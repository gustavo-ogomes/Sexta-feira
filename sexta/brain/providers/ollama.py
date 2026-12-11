"""Ollama (local, gratuito) — /api/chat com tool calling e streaming."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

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
        self.model = cfg.model            # modelo efetivo (pode cair para um candidato instalado)
        self.label = f"Ollama · {cfg.model}"
        self._checked = 0.0
        self._ok = False
        self._spawned = False

    @staticmethod
    def pick_model(want: str, installed: set[str], candidates: list[str]) -> str | None:
        """O modelo pedido, se instalado; senão o primeiro candidato instalado; senão qualquer modelo instalado."""
        def has(name: str) -> str | None:
            if name in installed:
                return name
            if f"{name}:latest" in installed:
                return f"{name}:latest"
            if ":" not in name:
                return next((n for n in sorted(installed) if n.split(":")[0] == name), None)
            return None

        for name in [want, *candidates]:
            if name and (hit := has(name)):
                return hit
        chat = sorted(n for n in installed if "embed" not in n)
        return chat[0] if chat else None

    @staticmethod
    def exe_path() -> Path | None:
        """ollama.exe da instalação por usuário (padrão do instalador oficial no Windows)."""
        if sys.platform != "win32":
            return None
        p = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        return p if p.is_file() else None

    def _spawn(self) -> bool:
        """Inicia `ollama serve` oculto, uma única vez (programa conhecido, caminho fixo, sem shell)."""
        if self._spawned or not self.cfg.autostart:
            return False
        exe = self.exe_path()
        if exe is None:
            return False
        self._spawned = True
        try:
            subprocess.Popen([str(exe), "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,  # noqa: S603
                             stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            log.info("Servidor do Ollama iniciado em segundo plano.")
            return True
        except OSError:
            log.exception("Não consegui iniciar o Ollama")
            return False

    async def _tags(self) -> set[str]:
        async with aiohttp.ClientSession() as s:
            async with s.get(self.cfg.base_url.rstrip("/") + "/api/tags",
                             timeout=aiohttp.ClientTimeout(total=1.5)) as r:
                data = await r.json()
        return {m.get("name", "") for m in data.get("models", [])}

    async def available(self) -> bool:
        if time.monotonic() - self._checked < 20:
            return self._ok
        self._checked = time.monotonic()
        try:
            names = await self._tags()
        except (aiohttp.ClientError, OSError, TimeoutError, ValueError):
            if not self._spawn():
                self._ok = False
                return False
            names = set()
            for _ in range(20):                 # até ~10 s para o servidor subir
                await asyncio.sleep(0.5)
                try:
                    names = await self._tags()
                    break
                except (aiohttp.ClientError, OSError, TimeoutError, ValueError):
                    continue
        model = self.pick_model(self.cfg.model, names, self.cfg.candidates)
        self._ok = model is not None
        if model and model != self.model:
            if model.split(":latest")[0] != self.cfg.model:
                log.warning("Modelo %s não instalado; usando %s.", self.cfg.model, model)
            self.model = model
            self.label = f"Ollama · {model}"
        if not self._ok and names is not None:
            log.warning("Ollama sem modelos instalados (ollama pull %s)", self.cfg.model)
        return self._ok

    async def warmup(self) -> None:
        """Carrega o modelo na memória sem gerar texto: a primeira resposta de verdade sai bem mais rápido."""
        if not self.cfg.warmup or not await self.available():
            return
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(self.cfg.base_url.rstrip("/") + "/api/generate",
                                  json={"model": self.model, "prompt": "", "keep_alive": self.cfg.keep_alive},
                                  timeout=aiohttp.ClientTimeout(total=120)) as r:
                    await r.read()
            log.info("Modelo %s carregado.", self.model)
        except (aiohttp.ClientError, OSError, TimeoutError):
            log.info("Pré-carregamento do modelo não concluído (seguirá sob demanda).")

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta: DeltaCallback = None, json_schema: dict | None = None) -> LLMResponse:
        body = {"model": self.model, "messages": to_ollama_messages(messages), "stream": True,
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
