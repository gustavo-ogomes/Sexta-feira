"""Protocolo do Ollama/OpenAI-compatível contra servidores falsos locais, e fluxo de ativação do orquestrador."""
import asyncio
import json

from aiohttp import web

from sexta.app import Options, SextaApp
from sexta.brain.providers.ollama import OllamaProvider
from sexta.brain.providers.openai_compat import OpenAICompatProvider
from sexta.config import OllamaCfg, OpenAICompatCfg


async def _serve(app: web.Application):
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    return runner, site._server.sockets[0].getsockname()[1]


async def test_ollama_streaming_and_tools():
    seen = {}

    async def tags(request):
        return web.json_response({"models": [{"name": "qwen3:8b"}]})

    async def chat(request):
        body = await request.json()
        seen["body"] = body
        resp = web.StreamResponse()
        await resp.prepare(request)
        if body["messages"][-1]["role"] == "tool":
            for piece in ["<think>x</think>", "Tocando ", "agora."]:
                await resp.write((json.dumps({"message": {"content": piece}}) + "\n").encode())
        else:
            await resp.write((json.dumps({"message": {"content": "", "tool_calls": [
                {"function": {"name": "play_music", "arguments": {"query": "Highway to Hell"}}}]}}) + "\n").encode())
        await resp.write((json.dumps({"done": True}) + "\n").encode())
        return resp

    app = web.Application()
    app.router.add_get("/api/tags", tags)
    app.router.add_post("/api/chat", chat)
    runner, port = await _serve(app)
    try:
        p = OllamaProvider(OllamaCfg(base_url=f"http://127.0.0.1:{port}", model="qwen3:8b"))
        assert await p.available()
        r = await p.chat([{"role": "user", "content": "toque"}], [{"type": "function", "function": {"name": "x"}}])
        assert r.tool_calls[0].name == "play_music" and r.tool_calls[0].arguments["query"] == "Highway to Hell"
        assert seen["body"]["think"] is False and seen["body"]["tools"]
        msgs = [{"role": "user", "content": "toque"},
                {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {
                    "name": "play_music", "arguments": {"query": "x"}}}]},
                {"role": "tool", "tool_call_id": "c1", "name": "play_music", "content": "{}"}]
        deltas = []

        async def on_delta(t):
            deltas.append(t)

        r = await p.chat(msgs, [], on_delta=on_delta)
        assert r.text == "Tocando agora." and not r.tool_calls
        assert seen["body"]["messages"][2]["tool_name"] == "play_music"
    finally:
        await runner.cleanup()


async def test_openai_compat(monkeypatch):
    seen = {}

    async def completions(request):
        seen["body"] = await request.json()
        seen["auth"] = request.headers.get("Authorization")
        return web.json_response({"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "t1", "type": "function", "function": {"name": "get_news", "arguments": "{\"categories\": [\"ia\"]}"}}]}}]})

    app = web.Application()
    app.router.add_post("/v1/chat/completions", completions)
    runner, port = await _serve(app)
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY", "test-key")
    try:
        p = OpenAICompatProvider(OpenAICompatCfg(base_url=f"http://127.0.0.1:{port}/v1", model="m"))
        assert await p.available()
        msgs = [{"role": "assistant", "content": "", "tool_calls": [{"id": "a", "type": "function",
                                                                     "function": {"name": "x", "arguments": {"k": 1}}}]}]
        r = await p.chat(msgs, [{"type": "function", "function": {"name": "get_news"}}])
        assert r.tool_calls[0].arguments == {"categories": ["ia"]}
        assert seen["auth"] == "Bearer test-key"
        assert isinstance(seen["body"]["messages"][0]["tool_calls"][0]["function"]["arguments"], str)
    finally:
        await runner.cleanup()


async def test_activation_flow(settings):
    settings.llm.chain = ["offline"]
    app = SextaApp(settings, Options(voice=False, prefetch=False, telemetry=False))
    events = []
    app.bus.subscribe("*", lambda t, d: events.append((t, d)))
    await app.start()
    try:
        o = app.orch
        assert not o.armed
        o.on_wake("sexta feira")                       # só o nome antes da frase completa: ignorado
        await asyncio.sleep(0.05)
        assert not any(t == "activation" for t, _ in events)
        await o.handle_text("Sexta-feira, hora de trabalhar")
        assert o.armed and any(t == "activation" for t, _ in events)
        greet = [d["text"] for t, d in events if t == "assistant.message" and d.get("kind") == "greeting"]
        assert greet and app.persona.title in greet[0]
        events.clear()
        await o.handle_text("que horas são")
        await asyncio.wait_for(o._task, 5)
        assert any(t == "assistant.message" and d.get("provider") == "offline" for t, d in events)
        assert app.state.state.value == "awaiting"
        await o.stop()
        assert any(t == "stopped" for t, _ in events)
    finally:
        await app.shutdown()


