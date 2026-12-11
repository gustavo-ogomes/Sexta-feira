"""Voz neural (Edge) + timbre de IA, retomada após interrupção, instância única, Ollama automático e instalador."""
import asyncio
import io
import json
import sys

import numpy as np
import pytest
from aiohttp import web

from sexta.app import Options, SextaApp
from sexta.brain.providers.ollama import OllamaProvider
from sexta.config import FXCfg, OllamaCfg, load_settings, save_overrides
from sexta.tts.fx import PRESETS, apply_fx, resolve


def _mp3(seconds: float = 0.5, sr: int = 24000) -> bytes:
    import av

    buf = io.BytesIO()
    with av.open(buf, "w", format="mp3") as out:
        st = out.add_stream("mp3", rate=sr)
        st.layout = "mono"
        n = int(sr * seconds)
        x = (0.3 * np.sin(2 * np.pi * 220 * np.arange(n) / sr)).astype(np.float32)
        for i in range(0, n, 1152):
            fr = av.AudioFrame.from_ndarray(x[None, i:i + 1152], format="flt", layout="mono")
            fr.sample_rate = sr
            for pkt in st.encode(fr):
                out.mux(pkt)
        for pkt in st.encode(None):
            out.mux(pkt)
    return buf.getvalue()


# ----------------------------------------------------------------------------------------------- timbre
def test_fx_presets_are_clean_and_not_metallic():
    sr = 24000
    rng = np.random.default_rng(1)
    voice = (np.sin(2 * np.pi * 180 * np.arange(sr) / sr) * (0.5 + 0.5 * np.sin(np.arange(sr) / 900))
             + 0.05 * rng.standard_normal(sr)).astype(np.float32)
    outs = {}
    for name in PRESETS:
        y = apply_fx(voice, sr, FXCfg(preset=name), 0.9)
        assert y.shape == voice.shape and np.isfinite(y).all()
        assert float(np.max(np.abs(y))) <= 0.9 * 0.95 + 1e-4
        outs[name] = y
    assert not np.allclose(outs["natural"], outs["ia_acolhedora"])
    # sem modulação em anel: nenhuma banda lateral forte em 180 ± 32 Hz (o "metal" da versão antiga)
    spec = np.abs(np.fft.rfft(outs["ia_acolhedora"]))
    f = np.fft.rfftfreq(sr, 1 / sr)
    side = spec[(np.abs(f - 148) < 2) | (np.abs(f - 212) < 2)].max()
    assert side < 0.05 * spec[np.abs(f - 180) < 2].max()
    assert resolve(FXCfg(enabled=False)) is None
    assert resolve(FXCfg(preset="personalizado", chorus_mix=0.3)).double_mix == 0.3


# ----------------------------------------------------------------------------------------------- Edge
def test_edge_tts_decodes_mp3_and_falls_back_to_francisca(monkeypatch):
    import edge_tts

    from sexta.tts.providers import EDGE_FALLBACK_VOICE, EdgeTTS, decode_audio

    data = _mp3()
    audio, sr = decode_audio(data)
    assert sr == 24000 and 0.4 * sr < len(audio) < 0.7 * sr and np.isfinite(audio).all()

    calls = []

    class FakeComm:
        def __init__(self, text, voice, **kw):
            calls.append((voice, kw["rate"], kw["pitch"]))
            self.voice = voice

        async def stream(self):
            if self.voice != EDGE_FALLBACK_VOICE:
                raise edge_tts.exceptions.NoAudioReceived("voz indisponível")
            yield {"type": "WordBoundary"}
            yield {"type": "audio", "data": data}

    monkeypatch.setattr(edge_tts, "Communicate", FakeComm)
    p = EdgeTTS("pt-BR-AntonioNeural", rate=1.1, pitch_hz=-4)
    out, sr = p.synthesize("Bom dia, senhor.")
    assert len(out) > 0 and sr == 24000
    assert calls[0] == ("pt-BR-AntonioNeural", "+10%", "-4Hz") and calls[1][0] == EDGE_FALLBACK_VOICE
    assert EdgeTTS("pf_dora").voice == EDGE_FALLBACK_VOICE                    # nome de voz de outro motor: padrão
    # vozes "Multilingual" trocam de idioma no meio da fala (português lido como espanhol): nunca são usadas
    assert EdgeTTS("pt-BR-ThalitaMultilingualNeural").voice == EDGE_FALLBACK_VOICE


