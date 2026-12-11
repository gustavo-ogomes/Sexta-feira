"""Provedor genérico compatível com a API de chat da OpenAI.

Serve LM Studio, llama.cpp server, Groq, OpenRouter, Gemini (endpoint OpenAI) etc. A chave vem de
OPENAI_COMPAT_API_KEY no .env. Camadas gratuitas têm limites que mudam — não dependemos delas.
"""
from __future__ import annotations

import json

import aiohttp

from ...config import OpenAICompatCfg, secret
from .base import DeltaCallback, LLMProvider, LLMResponse, Message, ProviderError, ToolCall, clean_text, parse_args


def _to_openai(messages: list[Message]) -> list[Message]:
    out = []
    for m in messages:
        m = dict(m)
        if m.get("tool_calls"):
            m["tool_calls"] = [{**tc, "function": {"name": tc["function"]["name"],
                                                   "arguments": json.dumps(tc["function"]["arguments"],
                                                                           ensure_ascii=False)
                                                   if isinstance(tc["function"]["arguments"], dict)
                                                   else tc["function"]["arguments"]}} for tc in m["tool_calls"]]
        out.append(m)
    return out


class OpenAICompatProvider(LLMProvider):
    name = "openai_compat"

    def __init__(self, cfg: OpenAICompatCfg, timeout: float = 90) -> None:
        self.cfg = cfg
        self.timeout = timeout
        self.label = f"API · {cfg.model}" if cfg.model else "API compatível"

    async def available(self) -> bool:
        local = "127.0.0.1" in self.cfg.base_url or "localhost" in self.cfg.base_url
        return bool(self.cfg.base_url and self.cfg.model and (local or secret("OPENAI_COMPAT_API_KEY")))

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta: DeltaCallback = None) -> LLMResponse:
        headers = {"Content-Type": "application/json"}
        key = secret("OPENAI_COMPAT_API_KEY")
        if key:
            headers["Authorization"] = f"Bearer {key}"
        body: dict = {"model": self.cfg.model, "messages": _to_openai(messages), "temperature": temperature}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(self.cfg.base_url.rstrip("/") + "/chat/completions", json=body, headers=headers,
                                  timeout=aiohttp.ClientTimeout(total=self.timeout)) as r:
                    if r.status == 429:
                        raise ProviderError("Limite de requisições da API atingido (camada gratuita?).")
                    if r.status != 200:
                        raise ProviderError(f"API respondeu {r.status}: {(await r.text())[:200]}")
                    data = await r.json()
        except (aiohttp.ClientError, TimeoutError) as e:
            raise ProviderError(f"Falha de comunicação com a API: {e}") from e
        msg = (data.get("choices") or [{}])[0].get("message") or {}
        calls = [ToolCall(tc["function"]["name"], parse_args(tc["function"].get("arguments")), tc.get("id") or "")
                 for tc in msg.get("tool_calls") or [] if tc.get("function")]
        text = clean_text(msg.get("content") or "")
        if text and on_delta:
            await on_delta(text)
        return LLMResponse(text, calls, self.name)
