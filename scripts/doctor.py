"""Diagnóstico do ambiente: python scripts/doctor.py

Só lê e testa (não instala, não altera arquivos, não usa serviços pagos). Mostra o que está pronto e o que falta,
com a correção sugerida para cada item.
"""
from __future__ import annotations

import importlib
import json
import platform
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OK, WARN, FAIL = "OK ", "!! ", "XX "
results: list[tuple[str, str, str, str]] = []


def check(name: str, status: str, detail: str = "", fix: str = "") -> None:
    results.append((status, name, detail, fix))


def has(mod: str) -> bool:
    try:
        importlib.import_module(mod)
        return True
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")   # consoles antigos do Windows sem UTF-8
    v = sys.version_info
    check("Python", OK if (3, 11) <= v[:2] <= (3, 13) else WARN, platform.python_version(),
          "" if (3, 11) <= v[:2] <= (3, 13) else "Use Python 3.11–3.13 (python.org).")
    check("Sistema", OK if sys.platform == "win32" else WARN, platform.platform(),
          "" if sys.platform == "win32" else "Automação do Windows, bandeja e vozes nativas só funcionam no Windows.")

    core = ["aiohttp", "pydantic", "psutil", "feedparser", "send2trash", "numpy", "dotenv"]
    missing = [m for m in core if not has(m)]
    check("Dependências principais", FAIL if missing else OK, ", ".join(missing) or "completas",
          "Execute scripts\\install_windows.bat (ou pip install -r requirements.txt)." if missing else "")

    try:
        from sexta.config import load_settings
        s = load_settings(ROOT)
        check("Configuração", OK, "config/default.toml" + (" + user.toml" if (ROOT / "config/user.toml").exists() else ""))
    except Exception as e:  # noqa: BLE001
        check("Configuração", FAIL, str(e)[:120], "Corrija o erro de sintaxe em config/user.toml.")
        s = None

    check("Janela (pywebview)", OK if has("webview") else WARN, "",
          "" if has("webview") else "pip install pywebview — sem ela, use: python -m sexta --browser")
    if sys.platform == "win32":
        check("Bandeja (pystray)", OK if has("pystray") else WARN, "", "" if has("pystray") else "pip install pystray pillow")

    # Áudio
    try:
        import sounddevice as sd
        ins = [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0]
        check("Microfone", OK if ins else FAIL, f"{len(ins)} entrada(s): {', '.join(ins[:2])}" if ins else "nenhum",
              "" if ins else "Conecte um microfone e permita o acesso em Configurações → Privacidade → Microfone.")
    except Exception as e:  # noqa: BLE001
        check("Microfone", FAIL, f"sounddevice: {e}"[:120], "pip install sounddevice (inclui PortAudio no Windows).")

    if s is not None:
        vm = s.path(s.activation.vosk_model)
        check("Wake word (Vosk)", OK if vm.exists() and has("vosk") else FAIL,
              str(vm.relative_to(ROOT)) if vm.exists() else "modelo ausente",
              "" if vm.exists() and has("vosk") else "pip install vosk && python scripts/download_models.py vosk")
        check("Reconhecimento (faster-whisper)", OK if has("faster_whisper") else WARN, s.stt.model if has("faster_whisper") else "",
              "" if has("faster_whisper") else "pip install faster-whisper (sem ele, usa o Vosk, menos preciso).")

        # Voz
        try:
            from sexta.tts.providers import provider_chain
            chain = provider_chain(s)
            names = [p.name for p in chain]
            first = names[0] if names else "null"
            check("Voz (TTS)", OK if first != "null" else WARN, " → ".join(names),
                  "" if first != "null" else "Instale uma voz pt-BR: Configurações → Hora e idioma → Fala → Adicionar vozes.")
        except Exception as e:  # noqa: BLE001
            check("Voz (TTS)", WARN, str(e)[:120])
        if s.tts.provider == "edge":
            check("Voz neural (Edge)", OK if has("edge_tts") and has("av") else WARN,
                  f"{s.tts.voice} · timbre {s.tts.fx.preset} · precisa de internet",
                  "" if has("edge_tts") and has("av") else "pip install edge-tts av")
        kdir = s.path("data/models/kokoro")
        kmodel = any((kdir / f).is_file() for f in ("kokoro-v1.0.int8.onnx", "kokoro-v1.0.onnx"))
        kvoices = (kdir / "voices-v1.0.bin").is_file()
        if s.tts.provider == "kokoro" or kmodel:
            check("Kokoro (voz offline)", OK if kmodel and kvoices and has("kokoro_onnx") else WARN,
                  "modelo e vozes presentes" if kmodel and kvoices else "modelo ausente",
                  "" if kmodel and kvoices and has("kokoro_onnx") else
                  "pip install kokoro-onnx && python scripts/download_models.py kokoro")
        if s.tts.provider == "elevenlabs" or s.tts.elevenlabs_enabled:
            check("ElevenLabs", WARN, "habilitado — consome créditos da sua conta", "Desligue em [tts] se não quiser custos.")

        # IA
        url = s.llm.ollama.base_url.rstrip("/") + "/api/tags"
        try:
            with urllib.request.urlopen(url, timeout=3) as r:  # noqa: S310 — endereço local configurado
                models = [m["name"] for m in json.load(r).get("models", [])]
            from sexta.brain.providers.ollama import OllamaProvider
            want = s.llm.ollama.model
            use = OllamaProvider.pick_model(want, set(models), s.llm.ollama.candidates)
            check("Ollama", OK if use else WARN, f"usando {use}" if use else "nenhum modelo instalado",
                  "" if use else f"ollama pull {want}")
        except Exception:  # noqa: BLE001
            check("Ollama", WARN, f"não respondeu em {s.llm.ollama.base_url}",
                  "Instale em ollama.com e rode: ollama pull " + s.llm.ollama.model + " (sem IA local: modo limitado).")

        # Cérebro (Obsidian) e estudo autônomo
        brain = s.path(s.obsidian.brain_path)
        n_sk = len(list((brain / "Habilidades").glob("*.md"))) if (brain / "Habilidades").is_dir() else 0
        check("Cérebro", OK, f"{brain} · {n_sk} habilidade(s)" + ("" if brain.exists() else " (criado ao iniciar)"),
              "Opcional: abra essa pasta no Obsidian como cofre para ver o grafo.")
        if s.obsidian.vault_path.strip():
            uv = Path(s.obsidian.vault_path).expanduser()
            check("Seu cofre Obsidian", OK if uv.is_dir() else FAIL, f"{uv} (somente leitura)",
                  "" if uv.is_dir() else "Corrija [obsidian] vault_path em config/user.toml.")
        lc = s.learning
        check("Estudo autônomo", OK if lc.enabled else WARN,
              f"{'ligado' if lc.enabled else 'desligado'} · janela {lc.window_start}–{lc.window_end} · ocioso {lc.idle_minutes} min"
              f" · manter acordado: {'sim' if lc.keep_awake else 'não'}",
              "Requer Ollama ativo, internet e o PC ligado sem suspender na janela (ver docs/CEREBRO.md).")

        roots = [r for r in s.security.allowed_roots if Path(r).expanduser().exists()]
        check("Pastas permitidas", OK if roots else WARN, f"{len(roots)} de {len(s.security.allowed_roots)} existem",
              "" if roots else "Ajuste [security] allowed_roots em config/user.toml.")
        check("Spotify", OK if s.spotify.client_id else WARN, "configurado" if s.spotify.client_id else "não configurado",
              "" if s.spotify.client_id else "Opcional — veja docs/SPOTIFY.md.")
        check("PDF (pypdf)", OK if has("pypdf") else WARN, "", "" if has("pypdf") else "Opcional: pip install pypdf")

    env = ROOT / ".env"
    check(".env", OK, "presente (não versionado)" if env.exists() else "ausente (opcional)")

    width = max(len(n) for _, n, _, _ in results)
    for st, name, detail, fix in results:
        print(f"{st} {name.ljust(width)}  {detail}")
        if fix:
            print(f"    {''.ljust(width)}  → {fix}")
    fails = sum(1 for r in results if r[0] == FAIL)
    print(f"\n{len(results)} verificações · {fails} falha(s) · "
          f"{sum(1 for r in results if r[0] == WARN)} aviso(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
