"""Cadeia de efeitos "levemente robótica", independente do provedor de voz.

passa-altas suave → modulação em anel sutil → chorus curto → reverberação metálica curta → normalização.
Tudo em numpy (sem dependências extras); custo ~poucos ms por frase.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from ..config import FXCfg


def highpass(x: np.ndarray, sr: int, hz: float) -> np.ndarray:
    if hz <= 0:
        return x
    # Filtro de 1ª ordem implementado no domínio da frequência (sem laço em Python).
    n = len(x)
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    gain = freqs / np.sqrt(freqs ** 2 + hz ** 2)
    return np.fft.irfft(spec * gain, n).astype(np.float32)


def ring_mod(x: np.ndarray, sr: int, hz: float, mix: float) -> np.ndarray:
    if mix <= 0:
        return x
    t = np.arange(len(x), dtype=np.float32) / sr
    return x * ((1 - mix) + mix * np.sin(2 * np.pi * hz * t, dtype=np.float32))


def chorus(x: np.ndarray, sr: int, ms: float, mix: float, rate_hz: float = 0.7, depth_ms: float = 1.8) -> np.ndarray:
    if mix <= 0 or ms <= 0:
        return x
    n = len(x)
    t = np.arange(n, dtype=np.float32)
    delay = (ms + depth_ms * np.sin(2 * np.pi * rate_hz * t / sr)) * sr / 1000.0
    idx = t - delay
    idx0 = np.clip(np.floor(idx).astype(np.int64), 0, n - 1)
    frac = np.clip(idx - np.floor(idx), 0, 1).astype(np.float32)
    idx1 = np.clip(idx0 + 1, 0, n - 1)
    wet = x[idx0] * (1 - frac) + x[idx1] * frac
    wet[idx < 0] = 0
    return (1 - mix) * x + mix * wet


@lru_cache(maxsize=8)
def _impulse(sr: int, seconds: float = 0.22) -> np.ndarray:
    rng = np.random.default_rng(7)
    n = int(sr * seconds)
    t = np.arange(n) / sr
    env = np.exp(-t * 22)
    ir = rng.standard_normal(n) * env * 0.35
    for f, a in ((1180, 0.5), (2350, 0.3), (3720, 0.18)):      # ressonâncias "metálicas"
        ir += a * np.sin(2 * np.pi * f * t) * np.exp(-t * 35)
    ir[0] = 1.0
    return (ir / np.abs(ir).sum() * 6).astype(np.float32)


def reverb(x: np.ndarray, sr: int, mix: float) -> np.ndarray:
    if mix <= 0:
        return x
    ir = _impulse(sr)
    n = len(x) + len(ir) - 1
    size = 1 << (n - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)].astype(np.float32)
    return (1 - mix) * x + mix * wet


def apply_fx(audio: np.ndarray, sr: int, cfg: FXCfg, volume: float = 0.9) -> np.ndarray:
    x = np.asarray(audio, dtype=np.float32).flatten()
    if x.size == 0:
        return x
    if cfg.enabled:
        x = highpass(x, sr, cfg.highpass_hz)
        x = ring_mod(x, sr, cfg.ring_mod_hz, cfg.ring_mix)
        x = chorus(x, sr, cfg.chorus_ms, cfg.chorus_mix)
        x = reverb(x, sr, cfg.reverb_mix)
    peak = float(np.max(np.abs(x))) or 1.0
    x = x / peak * 0.95 * max(0.0, min(1.0, volume))
    fade = min(len(x), int(sr * 0.008))
    if fade:
        x[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        x[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return x.astype(np.float32)


def envelope(x: np.ndarray, sr: int, fps: int = 30) -> np.ndarray:
    """RMS por quadro, normalizado 0..1 — alimenta a animação do núcleo durante a fala."""
    hop = max(1, sr // fps)
    n = len(x) // hop
    if n == 0:
        return np.zeros(1, dtype=np.float32)
    frames = x[: n * hop].reshape(n, hop)
    rms = np.sqrt((frames ** 2).mean(axis=1))
    top = float(np.percentile(rms, 95)) or 1.0
    return np.clip(rms / top, 0, 1).astype(np.float32)
