"""Motores de voz: palavra de ativação (wake word) e reconhecimento de fala (STT).

Wake word e STT são independentes entre si e do LLM. Todos recebem PCM int16 mono 16 kHz.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import unicodedata
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)


class EngineUnavailable(RuntimeError):
    pass


def normalize_phrase(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", t)).strip()


# ----------------------------------------------------------------- wake word
class WakeEngine:
    name = "none"

    def feed(self, pcm: bytes) -> str | None:
        """Retorna a frase detectada (normalizada) ou None."""
        return None

    def reset(self) -> None:
        pass


class VoskWake(WakeEngine):
    """Reconhecedor Vosk restrito a uma gramática com as frases de ativação + [unk].

    - Frase curta (ex.: "sexta feira") dispara já no resultado parcial (baixa latência) quando permitido.
    - Frase completa exige resultado final com confiança média >= min_confidence.
    """

    name = "vosk"

    def __init__(self, model_path: Path, full_phrase: str, short_phrase: str, sample_rate: int = 16000,
                 min_confidence: float = 0.6) -> None:
        try:
            from vosk import KaldiRecognizer, Model, SetLogLevel
        except ImportError as e:
            raise EngineUnavailable("Pacote 'vosk' não instalado.") from e
        if not model_path.is_dir():
            raise EngineUnavailable(f"Modelo Vosk não encontrado em {model_path} (scripts/download_models.py).")
        SetLogLevel(-1)
        self.full = normalize_phrase(full_phrase)
        self.short = normalize_phrase(short_phrase)
        self.min_conf = min_confidence
        self.allow_short = True
        self.model = Model(str(model_path))
        grammar = json.dumps([self.full, self.short, "[unk]"], ensure_ascii=False)
        self._rec = KaldiRecognizer(self.model, sample_rate, grammar)
        self._rec.SetWords(True)
        self._KR = KaldiRecognizer
        self.sample_rate = sample_rate

    def reset(self) -> None:
        self._rec.Reset()

    def feed(self, pcm: bytes) -> str | None:
        if self._rec.AcceptWaveform(pcm):
            res = json.loads(self._rec.Result())
            text = normalize_phrase(res.get("text", ""))
            words = res.get("result") or []
            conf = sum(w.get("conf", 0) for w in words) / len(words) if words else 0.0
            if text in (self.full, self.short) and conf >= self.min_conf:
                if text == self.short and not self.allow_short:
                    return None
                return text
            return None
        if self.allow_short:
            partial = normalize_phrase(json.loads(self._rec.PartialResult()).get("partial", ""))
            if partial == self.short:
                self._rec.Reset()
                return self.short
        return None


class OpenWakeWordEngine(WakeEngine):
    """openWakeWord com um modelo .onnx treinado para o nome definitivo (frames de 1280 amostras)."""

    name = "openwakeword"

    def __init__(self, model_path: Path, label: str, threshold: float = 0.5) -> None:
        try:
            from openwakeword.model import Model
        except ImportError as e:
            raise EngineUnavailable("Pacote 'openwakeword' não instalado.") from e
        if not model_path.is_file():
            raise EngineUnavailable(f"Modelo openWakeWord não encontrado: {model_path}")
        self.model = Model(wakeword_models=[str(model_path)], inference_framework="onnx")
        self.label = normalize_phrase(label)
        self.threshold = threshold
        self._buf = b""

    def feed(self, pcm: bytes) -> str | None:
        self._buf += pcm
        hit = None
        while len(self._buf) >= 2560:
            frame, self._buf = self._buf[:2560], self._buf[2560:]
            scores = self.model.predict(np.frombuffer(frame, dtype=np.int16))
            if scores and max(scores.values()) >= self.threshold:
                hit = self.label
        if hit:
            self.model.reset()
        return hit


# ------------------------------------------------------------------------ STT
class STTEngine:
    name = "none"

    def transcribe(self, pcm: bytes, sample_rate: int = 16000) -> str:  # pragma: no cover - abstrato
        raise NotImplementedError

    def warmup(self) -> None:
        pass


class FasterWhisperSTT(STTEngine):
    name = "faster_whisper"
    HINT = "Sexta-feira, Spotify, VS Code, YouTube, Highway to Hell, notícias, abrir, fechar, pesquisar."

    def __init__(self, model: str, device: str, compute_type: str, download_root: Path) -> None:
        try:
            import faster_whisper  # noqa: F401
        except ImportError as e:
            raise EngineUnavailable("Pacote 'faster-whisper' não instalado.") from e
        self.model_name, self.device, self.compute_type = model, device, compute_type
        self.root = download_root
        self._model = None
        self._lock = threading.Lock()

    def warmup(self) -> None:
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                self.root.mkdir(parents=True, exist_ok=True)
                log.info("Carregando Whisper '%s' (%s/%s)…", self.model_name, self.device, self.compute_type)
                self._model = WhisperModel(self.model_name, device=self.device, compute_type=self.compute_type,
                                           download_root=str(self.root))

    def transcribe(self, pcm: bytes, sample_rate: int = 16000) -> str:
        self.warmup()
        audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
        segments, _info = self._model.transcribe(audio, language="pt", beam_size=1, vad_filter=True,
                                                 initial_prompt=self.HINT, condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segments).strip()


class VoskSTT(STTEngine):
    name = "vosk"

    def __init__(self, model_path: Path, sample_rate: int = 16000) -> None:
        try:
            from vosk import KaldiRecognizer, Model, SetLogLevel
        except ImportError as e:
            raise EngineUnavailable("Pacote 'vosk' não instalado.") from e
        if not model_path.is_dir():
            raise EngineUnavailable(f"Modelo Vosk não encontrado em {model_path}")
        SetLogLevel(-1)
        self.model = Model(str(model_path))
        self._KR = KaldiRecognizer
        self.sample_rate = sample_rate

    def transcribe(self, pcm: bytes, sample_rate: int = 16000) -> str:
        rec = self._KR(self.model, sample_rate)
        rec.AcceptWaveform(pcm)
        return json.loads(rec.FinalResult()).get("text", "")
