"""Composition root: monta os módulos, conecta a UI e gerencia o ciclo de vida."""
from __future__ import annotations

import asyncio
import datetime
import logging
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from . import __version__
from .brain.agent import Agent
from .brain.providers.base import LLMProvider, ProviderError
from .brain.providers.offline import OfflineProvider
from .brain.providers.openai_compat import GEMINI_KEY, GeminiAuthError, GeminiProvider
from .config import Settings, overrides_path, save_overrides, secret
from .core.events import EventBus
from .core.logging_setup import setup_logging
from .core.orchestrator import Orchestrator
from .core.persona import Persona
from .core.state import AssistantState as S
from .core.state import StateMachine
from .memory.store import MemoryStore
from .news.aggregator import NewsAggregator
from .security.paths import PathGuard
from .security.permissions import PermissionManager
from .server.app import UIServer
from .shell import instance
from .core import ui_prefs
from .tools import all_tools, winapi
from .brain.learner import Learner
from .brain.skills import SkillStore
from .brain.vault import Vault
from .tools.apps import AppIndex
from .tools.base import ToolContext
from .tools.registry import ToolRegistry
from .tools.productivity import ReminderScheduler
from .tools.spotify import SpotifyClient
from .tools.system import disks, snapshot
from .tts.fx import PRESET_LABELS, PRESETS
from .tts.providers import EDGE_VOICES, provider_chain
from .tts.speaker import Speaker
from .voice import engines
from .web.search import WebSearch
from .finance.market import MarketData
from .profile import UserProfile
from .radar import Radar

log = logging.getLogger("sexta")


@dataclass
class Options:
    voice: bool = True
    prefetch: bool = True
    telemetry: bool = True


def build_providers(settings: Settings) -> list[LLMProvider]:
    llm = settings.llm
    factories = {
        "gemini": lambda: GeminiProvider(llm.gemini, llm.timeout_seconds),
        "offline": OfflineProvider,
    }
    chain = [name for name in dict.fromkeys(llm.chain) if name in factories]
    # Configurações antigas com somente provedores removidos passam a usar os provedores atuais.
    if chain in ([], ["offline"]) and any(name not in factories for name in llm.chain):
        chain = ["gemini", "offline"]
    if "offline" not in chain:
        chain.append("offline")
    return [factories[name]() for name in chain]


API_KEYS = (GEMINI_KEY,)
_KEY_RE = re.compile(r"^[A-Za-z0-9_\-.]{8,200}$")


def write_env_key(env_path: Path, name: str, value: str) -> None:
    """Grava/remove UMA linha NOME=valor no .env local (fora do Git). Não toca nas outras linhas."""
    if name not in API_KEYS:
        raise ValueError("chave não permitida")
    value = value.strip()
    if value and not _KEY_RE.match(value):
        raise ValueError("formato de chave inválido")
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    out, done = [], False
    for ln in lines:
        if ln.split("=", 1)[0].strip() == name:
            if value and not done:
                out.append(f"{name}={value}")
            done = True
        else:
            out.append(ln)
    if value and not done:
        out.append(f"{name}={value}")
    env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    if value:
        os.environ[name] = value
    else:
        os.environ.pop(name, None)


