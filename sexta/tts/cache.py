"""Cache de voz: frases curtas já sintetizadas (saudações, confirmações, avisos) tocam na hora, sem nova
requisição à voz online. Guarda só o áudio (nunca o texto em claro no nome do arquivo) em data/tts_cache.
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

MAX_TEXT = 160          # só frases curtas (respostas longas raramente se repetem)
MAX_FILES = 400


def trim_silence(x: np.ndarray, sr: int, threshold: float = 0.012, keep_ms: float = 30.0) -> np.ndarray:
    """Corta o silêncio do início e do fim que os motores de voz acrescentam (era o "atraso" entre frases)."""
    if x.size == 0:
        return x
    peak = float(np.max(np.abs(x))) or 1.0
    idx = np.flatnonzero(np.abs(x) > threshold * peak)
    if idx.size == 0:
        return x[:0]
    keep = int(sr * keep_ms / 1000)
    return x[max(0, idx[0] - keep): min(len(x), idx[-1] + keep)]


class TTSCache:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.mem: dict[str, tuple[np.ndarray, int]] = {}

    @staticmethod
    def key(provider, text: str) -> str | None:
        if not getattr(provider, "cacheable", False) or len(text) > MAX_TEXT:
            return None
        sig = "|".join(str(getattr(provider, a, "")) for a in ("name", "voice", "rate", "pitch_hz", "model"))
        return hashlib.sha1(f"{sig}|{text}".encode()).hexdigest()

    def get(self, key: str | None) -> tuple[np.ndarray, int] | None:
        if key is None:
            return None
        if key in self.mem:
            return self.mem[key]
        for f in self.folder.glob(f"{key}_*.npy"):
            try:
                sr = int(f.stem.rsplit("_", 1)[1])
                audio = np.load(f).astype(np.float32)
                self.mem[key] = (audio, sr)
                f.touch()
                return audio, sr
            except (OSError, ValueError):
                return None
        return None

    def put(self, key: str | None, audio: np.ndarray, sr: int, text: str = "") -> None:
        if key is None or audio.size == 0:
            return
        self.mem[key] = (audio, sr)
        if len(self.mem) > 200:
            self.mem.pop(next(iter(self.mem)))
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            np.save(self.folder / f"{key}_{sr}.npy", audio.astype(np.float16))
            files = sorted(self.folder.glob("*.npy"), key=lambda p: p.stat().st_mtime)
            for old in files[:-MAX_FILES]:
                old.unlink(missing_ok=True)
        except OSError:
            log.debug("Cache de voz indisponível", exc_info=True)