async def test_barge_in_keeps_wake_listening(settings):
    settings.llm.chain = ["offline"]
    settings.activation.barge_in = True
    app = SextaApp(settings, Options(voice=False, prefetch=False, telemetry=False))
    await app.start()

    class FakeVoice:
        enabled = True
        mode = "idle"
        wake = None

        def stop(self):
            pass

        def listen_wake(self):
            self.mode = "wake"

    try:
        o = app.orch
        o.voice = FakeVoice()
        o._arm()
        await o.say("Pois não, senhor.")
        assert o.voice.mode == "wake"
        o.voice.mode = "x"
        await o.say("Hoje é sexta-feira, senhor.")      # o próprio nome no texto: não escuta (evita auto-interrupção)
        assert o.voice.mode == "idle"
    finally:
        await app.shutdown()


async def test_early_speech_speaks_first_sentence_once(settings):
    import numpy as np
    from sexta.brain.providers.base import LLMResponse
    from sexta.brain.providers.scripted import ScriptedProvider
    from sexta.tts.providers import TTSProvider

    settings.llm.chain = ["offline"]
    app = SextaApp(settings, Options(voice=False, prefetch=False, telemetry=False))
    await app.start()

    class Tone(TTSProvider):
        name = "tone"

        def synthesize(self, text):
            return (np.sin(np.arange(441) / 3) * 0.3).astype(np.float32), 22050

    sp = app.speaker
    sp.chain = [Tone()]
    sp.provider = sp.chain[0]
    sp.sink = "ui"
    spoken = []
    app.bus.subscribe("speech.start", lambda t, d: spoken.append(d["text"]))
    reply = "Claro, senhor, já verifiquei tudo. Seu disco tem bastante espaço livre."
    app.agent.providers = [ScriptedProvider([LLMResponse(reply)])]
    try:
        await app.orch.handle_text("qual o espaço no disco")
        await asyncio.wait_for(app.orch._task, 5)
        assert spoken[0] == "Claro, senhor, já verifiquei tudo."
        assert " ".join(spoken) == reply                      # nada repetido, nada perdido
    finally:
        await app.shutdown()


async def test_news_briefing_focuses_each_item_in_order(settings):
    import time as _t
    from sexta.news.aggregator import NewsItem
    settings.llm.chain = ["offline"]
    app = SextaApp(settings, Options(voice=False, prefetch=False, telemetry=False))
    events = []
    app.bus.subscribe("*", lambda t, d: events.append((t, d)))
    await app.start()
    try:
        news = app.services["news"]
        news.last_result = [NewsItem(id=f"n{i}", title=f"Notícia {i}", link=f"https://x/{i}", source="Fonte", category="ciencia",
                                     published=None, summary="Resumo com detalhes suficientes para narrar.", age_hours=3)
                            for i in range(3)]
        news.last_fetch = _t.time()
        await app.orch.handle_text("me conte as notícias")
        await asyncio.wait_for(app.orch._task, 10)
        seq = [t for t, d in events if t in ("news.briefing", "news.focus")]
        assert seq == ["news.briefing", "news.focus", "news.focus", "news.focus", "news.briefing"]
        assert [d["id"] for t, d in events if t == "news.focus"] == ["n0", "n1", "n2"]
        assert any(t == "ui.layout" and d.get("mode") == "briefing" for t, d in events)
        line = app.persona.news_line(news.last_result[2], 2, 3)
        assert line.startswith("Por fim, em ciência: Notícia 2.") and "há 3 horas" in line
        events.clear()
        await app.handle_ui("ui.news.read", {"id": "n1"}, None)
        await asyncio.wait_for(app.orch._task, 5)
        assert [d["id"] for t, d in events if t == "news.focus"] == ["n1"]
    finally:
        await app.shutdown()


async def test_ollama_structured_output_schema_is_sent():
    from sexta.brain.learner import SKILL_SCHEMA
    seen = {}

    async def chat(request):
        seen["body"] = await request.json()
        resp = web.StreamResponse()
        await resp.prepare(request)
        await resp.write((json.dumps({"message": {"content": '{"nome": "x"}'}}) + "\n").encode())
        await resp.write((json.dumps({"done": True}) + "\n").encode())
        return resp

    app = web.Application()
    app.router.add_post("/api/chat", chat)
    runner, port = await _serve(app)
    try:
        p = OllamaProvider(OllamaCfg(base_url=f"http://127.0.0.1:{port}", model="qwen3:8b"))
        r = await p.chat([{"role": "user", "content": "x"}], [], json_schema=SKILL_SCHEMA)
        assert seen["body"]["format"]["required"][0] == "nome" and r.text == '{"nome": "x"}'
    finally:
        await runner.cleanup()
