"""Fala: síntese (provedor) → efeitos → reprodução, com envelope de amplitude para a UI e interrupção imediata.

Saída de áudio:
- "local": sounddevice (padrão no Windows).
- "ui": se não houver dispositivo local (ex.: desenvolvimento no navegador), envia WAV à interface, que toca.
"""
from __future__ import annotations

import asyncio
import base64
import io
import logging
import time
import wave

import numpy as np

from ..config import Settings
from ..core.events import EventBus
from .fx import apply_fx, envelope
from .providers import NullTTS, TTSProvider, provider_chain

log = logging.getLogger(__name__)


def to_wav_bytes(audio: np.ndarray, sr: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


class Speaker:
    def __init__(self, settings: Settings, bus: EventBus, provider: TTSProvider | None = None) -> None:
        self.settings = settings
        self.bus = bus
        self.chain = [provider] if provider else provider_chain(settings)
        self.provider = self.chain[0]
        log.info("Voz: %s", self.provider.name)
        self._sd = None
        self.sink = "ui"
        try:
            import sounddevice as sd

            sd.query_devices(kind="output")
            self._sd = sd
            self.sink = "local"
        except Exception as e:  # noqa: BLE001 — PortAudio ausente / sem dispositivo
            log.info("Sem saída de áudio local (%s); a fala será enviada à interface.", e)
        self._stop = asyncio.Event()
        self._lock = asyncio.Lock()
        self.speaking = False

    @property
    def enabled(self) -> bool:
        return not isinstance(self.provider, NullTTS)

    def status(self) -> dict:
        return {"provider": self.provider.name, "sink": self.sink, "enabled": self.enabled}

    def stop(self) -> None:
        self._stop.set()
        if self._sd is not None:
            try:
                self._sd.stop()
            except Exception:  # noqa: BLE001
                pass

    async def say(self, text: str) -> bool:
        """Fala o texto. Retorna False se foi interrompida."""
        text = text.strip()
        if not text:
            return True
        async with self._lock:
            self._stop.clear()
            if not self.enabled:
                await self.bus.publish("speech.text", {"text": text})
                return True
            while True:
                try:
                    raw, sr = await asyncio.to_thread(self.provider.synthesize, text)
                    break
                except Exception as e:  # noqa: BLE001 — troca para o próximo provedor da cadeia
                    log.exception("Falha na síntese de voz (%s)", self.provider.name)
                    await self.bus.publish("speech.error", {"provider": self.provider.name, "error": str(e)})
                    idx = self.chain.index(self.provider) if self.provider in self.chain else -1
                    if idx < 0 or idx + 1 >= len(self.chain):
                        await self.bus.publish("speech.text", {"text": text})
                        return True
                    self.provider = self.chain[idx + 1]
                    await self.bus.publish("voice.tts", self.status())
                    if not self.enabled:
                        await self.bus.publish("speech.text", {"text": text})
                        return True
            if self._stop.is_set() or raw.size == 0:
                return not self._stop.is_set()
            audio = await asyncio.to_thread(apply_fx, raw, sr, self.settings.tts.fx, self.settings.tts.volume)
            env = envelope(audio, sr, 30)
            duration = len(audio) / sr
            self.speaking = True
            try:
                if self.sink == "local":
                    return await self._play_local(audio, sr, env, duration, text)
                return await self._play_ui(audio, sr, env, duration, text)
            finally:
                self.speaking = False
                await self.bus.publish("speech.end", {})
                await self.bus.publish("audio.level", {"source": "tts", "level": 0.0})

    async def _play_local(self, audio, sr, env, duration, text) -> bool:
        await self.bus.publish("speech.start", {"text": text, "duration": duration})
        dev = self.settings.audio.output_device or None
        self._sd.play(audio, sr, device=dev)
        t0 = time.monotonic()
        while True:
            el = time.monotonic() - t0
            if self._stop.is_set():
                self._sd.stop()
                return False
            if el >= duration + 0.05:
                break
            i = min(len(env) - 1, int(el * 30))
            await self.bus.publish("audio.level", {"source": "tts", "level": float(env[i])})
            await asyncio.sleep(1 / 20)
        return True

    async def _play_ui(self, audio, sr, env, duration, text) -> bool:
        wav = base64.b64encode(to_wav_bytes(audio, sr)).decode()
        await self.bus.publish("speech.start", {"text": text, "duration": duration, "wav": wav,
                                                "envelope": [round(float(v), 3) for v in env], "fps": 30})
        try:
            await asyncio.wait_for(self._stop.wait(), timeout=duration + 0.2)
            await self.bus.publish("speech.cancel", {})
            return False
        except asyncio.TimeoutError:
            return True
