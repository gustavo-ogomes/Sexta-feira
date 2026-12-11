"""Máquina de estados única do assistente. Dirige UI, áudio e lógica."""
from __future__ import annotations

import logging
import time
from enum import Enum

from .events import EventBus

log = logging.getLogger(__name__)


class AssistantState(str, Enum):
    BOOTING = "booting"
    STANDBY = "standby"
    LISTENING = "listening"
    PROCESSING = "processing"
    SEARCHING = "searching"
    SPEAKING = "speaking"
    EXECUTING = "executing"
    AWAITING = "awaiting"      # aguardando resposta/confirmação do usuário
    ERROR = "error"


S = AssistantState

# Transições permitidas. ERROR e STANDBY são alcançáveis de qualquer estado (parada/erro).
_ALLOWED: dict[AssistantState, set[AssistantState]] = {
    S.BOOTING: {S.STANDBY, S.SPEAKING, S.LISTENING, S.AWAITING},
    S.STANDBY: {S.LISTENING, S.PROCESSING, S.SPEAKING, S.SEARCHING, S.EXECUTING, S.AWAITING},
    S.LISTENING: {S.PROCESSING, S.AWAITING, S.SPEAKING},
    S.PROCESSING: {S.SPEAKING, S.SEARCHING, S.EXECUTING, S.AWAITING, S.LISTENING},
    S.SEARCHING: {S.PROCESSING, S.SPEAKING, S.AWAITING, S.EXECUTING},
    S.EXECUTING: {S.PROCESSING, S.SPEAKING, S.AWAITING, S.SEARCHING},
    S.SPEAKING: {S.AWAITING, S.LISTENING, S.PROCESSING, S.SPEAKING},
    S.AWAITING: {S.LISTENING, S.PROCESSING, S.SPEAKING, S.EXECUTING, S.SEARCHING},
    S.ERROR: {S.SPEAKING, S.AWAITING, S.LISTENING, S.PROCESSING},
}


class StateMachine:
    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self.state = S.BOOTING
        self.since = time.monotonic()
        self.history: list[tuple[float, AssistantState, str]] = []

    def can(self, new: AssistantState) -> bool:
        return new in (S.STANDBY, S.ERROR) or new in _ALLOWED.get(self.state, set())

    async def set(self, new: AssistantState, reason: str = "", detail: str = "") -> bool:
        if new == self.state and new != S.SPEAKING:
            return True
        if not self.can(new):
            log.debug("Transição ignorada %s -> %s (%s)", self.state.value, new.value, reason)
            return False
        old = self.state
        self.state = new
        self.since = time.monotonic()
        self.history.append((time.time(), new, reason))
        del self.history[:-100]
        log.debug("Estado %s -> %s (%s)", old.value, new.value, reason)
        await self.bus.publish("state.changed", {"state": new.value, "previous": old.value,
                                                 "reason": reason, "detail": detail})
        return True
