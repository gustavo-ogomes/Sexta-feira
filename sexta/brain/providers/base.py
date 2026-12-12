"""Interface comum dos provedores de LLM. Mensagens no formato estilo OpenAI (dicts)."""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

Message = dict[str, Any]
DeltaCallback = Callable[[str], Awaitable[None]] | None


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str = field(default_factory=lambda: "call_" + uuid.uuid4().hex[:10])
    extra_content: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    provider: str = ""
    extra_content: dict[str, Any] = field(default_factory=dict)


class ProviderError(RuntimeError):
    def __init__(self, message: str = "", status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


_THINK = re.compile(r"<think>.*?</think>", re.S)


def clean_text(text: str) -> str:
    return _THINK.sub("", text or "").strip()


def parse_args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            v = json.loads(raw)
            return v if isinstance(v, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


class LLMProvider:
    name = "base"
    label = "LLM"
    limited = False   # True = sem raciocínio real (roteador offline)

    async def available(self) -> bool:  # pragma: no cover - abstrato
        raise NotImplementedError

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta: DeltaCallback = None) -> LLMResponse:  # pragma: no cover - abstrato
        raise NotImplementedError

    async def close(self) -> None:
        pass
