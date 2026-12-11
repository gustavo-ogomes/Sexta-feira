"""Baixa modelos locais gratuitos para data/models/.

Uso: python scripts/download_models.py [vosk] [whisper] [piper] [kokoro]
- vosk:    vosk-model-small-pt-0.3 (31 MB, Apache-2.0) — palavra de ativação e STT de reserva.
- whisper: faster-whisper 'small' (~460 MB, MIT) — STT principal (também baixa sozinho no 1º uso).
- piper:   voz pt_BR-faber-medium (~63 MB) — requer `pip install piper-tts`.
- kokoro:  kokoro-v1.0.onnx + voices-v1.0.bin (~340 MB, Apache-2.0) — requer `pip install kokoro-onnx`.
"""
from __future__ import annotations

import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "data" / "models"

VOSK_URL = "https://alphacephei.com/vosk/models/vosk-model-small-pt-0.3.zip"
PIPER = "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/"
KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def fetch(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"✓ {dest.name} já existe")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"↓ {url}")

    def hook(blocks, bs, total):
        if total > 0:
            pct = min(100, blocks * bs * 100 // total)
            print(f"\r  {pct:3d}% de {total / 2**20:.0f} MB", end="", flush=True)

    urllib.request.urlretrieve(url, tmp, hook)  # noqa: S310 — URLs fixas https
    tmp.replace(dest)
    print()


def vosk() -> None:
    target = MODELS / "vosk-model-small-pt-0.3"
    if target.is_dir():
        print("✓ Vosk pt já instalado")
        return
    z = MODELS / "vosk-model-small-pt-0.3.zip"
    fetch(VOSK_URL, z)
    with zipfile.ZipFile(z) as zf:
        zf.extractall(MODELS)
    z.unlink()
    print("✓ Vosk pronto")


def whisper() -> None:
    from faster_whisper import WhisperModel

    WhisperModel("small", device="cpu", compute_type="int8", download_root=str(MODELS / "whisper"))
    print("✓ Whisper small pronto")


def piper() -> None:
    for f in ("pt_BR-faber-medium.onnx", "pt_BR-faber-medium.onnx.json", "MODEL_CARD"):
        fetch(PIPER + f, MODELS / "piper" / (f if f != "MODEL_CARD" else "pt_BR-faber-medium.MODEL_CARD.txt"))
    print("✓ Piper pronto — defina [tts] provider = \"piper\" em config/user.toml")


def kokoro() -> None:
    full = "--full" in sys.argv   # padrão: int8 (88 MB, rápido na CPU); --full: fp32 (310 MB)
    for f in ("kokoro-v1.0.onnx" if full else "kokoro-v1.0.int8.onnx", "voices-v1.0.bin"):
        fetch(KOKORO + f, MODELS / "kokoro" / f)
    print("✓ Kokoro pronto — defina [tts] provider = \"kokoro\" e voice = \"pf_dora\" (ou pm_alex)")


if __name__ == "__main__":
    targets = [a for a in sys.argv[1:] if not a.startswith("--")] or ["vosk", "kokoro"]
    failed = []
    for t in targets:
        try:
            {"vosk": vosk, "whisper": whisper, "piper": piper, "kokoro": kokoro}[t]()
        except Exception as e:  # noqa: BLE001 — um download com falha não impede os demais
            failed.append(t)
            print(f"✗ {t}: {e}. Tente de novo mais tarde:  python scripts/download_models.py {t}")
    sys.exit(1 if failed else 0)
