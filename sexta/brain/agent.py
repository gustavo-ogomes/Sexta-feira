"""Laço de raciocínio com ferramentas (ReAct / function calling) e cadeia de provedores com fallback."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re
import time
from typing import Awaitable, Callable

from ..config import Settings
from ..core.events import EventBus
from ..memory.store import MemoryStore
from ..tools.base import ToolContext, Turn
from ..tools.registry import ToolRegistry
from .prompts import system_prompt
from .traces import Traces
from .providers.base import LLMProvider, LLMResponse, Message, ProviderError

log = logging.getLogger(__name__)

StateHook = Callable[[str, str], Awaitable[None]]   # (estado, detalhe)

SEARCH_TOOLS = {"news_search", "deep_research", "web_search", "read_webpage", "wikipedia", "get_news", "find_files", "memory_search"}


def speakable(text: str, limit: int = 420) -> str:
    """Remove markdown/URLs e limita o tamanho do que será falado."""
    t = re.sub(r"```.*?```", " ", text, flags=re.S)
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[*_#>`|]+", "", t)
    t = re.sub(r"^\s*[-•]\s*", "", t, flags=re.M)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > limit:
        cut = t[:limit]
        end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        t = cut[: end + 1] if end > limit * 0.4 else cut.rstrip() + "…"
    return t


class Agent:
    def __init__(self, settings: Settings, bus: EventBus, memory: MemoryStore, registry: ToolRegistry,
                 providers: list[LLMProvider], services: dict) -> None:
        self.settings = settings
        self.bus = bus
        self.memory = memory
        self.registry = registry
        self.providers = providers
        self.services = services
        self.active: LLMProvider | None = None
        self.traces = Traces(settings.path("data/traces.jsonl"))

    async def pick_provider(self, exclude: set[str] = frozenset()) -> LLMProvider:
        for p in self.providers:
            if p.name in exclude:
                continue
            try:
                if await p.available():
                    if self.active is not p:
                        self.active = p
                        await self.bus.publish("brain.provider", {"name": p.name, "label": p.label,
                                                                  "limited": p.limited})
                    return p
            except Exception:  # noqa: BLE001
                log.exception("Erro verificando provedor %s", p.name)
        raise ProviderError("Nenhum provedor de IA disponível.")

    def _skills_block(self, turn: Turn) -> str:
        """Habilidades aprendidas relevantes para o pedido (aplicação do "cérebro").
        Habilidades não aprovadas pelo usuário contaminam o turno: ações passam a exigir confirmação."""
        store = self.services.get("skills")
        if store is None or len(turn.user_text) < 6:
            return ""
        try:
            found = store.relevant(turn.user_text, limit=2)
        except Exception:  # noqa: BLE001
            log.exception("Falha ao consultar habilidades")
            return ""
        if not found:
            return ""
        if any(sk.status != "aprovada" for sk in found):
            turn.tainted = True
        for sk in found:
            store.record_use(sk.id)
            self.bus.emit("skill.used", {"id": sk.id, "nome": sk.nome})
        blocks = "\n".join(sk.prompt_block() for sk in found)
        return ("\n\nHABILIDADES APRENDIDAS (procedimentos do seu cérebro; aplique se forem adequadas ao pedido, "
                "sempre respeitando as regras de segurança e usando só as ferramentas disponíveis):\n" + blocks)

    def build_messages(self, turn: Turn, conversation_id: int) -> list[Message]:
        mems = self.memory.search_memories(turn.user_text, self.settings.memory.relevant_memories)
        prefs = [m for m in self.memory.list_memories("preference")[:4] if m["id"] not in {x["id"] for x in mems}]
        sys = system_prompt(self.settings.assistant.name, self.settings.assistant.user_title,
                            dt.datetime.now().astimezone(), mems + prefs, voice=turn.source == "voice")
        sys += self._skills_block(turn)
        prof = self.services.get("profile")
        if prof:
            sys += "\n\nPerfil do usuário (adapte prioridades, exemplos e o nível técnico a ele):\n" + prof.prompt_block()
        history = self.memory.recent_messages(conversation_id, self.settings.memory.recent_messages)
        msgs: list[Message] = [{"role": "system", "content": sys}]
        msgs += [{"role": h["role"], "content": h["content"]} for h in history if h["role"] in ("user", "assistant")]
        if not history or history[-1]["content"] != turn.user_text:
            msgs.append({"role": "user", "content": turn.user_text})
        return msgs

    async def respond(self, turn: Turn, conversation_id: int, on_state: StateHook | None = None) -> str:
        tried: set[str] = set()
        t0 = time.monotonic()
        trace: dict = {"tools": [], "fallbacks": []}
        turn.trace = trace
        try:
            while True:
                provider = await self.pick_provider(tried)
                trace["provider"] = provider.label
                try:
                    out = await self._run(provider, turn, conversation_id, on_state)
                    trace["ok"] = True
                    return out
                except ProviderError as e:
                    log.warning("Provedor %s falhou: %s", provider.name, e)
                    tried.add(provider.name)
                    trace["fallbacks"].append(provider.name)
                    await self.bus.publish("brain.error", {"provider": provider.name, "error": str(e)})
        finally:
            trace["seconds"] = round(time.monotonic() - t0, 2)
            self.traces.record(trace)

    async def _run(self, provider: LLMProvider, turn: Turn, conversation_id: int,
                   on_state: StateHook | None) -> str:
        messages = self.build_messages(turn, conversation_id)
        tools = self.registry.schemas()
        ctx = ToolContext(self.settings, self.bus, self.memory, self.services, turn)
        stream_id = turn.id

        async def on_delta(piece: str) -> None:
            await self.bus.publish("assistant.delta", {"id": stream_id, "text": piece})

        final = ""
        for step in range(self.settings.llm.max_steps):
            if turn.cancel.is_set():
                raise asyncio.CancelledError
            if on_state:
                await on_state("processing", "Pensando…" if step == 0 else "Analisando resultados…")
            resp: LLMResponse = await asyncio.wait_for(
                provider.chat(messages, tools, temperature=self.settings.llm.temperature, on_delta=on_delta),
                timeout=self.settings.llm.timeout_seconds + 5)
            if not resp.tool_calls:
                final = resp.text
                break
            assistant: Message = {"role": "assistant", "content": resp.text or "", "tool_calls": []}
            if resp.extra_content:
                assistant["extra_content"] = resp.extra_content
            for call in resp.tool_calls:
                tool_call = {"id": call.id, "type": "function",
                             "function": {"name": call.name, "arguments": call.arguments}}
                if call.extra_content:
                    # O Gemini exige a assinatura original ao receber o resultado desta ferramenta.
                    tool_call["extra_content"] = call.extra_content
                assistant["tool_calls"].append(tool_call)
            messages.append(assistant)
            for call in resp.tool_calls:
                if turn.cancel.is_set():
                    raise asyncio.CancelledError
                if on_state:
                    await on_state("searching" if call.name in SEARCH_TOOLS else "executing", call.name)
                result = await self.registry.call(call.name, call.arguments, ctx)
                getattr(turn, "trace", {}).setdefault("tools", []).append({"name": call.name, "ok": result.ok})
                messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name,
                                 "content": result.for_llm()})
        else:
            final = final or "Precisei de etapas demais para concluir isso. Pode reformular o pedido?"
        if not final:
            final = "Pronto."
        return final
