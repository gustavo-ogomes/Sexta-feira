"""Protocolo de Gemini e Groq contra servidores falsos locais, e fluxo de ativação do orquestrador."""
import asyncio

import pytest

from aiohttp import web

from sexta.app import Options, SextaApp
from sexta.brain.providers.openai_compat import CloudProvider
from sexta.config import CloudLLMCfg


async def _serve(app: web.Application):
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    return runner, site._server.sockets[0].getsockname()[1]


@pytest.mark.parametrize(("provider", "env_key"), [("gemini", "GEMINI_API_KEY"), ("groq", "GROQ_API_KEY")])
async def test_cloud_tool_protocol(monkeypatch, provider, env_key):
    seen = {}

    async def completions(request):
        seen["body"] = await request.json()
        seen["auth"] = request.headers.get("Authorization")
        return web.json_response({"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "t1", "type": "function", "function": {"name": "get_news", "arguments": "{\"categories\": [\"ia\"]}"}}]}}]})

    app = web.Application()
    app.router.add_post("/v1/chat/completions", completions)
    runner, port = await _serve(app)
    monkeypatch.setenv(env_key, "test-key")
    try:
        p = CloudProvider(provider, CloudLLMCfg(base_url=f"http://127.0.0.1:{port}/v1", models=["m"]))
        assert await p.available()
        msgs = [{"role": "assistant", "content": "", "tool_calls": [{"id": "a", "type": "function",
                                                                     "function": {"name": "x", "arguments": {"k": 1}}}]},
                {"role": "tool", "name": "x", "tool_call_id": "a", "content": "{}"}]
        r = await p.chat(msgs, [{"type": "function", "function": {"name": "get_news"}}])
        assert r.tool_calls[0].arguments == {"categories": ["ia"]}
        assert r.provider == provider and r.tool_calls[0].id == "t1"
        assert seen["auth"] == "Bearer test-key"
        assert seen["body"]["messages"][1]["tool_call_id"] == "a"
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


@pytest.mark.parametrize("groq_available", [True, False])
async def test_conversation_uses_groq_then_offline(settings, bus, memory, monkeypatch, groq_available):
    from sexta.app import build_providers
    from sexta.brain.agent import Agent
    from sexta.security.permissions import PermissionManager
    from sexta.tools.base import Turn
    from sexta.tools.registry import ToolRegistry

    requests = []

    async def completions(request):
        body = await request.json()
        requests.append(body["model"])
        if body["model"] == "gemini-test":
            return web.json_response({"error": {"message": "model not found"}}, status=404)
        return web.json_response({"choices": [{"message": {"content": "Resposta do Groq."}}]})

    app = web.Application()
    app.router.add_post("/v1/chat/completions", completions)
    runner, port = await _serve(app)
    model_url = f"http://127.0.0.1:{port}/v1"
    settings.llm.gemini = CloudLLMCfg(base_url=model_url, models=["gemini-test"])
    settings.llm.groq = CloudLLMCfg(base_url=model_url, models=["groq-test"])
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    if groq_available:
        monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    else:
        monkeypatch.delenv("GROQ_API_KEY", raising=False)

    registry = ToolRegistry(PermissionManager(bus, settings.security.confirm_timeout_seconds))
    agent = Agent(settings, bus, memory, registry, build_providers(settings), {})
    try:
        response = await agent.respond(Turn("Escreva uma explicação detalhada."), memory.new_conversation())
        if groq_available:
            assert response == "Resposta do Groq."
            assert agent.active.name == "groq"
            assert requests == ["gemini-test", "groq-test"]
        else:
            assert "modo limitado" in response
            assert agent.active.name == "offline"
            assert requests == ["gemini-test"]
    finally:
        await runner.cleanup()
