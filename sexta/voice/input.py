"""Captura de microfone e roteamento dos quadros: wake word (standby) ou gravação de comando (escuta).

Uma thread de trabalho consome os quadros do callback do PortAudio. Em modo "wake", só o detector leve roda.
Em modo "command", um VAD por energia com piso de ruído adaptativo detecta início e fim da fala.
"""
from __future__ import annotations

import asyncio
import collections
import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np

from ..config import Settings
from ..core.events import EventBus
from .engines import WakeEngine

log = logging.getLogger(__name__)

FRAME_MS = 30


@dataclass
class EndpointConfig:
    sample_rate: int = 16000
    energy_threshold: float = 0.012
    silence_seconds: float = 0.8
    max_seconds: float = 15.0
    start_timeout: float = 6.0
    preroll_ms: int = 300


class Endpointer:
    """VAD por energia: decide quando o comando começou e terminou. Testável sem microfone."""

    def __init__(self, cfg: EndpointConfig) -> None:
        self.cfg = cfg
        self.noise = cfg.energy_threshold / 3
        self.reset()

    def reset(self) -> None:
        self.frames: list[bytes] = []
        self.pre: collections.deque[bytes] = collections.deque(maxlen=max(1, self.cfg.preroll_ms // FRAME_MS))
        self.started = False
        self.elapsed = 0.0
        self.speech_time = 0.0
        self.silence = 0.0

    def push(self, frame: bytes) -> str | None:
        """Retorna None (continua), 'done' (fim de fala) ou 'timeout' (ninguém falou)."""
        dur = len(frame) / 2 / self.cfg.sample_rate
        self.elapsed += dur
        x = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(x * x))) if x.size else 0.0
        thr = max(self.cfg.energy_threshold, self.noise * 3.0)
        voiced = rms > thr
        if not self.started:
            self.pre.append(frame)
            if voiced:
                self.started = True
                self.frames.extend(self.pre)
            else:
                self.noise = 0.95 * self.noise + 0.05 * rms
                if self.elapsed > self.cfg.start_timeout:
                    return "timeout"
            return None
        self.frames.append(frame)
        if voiced:
            self.speech_time += dur
            self.silence = 0.0
        else:
            self.silence += dur
        if self.silence >= self.cfg.silence_seconds and self.speech_time > 0.15:
            return "done"
        if self.elapsed >= self.cfg.max_seconds:
            return "done"
        return None

    def audio(self) -> bytes:
        return b"".join(self.frames)


class VoiceInput:
    def __init__(self, settings: Settings, bus: EventBus, loop: asyncio.AbstractEventLoop,
                 on_wake: Callable[[str], None], on_command: Callable[[bytes | None], None]) -> None:
        self.settings = settings
        self.bus = bus
        self.loop = loop
        self.on_wake = on_wake
        self.on_command = on_command
        self.wake: WakeEngine | None = None
        a = settings.audio
        self.endpointer = Endpointer(EndpointConfig(a.sample_rate, a.energy_threshold, a.silence_seconds,
                                                    a.max_command_seconds))
        self.mode = "wake"            # wake | command | idle
        self.enabled = False
        self.error: str | None = None
        self._q: queue.Queue[bytes] = queue.Queue(maxsize=200)
        self._stream = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._last_level = 0.0

    # ------------------------------------------------------------ controle
    def start(self) -> bool:
        if self.enabled:
            return True
        try:
            import sounddevice as sd

            a = self.settings.audio
            self._stream = sd.RawInputStream(samplerate=a.sample_rate, channels=1, dtype="int16",
                                             blocksize=int(a.sample_rate * FRAME_MS / 1000),
                                             device=a.input_device or None, callback=self._callback)
            self._stream.start()
        except Exception as e:  # noqa: BLE001 — sem PortAudio/sem microfone
            self.error = f"Microfone indisponível: {e}"
            log.warning(self.error)
            return False
        self.error = None
        self.enabled = True
        self._running = True
        self._thread = threading.Thread(target=self._worker, name="voice-input", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._running = False
        self.enabled = False
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:  # noqa: BLE001
                pass
            self._stream = None

    def listen_command(self) -> None:
        self.endpointer.reset()
        self._drain()
        self.mode = "command"

    def listen_wake(self) -> None:
        if self.wake:
            self.wake.reset()
        self.mode = "wake"

    def _drain(self) -> None:
        try:
            while True:
                self._q.get_nowait()
        except queue.Empty:
            pass

    # ------------------------------------------------------------ captura
    def _callback(self, indata, frames, time_info, status) -> None:  # thread do PortAudio
        try:
            self._q.put_nowait(bytes(indata))
        except queue.Full:
            pass

    def _worker(self) -> None:
        while self._running:
            try:
                frame = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            now = time.monotonic()
            if now - self._last_level > 0.05:
                self._last_level = now
                x = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
                level = min(1.0, float(np.sqrt(np.mean(x * x))) * 12)
                self.bus.emit("audio.level", {"source": "mic", "level": round(level, 3)})
            try:
                if self.mode == "wake" and self.wake is not None:
                    hit = self.wake.feed(frame)
                    if hit:
                        self.mode = "idle"
                        self.loop.call_soon_threadsafe(self.on_wake, hit)
                elif self.mode == "command":
                    res = self.endpointer.push(frame)
                    if res:
                        self.mode = "idle"
                        audio = self.endpointer.audio() if res == "done" else None
                        self.loop.call_soon_threadsafe(self.on_command, audio)
            except Exception:  # noqa: BLE001
                log.exception("Erro no processamento de áudio")
