"""Fala: síntese (provedor) → efeitos → reprodução, com envelope de amplitude para a UI e interrupção imediata.

Saída de áudio:
- "local": sounddevice (padrão no Windows).
- "ui": se não houver dispositivo local (ex.: desenvolvimento no navegador), envia WAV à interface, que toca.
"""
from __future__ import annotations

import asyncio
import re
import base64
import io
import logging
import time
import wave

import numpy as np

from ..config import Settings
from ..core.events import EventBus
from .fx import apply_fx, envelope
from .cache import TTSCache, trim_silence
from .providers import NullTTS, TTSProvider, provider_chain

log = logging.getLogger(__name__)


_SENT_RE = re.compile(r"(?<=[.!?…;:])\s+")


def split_sentences(text: str, target: int = 180) -> list[str]:
    """Primeiro trecho = primeira frase (curto, para começar a falar logo); os demais agrupados até ~target."""
    out: list[str] = []
    for p in (p.strip() for p in _SENT_RE.split(text)):
        if not p:
            continue
        first_short = len(out) == 1 and len(out[0]) < 40
        if out and (first_short or (len(out) > 1 and len(out[-1]) + len(p) < target)):
            out[-1] += " " + p
        else:
            out.append(p)
    out = out or [text]
    # Latência: se a 1ª frase for longa, fala antes a primeira oração (vírgula/travessão entre 20 e 90 caracteres).
    if len(out[0]) > 64:
        m = re.search(r"^(.{20,90}?[,—–])\s+(?=\S)", out[0])
        if m and len(out[0]) - m.end() > 20:
            out[0:1] = [m.group(1), out[0][m.end():]]
    return out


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
        self.muted = not settings.tts.speak   # True: mostra o texto em vez de falar
        self.remainder = ""                   # o que ficou por dizer na última fala interrompida
        self.cache = TTSCache(settings.path("data/tts_cache"))
        self._primary_retry_at = 0.0          # após cair para um provedor reserva, tenta o principal de novo

    def set_chain(self, chain: list[TTSProvider]) -> None:
        """Troca a voz em tempo real (painel de Configurações)."""
        self.chain = chain or [NullTTS()]
        self.provider = self.chain[0]
        self._primary_retry_at = 0.0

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

    async def _synth(self, text: str):
        """Sintetiza com a cadeia de provedores; retorna (audio_fx, sr) ou None (sem voz disponível).
        Frases curtas repetidas (saudações, confirmações) saem do cache: fala instantânea."""
        if self.provider is not self.chain[0] and self._primary_retry_at and time.monotonic() >= self._primary_retry_at:
            self.provider = self.chain[0]           # falha de rede costuma ser passageira: volta à voz principal
            self._primary_retry_at = 0.0
        while True:
            p = self.provider
            if isinstance(p, NullTTS):
                return None
            key = self.cache.key(p, text)
            hit = self.cache.get(key)
            if hit is not None:
                raw, sr = hit
                break
            try:
                raw, sr = await asyncio.to_thread(p.synthesize, text)
                raw = trim_silence(np.asarray(raw, dtype=np.float32), sr)
                self.cache.put(key, raw, sr, text)
                break
            except Exception as e:  # noqa: BLE001 — troca para o próximo provedor da cadeia
                log.exception("Falha na síntese de voz (%s)", p.name)
                if self.provider is p:              # trechos em paralelo: só o primeiro que falhar avança a cadeia
                    await self.bus.publish("speech.error", {"provider": p.name, "error": str(e)})
                    idx = self.chain.index(p) if p in self.chain else -1
                    if idx < 0 or idx + 1 >= len(self.chain):
                        return None
                    self.provider = self.chain[idx + 1]
                    self._primary_retry_at = time.monotonic() + 60
                    await self.bus.publish("voice.tts", self.status())
                if not self.enabled:
                    return None
        if raw.size == 0:
            return np.zeros(0, dtype=np.float32), sr
        audio = await asyncio.to_thread(apply_fx, raw, sr, self.settings.tts.fx, self.settings.tts.volume)
        return audio, sr

    async def say(self, text: str) -> bool:
        """Fala o texto frase a frase. Os trechos seguintes são sintetizados EM PARALELO enquanto o atual toca
        (voz online: várias requisições simultâneas), então não há espera entre as frases.
        Retorna False se foi interrompida."""
        text = text.strip()
        if not text:
            return True
        async with self._lock:
            self._stop.clear()
            self.remainder = ""
            if not self.enabled or self.muted:
                await self.bus.publish("speech.text", {"text": text})
                return True
            chunks = split_sentences(text)
            sem = asyncio.Semaphore(max(1, getattr(self.provider, "parallel", 1)))

            async def job(c: str):
                async with sem:
                    return await self._synth(c)

            jobs = [asyncio.ensure_future(job(c)) for c in chunks]
            self.speaking = True
            i = 0
            try:
                for i, chunk in enumerate(chunks):
                    res = await jobs[i]
                    if res is None:  # nenhuma voz funcionou: mostra o restante como texto
                        await self.bus.publish("speech.text", {"text": " ".join(chunks[i:])})
                        return True
                    if self._stop.is_set():
                        self.remainder = " ".join(chunks[i:])
                        return False
                    audio, sr = res
                    if audio.size == 0:
                        continue
                    if i + 1 < len(chunks):    # pausa curta e natural entre trechos (o silêncio do motor foi cortado)
                        pause = 0.08 if chunk.endswith((",", "—", "–")) else 0.16
                        audio = np.concatenate([audio, np.zeros(int(sr * pause), dtype=audio.dtype)])
                    env = envelope(audio, sr, 30)
                    duration = len(audio) / sr
                    play = self._play_local if self.sink == "local" else self._play_ui
                    if not await play(audio, sr, env, duration, chunk):
                        self.remainder = " ".join(chunks[i:])   # o trecho cortado é repetido inteiro
                        return False
                return True
            except asyncio.CancelledError:
                self.remainder = " ".join(chunks[i:])   # tarefa cancelada (parar/barge-in) no meio da fala
                raise
            finally:
                for j in jobs:
                    if not j.done():
                        j.cancel()
                self.speaking = False
                await self.bus.publish("speech.end", {})
                await self.bus.publish("audio.level", {"source": "tts", "level": 0.0})

    async def prewarm(self, phrases: list[str]) -> None:
        """Deixa no cache as frases mais comuns (saudação, "pois não?"), para a primeira resposta ser imediata."""
        for ph in phrases:
            for chunk in split_sentences(ph):            # o cache é por trecho, exatamente como say() fala
                if not self.enabled or self.speaking:
                    return
                p = self.provider
                key = self.cache.key(p, chunk)
                if key is None or self.cache.get(key) is not None:
                    continue
                try:
                    raw, sr = await asyncio.to_thread(p.synthesize, chunk)
                    self.cache.put(key, trim_silence(np.asarray(raw, np.float32), sr), sr, chunk)
                except Exception:  # noqa: BLE001 — sem rede agora: tenta de novo na próxima inicialização
                    return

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
