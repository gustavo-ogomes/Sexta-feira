"""Cliente de chat do Gemini pelo protocolo compatível com a API da OpenAI."""
from __future__ import annotations

import json

import aiohttp

from ...config import CloudLLMCfg, secret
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


GEMINI_KEY = "GEMINI_API_KEY"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
KEY_REJECTED = "O Google rejeitou a chave do Gemini. Crie uma nova no Google AI Studio e salve em Sistema."


class GeminiAuthError(ProviderError):
    pass


async def response_error(response: aiohttp.ClientResponse) -> ProviderError:
    status = response.status
    if status in (401, 403):
        return GeminiAuthError(KEY_REJECTED, status)
    if status == 400:
        detail = (await response.text()).lower()
        if any(marker in detail for marker in ("invalid auth key", "api_key_invalid", "api key not valid",
                                                "access_token_type_unsupported", "invalid authorization header")):
            return GeminiAuthError(KEY_REJECTED, status)
        if "thought_signature" in detail:
            return ProviderError("O Gemini recusou a continuação da chamada de ferramenta.", status)
        if "model_not_found" in detail or ("model" in detail and "not found" in detail):
            return ProviderError("O modelo selecionado não está disponível no Gemini.", status=404)
    if status == 429:
        return ProviderError("O Gemini atingiu o limite de requisições ou de cota.", status)
    return ProviderError(f"O Gemini respondeu com erro HTTP {status}.", status)


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, cfg: CloudLLMCfg, timeout: float = 90) -> None:
        self.timeout = timeout
        self.base_url = (cfg.base_url or GEMINI_URL).rstrip("/")
        self.models = [m for m in cfg.models if m] or ["gemini-4-hydrogen"]
        self._idx = 0
        self._rejected_key = ""
        self.label = f"Gemini · {self.models[0]}"

    @property
    def key_rejected(self) -> bool:
        return bool(self._rejected_key and self._rejected_key == secret(GEMINI_KEY))

    async def available(self) -> bool:
        return bool(secret(GEMINI_KEY)) and not self.key_rejected

    async def verify_key(self, key: str) -> None:
        """Consulta o catálogo oficial, sem enviar uma conversa ou gerar uma resposta."""
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                async with session.get(f"{self.base_url}/models", headers={"Authorization": f"Bearer {key}"},
                                       allow_redirects=False) as response:
                    if response.status != 200:
                        raise await response_error(response)
        except (aiohttp.ClientError, TimeoutError):
            raise ProviderError("Não foi possível verificar a chave do Gemini. Tente novamente.") from None
        if key == self._rejected_key:
            self._rejected_key = ""

    async def check_configured_key(self) -> None:
        key = secret(GEMINI_KEY)
        if key:
            try:
                await self.verify_key(key)
            except GeminiAuthError:
                self._rejected_key = key
                raise

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta: DeltaCallback = None) -> LLMResponse:
        last: ProviderError | None = None
        n = len(self.models)
        for k in range(n):
            i = (self._idx + k) % n
            try:
                resp = await self._chat(self.base_url, self.models[i], messages, tools, temperature, on_delta)
            except GeminiAuthError:
                raise
            except ProviderError as e:
                last = e
                if e.status not in (404, 429, 500, 502, 503, 504):
                    raise
                continue
            if i != self._idx:
                self._idx = i
                self.label = f"Gemini · {self.models[i]}"
            return resp
        raise last or ProviderError("Nenhum modelo disponível.")

    async def _chat(self, base_url: str, model: str, messages: list[Message], tools: list[dict],
                    temperature: float, on_delta: DeltaCallback) -> LLMResponse:
        headers = {"Content-Type": "application/json"}
        key = secret(GEMINI_KEY)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        body: dict = {"model": model, "messages": _to_openai(messages), "temperature": temperature}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(base_url.rstrip("/") + "/chat/completions", json=body, headers=headers,
                                  timeout=aiohttp.ClientTimeout(total=self.timeout), allow_redirects=False) as r:
                    if r.status != 200:
                        error = await response_error(r)
                        if isinstance(error, GeminiAuthError):
                            self._rejected_key = key
                        raise error
                    data = await r.json()
        except (aiohttp.ClientError, TimeoutError, ValueError):
            raise ProviderError("Falha de comunicação com a API do Gemini.") from None
        msg = (data.get("choices") or [{}])[0].get("message") or {}
        calls = [
            ToolCall(tc["function"]["name"], parse_args(tc["function"].get("arguments")), tc.get("id") or "",
                     extra_content=tc.get("extra_content") or {})
            for tc in msg.get("tool_calls") or [] if tc.get("function")
        ]
        text = clean_text(msg.get("content") or "")
        if text and on_delta:
            await on_delta(text)
        return LLMResponse(text, calls, self.name, extra_content=msg.get("extra_content") or {})
