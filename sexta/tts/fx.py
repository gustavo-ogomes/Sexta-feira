"""Timbre de "IA acolhedora", independente do provedor de voz.

A voz-base (neural) já é natural; o efeito só dá o brilho de assistente digital, sem soar metálico:
passa-altas → equalização (calor + presença + ar) → compressão suave → duplicação curta (brilho "holográfico")
→ cintilação digital nos agudos → ambiência curta de sala → normalização.

Presets (`[tts.fx] preset`):
- natural:        sem efeito (só normalização).
- ia_acolhedora:  padrão — presença e calor, duplicação sutil e ambiência curta.
- holograma:      um pouco mais de duplicação, cintilação e ar.
- personalizado:  usa os campos numéricos de [tts.fx].
Sem modulação em anel (é o que dava o som metálico/robótico da versão anterior).
Tudo em numpy, poucos ms por frase.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from ..config import FXCfg


@dataclass(frozen=True)
class Preset:
    highpass_hz: float = 90.0
    warmth_db: float = 0.0        # prateleira de graves (~220 Hz)
    presence_db: float = 0.0      # pico em ~3 kHz (inteligibilidade, "proximidade")
    air_db: float = 0.0           # prateleira de agudos (~9 kHz)
    comp_ratio: float = 1.0       # compressão suave (1 = desligada)
    double_ms: float = 0.0        # duplicação curta modulada
    double_mix: float = 0.0
    shimmer_mix: float = 0.0      # cópia só dos agudos, atrasada: brilho digital
    room_mix: float = 0.0         # ambiência curta (sala pequena, sem ressonâncias)


PRESETS: dict[str, Preset] = {
    "natural": Preset(highpass_hz=60.0),
    "ia_acolhedora": Preset(highpass_hz=90.0, warmth_db=1.5, presence_db=2.5, air_db=1.5, comp_ratio=2.2,
                            double_ms=11.0, double_mix=0.11, shimmer_mix=0.05, room_mix=0.07),
    "holograma": Preset(highpass_hz=110.0, warmth_db=1.0, presence_db=3.0, air_db=3.0, comp_ratio=2.6,
                        double_ms=13.0, double_mix=0.2, shimmer_mix=0.1, room_mix=0.11),
}
PRESET_LABELS = {"ia_acolhedora": "IA acolhedora", "holograma": "Holograma", "natural": "Natural"}


def resolve(cfg: FXCfg) -> Preset | None:
    if not cfg.enabled:
        return None
    if cfg.preset == "personalizado":
        return Preset(highpass_hz=cfg.highpass_hz, presence_db=cfg.presence_db, warmth_db=cfg.warmth_db,
                      air_db=cfg.air_db, comp_ratio=cfg.comp_ratio, double_ms=cfg.chorus_ms,
                      double_mix=cfg.chorus_mix, shimmer_mix=cfg.shimmer_mix, room_mix=cfg.reverb_mix)
    return PRESETS.get(cfg.preset, PRESETS["ia_acolhedora"])


def _db(g: float) -> float:
    return 10 ** (g / 20)


def equalize(x: np.ndarray, sr: int, p: Preset) -> np.ndarray:
    """Passa-altas + curvas suaves aplicadas no domínio da frequência (sem laço em Python)."""
    n = len(x)
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / sr)
    gain = np.ones_like(f)
    if p.highpass_hz > 0:
        gain *= (f / np.sqrt(f ** 2 + p.highpass_hz ** 2)) ** 2          # 2ª ordem: limpa o "boom" grave
    if p.warmth_db:
        gain *= 1 + (_db(p.warmth_db) - 1) / (1 + (f / 220.0) ** 2)
    if p.presence_db:
        gain *= 1 + (_db(p.presence_db) - 1) * np.exp(-0.5 * (np.log2(np.maximum(f, 1) / 3000.0) / 0.6) ** 2)
    if p.air_db:
        gain *= 1 + (_db(p.air_db) - 1) / (1 + (9000.0 / np.maximum(f, 1)) ** 2)
    return np.fft.irfft(spec * gain, n).astype(np.float32)


def compress(x: np.ndarray, sr: int, ratio: float, threshold: float = 0.25) -> np.ndarray:
    """Compressão suave por envelope RMS (ataque/relaxamento ~10 ms): voz mais "presente" e uniforme."""
    if ratio <= 1.0 or x.size == 0:
        return x
    win = max(1, int(sr * 0.010))
    env = np.sqrt(np.convolve(x * x, np.ones(win, dtype=np.float32) / win, mode="same")) + 1e-9
    peak = float(np.percentile(env, 99)) or 1.0
    lvl = env / peak
    gain = np.where(lvl > threshold, (lvl / threshold) ** (1 / ratio - 1), 1.0).astype(np.float32)
    return x * gain


def chorus(x: np.ndarray, sr: int, ms: float, mix: float, rate_hz: float = 0.35, depth_ms: float = 0.6) -> np.ndarray:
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


def shimmer(x: np.ndarray, sr: int, mix: float, delay_ms: float = 17.0) -> np.ndarray:
    """Cópia só dos agudos (> 4 kHz), atrasada: um brilho "digital" discreto, sem metal."""
    if mix <= 0:
        return x
    n = len(x)
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / sr)
    hi = np.fft.irfft(spec * (f > 4000), n).astype(np.float32)
    d = int(sr * delay_ms / 1000)
    wet = np.zeros_like(x)
    wet[d:] = hi[: n - d] if d < n else 0
    return x + mix * wet


@lru_cache(maxsize=8)
def _room(sr: int, seconds: float = 0.32) -> np.ndarray:
    """Resposta de sala pequena: ruído suavizado com decaimento exponencial e pré-atraso (sem ressonâncias)."""
    rng = np.random.default_rng(11)
    n = int(sr * seconds)
    t = np.arange(n) / sr
    noise = np.convolve(rng.standard_normal(n), np.ones(6) / 6, mode="same")   # tira o "chiado" dos agudos
    ir = noise * np.exp(-t * 14) * 0.5
    pre = int(sr * 0.012)
    ir[:pre] = 0
    ir[0] = 1.0
    return (ir / np.abs(ir).sum() * 5).astype(np.float32)


def room(x: np.ndarray, sr: int, mix: float) -> np.ndarray:
    if mix <= 0:
        return x
    ir = _room(sr)
    n = len(x) + len(ir) - 1
    size = 1 << (n - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)].astype(np.float32)
    return (1 - mix) * x + mix * wet


def apply_fx(audio: np.ndarray, sr: int, cfg: FXCfg, volume: float = 0.9) -> np.ndarray:
    x = np.asarray(audio, dtype=np.float32).flatten()
    if x.size == 0:
        return x
    p = resolve(cfg)
    if p is not None:
        x = equalize(x, sr, p)
        x = compress(x, sr, p.comp_ratio)
        x = chorus(x, sr, p.double_ms, p.double_mix)
        x = shimmer(x, sr, p.shimmer_mix)
        x = room(x, sr, p.room_mix)
    x = np.nan_to_num(x)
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
