"""Provedor genérico compatível com a API de chat da OpenAI.

Serve LM Studio, llama.cpp server, Groq, OpenRouter, Gemini (endpoint OpenAI) etc. A chave vem de
OPENAI_COMPAT_API_KEY no .env. Camadas gratuitas têm limites que mudam — não dependemos delas.
"""
from __future__ import annotations

import json

import aiohttp

from ...config import CloudLLMCfg, OpenAICompatCfg, secret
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

    key_env = "OPENAI_COMPAT_API_KEY"

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta: DeltaCallback = None) -> LLMResponse:
        return await self._chat(self.cfg.base_url, self.cfg.model, messages, tools, temperature, on_delta)

    async def _chat(self, base_url: str, model: str, messages: list[Message], tools: list[dict],
                    temperature: float, on_delta: DeltaCallback) -> LLMResponse:
        headers = {"Content-Type": "application/json"}
        key = secret(self.key_env)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        body: dict = {"model": model, "messages": _to_openai(messages), "temperature": temperature}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(base_url.rstrip("/") + "/chat/completions", json=body, headers=headers,
                                  timeout=aiohttp.ClientTimeout(total=self.timeout)) as r:
                    if r.status == 429:
                        raise ProviderError("Limite de requisições da API atingido (camada gratuita?).", status=429)
                    if r.status != 200:
                        raise ProviderError(f"API respondeu {r.status}: {(await r.text())[:200]}", status=r.status)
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


CLOUD_PRESETS = {
    "gemini": ("Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
    "groq": ("Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY"),
}


class CloudProvider(OpenAICompatProvider):
    """Cérebro na nuvem gratuito (Gemini/Groq). Se um modelo não existir ou estourar a cota, tenta o próximo."""

    def __init__(self, name: str, cfg: CloudLLMCfg, timeout: float = 90) -> None:
        label, default_url, key_env = CLOUD_PRESETS[name]
        self.name, self.key_env, self.timeout = name, key_env, timeout
        self.base_url = cfg.base_url or default_url
        self.models = [m for m in cfg.models if m] or ["default"]
        self.cfg = cfg
        self._idx = 0
        self.label = f"{label} · {self.models[0]}"

    async def available(self) -> bool:
        return bool(secret(self.key_env))

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta: DeltaCallback = None) -> LLMResponse:
        last: ProviderError | None = None
        n = len(self.models)
        for k in range(n):
            i = (self._idx + k) % n
            try:
                resp = await self._chat(self.base_url, self.models[i], messages, tools, temperature, on_delta)
            except ProviderError as e:
                last = e
                if getattr(e, "status", None) in (400, 401, 403) and "model" not in str(e).lower():
                    raise                                   # chave inválida/pedido ruim: outro modelo não resolve
                if getattr(e, "status", None) is None:
                    raise                                   # sem rede: passa ao próximo provedor
                continue
            if i != self._idx:
                self._idx = i
                self.label = f"{CLOUD_PRESETS[self.name][0]} · {self.models[i]}"
            return resp
        raise last or ProviderError("Nenhum modelo disponível.")
