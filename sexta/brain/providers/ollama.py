"""Ollama (local, gratuito) — /api/chat com tool calling e streaming."""
from __future__ import annotations

import json
import logging
import time

import aiohttp

from ...config import OllamaCfg
from .base import DeltaCallback, LLMProvider, LLMResponse, Message, ProviderError, ToolCall, clean_text, parse_args

log = logging.getLogger(__name__)


def to_ollama_messages(messages: list[Message]) -> list[dict]:
    out = []
    for m in messages:
        mm: dict = {"role": m["role"], "content": m.get("content") or ""}
        if m.get("tool_calls"):
            mm["tool_calls"] = [{"function": {"name": tc["function"]["name"],
                                              "arguments": parse_args(tc["function"].get("arguments"))}}
                                for tc in m["tool_calls"]]
        if m["role"] == "tool" and m.get("name"):
            mm["tool_name"] = m["name"]
        out.append(mm)
    return out


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, cfg: OllamaCfg, timeout: float = 90) -> None:
        self.cfg = cfg
        self.timeout = timeout
        self.label = f"Ollama · {cfg.model}"
        self._checked = 0.0
        self._ok = False

    async def available(self) -> bool:
        if time.monotonic() - self._checked < 20:
            return self._ok
        self._checked = time.monotonic()
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(self.cfg.base_url.rstrip("/") + "/api/tags",
                                 timeout=aiohttp.ClientTimeout(total=1.5)) as r:
                    data = await r.json()
            names = {m.get("name", "") for m in data.get("models", [])}
            want = self.cfg.model
            self._ok = want in names or f"{want}:latest" in names or any(n.split(":")[0] == want for n in names)
            if not self._ok:
                log.warning("Ollama ativo, mas o modelo %s não está instalado (ollama pull %s)", want, want)
        except (aiohttp.ClientError, OSError, TimeoutError, ValueError):
            self._ok = False
        return self._ok

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta: DeltaCallback = None, json_schema: dict | None = None) -> LLMResponse:
        body = {"model": self.cfg.model, "messages": to_ollama_messages(messages), "stream": True,
                "options": {"temperature": temperature}, "keep_alive": self.cfg.keep_alive, "think": False}
        if tools:
            body["tools"] = tools
        if json_schema:
            body["format"] = json_schema      # saída estruturada (Ollama ≥ 0.5): JSON garantido no formato pedido
        text, calls = "", []
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(self.cfg.base_url.rstrip("/") + "/api/chat", json=body,
                                  timeout=aiohttp.ClientTimeout(total=self.timeout)) as r:
                    if r.status == 400 and "think" in (await r.text()):
                        raise ProviderError("Versão do Ollama sem suporte a 'think'; atualize o Ollama.")
                    if r.status != 200:
                        raise ProviderError(f"Ollama respondeu {r.status}: {(await r.text())[:200]}")
                    async for line in r.content:
                        if not line.strip():
                            continue
                        chunk = json.loads(line)
                        if chunk.get("error"):
                            raise ProviderError(chunk["error"])
                        msg = chunk.get("message") or {}
                        piece = msg.get("content") or ""
                        if piece:
                            text += piece
                            if on_delta and "<think>" not in text:
                                await on_delta(piece)
                        for tc in msg.get("tool_calls") or []:
                            fn = tc.get("function", {})
                            calls.append(ToolCall(fn.get("name", ""), parse_args(fn.get("arguments"))))
                        if chunk.get("done"):
                            break
        except (aiohttp.ClientError, TimeoutError) as e:
            self._checked = 0
            raise ProviderError(f"Falha de comunicação com o Ollama: {e}") from e
        return LLMResponse(clean_text(text), calls, self.name)