def test_voice_overrides_persist_only_allowed_keys(tmp_path):
    ov = tmp_path / "ui_overrides.json"
    save_overrides(ov, {"tts": {"provider": "edge", "voice": "pt-BR-FranciscaNeural",
                                "fx": {"preset": "holograma", "evil": 1}, "rate": 9}})
    raw = json.loads(ov.read_text(encoding="utf-8"))
    assert raw == {"tts": {"provider": "edge", "voice": "pt-BR-FranciscaNeural", "fx": {"preset": "holograma"}}}


# ----------------------------------------------------------------------------------------------- retomada
async def test_continue_resumes_interrupted_speech(settings):
    from sexta.core.orchestrator import CONTINUE_RE
    from sexta.tts.providers import TTSProvider

    for phrase in ("pode continuar", "continue", "onde voce parou", "o que voce estava falando", "prossiga"):
        assert CONTINUE_RE.match(phrase), phrase
    assert not CONTINUE_RE.match("continue a música no spotify")

    settings.llm.chain = ["offline"]
    app = SextaApp(settings, Options(voice=False, prefetch=False, telemetry=False))
    await app.start()

    class Tone(TTSProvider):
        name = "tone"

        def synthesize(self, text):
            return (np.sin(np.arange(8820) / 3) * 0.3).astype(np.float32), 22050   # 0,4 s por trecho

    sp = app.speaker
    sp.chain = [Tone()]
    sp.provider = sp.chain[0]
    sp.sink = "ui"
    spoken = []
    app.bus.subscribe("speech.start", lambda t, d: spoken.append(d["text"]))
    text = "Primeira parte da explicação. " + " ".join(f"Detalhe número {i} que o senhor ainda não ouviu." for i in range(8))
    try:
        o = app.orch
        o._arm()
        task = asyncio.ensure_future(o.say(text))
        await asyncio.sleep(1.2)                         # 1º trecho (~0,8 s) já foi dito; corta no meio do 2º
        await o.stop()
        assert await task is False
        assert o.resume_text and o.resume_text in text and len(o.resume_text) < len(text)
        rest = o.resume_text
        spoken.clear()
        await o.handle_text("Sexta-feira, pode continuar")
        assert " ".join(spoken) == rest and o.resume_text == ""
    finally:
        await app.shutdown()


# ----------------------------------------------------------------------------------------------- Ollama
def test_ollama_picks_installed_model():
    pick = OllamaProvider.pick_model
    cands = ["qwen3.5:9b", "qwen3.5:4b", "qwen3:8b", "qwen3:4b"]
    assert pick("qwen3.5:4b", {"qwen3.5:4b"}, cands) == "qwen3.5:4b"
    assert pick("qwen3.5:4b", {"qwen3:8b", "nomic-embed-text:latest"}, cands) == "qwen3:8b"
    assert pick("llama3.2", {"llama3.2:latest"}, cands) == "llama3.2:latest"
    assert pick("qwen3.5:4b", {"mistral:7b", "nomic-embed-text:latest"}, cands) == "mistral:7b"
    assert pick("qwen3.5:4b", set(), cands) is None


async def test_ollama_falls_back_to_installed_model():
    seen = {}

    async def tags(request):
        return web.json_response({"models": [{"name": "qwen3:4b"}]})

    async def chat(request):
        seen.update(await request.json())
        resp = web.StreamResponse()
        await resp.prepare(request)
        await resp.write(json.dumps({"message": {"content": "ok"}, "done": True}).encode() + b"\n")
        return resp

    app = web.Application()
    app.router.add_get("/api/tags", tags)
    app.router.add_post("/api/chat", chat)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    try:
        p = OllamaProvider(OllamaCfg(base_url=f"http://127.0.0.1:{port}", model="qwen3.5:4b", autostart=False))
        assert await p.available() and p.model == "qwen3:4b" and "qwen3:4b" in p.label
        r = await p.chat([{"role": "user", "content": "oi"}], [])
        assert r.text == "ok" and seen["model"] == "qwen3:4b"
    finally:
        await runner.cleanup()


