"""Provedores de síntese de voz. Todos devolvem (áudio float32 mono, sample_rate).

Trocar de voz = mudar `tts.provider` na configuração. Nada mais no sistema depende do provedor.
"""
from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path

import numpy as np

from ..config import Settings, secret

log = logging.getLogger(__name__)
logging.getLogger("phonemizer").setLevel(logging.ERROR)   # o espeak avisa a cada frase; ruído no log


class TTSUnavailable(RuntimeError):
    pass


class TTSProvider:
    name = "base"
    cacheable = False     # pode guardar frases curtas no cache de voz
    parallel = 1          # quantos trechos podem ser sintetizados ao mesmo tempo

    def available(self) -> bool:
        return True

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:  # pragma: no cover - abstrato
        raise NotImplementedError


class NullTTS(TTSProvider):
    """Sem voz: o texto aparece apenas na tela."""

    name = "null"

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        return np.zeros(0, dtype=np.float32), 22050


class SapiTTS(TTSProvider):
    """Windows SAPI 5 (vozes instaladas, ex.: Microsoft Maria/Daniel pt-BR). Renderiza em memória."""

    name = "sapi"
    cacheable = True

    def __init__(self, voice_hint: str = "", rate: float = 1.0) -> None:
        self.voice_hint = voice_hint
        self.rate = rate
        self._lock = threading.Lock()

    def available(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            import win32com.client  # noqa: F401
            return True
        except ImportError:
            return False

    def voices(self) -> list[str]:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        v = win32com.client.Dispatch("SAPI.SpVoice")
        return [v.GetVoices().Item(i).GetDescription() for i in range(v.GetVoices().Count)]

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        import pythoncom
        import win32com.client

        with self._lock:
            pythoncom.CoInitialize()
            try:
                voice = win32com.client.Dispatch("SAPI.SpVoice")
                tokens = voice.GetVoices()
                chosen = None
                for i in range(tokens.Count):
                    desc = tokens.Item(i).GetDescription()
                    if self.voice_hint and self.voice_hint.lower() in desc.lower():
                        chosen = tokens.Item(i)
                        break
                if chosen is None:
                    pt = voice.GetVoices("Language=416")   # 0x416 = pt-BR
                    if pt.Count:
                        chosen = pt.Item(0)
                if chosen is not None:
                    voice.Voice = chosen
                voice.Rate = max(-10, min(10, round((self.rate - 1.0) * 10)))
                stream = win32com.client.Dispatch("SAPI.SpMemoryStream")
                fmt = win32com.client.Dispatch("SAPI.SpAudioFormat")
                fmt.Type = 22  # SAFT22kHz16BitMono
                stream.Format = fmt
                voice.AudioOutputStream = stream
                voice.Speak(text, 0)
                data = bytes(stream.GetData())
            finally:
                pythoncom.CoUninitialize()
        pcm = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
        return pcm, 22050


class WinRTTTS(TTSProvider):
    """Windows.Media.SpeechSynthesis (WinRT) — enxerga também as vozes "OneCore" (ex.: Maria pt-BR em Windows
    em inglês com pacote de idioma), que o SAPI 5 não vê. Requer os pacotes pywinrt (MIT)."""

    name = "winrt"
    cacheable = True

    def __init__(self, voice_hint: str = "", rate: float = 1.0, language: str = "pt-BR") -> None:
        self.voice_hint = voice_hint
        self.rate = rate
        self.language = language.lower()

    def available(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            from winrt.windows.media.speechsynthesis import SpeechSynthesizer
        except ImportError:
            return False
        try:
            return any(v.language.lower() == self.language for v in SpeechSynthesizer.all_voices)
        except Exception:  # noqa: BLE001
            return False

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        import asyncio
        import io
        import wave

        from winrt.windows.media.speechsynthesis import SpeechSynthesizer
        from winrt.windows.storage.streams import DataReader

        async def run() -> bytes:
            synth = SpeechSynthesizer()
            voices = list(SpeechSynthesizer.all_voices)
            pick = next((v for v in voices if self.voice_hint and self.voice_hint.lower() in v.display_name.lower()),
                        None) or next((v for v in voices if v.language.lower() == self.language), None)
            if pick is not None:
                synth.voice = pick
            try:
                synth.options.speaking_rate = max(0.5, min(3.0, self.rate))
            except Exception:  # noqa: BLE001 — versões antigas do Windows
                pass
            stream = await synth.synthesize_text_to_stream_async(text)
            size = stream.size
            reader = DataReader(stream.get_input_stream_at(0))
            await reader.load_async(size)
            # A forma de copiar bytes varia entre versões do pywinrt: tenta as conhecidas.
            try:
                return bytes(memoryview(reader.read_buffer(size)))
            except TypeError:
                buf = bytearray(size)
                reader.read_bytes(buf)
                return bytes(buf)

        data = asyncio.run(run())
        with wave.open(io.BytesIO(data)) as w:
            sr, width, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
            frames = w.readframes(w.getnframes())
        if width == 2:
            pcm = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
        else:  # WAV de 8 bits é sem sinal
            pcm = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        if ch > 1:
            pcm = pcm.reshape(-1, ch).mean(axis=1)
        return pcm, sr


class PiperTTS(TTSProvider):
    """Piper (local, neural). Requer `pip install piper-tts` (GPL-3.0) e um modelo .onnx + .onnx.json."""

    name = "piper"
    cacheable = True

    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path
        self._voice = None

    def available(self) -> bool:
        try:
            import piper  # noqa: F401
        except ImportError:
            return False
        return self.model_path.is_file()

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        from piper import PiperVoice

        if self._voice is None:
            self._voice = PiperVoice.load(str(self.model_path))
        parts, sr = [], 22050
        for chunk in self._voice.synthesize(text):
            sr = chunk.sample_rate
            arr = getattr(chunk, "audio_float_array", None)
            if arr is None:
                arr = np.frombuffer(chunk.audio_int16_bytes, dtype=np.int16).astype(np.float32) / 32768.0
            parts.append(np.asarray(arr, dtype=np.float32))
        return (np.concatenate(parts) if parts else np.zeros(0, np.float32)), sr


class KokoroTTS(TTSProvider):
    """Kokoro-82M via kokoro-onnx (local). Vozes pt-BR: pf_dora, pm_alex, pm_santa."""

    name = "kokoro"
    cacheable = True

    def __init__(self, model_dir: Path, voice: str = "pf_dora", speed: float = 1.0) -> None:
        # Prefere o modelo completo se existir; senão o int8 (88 MB, mais leve e rápido na CPU).
        full, int8 = model_dir / "kokoro-v1.0.onnx", model_dir / "kokoro-v1.0.int8.onnx"
        self.model = full if full.is_file() or not int8.is_file() else int8
        self.voices = model_dir / "voices-v1.0.bin"
        self.voice = voice or "pf_dora"
        self.speed = speed
        self._k = None

    def available(self) -> bool:
        try:
            import kokoro_onnx  # noqa: F401
        except ImportError:
            return False
        return self.model.is_file() and self.voices.is_file()

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        from kokoro_onnx import Kokoro

        if self._k is None:
            self._k = Kokoro(str(self.model), str(self.voices))
        from .normalize import normalize_pt

        samples, sr = self._k.create(normalize_pt(text), voice=self.voice, speed=self.speed, lang="pt-br")
        return np.asarray(samples, dtype=np.float32), int(sr)


# Só vozes MONOLÍNGUES pt-BR: as "Multilingual" detectam o idioma frase a frase e às vezes leem português
# com sotaque/fonética de espanhol.
EDGE_VOICES = {
    "pt-BR-FranciscaNeural": "Francisca (neural, feminina)",
    "pt-BR-AntonioNeural": "Antônio (neural, masculina)",
}
EDGE_FALLBACK_VOICE = "pt-BR-FranciscaNeural"


def decode_audio(data: bytes) -> tuple[np.ndarray, int]:
    """Decodifica MP3/OGG/WAV em memória para float32 mono (PyAV, já instalado com o faster-whisper)."""
    import io

    import av

    parts: list[np.ndarray] = []
    with av.open(io.BytesIO(data)) as container:
        stream = container.streams.audio[0]
        sr = int(stream.rate or 24000)
        resampler = av.AudioResampler(format="flt", layout="mono", rate=sr)
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                parts.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):
            parts.append(out.to_ndarray().reshape(-1))
    audio = np.concatenate(parts).astype(np.float32) if parts else np.zeros(0, np.float32)
    return audio, sr


class EdgeTTS(TTSProvider):
    """Vozes neurais da Microsoft usadas na "leitura em voz alta" do Edge (online, gratuitas, sem conta).

    Biblioteca `edge-tts` (LGPL-3.0). Requer internet; o texto falado é enviado ao serviço da Microsoft.
    Se a voz escolhida falhar, tenta a Francisca antes de desistir (o Speaker então usa o próximo provedor).
    """

    name = "edge"
    cacheable = True
    parallel = 4          # requisições simultâneas: o próximo trecho fica pronto antes de o atual terminar

    def __init__(self, voice: str = EDGE_FALLBACK_VOICE, rate: float = 1.0, pitch_hz: int = 0) -> None:
        ok = voice.startswith("pt-BR-") and voice.endswith("Neural") and "Multilingual" not in voice
        self.voice = voice if ok else EDGE_FALLBACK_VOICE
        self.rate = rate
        self.pitch_hz = pitch_hz

    def available(self) -> bool:
        try:
            import av  # noqa: F401
            import edge_tts  # noqa: F401
        except ImportError:
            return False
        return True

    @staticmethod
    def _proxy() -> str | None:
        import os

        return os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None

    def _fetch(self, text: str, voice: str) -> bytes:
        import asyncio

        import edge_tts

        pct = round((self.rate - 1.0) * 100)
        comm = edge_tts.Communicate(text, voice, rate=f"{pct:+d}%", pitch=f"{int(self.pitch_hz):+d}Hz",
                                    proxy=self._proxy(), connect_timeout=8, receive_timeout=30)

        async def run() -> bytes:
            buf = bytearray()
            async for chunk in comm.stream():
                if chunk.get("type") == "audio":
                    buf += chunk["data"]
            return bytes(buf)

        return asyncio.run(run())

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        try:
            data = self._fetch(text, self.voice)
        except Exception:  # noqa: BLE001 — voz indisponível/temporária: tenta a voz clássica
            if self.voice == EDGE_FALLBACK_VOICE:
                raise
            log.warning("Voz %s falhou; tentando %s", self.voice, EDGE_FALLBACK_VOICE)
            data = self._fetch(text, EDGE_FALLBACK_VOICE)
        if not data:
            raise TTSUnavailable("O serviço de voz não devolveu áudio.")
        return decode_audio(data)


class GeminiTTS(TTSProvider):
    """Gemini TTS (Google, nuvem; cota GRATUITA da API). Só é usado com GEMINI_API_KEY no .env.

    Aceita instrução de estilo ("assistente calorosa e confiante"). Erro de cota → o Speaker passa ao próximo.
    """

    name = "gemini"
    cacheable = True

    def __init__(self, model: str, voice: str, style: str) -> None:
        self.model = model
        self.voice = voice or "Aoede"
        self.style = style

    def available(self) -> bool:
        return bool(secret("GEMINI_API_KEY") and self.model)

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        import base64
        import json
        import urllib.request

        if not self.available():
            raise TTSUnavailable("Gemini TTS sem chave.")
        body = {"contents": [{"parts": [{"text": f"{self.style}: {text}" if self.style else text}]}],
                "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice}}}}}
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            data=json.dumps(body).encode(), method="POST",
            headers={"x-goog-api-key": secret("GEMINI_API_KEY"), "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 — URL fixa https
            data = json.loads(r.read())
        part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw = base64.b64decode(part["data"])
        mime = part.get("mimeType", "")
        sr = 24000
        if "rate=" in mime:
            try:
                sr = int(mime.split("rate=")[1].split(";")[0])
            except ValueError:
                pass
        return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0, sr


class ElevenLabsTTS(TTSProvider):
    """ElevenLabs (nuvem, PAGO por créditos). Só funciona com tts.elevenlabs_enabled=true E ELEVENLABS_API_KEY.

    Desativado por padrão: nenhuma chamada é feita sem ativação explícita do usuário.
    """

    name = "elevenlabs"

    def __init__(self, enabled: bool, voice_id: str) -> None:
        self.enabled = enabled
        self.voice_id = voice_id

    def available(self) -> bool:
        return bool(self.enabled and self.voice_id and secret("ELEVENLABS_API_KEY"))

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        if not self.available():
            raise TTSUnavailable("ElevenLabs desativado.")
        import json
        import urllib.request

        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}?output_format=pcm_22050",
            data=json.dumps({"text": text, "model_id": "eleven_multilingual_v2"}).encode(),
            headers={"xi-api-key": secret("ELEVENLABS_API_KEY"), "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 — URL fixa https
            data = r.read()
        return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0, 22050


def build_provider(name: str, settings: Settings) -> TTSProvider:
    t = settings.tts
    if name == "sapi":
        return SapiTTS(t.voice if t.provider == "sapi" else "", t.rate)
    if name == "winrt":
        return WinRTTTS(t.voice if t.provider == "winrt" else "", t.rate, settings.assistant.language)
    if name == "piper":
        return PiperTTS(settings.path(t.voice or "data/models/piper/pt_BR-faber-medium.onnx"))
    if name == "kokoro":
        return KokoroTTS(settings.path("data/models/kokoro"), t.voice if t.provider == "kokoro" else "pf_dora", t.rate)
    if name == "edge":
        return EdgeTTS(t.voice if t.provider == "edge" else "", t.rate, t.pitch_hz)
    if name == "gemini":
        return GeminiTTS(t.gemini_model, t.gemini_voice, t.gemini_style)
    if name == "elevenlabs":
        return ElevenLabsTTS(t.elevenlabs_enabled, secret("ELEVENLABS_VOICE_ID"))
    return NullTTS()


def provider_chain(settings: Settings) -> list[TTSProvider]:
    """Provedores disponíveis, na ordem de preferência (sempre termina em NullTTS)."""
    order = [settings.tts.provider] + [n for n in settings.tts.fallback if n != settings.tts.provider]
    out: list[TTSProvider] = []
    for name in order:
        if name == "null":
            continue
        p = build_provider(name, settings)
        try:
            if p.available():
                out.append(p)
        except Exception:  # noqa: BLE001
            log.exception("Provedor de voz %s falhou na verificação", name)
    out.append(NullTTS())
    return out


def select_provider(settings: Settings) -> TTSProvider:
    order = [settings.tts.provider] + [n for n in settings.tts.fallback if n != settings.tts.provider]
    for name in order:
        p = build_provider(name, settings)
        try:
            if p.available():
                log.info("Voz: %s", p.name)
                return p
        except Exception:  # noqa: BLE001
            log.exception("Provedor de voz %s falhou na verificação", name)
        log.info("Voz %s indisponível; tentando a próxima", name)
    return NullTTS()
