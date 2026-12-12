"""Protocolo do Gemini contra servidores falsos locais, e fluxo de ativação do orquestrador."""
import asyncio

import pytest

from aiohttp import web

from sexta.app import Options, SextaApp
from sexta.brain.providers.openai_compat import GeminiAuthError, GeminiProvider
from sexta.config import CloudLLMCfg


async def _serve(app: web.Application):
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    return runner, site._server.sockets[0].getsockname()[1]


async def test_cloud_tool_protocol(monkeypatch):
    seen = {}

    async def completions(request):
        seen["body"] = await request.json()
        seen["auth"] = request.headers.get("Authorization")
        return web.json_response({"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "t1", "type": "function", "function": {"name": "get_news", "arguments": "{\"categories\": [\"ia\"]}"}}]}}]})

    app = web.Application()
    app.router.add_post("/v1/chat/completions", completions)
    runner, port = await _serve(app)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    try:
        p = GeminiProvider(CloudLLMCfg(base_url=f"http://127.0.0.1:{port}/v1", models=["m"]))
        assert await p.available()
        msgs = [{"role": "assistant", "content": "", "tool_calls": [{"id": "a", "type": "function",
                                                                     "function": {"name": "x", "arguments": {"k": 1}}}]},
                {"role": "tool", "name": "x", "tool_call_id": "a", "content": "{}"}]
        r = await p.chat(msgs, [{"type": "function", "function": {"name": "get_news"}}])
        assert r.tool_calls[0].arguments == {"categories": ["ia"]}
        assert r.provider == "gemini" and r.tool_calls[0].id == "t1"
        assert seen["auth"] == "Bearer test-key"
        assert seen["body"]["messages"][1]["tool_call_id"] == "a"
        assert isinstance(seen["body"]["messages"][0]["tool_calls"][0]["function"]["arguments"], str)
    finally:
        await runner.cleanup()


async def test_gemini_tool_round_trip_preserves_signatures(settings, bus, memory, monkeypatch):
    from sexta.app import build_providers
    from sexta.brain.agent import Agent
    from sexta.security.permissions import PermissionManager
    from sexta.tools import all_tools
    from sexta.tools.base import Turn
    from sexta.tools.registry import ToolRegistry

    signature = {"google": {"thought_signature": "signed-tool-call"}}
    message_meta = {"google": {"thought_signature": "signed-assistant-message"}}
    requests = []

    async def completions(request):
        body = await request.json()
        requests.append(body)
        if len(requests) == 1:
            return web.json_response({"choices": [{"message": {
                "role": "assistant", "extra_content": message_meta,
                "tool_calls": [
                    {"id": "call_signed", "type": "function", "extra_content": signature,
                     "function": {"name": "get_datetime", "arguments": "{}"}},
                    {"id": "call_sibling", "type": "function",
                     "function": {"name": "get_datetime", "arguments": "{}"}},
                ],
            }}]})
        assistant, result, sibling = body["messages"][-3:]
        calls = assistant["tool_calls"]
        if (assistant.get("extra_content") != message_meta or calls[0].get("extra_content") != signature
                or calls[1].get("extra_content") is not None or result["tool_call_id"] != "call_signed"
                or sibling["tool_call_id"] != "call_sibling" or calls[0]["function"]["arguments"] != "{}"):
            return web.json_response({"error": {"message": "Missing thought_signature"}}, status=400)
        return web.json_response({"choices": [{"message": {"content": "Recebi o horário."}}]})

    server = web.Application()
    server.router.add_post("/v1/chat/completions", completions)
    runner, port = await _serve(server)
    settings.llm.gemini = CloudLLMCfg(base_url=f"http://127.0.0.1:{port}/v1", models=["gemini-test"])
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    registry = ToolRegistry(PermissionManager(bus, 1))
    registry.register(next(tool for tool in all_tools() if tool.name == "get_datetime"))
    agent = Agent(settings, bus, memory, registry, build_providers(settings), {})
    try:
        assert await agent.respond(Turn("Que horas são?"), memory.new_conversation()) == "Recebi o horário."
        assert agent.active.name == "gemini"
        assert len(requests) == 2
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


async def test_gemini_authentication_rejection_and_replacement(settings, bus, memory, monkeypatch):
    from sexta.app import build_providers
    from sexta.brain.agent import Agent
    from sexta.security.permissions import PermissionManager
    from sexta.tools.base import Turn
    from sexta.tools.registry import ToolRegistry

    requests = []

    async def models(request):
        if request.headers.get("Authorization") == "Bearer nova-chave":
            return web.json_response({"data": []})
        return web.json_response({"error": {"message": "Invalid Auth key."}}, status=400)

    async def completions(request):
        requests.append((await request.json())["model"])
        if request.headers.get("Authorization") != "Bearer nova-chave":
            return web.json_response({"error": {"message": "Invalid Auth key. Detalhe privado."}}, status=400)
        return web.json_response({"choices": [{"message": {"content": "Resposta do Gemini."}}]})

    app = web.Application()
    app.router.add_get("/v1/models", models)
    app.router.add_post("/v1/chat/completions", completions)
    runner, port = await _serve(app)
    settings.llm.gemini = CloudLLMCfg(base_url=f"http://127.0.0.1:{port}/v1", models=["primeiro", "reserva"])
    monkeypatch.setenv("GEMINI_API_KEY", "chave-antiga")
    registry = ToolRegistry(PermissionManager(bus, settings.security.confirm_timeout_seconds))
    providers = build_providers(settings)
    gemini = providers[0]
    agent = Agent(settings, bus, memory, registry, providers, {})
    errors = []
    bus.subscribe("brain.error", lambda _, data: errors.append(data["error"]))
    try:
        for _ in range(2):
            response = await agent.respond(Turn("Escreva uma explicação."), memory.new_conversation())
            assert "modo limitado" in response and agent.active.name == "offline"
        assert gemini.key_rejected and requests == ["primeiro"]
        assert len(errors) == 1 and "Google rejeitou" in errors[0] and "Detalhe privado" not in errors[0]
        with pytest.raises(GeminiAuthError):
            await gemini.verify_key("outra-invalida")
        await gemini.verify_key("nova-chave")
        monkeypatch.setenv("GEMINI_API_KEY", "nova-chave")
        assert not gemini.key_rejected and await gemini.available()
        assert await agent.respond(Turn("Explique isto."), memory.new_conversation()) == "Resposta do Gemini."
    finally:
        await runner.cleanup()