class SextaApp:
    def __init__(self, settings: Settings, options: Options | None = None) -> None:
        self.settings = settings
        self.options = options or Options()
        self.bus = EventBus()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.ready = asyncio.Event()
        self._tasks: list[asyncio.Task] = []
        self.voice_status: dict[str, Any] = {"mic": False, "wake": None, "stt": None, "error": None}

    # ------------------------------------------------------------- montagem
    async def start(self) -> None:
        s = self.settings
        setup_logging(s.logging.level, s.path(s.logging.dir))
        log.info("Iniciando %s v%s", s.assistant.name, __version__)
        self.loop = asyncio.get_running_loop()
        self.bus.bind_loop(self.loop)
        self.memory = MemoryStore(s.path(s.memory.db_path))
        self.state = StateMachine(self.bus)
        self.permissions = PermissionManager(self.bus, s.security.confirm_timeout_seconds)
        self.registry = ToolRegistry(self.permissions)
        for t in all_tools():
            self.registry.register(t)
        apps = AppIndex()
        self.services: dict[str, Any] = {
            "apps": apps, "paths": PathGuard(s.security.allowed_roots), "web": WebSearch(s.web),
            "news": NewsAggregator(s.news, self.bus), "spotify": SpotifyClient(s), "organize_plans": {},
            "reminders": ReminderScheduler(self.memory, self.bus),
            "market": MarketData(s.market.cache_seconds), "profile": UserProfile(s.profile, self.memory),
        }
        self.services["news"].affinity = self.services["profile"].affinity
        self.services["radar"] = Radar(s, self.bus, self.services["news"], self.services["market"],
                                       self.services["profile"], self.memory)
        self.services["reminders"].start()
        self._tasks.append(asyncio.create_task(asyncio.to_thread(apps.build)))
        self.agent = Agent(s, self.bus, self.memory, self.registry, build_providers(s), self.services)
        self._setup_brain()
        self.speaker = Speaker(s, self.bus)
        self._bg: set[asyncio.Task] = set()
        self.persona = Persona(s.assistant)
        self.orch = Orchestrator(s, self.bus, self.state, self.memory, self.agent, self.speaker, self.permissions,
                                 self.persona, self.services)
        self.bus.subscribe("reminder.due", self._on_reminder)
        self.bus.subscribe("learning.finished", self._on_learned)
        learner = self.services["learner"]
        learner.last_interaction = lambda: self.orch.last_interaction
        self.orch.learner = learner
        learner.start()
        self.services["radar"].speak = self._radar_speak
        self.services["radar"].start()
        self.server = UIServer(self.bus, s.root / "frontend", s.ui.host, s.ui.port)
        self.server.handler = self.handle_ui
        self.server.on_connect = self.on_connect
        await self.server.start()
        self.server.control = self._control_action
        instance.write(s.path("data/instance.json"), self.server.port, self.server.control_token)
        if self.options.voice:
            self._tasks.append(asyncio.create_task(self.setup_voice()))
        if self.options.prefetch and s.news.prefetch_on_start:
            self._tasks.append(asyncio.create_task(self._prefetch()))
        if self.options.telemetry:
            self._tasks.append(asyncio.create_task(self._telemetry()))
        self._tasks.append(asyncio.create_task(self._check_gemini_on_start()))
        if self.options.voice:
            self._tasks.append(asyncio.create_task(
                self.speaker.prewarm(self.persona.common_phrases(datetime.datetime.now()))))
        await self.state.set(S.STANDBY, "boot")
        self.ready.set()

    async def _control_action(self, action: str) -> None:
        """Pedido de outra execução (atalho do Menu Iniciar com a Sexta já rodando em segundo plano)."""
        if action == "activate":
            await self.orch.activate(source="shortcut")
        elif action == "quit":        # pedido do desinstalador/atualizador: fecha para liberar os arquivos
            await self.bus.publish("window.mode", {"mode": "quit"})
        else:
            await self.bus.publish("window.mode", {"mode": "show"})

    async def setup_voice(self) -> None:
        from .voice.input import VoiceInput

        s = self.settings
        a = s.activation
        # STT
        stt = None
        try:
            if s.stt.engine == "faster_whisper":
                stt = engines.FasterWhisperSTT(s.stt.model, s.stt.device, s.stt.compute_type, s.path(s.stt.model_dir))
        except engines.EngineUnavailable as e:
            log.info("%s", e)
        if stt is None:
            try:
                stt = engines.VoskSTT(s.path(a.vosk_model), s.audio.sample_rate)
            except engines.EngineUnavailable as e:
                log.info("%s", e)
        self.orch.stt = stt
        self.voice_status["stt"] = stt.name if stt else None
        # Microfone
        voice = VoiceInput(s, self.bus, self.loop, self.orch.on_wake, self.orch.on_command_audio)
        if not await asyncio.to_thread(voice.start):
            self.voice_status["error"] = voice.error
            await self.publish_voice_status()
            return
        self.orch.voice = voice
        self.voice_status["mic"] = True
        # Wake word
        try:
            if a.wake_engine == "openwakeword" and a.openwakeword_model:
                voice.wake = await asyncio.to_thread(engines.OpenWakeWordEngine, s.path(a.openwakeword_model),
                                                     a.short_phrase)
            elif a.wake_engine == "vosk":
                wake = await asyncio.to_thread(engines.VoskWake, s.path(a.vosk_model), a.full_phrase,
                                               a.short_phrase, s.audio.sample_rate, a.min_confidence)
                wake.allow_short = self.orch.armed
                voice.wake = wake
        except engines.EngineUnavailable as e:
            self.voice_status["error"] = str(e)
            log.warning("Palavra de ativação indisponível: %s", e)
        self.voice_status["wake"] = voice.wake.name if voice.wake else None
        voice.listen_wake()
        await self.publish_voice_status()
        if isinstance(stt, engines.FasterWhisperSTT):   # carrega/baixa o modelo em segundo plano
            try:
                await asyncio.to_thread(stt.warmup)
            except Exception as e:  # noqa: BLE001
                log.warning("Whisper indisponível (%s); usando Vosk se possível", e)
                try:
                    self.orch.stt = engines.VoskSTT(s.path(a.vosk_model), s.audio.sample_rate)
                except engines.EngineUnavailable:
                    self.orch.stt = None
                self.voice_status["stt"] = self.orch.stt.name if self.orch.stt else None
                await self.publish_voice_status()

    def _setup_brain(self) -> None:
        """Cérebro (Obsidian): índice, habilidades e estudo autônomo."""
        s = self.settings
        ob = s.obsidian
        brain = s.path(ob.brain_path)
        user_vault = Path(ob.vault_path).expanduser() if ob.vault_path.strip() else None
        vault = Vault(brain, user_vault, s.path(ob.index_path), ob.exclude)
        risks = {d["name"]: d["risk"] for d in self.registry.describe()}
        skills = SkillStore(vault, self.memory, risks)
        roots = [str(brain)] + ([str(user_vault)] if user_vault else [])
        self.services.update({"vault": vault, "skills": skills, "vault_guard": PathGuard(roots),
                              "learner": Learner(s, self.bus, self.memory, self.agent, self.services["web"], skills,
                                                 self.registry)})
        self._tasks.append(asyncio.create_task(self._vault_watch()))

    async def _vault_watch(self) -> None:
        """Mantém o índice atualizado (varredura incremental por data de modificação)."""
        while True:
            try:
                await asyncio.to_thread(self.services["vault"].scan)
            except Exception:  # noqa: BLE001
                log.exception("Falha ao indexar o cofre")
            await asyncio.sleep(120)

    async def _on_reminder(self, topic: str, r: dict) -> None:
        late = " (atrasado: o computador estava desligado)" if r.get("late_seconds", 0) > 120 else ""
        await self.bus.publish("window.mode", {"mode": "show"})
        await self.orch.say(f"Lembrete, {self.persona.title}: {r['text']}.{late}", kind="reminder")
        await self.orch.after_reply("text")

    async def _radar_speak(self, text: str) -> None:
        """Fala um aviso do radar só se a assistente estiver acordada e ociosa (nunca interrompe)."""
        if self.state.state in (S.STANDBY, S.BOOTING) or self.orch.busy():
            return
        await self.orch.say(text, kind="radar")

    async def _on_learned(self, topic: str, d: dict) -> None:
        """Estudo terminou com o usuário presente (ex.: "estude sobre X"): conta na hora e mostra o mapa.
        Em espera (madrugada), o anúncio fica para quando ele chamar."""
        learned = [x for x in d.get("learned", []) if x.get("id")]
        if not learned or self.state.state in (S.STANDBY, S.BOOTING) or self.orch.busy():
            return
        names = [x["nome"] for x in learned]
        self.orch.learner.mark_announced()
        await self.bus.publish("ui.layout", {"mode": "brain", "highlight": [x["id"] for x in learned]})
        what = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]
        await self.orch.say(f"Terminei de estudar, {self.persona.title}. Aprendi: {what}. Já está no meu mapa neural.",
                            kind="learned")
        await self.orch.after_reply("text")

    async def publish_voice_status(self) -> None:
        await self.bus.publish("voice.status", {**self.voice_status, "tts": self.speaker.status(),
                                                "armed": self.orch.armed})

    async def _prefetch(self) -> None:
        await asyncio.sleep(3)
        try:
            await self.services["news"].collect(None, emit=False)
            log.info("Notícias pré-carregadas: %d", len(self.services["news"].last_result))
        except Exception:  # noqa: BLE001
            log.exception("Pré-carregamento de notícias falhou")

    async def _telemetry(self) -> None:
        tick = 0
        while True:
            await asyncio.sleep(2.5)
            if not self.server.clients:
                continue
            try:
                data = await asyncio.to_thread(snapshot)
                if tick % 12 == 0:
                    self._disks = await asyncio.to_thread(disks)
                data["disks"] = getattr(self, "_disks", [])
                tick += 1
                await self.bus.publish("system.telemetry", data)
            except Exception:  # noqa: BLE001
                log.debug("telemetria falhou", exc_info=True)

    def _gemini(self) -> GeminiProvider:
        for provider in self.agent.providers:
            if isinstance(provider, GeminiProvider):
                return provider
        return GeminiProvider(self.settings.llm.gemini, self.settings.llm.timeout_seconds)

    async def _check_gemini_on_start(self) -> None:
        for provider in self.agent.providers:
            if isinstance(provider, GeminiProvider):
                try:
                    await provider.check_configured_key()
                except GeminiAuthError as error:
                    await self.bus.publish("brain.error", {"provider": "gemini", "error": str(error)})
                except ProviderError as error:
                    log.info("%s", error)
        await self.agent.pick_provider()

    # ------------------------------------------------------------------- UI
    async def on_connect(self, ws) -> None:
        p = self.agent.active
        await self.server.send(ws, "hello.ok", {
            "version": __version__, "config": self.settings.public(), "state": self.state.state.value,
            "provider": {"name": p.name, "label": p.label, "limited": p.limited} if p else None,
            "voice": {**self.voice_status, "tts": self.speaker.status(), "armed": self.orch.armed},
            "tools": self.registry.describe(), "platform": sys.platform,
            "news_ready": bool(self.services["news"].last_result),
            "pending": [pc.public() for pc in self.permissions.pending.values()],
            "prefs": ui_prefs.load(self.settings.path("data/ui_prefs.json")),
        })

    async def handle_ui(self, topic: str, data: dict[str, Any], ws) -> None:
        o = self.orch
        if topic == "ui.text":
            await o.handle_text(str(data.get("text", ""))[:2000], source="text")
        elif topic == "ui.activate":
            await o.activate(source="ui")
        elif topic == "ui.listen":
            if o.voice and o.voice.enabled:
                o.speaker.stop()
                await o.listen()
            else:
                await self.bus.publish("assistant.message", {"kind": "error",
                                                             "text": self.voice_status.get("error") or
                                                             "Microfone indisponível."})
        elif topic == "ui.stop":
            await o.stop()
        elif topic == "ui.mic":
            await self.set_mic(bool(data.get("enabled")))
        elif topic == "ui.confirm":
            self.permissions.resolve(str(data.get("id", "")), bool(data.get("approved")), "click")
        elif topic == "ui.news":
            cats = [c for c in data.get("categories") or [] if isinstance(c, str)]
            await self.bus.publish("ui.layout", {"mode": "news", "categories": cats})
            await self.services["news"].collect(cats or None, emit=True)
        elif topic == "ui.memory.list":
            await self.server.send(ws, "memory.list", {"memories": self.memory.list_memories(),
                                                       "conversations": self.memory.conversation_preview(15),
                                                       "audit": self.memory.audit_entries(30)})
        elif topic == "ui.memory.delete":
            self.memory.delete_memory(int(data.get("id", 0)))
            await self.handle_ui("ui.memory.list", {}, ws)
        elif topic == "ui.history.get":
            cid = int(data.get("id", 0))
            await self.server.send(ws, "history.messages", {"id": cid, "messages": self.memory.recent_messages(cid, 200)})
        elif topic == "ui.history.delete":
            cid = int(data.get("id", 0))
            self.memory.delete_conversation(cid)
            if o.conversation_id == cid:
                o.conversation_id = None
            await self.handle_ui("ui.memory.list", {}, ws)
        elif topic == "ui.memory.clear":
            what = data.get("what")
            if what == "memories":
                self.memory.clear_memories()
            elif what == "history":
                self.memory.clear_history()
                o.conversation_id = None
            await self.handle_ui("ui.memory.list", {}, ws)
        elif topic == "ui.window":
            await self.bus.publish("window.mode", {"mode": str(data.get("mode", "show"))})
        elif topic == "ui.open_url":
            url = str(data.get("url", ""))
            if urlparse(url).scheme in ("http", "https"):
                await asyncio.to_thread(winapi.open_target, url)
        elif topic == "ui.standby":
            await o.go_standby()
        elif topic == "ui.spotify.connect":
            # Clique explícito do usuário; passa pela camada de ferramentas (validação, permissões, auditoria).
            # Em segundo plano: a autorização espera o retorno do navegador por até 3 minutos.
            async def connect() -> None:
                ctx = ToolContext(self.settings, self.bus, self.memory, self.services, None)
                await self.registry.call("spotify_connect", {}, ctx)
                await self.server.send(ws, "status", await self.status())
            self._bg.add(t := asyncio.get_running_loop().create_task(connect()))
            t.add_done_callback(self._bg.discard)
        elif topic == "ui.news.read":
            await o.read_news_item(str(data.get("id", "")))
        elif topic == "ui.brain.graph":
            v = self.services["vault"]
            await asyncio.to_thread(v.scan)
            hl = [str(x) for x in data.get("highlight", [])][:20]
            g = await asyncio.to_thread(v.graph, self.settings.obsidian.show_vault_in_map, 250, hl)
            await self.server.send(ws, "brain.graph", g)
        elif topic == "ui.skills.list":
            await self.server.send(ws, "skills.list", await self.skills_payload())
        elif topic == "ui.skills.status":
            # Mudança de status pelo usuário (clique): só altera notas de habilidade do próprio cérebro.
            await asyncio.to_thread(self.services["skills"].set_status, str(data.get("id", "")), str(data.get("status", "")))
            await asyncio.to_thread(self.services["vault"].scan)
            await self.server.send(ws, "skills.list", await self.skills_payload())
        elif topic == "ui.study.now":
            learner = self.services["learner"]
            if not learner.running:
                t = asyncio.get_running_loop().create_task(learner.session(reason="botão Estudar agora"))
                self._bg.add(t)
                t.add_done_callback(self._bg.discard)
        elif topic == "ui.status":
            if data.get("persist"):
                self._persist_ui()
            await self.server.send(ws, "status", await self.status())
        elif topic == "ui.setting":
            # Ajustes de sessão (lista fechada de chaves); "persist" grava só em data/ui_overrides.json.
            key, val = str(data.get("key", "")), bool(data.get("value"))
            if key == "barge_in":
                self.settings.activation.barge_in = val
            elif key == "speech":
                self.speaker.muted = not val
                if not val:
                    self.speaker.stop()
            if data.get("persist"):
                self._persist_ui()
            await self.server.send(ws, "status", await self.status())
        elif topic == "ui.prefs":
            await asyncio.to_thread(ui_prefs.update, self.settings.path("data/ui_prefs.json"), data)
        elif topic == "ui.apikey":
            name = str(data.get("name", ""))
            value = str(data.get("value", "")).strip()
            try:
                if name != GEMINI_KEY or (value and not _KEY_RE.fullmatch(value)):
                    raise ValueError("Informe uma chave do Google AI Studio no campo Gemini.")
                if value:
                    await self._gemini().verify_key(value)
                await asyncio.to_thread(write_env_key, self.settings.root / ".env", name, value)
                await self.agent.pick_provider()
                text = "Chave do Gemini verificada e salva." if value else "Chave do Gemini removida."
                await self.bus.publish("assistant.message", {"kind": "info", "text": text})
            except (ValueError, OSError, ProviderError) as e:
                await self.bus.publish("assistant.message", {"kind": "error", "text": str(e)})
            await self.server.send(ws, "status", await self.status())
        elif topic == "ui.voice":
            await self.set_voice(data.get("voice"), data.get("preset"), bool(data.get("persist", True)))
            await self.server.send(ws, "status", await self.status())
        elif topic == "ui.voice.test":
            if not self.speaker.speaking:
                await self.orch.say(f"Olá, {self.orch.persona.title}. Esta é a minha voz. "
                                    "Estou aqui sempre que precisar.", kind="reply")
                await self.orch.after_reply("text")
        elif topic == "ui.autostart":
            from .shell import autostart
            ok = await asyncio.to_thread(autostart.set_enabled, bool(data.get("enabled")), self.settings.root)
            if not ok:
                await self.bus.publish("assistant.message", {"kind": "error",
                                                             "text": "Não consegui alterar a inicialização com o Windows."})
            await self.server.send(ws, "status", await self.status())

    def _persist_ui(self) -> None:
        t = self.settings.tts
        save_overrides(self.settings.overrides_file or overrides_path(self.settings.root),
                       {"activation": {"barge_in": self.settings.activation.barge_in},
                        "tts": {"speak": not self.speaker.muted, "provider": t.provider, "voice": t.voice,
                                "fx": {"preset": t.fx.preset}}})

    async def set_voice(self, voice: Any = None, preset: Any = None, persist: bool = True) -> None:
        """Troca voz/timbre em tempo real (escolha do usuário no painel). Só valores de listas fechadas."""
        t = self.settings.tts
        if isinstance(voice, str) and voice:
            if voice in EDGE_VOICES:
                t.provider, t.voice = "edge", voice
            elif voice in ("kokoro", "winrt", "sapi", "gemini"):
                t.provider = voice
                t.voice = "pf_dora" if voice == "kokoro" else ""
            self.speaker.stop()
            self.speaker.set_chain(await asyncio.to_thread(provider_chain, self.settings))
            await self.bus.publish("voice.tts", self.speaker.status())
        if isinstance(preset, str) and preset in (*PRESETS, "personalizado"):
            t.fx.preset, t.fx.enabled = preset, True
        if persist:
            self._persist_ui()

    def voice_options(self) -> dict[str, Any]:
        from .shell import autostart

        t = self.settings.tts
        voices = [{"id": k, "label": v} for k, v in EDGE_VOICES.items()]
        voices += [{"id": "gemini", "label": "Gemini (precisa de GEMINI_API_KEY)"},
                   {"id": "kokoro", "label": "Kokoro (offline)"}, {"id": "winrt", "label": "Voz do Windows"}]
        current = t.voice if t.provider == "edge" else t.provider
        return {"voice": current, "preset": t.fx.preset if t.fx.enabled else "natural", "voices": voices,
                "presets": [{"id": k, "label": v} for k, v in PRESET_LABELS.items()],
                "autostart": autostart.is_enabled(), "autostart_supported": sys.platform == "win32"}

    async def skills_payload(self) -> dict[str, Any]:
        store = self.services["skills"]
        uses = store.uses()
        skills = await asyncio.to_thread(store.all)
        return {"skills": [sk.public(uses.get(sk.id, 0)) for sk in skills], "study": self.services["learner"].status(),
                "brain_path": str(store.vault.brain),
                "vault_path": str(store.vault.user_vault) if store.vault.user_vault else ""}

    async def status(self) -> dict[str, Any]:
        """Diagnóstico para o painel 'Sistema' (somente leitura, sem segredos)."""
        llm = []
        for p in self.agent.providers:
            try:
                ok = await asyncio.wait_for(p.available(), 4)
            except Exception:  # noqa: BLE001
                ok = False
            llm.append({"name": p.name, "label": p.label, "available": ok, "limited": p.limited,
                        "active": p is self.agent.active})
        news = self.services["news"]
        sp = self.services["spotify"]
        return {
            "version": __version__, "platform": sys.platform, "llm": llm,
            "voice": {**self.voice_status, "armed": self.orch.armed},
            "tts": {**self.speaker.status(), "muted": self.speaker.muted,
                    "chain": [t.name for t in self.speaker.chain]},
            "settings": {"barge_in": self.settings.activation.barge_in, "speech": not self.speaker.muted},
            "voice_opts": self.voice_options(),
            "keys": {k: bool(secret(k)) for k in API_KEYS},
            "gemini_key_rejected": self._gemini().key_rejected,
            "spotify": {"configured": sp.configured, "authorized": sp.authorized},
            "news": {"items": len(news.last_result), "last_fetch": news.last_fetch},
            "reminders": len(self.services["reminders"].all()),
            "roots": [str(r) for r in self.services["paths"].roots],
            "tools": len(self.registry.describe()),
            "perf": self.agent.traces.summary(),
        }

    async def set_mic(self, enabled: bool) -> None:
        v = self.orch.voice
        if enabled and not v:
            await self.setup_voice()
        elif v:
            if enabled:
                await asyncio.to_thread(v.start)
                v.listen_wake()
            else:
                v.stop()
        self.voice_status["mic"] = bool(self.orch.voice and self.orch.voice.enabled)
        await self.publish_voice_status()

    async def shutdown(self) -> None:
        for t in self._tasks:
            t.cancel()
        if self.services["reminders"]._task:
            self.services["reminders"]._task.cancel()
        rt = self.services["radar"]._task
        if rt:
            rt.cancel()
        lt = self.services["learner"]._task
        if lt:
            lt.cancel()
        # Encerra o turno em andamento ANTES de fechar memória/cérebro (ele ainda grava "(interrompido)").
        turn = self.orch._task
        if turn and not turn.done():
            turn.cancel()
            await asyncio.gather(turn, return_exceptions=True)
        pending = [t for t in [*self._tasks, lt] if t and not t.done()]
        if pending:
            await asyncio.wait(pending, timeout=2)
        self.services["vault"].close()
        if self.orch.voice:
            self.orch.voice.stop()
        self.speaker.stop()
        await self.server.stop()
        instance.clear(self.settings.path("data/instance.json"))
        self.memory.close()
