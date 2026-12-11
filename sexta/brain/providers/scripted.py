"""Provedor roteirizado, apenas para testes automatizados (não é usado em produção)."""
from __future__ import annotations

from .base import LLMProvider, LLMResponse, Message


class ScriptedProvider(LLMProvider):
    name = "scripted"
    label = "Roteiro de teste"

    def __init__(self, script: list[LLMResponse]) -> None:
        self.script = list(script)
        self.seen: list[list[Message]] = []

    async def available(self) -> bool:
        return True

    async def chat(self, messages, tools, *, temperature=0.4, on_delta=None) -> LLMResponse:
        self.seen.append(list(messages))
        resp = self.script.pop(0) if self.script else LLMResponse("fim")
        if resp.text and on_delta:
            await on_delta(resp.text)
        return resp