# ----------------------------------------------------------------------------------------------- instância única
async def test_single_instance_control(settings, tmp_path):
    from sexta.shell import instance

    settings.llm.chain = ["offline"]
    app = SextaApp(settings, Options(voice=False, prefetch=False, telemetry=False))
    await app.start()
    modes = []
    app.bus.subscribe("window.mode", lambda t, d: modes.append(d["mode"]))
    info = settings.path("data/instance.json")
    try:
        assert json.loads(info.read_text())["port"] == app.server.port
        assert await asyncio.to_thread(instance.signal, info, "ping")
        assert modes == []
        assert await asyncio.to_thread(instance.signal, info, "show")
        await asyncio.sleep(0.05)
        assert modes == ["show"]
        fake = tmp_path / "bad.json"
        fake.write_text(json.dumps({"port": app.server.port, "token": "errado"}))
        assert not await asyncio.to_thread(instance.signal, fake, "show")
        assert not await asyncio.to_thread(instance.signal, tmp_path / "nao_existe.json", "show")
    finally:
        await app.shutdown()
    assert not info.exists()


# ----------------------------------------------------------------------------------------------- instalador
def test_installer_copy_preserves_user_data(tmp_path):
    from scripts import installer

    src, dst = tmp_path / "src", tmp_path / "dst"
    (src / "sexta").mkdir(parents=True)
    (src / "config").mkdir()
    (src / ".git").mkdir()
    (src / "data").mkdir()
    (src / "sexta" / "app.py").write_text("v2")
    (src / "sexta" / "__pycache__").mkdir()
    (src / "sexta" / "__pycache__" / "x.pyc").write_text("x")
    (src / "config" / "default.toml").write_text("novo")
    (src / "config" / "user.toml").write_text("do zip")
    (src / ".git" / "HEAD").write_text("ref")
    (src / "data" / "sexta.db").write_text("db do zip")
    (src / ".env").write_text("SEGREDO=zip")
    # instalação anterior com dados do usuário
    (dst / "data").mkdir(parents=True)
    (dst / "data" / "sexta.db").write_text("minha memória")
    (dst / "config").mkdir()
    (dst / "config" / "user.toml").write_text("[assistant]\ncity = \"Recife\"\n")
    (dst / "sexta").mkdir()
    (dst / "sexta" / "app.py").write_text("v1")

    n, kept = installer.copy_app(src, dst)
    assert (dst / "sexta" / "app.py").read_text() == "v2" and (dst / "config" / "default.toml").read_text() == "novo"
    assert (dst / "data" / "sexta.db").read_text() == "minha memória"
    assert "Recife" in (dst / "config" / "user.toml").read_text() and "config/user.toml" in [k.replace("\\", "/") for k in kept]
    assert not (dst / ".git").exists() and not (dst / "sexta" / "__pycache__").exists()
    assert (dst / ".env").read_text() == "SEGREDO=zip"          # não existia no destino: copiado uma vez
    assert (dst / installer.MARKER).exists()


def test_installer_toml_and_models(tmp_path):
    from scripts import installer

    f = tmp_path / "user.toml"
    assert installer.toml_set_if_missing(f, "llm.ollama", "model", "qwen3.5:4b")
    assert not installer.toml_set_if_missing(f, "llm.ollama", "model", "outro")
    assert installer.toml_set_if_missing(f, "assistant", "city", 'São "Paulo"')
    import tomllib
    data = tomllib.loads(f.read_text(encoding="utf-8"))
    assert data["llm"]["ollama"]["model"] == "qwen3.5:4b" and data["assistant"]["city"] == 'São "Paulo"'
    f2 = tmp_path / "u2.toml"
    f2.write_text("[assistant]\nname = \"ASTÉRIA\"\n")
    installer.toml_set_if_missing(f2, "assistant", "city", "Recife")
    d2 = tomllib.loads(f2.read_text(encoding="utf-8"))
    assert d2["assistant"] == {"name": "ASTÉRIA", "city": "Recife"}
    s = load_settings(user_file=f)
    assert s.llm.ollama.model == "qwen3.5:4b"
    assert installer.model_candidates(32)[0] == "qwen3.5:9b" and installer.model_candidates(8)[0] == "qwen3.5:4b"


