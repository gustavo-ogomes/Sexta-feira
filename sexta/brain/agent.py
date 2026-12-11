"""Laço de raciocínio com ferramentas (ReAct / function calling) e cadeia de provedores com fallback."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re
from typing import Awaitable, Callable

from ..config import Settings
from ..core.events import EventBus
from ..memory.store import MemoryStore
from ..tools.base import ToolContext, Turn
from ..tools.registry import ToolRegistry
from .prompts import system_prompt
from .providers.base import LLMProvider, LLMResponse, Message, ProviderError

log = logging.getLogger(__name__)

StateHook = Callable[[str, str], Awaitable[None]]   # (estado, detalhe)

SEARCH_TOOLS = {"web_search", "read_webpage", "wikipedia", "get_news", "find_files", "memory_search"}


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

    def build_messages(self, turn: Turn, conversation_id: int) -> list[Message]:
        mems = self.memory.search_memories(turn.user_text, self.settings.memory.relevant_memories)
        prefs = [m for m in self.memory.list_memories("preference")[:4] if m["id"] not in {x["id"] for x in mems}]
        sys = system_prompt(self.settings.assistant.name, self.settings.assistant.user_title,
                            dt.datetime.now().astimezone(), mems + prefs, voice=turn.source == "voice")
        history = self.memory.recent_messages(conversation_id, self.settings.memory.recent_messages)
        msgs: list[Message] = [{"role": "system", "content": sys}]
        msgs += [{"role": h["role"], "content": h["content"]} for h in history if h["role"] in ("user", "assistant")]
        if not history or history[-1]["content"] != turn.user_text:
            msgs.append({"role": "user", "content": turn.user_text})
        return msgs

    async def respond(self, turn: Turn, conversation_id: int, on_state: StateHook | None = None) -> str:
        tried: set[str] = set()
        while True:
            provider = await self.pick_provider(tried)
            try:
                return await self._run(provider, turn, conversation_id, on_state)
            except ProviderError as e:
                log.warning("Provedor %s falhou: %s", provider.name, e)
                tried.add(provider.name)
                await self.bus.publish("brain.error", {"provider": provider.name, "error": str(e)})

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
            messages.append({"role": "assistant", "content": resp.text or "",
                             "tool_calls": [{"id": c.id, "type": "function",
                                             "function": {"name": c.name, "arguments": c.arguments}}
                                            for c in resp.tool_calls]})
            for call in resp.tool_calls:
                if turn.cancel.is_set():
                    raise asyncio.CancelledError
                if on_state:
                    await on_state("searching" if call.name in SEARCH_TOOLS else "executing", call.name)
                result = await self.registry.call(call.name, call.arguments, ctx)
                messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name,
                                 "content": result.for_llm()})
        else:
            final = final or "Precisei de etapas demais para concluir isso. Pode reformular o pedido?"
        if not final:
            final = "Pronto."
        return final
