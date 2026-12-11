"""Bancada de voz: sintetiza um corpus pt-BR com o motor configurado e mede qualidade e desempenho.

Uso:  python scripts/voice_check.py [--provider kokoro] [--voice pf_dora] [--no-fx] [--out data/voice_check]
Saída: WAVs por frase + relatório Markdown (RTF, latência da 1ª frase, pico, RMS, clipping, silêncios, texto normalizado).
Não envia nada para a internet; ElevenLabs nunca é usado por este script.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sexta.config import load_settings  # noqa: E402
from sexta.tts.fx import apply_fx  # noqa: E402
from sexta.tts.normalize import normalize_pt  # noqa: E402
from sexta.tts.providers import provider_chain  # noqa: E402
from sexta.tts.speaker import split_sentences  # noqa: E402

CORPUS = [
    ("saudação", "Bom dia, senhor. Estou aqui."),
    ("pergunta", "Quer que eu apresente as principais notícias da noite?"),
    ("números", "O disco C tem 1.250 GB livres de 2 TB, e a memória está em 63%."),
    ("dinheiro", "O orçamento ficou em R$ 3.499,90, cerca de R$ 120 a menos que no mês passado."),
    ("horas", "Seu lembrete está marcado para 07:30, e a reunião começa às 14:05."),
    ("clima", "Em São Paulo faz 23 °C agora, com máxima de 28 °C e 40% de chance de chuva."),
    ("siglas", "A RAM e o SSD estão bem; o Wi-Fi caiu às 9h, e o PDF foi salvo na pasta Documentos."),
    ("nomes", "Abrindo o Spotify e tocando Highway to Hell, do AC/DC."),
    ("abreviações", "O Dr. Silva e a Sra. Costa confirmaram presença na sala nº 12."),
    ("longa", "Enquanto o senhor dormia, estudei e aprendi uma habilidade nova: organizar a semana de estudos. "
              "Ela divide as matérias em blocos de cinquenta minutos e agenda revisões depois de um, três e sete dias. "
              "Já está no meu cérebro. Veja como ficou o meu mapa neural."),
    ("notícia", "Primeiro, em ciência: missão lunar tripulada conclui primeira etapa com sucesso. "
                "A cápsula entrou na órbita lunar após três dias de viagem. Publicado por Agência Espacial há 2 horas."),
    ("economia", "O PIB cresceu +2,1% e o governo anunciou US$ 3 bi em investimentos até 15/12. "
                 "A decisão saiu em 10/12/2026, segundo g1 ponto globo ponto com."),
    ("confirmação", "Para fechar o Chrome preciso da sua autorização. Diga confirmo ou cancela."),
]


def db(x: float) -> float:
    return 20 * np.log10(max(x, 1e-9))


def silence_edges(a: np.ndarray, sr: int, thr: float = 0.01) -> tuple[float, float]:
    idx = np.flatnonzero(np.abs(a) > thr)
    if not idx.size:
        return len(a) / sr, 0.0
    return idx[0] / sr, (len(a) - idx[-1]) / sr


def save_wav(path: Path, a: np.ndarray, sr: int) -> None:
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider"); ap.add_argument("--voice"); ap.add_argument("--no-fx", action="store_true")
    ap.add_argument("--out", default="data/voice_check")
    a = ap.parse_args()
    s = load_settings(ROOT)
    if a.provider:
        s.tts.provider = a.provider
    if a.voice:
        s.tts.voice = a.voice
    if s.tts.provider == "elevenlabs":
        print("ElevenLabs não é testado por este script (evita gastar créditos)."); return 2
    s.tts.fallback = []
    chain = provider_chain(s)
    prov = chain[0] if chain else None
    if prov is None or prov.name == "null":
        print(f"Motor '{s.tts.provider}' indisponível neste computador."); return 1
    out = (ROOT / a.out) if not Path(a.out).is_absolute() else Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"Motor: {prov.name} · voz {s.tts.voice} · efeitos {'não' if a.no_fx else 'sim'} · saída {out}")
    t = time.perf_counter(); prov.synthesize("Teste."); warm = time.perf_counter() - t
    rows, rtfs = [], []
    for name, text in CORPUS:
        chunks = split_sentences(text)
        t0 = time.perf_counter(); first_latency = None; parts = []; sr = 22050
        for c in chunks:
            raw, sr = prov.synthesize(c)
            if first_latency is None:
                first_latency = time.perf_counter() - t0
            parts.append(raw if a.no_fx else apply_fx(raw, sr, s.tts.fx, s.tts.volume))
        synth = time.perf_counter() - t0
        audio = np.concatenate(parts) if parts else np.zeros(0, np.float32)
        dur = len(audio) / sr if sr else 0
        rtf = synth / dur if dur else float("inf")
        rtfs.append(rtf)
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        rms = float(np.sqrt(np.mean(audio ** 2))) if audio.size else 0.0
        clip = float(np.mean(np.abs(audio) >= 0.999) * 100) if audio.size else 0.0
        lead, trail = silence_edges(audio, sr)
        save_wav(out / f"{name}.wav", audio, sr)
        rows.append((name, len(chunks), dur, synth, rtf, first_latency or 0, db(peak), db(rms), clip, lead, trail, normalize_pt(text)))
        print(f"  {name:13s} {dur:5.2f}s áudio · síntese {synth:5.2f}s · RTF {rtf:4.2f} · 1ª frase {first_latency:4.2f}s · "
              f"pico {db(peak):5.1f} dBFS · RMS {db(rms):5.1f} dBFS · clip {clip:.2f}%")
    rep = [f"# Bancada de voz — {prov.name} ({s.tts.voice})", "",
           f"Data: {time.strftime('%d/%m/%Y %H:%M')} · efeitos: {'desligados' if a.no_fx else 'ligados'} · aquecimento (1ª síntese): {warm:.2f}s",
           f"RTF mediano: **{statistics.median(rtfs):.2f}** (abaixo de 1 = mais rápido que o tempo real)", "",
           "| Frase | Trechos | Áudio (s) | Síntese (s) | RTF | 1ª frase (s) | Pico (dBFS) | RMS (dBFS) | Clipping | Silêncio ini/fim (s) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        rep.append(f"| {r[0]} | {r[1]} | {r[2]:.2f} | {r[3]:.2f} | {r[4]:.2f} | {r[5]:.2f} | {r[6]:.1f} | {r[7]:.1f} | {r[8]:.2f}% | {r[9]:.2f} / {r[10]:.2f} |")
    rep += ["", "## Texto como foi lido (após normalização)", ""] + [f"- **{r[0]}**: {r[11]}" for r in rows]
    (out / "relatorio.md").write_text("\n".join(rep) + "\n", "utf-8")
    print(f"Relatório: {out / 'relatorio.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