def test_uninstall_plan_keeps_data(tmp_path):
    from scripts import uninstall

    for p in ("data/sexta.db", "config/user.toml", "config/default.toml", ".env", "sexta/app.py", ".venv/x",
              "DESINSTALAR.bat", "README.md"):
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_text("x")
    keep = {p.relative_to(tmp_path).as_posix() for p in uninstall.plan(tmp_path, keep_data=True)}
    assert keep == {"config/default.toml", "sexta", "README.md"}
    allp = {p.relative_to(tmp_path).as_posix() for p in uninstall.plan(tmp_path, keep_data=False)}
    assert {"data", ".env", "config"} <= allp and ".venv" not in allp and "DESINSTALAR.bat" not in allp


@pytest.mark.skipif(sys.platform == "win32", reason="atalhos reais só no Windows")
def test_autostart_is_noop_off_windows():
    from sexta.shell import autostart

    assert autostart.is_enabled() is False and autostart.set_enabled(True) is False


# ----------------------------------------------------------------------------------------------- latência da fala
def test_trim_silence_cuts_engine_padding():
    from sexta.tts.cache import trim_silence

    sr = 24000
    tone = (0.5 * np.sin(np.arange(sr // 2) / 3)).astype(np.float32)
    padded = np.concatenate([np.zeros(sr // 2, np.float32), tone, np.zeros(sr // 3, np.float32)])
    out = trim_silence(padded, sr)
    assert len(tone) <= len(out) <= len(tone) + int(sr * 0.07)


async def test_speaker_synthesizes_ahead_in_parallel_and_caches(settings, bus, tmp_path):
    import threading
    import time as _t

    from sexta.tts.cache import TTSCache
    from sexta.tts.providers import TTSProvider
    from sexta.tts.speaker import Speaker

    state = {"now": 0, "max": 0, "calls": 0}
    lock = threading.Lock()

    class SlowOnline(TTSProvider):
        name, voice, cacheable, parallel = "slow", "v", True, 4

        def synthesize(self, text):
            with lock:
                state["now"] += 1
                state["calls"] += 1
                state["max"] = max(state["max"], state["now"])
            _t.sleep(0.15)
            with lock:
                state["now"] -= 1
            return (np.sin(np.arange(2205) / 3) * 0.3).astype(np.float32), 22050

    sp = Speaker(settings, bus)
    sp.chain = [SlowOnline()]
    sp.provider = sp.chain[0]
    sp.sink = "ui"
    sp.cache = TTSCache(tmp_path / "cache")
    text = "Primeira frase bem completa para começar. " + " ".join(f"Frase número {i} da resposta." for i in range(10))
    assert await sp.say(text)
    assert state["max"] >= 2                     # próximos trechos sintetizados ao mesmo tempo, sem fila
    state["calls"] = 0
    assert await sp.say("Pois não, senhor.")
    assert await sp.say("Pois não, senhor.")
    assert state["calls"] == 1                   # 2ª vez veio do cache: fala instantânea
    assert any((tmp_path / "cache").glob("*.npy"))
    await sp.prewarm(["Sim, senhor?"])
    assert state["calls"] == 2


def test_common_phrases_cover_greetings():
    import datetime as dt

    from sexta.config import AssistantCfg
    from sexta.core.persona import Persona

    ph = Persona(AssistantCfg()).common_phrases(dt.datetime(2026, 12, 11, 9, 0))
    assert "Pois não?" in ph and any(p.startswith("Bom dia") for p in ph)


def test_logo_icon_sizes(tmp_path):
    from PIL import Image

    from sexta.shell.icon import make_icon, save_ico

    ico = save_ico(tmp_path / "s.ico")
    sizes = Image.open(ico).info["sizes"]
    assert {(16, 16), (32, 32), (256, 256)} <= set(sizes)
    big = make_icon(256)
    assert big.getpixel((128, 128))[3] == 255 and big.getpixel((2, 2))[3] == 0     # disco opaco, cantos transparentes


# ----------------------------------------------------------------------------------------------- cérebro na nuvem
async def test_cloud_provider_falls_back_to_next_model(monkeypatch):
    from sexta.brain.providers.openai_compat import CloudProvider
    from sexta.config import CloudLLMCfg

    seen = []

    async def chat(request):
        body = await request.json()
        seen.append((body["model"], request.headers.get("Authorization")))
        if body["model"] == "inexistente":
            return web.json_response({"error": {"message": "model not found"}}, status=404)
        return web.json_response({"choices": [{"message": {"content": "olá", "tool_calls": [
            {"id": "c1", "function": {"name": "get_datetime", "arguments": "{}"}}]}}]})

    app = web.Application()
    app.router.add_post("/v1/chat/completions", chat)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    try:
        cfg = CloudLLMCfg(base_url=f"http://127.0.0.1:{port}/v1", models=["inexistente", "bom"])
        p = CloudProvider("gemini", cfg)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        assert not await p.available()
        monkeypatch.setenv("GEMINI_API_KEY", "chave-teste-123")
        assert await p.available()
        r = await p.chat([{"role": "user", "content": "oi"}], [])
        assert r.text == "olá" and r.tool_calls[0].name == "get_datetime" and r.provider == "gemini"
        assert seen == [("inexistente", "Bearer chave-teste-123"), ("bom", "Bearer chave-teste-123")]
        assert "bom" in p.label
        await p.chat([{"role": "user", "content": "oi"}], [])
        assert seen[-1][0] == "bom" and len(seen) == 3          # lembra o modelo que funcionou
    finally:
        await runner.cleanup()


def test_default_brain_chain_is_cloud_first():
    from sexta.app import build_providers

    s = load_settings()
    names = [p.name for p in build_providers(s)]
    assert names[:3] == ["gemini", "groq", "ollama"] and names[-1] == "offline"
    assert "gemini" not in s.tts.fallback


def test_write_env_key_only_allowed(tmp_path, monkeypatch):
    from sexta.app import write_env_key

    env = tmp_path / ".env"
    env.write_text("SPOTIFY_CLIENT_ID=abc\nGEMINI_API_KEY=velha\n", encoding="utf-8")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    write_env_key(env, "GEMINI_API_KEY", "  AIzaNova_123-x  ")
    assert env.read_text(encoding="utf-8") == "SPOTIFY_CLIENT_ID=abc\nGEMINI_API_KEY=AIzaNova_123-x\n"
    import os
    assert os.environ["GEMINI_API_KEY"] == "AIzaNova_123-x"
    with pytest.raises(ValueError):
        write_env_key(env, "SPOTIFY_CLIENT_ID", "zzzzzzzzzz")
    with pytest.raises(ValueError):
        write_env_key(env, "GROQ_API_KEY", "abc\nX=1")
    write_env_key(env, "GEMINI_API_KEY", "")
    assert env.read_text(encoding="utf-8") == "SPOTIFY_CLIENT_ID=abc\n" and "GEMINI_API_KEY" not in os.environ


async def test_status_reports_keys_without_values(settings, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "segredo-nao-mostrar")
    settings.llm.chain = ["offline"]
    app = SextaApp(settings, Options(voice=False, prefetch=False, telemetry=False))
    await app.start()
    try:
        st = await app.status()
        assert st["keys"]["GEMINI_API_KEY"] is True
        assert "segredo-nao-mostrar" not in json.dumps(st, default=str)
    finally:
        await app.shutdown()
