"""Barramento de eventos assíncrono (pub/sub por tópico).

Os módulos publicam fatos ("state.changed", "news.item"...) sem conhecer quem consome.
Assinantes podem ser corrotinas ou funções comuns. Um assinante com erro nunca derruba os outros.
Assinatura com "*" recebe tudo (usada pela ponte WebSocket da UI).
"""
from __future__ import annotations

import asyncio
import inspect
import logging
from collections import defaultdict
from typing import Any, Awaitable, Callable

log = logging.getLogger(__name__)

Handler = Callable[[str, dict[str, Any]], Awaitable[None] | None]


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, list[Handler]] = defaultdict(list)
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, topic: str, handler: Handler) -> Callable[[], None]:
        self._subs[topic].append(handler)

        def unsubscribe() -> None:
            if handler in self._subs.get(topic, []):
                self._subs[topic].remove(handler)

        return unsubscribe

    async def publish(self, topic: str, data: dict[str, Any] | None = None) -> None:
        data = data or {}
        handlers = list(self._subs.get(topic, [])) + list(self._subs.get("*", []))
        for h in handlers:
            try:
                res = h(topic, data)
                if inspect.isawaitable(res):
                    await res
            except Exception:  # noqa: BLE001
                log.exception("Erro no assinante de %s", topic)

    def emit(self, topic: str, data: dict[str, Any] | None = None) -> None:
        """Publica de forma 'fire-and-forget'. Seguro a partir de qualquer thread."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            loop.create_task(self.publish(topic, data))
        else:
            asyncio.run_coroutine_threadsafe(self.publish(topic, data), loop)
