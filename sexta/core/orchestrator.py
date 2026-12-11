"""Orquestrador: ativação → escuta → cérebro → fala, com interrupção imediata a qualquer momento."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re
import time

from ..brain.agent import Agent, speakable
from ..brain.learner import GAP_RE
from ..brain.providers.base import ProviderError
from ..config import Settings
from ..memory.store import MemoryStore
from ..security.permissions import PermissionManager
from ..tools.base import Turn
from ..tts.speaker import Speaker
from ..voice.engines import STTEngine, normalize_phrase
from .events import EventBus
from .persona import Persona
from .state import AssistantState as S
from .state import StateMachine

log = logging.getLogger(__name__)

STOP_RE = re.compile(r"^(pare|para|parar|chega|cancela|cancelar|cancele|silencio|quieta|stop|interromper|"
                     r"interrompa|pode parar)( tudo| agora| por favor)?$")
YES_RE = re.compile(r"^(sim|quero|claro|pode|pode sim|por favor|com certeza|manda|mostra|mostre|vamos|ok|okay|"
                    r"isso|positivo|sim por favor|quero sim|pode mostrar)\b")
NO_RE = re.compile(r"^(nao|agora nao|depois|dispenso|negativo|nao obrigado|deixa)\b")
CONFIRM_RE = re.compile(r"^(confirmo|autorizo|confirmar|autorizado|pode executar|sim confirmo)\b")
DENY_RE = re.compile(r"^(nao autorizo|negar|nego|cancela|cancelar|nao)\b")
CONTINUE_RE = re.compile(r"^(pode )?(continue|continua|continuar|prossiga|prossegue|segue|siga|termine|termina|terminar)"
                         r"( falando| de falar| o que estava (falando|dizendo)| por favor)?$"
                         r"|^(onde|aonde) (voce|vc) (parou|estava)\b"
                         r"|^o que (voce|vc) (estava|tava) (falando|dizendo)\b")
RESUME_TTL = 15 * 60


class Orchestrator:
    def __init__(self, settings: Settings, bus: EventBus, state: StateMachine, memory: MemoryStore, agent: Agent,
                 speaker: Speaker, permissions: PermissionManager, persona: Persona, services: dict,
                 stt: STTEngine | None = None) -> None:
        self.settings = settings
        self.bus = bus
        self.state = state
        self.memory = memory
        self.agent = agent
        self.speaker = speaker
        self.permissions = permissions
        self.persona = persona
        self.services = services
        self.stt = stt
        self.voice = None                 # VoiceInput, atribuído pelo app quando o microfone está disponível
        self.learner = None               # Learner (aprendizado autônomo), atribuído pelo app
        self.armed = settings.activation.arming_scope == "never"
        self.resume_text = ""                 # fala interrompida que ainda pode ser retomada ("pode continuar")
        self.resume_at = 0.0
        self.cancelled_request = ""           # pedido interrompido antes de a resposta ficar pronta
        self.pending_offer: str | None = None
        self.conversation_id: int | None = None
        self.last_interaction: float | None = memory.kv_get("last_interaction")
        self._task: asyncio.Task | None = None
        self._turn: Turn | None = None
        self._idle_task: asyncio.Task | None = None
        self._hide_task: asyncio.Task | None = None
        if settings.activation.arming_scope == "day" and memory.kv_get("armed_day") == dt.date.today().isoformat():
            self.armed = True

    # ---------------------------------------------------------------- util
    def _touch(self) -> None:
        self.last_interaction = time.time()
        self.memory.kv_set("last_interaction", self.last_interaction)

    def _conversation(self) -> int:
        if self.conversation_id is None or (self.last_interaction and time.time() - self.last_interaction > 1800):
            self.conversation_id = self.memory.new_conversation()
        return self.conversation_id

    def _arm(self) -> None:
        self.armed = True
        self.memory.kv_set("armed_day", dt.date.today().isoformat())
        if self.voice and self.voice.wake is not None and hasattr(self.voice.wake, "allow_short"):
            self.voice.wake.allow_short = True
        self.bus.emit("activation.armed", {"armed": True})

    async def set_state(self, st: str | S, detail: str = "") -> None:
        await self.state.set(S(st) if isinstance(st, str) else st, detail=detail)

    def busy(self) -> bool:
        return self._task is not None and not self._task.done()

    # ------------------------------------------------------------ ativação
    def on_wake(self, phrase: str) -> None:
        """Chamado (no loop) quando a palavra de ativação é detectada."""
        full = normalize_phrase(self.settings.activation.full_phrase)
        if not self.armed and phrase != full:
            log.info("Ignorando '%s': a primeira ativação exige a frase completa.", phrase)
            self.voice and self.voice.listen_wake()
            return
        if self.speaker.speaking:
            self.speaker.stop()               # barge-in: cala na hora; activate() cancela o resto
        asyncio.get_running_loop().create_task(self.activate(source="voice", phrase=phrase))

    async def activate(self, source: str = "voice", phrase: str = "") -> None:
        """Desperta: mostra a interface, cumprimenta e começa a escutar."""
        if self.busy():
            await self.stop(silent=True)
        first = not self.armed
        if first:
            self._arm()
        if self._hide_task:
            self._hide_task.cancel()
        await self.bus.publish("window.mode", {"mode": "show"})
        await self.bus.publish("activation", {"source": source, "first": first, "phrase": phrase})
        hours = (time.time() - self.last_interaction) / 3600 if self.last_interaction else None
        news = self.services.get("news")
        news_ready = bool(news and news.last_result)
        learned: list[dict] = []
        if self.learner is not None:
            self.learner.pause()              # o usuário chegou: estudo em segundo plano cede a vez
            learned = self.learner.unannounced()
        if first or hours is None or hours >= 0.5:
            text, offer = self.persona.greeting(dt.datetime.now(), hours, news_ready and not learned)
        else:
            text, offer = self.persona.wake_ack(), False
        if learned:
            # Aprendeu algo enquanto o usuário estava fora: conta e mostra o mapa neural (sem oferecer notícias agora).
            names = [str(item.get("nome", "")) for item in learned if item.get("nome")] or ["uma habilidade"]
            text, offer = self.persona.learned(names, dt.datetime.now()), False
            self.learner.mark_announced()
            await self.bus.publish("ui.layout", {"mode": "brain", "highlight": [i.get("id") for i in learned]})
        self.pending_offer = "news" if offer else None
        self._touch()
        if not await self.say(text, kind="greeting"):
            return                            # interrompida (barge-in/parar): quem interrompeu assume
        await self.listen()

    async def listen(self) -> None:
        if self.voice and self.voice.enabled:
            await self.set_state(S.LISTENING)
            self.voice.endpointer.cfg.start_timeout = 6.0
            self.voice.listen_command()
        else:
            await self.set_state(S.AWAITING, "Digite um comando")
            self._resume_wake()
            self._schedule_idle()

    def on_command_audio(self, audio: bytes | None) -> None:
        asyncio.get_running_loop().create_task(self._handle_audio(audio))

    async def _handle_audio(self, audio: bytes | None) -> None:
        if audio is None:   # ninguém falou
            await self.go_standby()
            return
        if self.stt is None:
            await self.say("O reconhecimento de fala não está disponível. Pode digitar o comando.")
            await self.go_standby()
            return
        await self.set_state(S.PROCESSING, "Transcrevendo…")
        try:
            text = await asyncio.to_thread(self.stt.transcribe, audio, self.settings.audio.sample_rate)
        except Exception as e:  # noqa: BLE001
            log.exception("Falha na transcrição")
            await self.error(f"Falha no reconhecimento de fala: {e}")
            return
        await self.bus.publish("transcript.final", {"text": text})
        if not text.strip():
            await self.go_standby()
            return
        await self.handle_text(text, source="voice")

    # --------------------------------------------------------------- turnos
    async def handle_text(self, text: str, source: str = "text") -> None:
        text = text.strip()
        if not text:
            return
        n = normalize_phrase(text)
        n = re.sub(r"^(sexta feira|sexta)\s+", "", n)
        await self.bus.publish("user.message", {"text": text, "source": source})
        if STOP_RE.match(n):
            await self.stop()
            return
        if CONTINUE_RE.match(n) and await self.resume(source):
            return
        if self.permissions.pending:
            if CONFIRM_RE.match(n) and self.permissions.resolve_latest_by_voice(True):
                return
            if DENY_RE.match(n) and self.permissions.resolve_latest_by_voice(False):
                return
        if n in ("hora de trabalhar", normalize_phrase(self.settings.activation.full_phrase)):
            if not self.armed:
                self._arm()
            await self.activate(source=source)
            return
        if self.busy():
            await self.stop(silent=True)
        offer, self.pending_offer = self.pending_offer, None
        if offer == "news":
            if YES_RE.match(n):
                self._touch()
                turn = Turn(text, source)
                self._turn = turn
                self._task = asyncio.get_running_loop().create_task(self._briefing_task(turn, {}))
                return
            elif NO_RE.match(n):
                self._touch()
                await self.say(f"Tudo bem, {self.persona.title}. Estou à disposição.")
                await self.after_reply(source)
                return
        self._touch()
        turn = Turn(text, source)
        self._turn = turn
        self._task = asyncio.get_running_loop().create_task(self._run_turn(turn))

    async def _run_turn(self, turn: Turn) -> None:
        conv = self._conversation()
        self.memory.add_message(conv, "user", turn.user_text, {"source": turn.source})

        async def on_state(st: str, detail: str) -> None:
            await self.set_state(st, detail)

        early = (_EarlySpeech(self, turn) if self.settings.llm.early_speech and self.speaker.enabled
                 and not self.speaker.muted else None)
        try:
            reply = await self.agent.respond(turn, conv, on_state)
        except asyncio.CancelledError:
            self.memory.add_message(conv, "assistant", "(interrompido antes de responder)", {"interrupted": True})
            self.cancelled_request = turn.user_text
            raise
        except ProviderError as e:
            await self.error(str(e))
            return
        except Exception as e:  # noqa: BLE001
            log.exception("Erro no turno")
            await self.error(f"Algo deu errado: {e}")
            return
        finally:
            if early:
                early.close()
        self.memory.add_message(conv, "assistant", reply)
        self.cancelled_request = ""
        if self.learner is not None and GAP_RE.search(reply[:400]):
            self.learner.add_gap(turn.user_text)   # lacuna: vira tema de estudo na próxima sessão
        await self.bus.publish("assistant.message", {"id": turn.id, "text": reply,
                                                     "provider": self.agent.active.name if self.agent.active else ""})
        limit = 420 if turn.source == "voice" else 260
        rest = reply
        if early and early.spoken:
            tail = reply[len(early.spoken):] if reply.startswith(early.spoken) else ""
            try:
                ok = await early.wait()
            except asyncio.CancelledError:
                self._set_resume(f"{self.speaker.remainder} {tail}")
                raise
            if not ok:
                # fala inicial interrompida: guarda o que faltou (o trecho cortado + o resto da resposta)
                self._set_resume(f"{self.speaker.remainder} {tail}")
                return
            if reply.startswith(early.spoken):
                rest = reply[len(early.spoken):]
                limit = max(0, limit - len(early.spoken))
        if turn.followup.get("morning") is not None:
            await self.morning(**turn.followup["morning"])
            await self.after_reply(turn.source)
            return
        if turn.followup.get("present_news") is not None:
            if rest.strip() and limit:
                if not await self.say(speakable(rest, 160), kind="reply", show=False):
                    return
            await self.present_news(**turn.followup["present_news"])
            await self.after_reply(turn.source)
            return
        if rest.strip() and limit:
            await self.say(speakable(rest, limit), kind="reply", show=False)
        await self.after_reply(turn.source)

    async def _briefing_task(self, turn: Turn, opts: dict) -> None:
        try:
            await (self.present_news(**opts) if opts else self.morning())
        except Exception:  # noqa: BLE001
            log.exception("Falha na apresentação das notícias")
            await self.error("Não consegui apresentar as notícias agora.")
            return
        await self.after_reply(turn.source)

    async def read_news_item(self, item_id: str) -> None:
        """Releitura de uma notícia escolhida na apresentação (clique numa janela lateral)."""
        card = getattr(self, "_brief_cards", {}).get(item_id)
        if card is not None:
            if self.busy():
                await self.stop(silent=True)
            await self.bus.publish("news.focus", {"id": item_id})
            await self.say(card["speech"], kind="news", show=False)
            await self.set_state(S.AWAITING)
            return
        news = self.services.get("news")
        items = news.last_result if news else []
        idx = next((i for i, it in enumerate(items) if it.id == item_id), -1)
        if idx < 0:
            return
        if self.busy():
            await self.stop(silent=True)
        self._touch()
        item = items[idx]

        async def run() -> None:
            await self.bus.publish("news.focus", {"id": item.id, "index": idx, "total": len(items)})
            line = self.persona.news_line(item, 0, 1).split(": ", 1)[-1]
            if await self.say(line, kind="news", show=False):
                await self.after_reply("text")

        self._task = asyncio.get_running_loop().create_task(run())

    async def morning(self, news_count: int = 4) -> bool:
        """Rotina de "bom dia": cartões passam pelo centro enquanto são narrados (agenda, clima, o que pede atenção,
        mercado, notícias com foto) e depois se alinham numa fileira, deixando o centro livre."""
        from .briefing_cards import build_cards
        await self.bus.publish("ui.layout", {"mode": "briefing"})
        await self.bus.publish("brief.loading", {"title": "Atualizando o radar de notícias…",
                                                 "subtitle": "Consolidando agenda, clima, mercado e manchetes para o seu briefing.",
                                                 "steps": ["agenda", "clima", "mercado", "notícias"]})
        await self.set_state(S.SEARCHING, "morning")
        from .persona import period
        greet = {"manha": "Bom dia", "tarde": "Boa tarde", "noite": "Boa noite", "madrugada": "Olá"}[period(dt.datetime.now())]
        greet = f"{greet}, {self.persona.title}. Um instante, estou reunindo o seu briefing."
        speak_task = asyncio.create_task(self.say(greet, kind="news", show=False))
        cards = await build_cards(self.settings, self.services, self.persona, news_count)
        await speak_task
        if not cards:
            await self.bus.publish("news.briefing", {"stage": "end", "items": []})
            await self.say(f"Não consegui reunir informações agora, {self.persona.title}.", kind="news")
            return False
        await self.bus.publish("news.briefing", {"stage": "start", "items": [c["item"] for c in cards]})
        self._brief_cards = {c["item"]["id"]: c for c in cards}
        completed = True
        for idx, c in enumerate(cards):
            await self.bus.publish("news.focus", {"id": c["item"]["id"], "index": idx, "total": len(cards)})
            if not await self.say(c["speech"], kind="news", show=False):
                completed = False
                break
        await self.bus.publish("news.briefing", {"stage": "end", "completed": completed})
        if completed:
            await self.say(f"É isso por agora, {self.persona.title}. O radar continua de olho.", kind="news", show=False)
        return completed

    async def present_news(self, categories: list[str] | None = None, count: int = 5) -> bool:
        """Apresentação guiada: cada notícia vai ao centro da tela enquanto é narrada; as já narradas se
        organizam nos arredores. Interrompível a qualquer momento (parar / barge-in)."""
        news = self.services.get("news")
        if news is None:
            return False
        await self.bus.publish("ui.layout", {"mode": "briefing"})
        fresh = news.last_result and news.last_fetch and time.time() - news.last_fetch < 1800 and not categories
        if not fresh:
            await self.set_state(S.SEARCHING, "get_news")
            await news.collect(categories or None, emit=False)
        items = [i for i in news.last_result if not categories or i.category in categories][:max(1, min(8, count))]
        if not items:
            await self.bus.publish("news.briefing", {"stage": "end", "items": []})
            await self.say(f"Não consegui obter notícias agora, {self.persona.title}. Verifique a conexão.", kind="news")
            return False
        await self.bus.publish("news.briefing", {"stage": "start", "items": [i.public() for i in items]})
        completed = True
        for idx, item in enumerate(items):
            await self.bus.publish("news.focus", {"id": item.id, "index": idx, "total": len(items)})
            if not await self.say(self.persona.news_line(item, idx, len(items)), kind="news", show=False):
                completed = False
                break
        await self.bus.publish("news.briefing", {"stage": "end", "completed": completed})
        if completed:
            await self.say(self.persona.news_close(), kind="news", show=False)
        return completed

    async def after_reply(self, source: str) -> None:
        if source == "voice" and self.voice and self.voice.enabled:
            await self.set_state(S.LISTENING, "follow-up")
            self.voice.endpointer.cfg.start_timeout = self.settings.activation.follow_up_seconds
            self.voice.listen_command()
        else:
            await self.set_state(S.AWAITING)
            self._resume_wake()
            self._schedule_idle()

    def _resume_wake(self) -> None:
        """Volta a escutar a palavra de ativação (ex.: depois de responder a um comando digitado)."""
        if self.voice and self.voice.enabled:
            self.voice.endpointer.cfg.start_timeout = 6.0
            self.voice.listen_wake()

    def _schedule_idle(self, seconds: float = 45) -> None:
        if self._idle_task:
            self._idle_task.cancel()

        async def idle() -> None:
            await asyncio.sleep(seconds)
            if self.state.state == S.AWAITING and not self.busy() and not self.permissions.pending:
                await self.go_standby()

        self._idle_task = asyncio.get_running_loop().create_task(idle())

    async def say(self, text: str, kind: str = "reply", show: bool = True) -> bool:
        if show:
            await self.bus.publish("assistant.message", {"text": text, "kind": kind})
        if self.voice and self.voice.enabled:
            # Barge-in (opcional): durante a fala, continua ouvindo só a palavra de ativação para poder ser interrompida.
            # Desligado se o próprio texto contém o nome (evita que a assistente se interrompa pelo alto-falante).
            name = normalize_phrase(self.settings.activation.short_phrase)
            if self.settings.activation.barge_in and self.armed and name not in normalize_phrase(text):
                self.voice.listen_wake()
            else:
                self.voice.mode = "idle"      # não escuta a própria voz
        await self.set_state(S.SPEAKING)
        try:
            ok = await self.speaker.say(text)
        except asyncio.CancelledError:
            if self.speaker.remainder and kind not in ("greeting", "ack"):
                self._set_resume(self.speaker.remainder)
            raise
        if not ok and self.speaker.remainder and kind not in ("greeting", "ack"):
            self._set_resume(self.speaker.remainder)
        return ok

    def _set_resume(self, text: str) -> None:
        text = " ".join(text.split())
        if text:
            self.resume_text, self.resume_at = text, time.time()

    async def resume(self, source: str) -> bool:
        """"Pode continuar": retoma a fala interrompida (ou refaz o pedido cortado antes da resposta).
        Funciona sem modelo de IA — o texto que faltava fica guardado aqui."""
        if self.resume_text and time.time() - self.resume_at < RESUME_TTL:
            text, self.resume_text = self.resume_text, ""
            if self.busy():
                await self.stop(silent=True)
            self._touch()
            if await self.say(text, kind="reply"):
                await self.after_reply(source)
            return True
        if self.cancelled_request:
            req, self.cancelled_request = self.cancelled_request, ""
            if self.busy():
                await self.stop(silent=True)
            self._touch()
            turn = Turn(req, source)
            self._turn = turn
            self._task = asyncio.get_running_loop().create_task(self._run_turn(turn))
            return True
        return False

    async def go_standby(self) -> None:
        await self.set_state(S.STANDBY)
        self._resume_wake()
        self._schedule_hide()

    def _schedule_hide(self) -> None:
        """Em espera por alguns minutos: o painel volta discretamente para a bandeja (continua ouvindo)."""
        minutes = self.settings.ui.auto_hide_minutes
        if self._hide_task:
            self._hide_task.cancel()
        if minutes <= 0:
            return

        async def hide() -> None:
            await asyncio.sleep(minutes * 60)
            if self.state.state == S.STANDBY and not self.busy() and not self.permissions.pending:
                await self.bus.publish("window.mode", {"mode": "hide"})

        self._hide_task = asyncio.get_running_loop().create_task(hide())

    async def error(self, message: str) -> None:
        await self.set_state(S.ERROR, message)
        await self.bus.publish("assistant.message", {"text": message, "kind": "error"})
        await asyncio.sleep(1.2)
        await self.speaker.say(speakable(message, 200))
        await self.set_state(S.AWAITING)
        self._resume_wake()
        self._schedule_idle()

    async def stop(self, silent: bool = False) -> None:
        """Interrupção imediata: cancela tarefa, fala, confirmações pendentes."""
        if self._turn:
            self._turn.cancel.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(self._task), 2)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):  # noqa: BLE001
                pass
        self.permissions.deny_all("stop")
        self.speaker.stop()
        await self.bus.publish("stopped", {})
        if not silent:
            await self.set_state(S.AWAITING, "Interrompido")
            self._resume_wake()
            self._schedule_idle(20)


class _EarlySpeech:
    """Fala a primeira frase da resposta assim que ela chega pelo streaming do modelo (menor latência percebida).
    O restante é falado depois, sem repetir o que já foi dito."""

    _END = re.compile(r"[.!?…](?=\s)")

    def __init__(self, orch: "Orchestrator", turn: Turn) -> None:
        self.orch = orch
        self.turn = turn
        self.buf = ""
        self.spoken = ""
        self.task: asyncio.Task | None = None
        self._unsub = orch.bus.subscribe("assistant.delta", self._on_delta)

    def _on_delta(self, topic: str, data: dict) -> None:
        if self.spoken or data.get("id") != self.turn.id:
            return
        self.buf += data.get("text", "")
        if "```" in self.buf or self.buf.lstrip().startswith(("-", "*", "#", "|", "1.")):
            return                              # listas/código: espera a resposta inteira
        m = self._END.search(self.buf, 20)
        if m and m.end() <= 200:
            self.spoken = self.buf[: m.end()]
            text = speakable(self.spoken)
            if text:
                self.task = asyncio.get_running_loop().create_task(self.orch.say(text, kind="reply", show=False))

    async def wait(self) -> bool:
        return await self.task if self.task else True

    def close(self) -> None:
        self._unsub()
