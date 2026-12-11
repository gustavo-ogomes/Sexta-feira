import asyncio
import time

from sexta.brain.providers.offline import route
from sexta.tools.base import ToolContext
from sexta.tools.productivity import ReminderArgs, ReminderScheduler, SetReminder, Weather, WeatherArgs, _parse_at


def test_offline_reminder_routes():
    c = route("me lembre em 10 minutos de tirar o café")
    assert c.name == "set_reminder" and c.arguments["in_minutes"] == 10
    c = route("lembre-me às 15:30 da reunião")
    assert c.name == "set_reminder" and c.arguments["at"] == "15:30" and c.arguments["text"] == "reunião"
    assert route("quais são meus lembretes").name == "list_reminders"
    assert route("Lembre-se que eu prefiro café sem açúcar").name == "memory_save"


def test_parse_at_future():
    assert _parse_at("00:00") > time.time()
    assert _parse_at("2030-01-02 10:00") > time.time()


def test_reminder_args_exclusive():
    import pydantic, pytest
    with pytest.raises(pydantic.ValidationError):
        ReminderArgs(text="x")
    with pytest.raises(pydantic.ValidationError):
        ReminderArgs(text="x", in_minutes=1, at="10:00")


async def test_scheduler_fires_and_persists(settings, memory, bus):
    sched = ReminderScheduler(memory, bus)
    got = []
    bus.subscribe("reminder.due", lambda t, p: got.append(p))
    ctx = ToolContext(settings=settings, bus=bus, memory=memory, services={"reminders": sched})
    r = await SetReminder().run(ReminderArgs(text="café", in_minutes=60), ctx)
    assert r.ok and len(sched.all()) == 1
    sched.add(time.time() - 1, "agora")
    sched.start()
    for _ in range(30):
        if got:
            break
        await asyncio.sleep(0.05)
    sched._task.cancel()
    assert got and got[0]["text"] == "agora"
    assert [x["text"] for x in ReminderScheduler(memory, bus).all()] == ["café"]


async def test_weather_requires_city(settings, memory, bus):
    settings.assistant.city = ""
    ctx = ToolContext(settings=settings, bus=bus, memory=memory)
    r = await Weather().run(WeatherArgs(), ctx)
    assert not r.ok and "cidade" in r.message.lower()


async def test_read_docx_and_odt(settings, memory, bus, tmp_path):
    import zipfile
    from sexta.security.paths import PathGuard
    from sexta.tools.files import PathArgs, ReadFile
    home = tmp_path / "home"
    with zipfile.ZipFile(home / "a.docx", "w") as z:
        z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Olá &amp; mundo</w:t></w:r></w:p><w:p><w:t>linha 2</w:t></w:p></w:body></w:document>")
    with zipfile.ZipFile(home / "b.odt", "w") as z:
        z.writestr("content.xml", "<office:document-content><text:p>Relatório</text:p></office:document-content>")
    ctx = ToolContext(settings=settings, bus=bus, memory=memory, services={"paths": PathGuard(settings.security.allowed_roots)})
    r = await ReadFile().run(PathArgs(path=str(home / "a.docx")), ctx)
    assert r.ok and r.untrusted and "Olá & mundo\nlinha 2" in r.data["content"]
    r = await ReadFile().run(PathArgs(path=str(home / "b.odt")), ctx)
    assert r.ok and "Relatório" in r.data["content"]


def test_window_routes_and_matching(monkeypatch):
    import os
    from sexta.tools import apps, winapi
    assert route("mostre a área de trabalho").arguments == {"action": "show_desktop"}
    assert route("traga o Chrome para frente").arguments == {"action": "focus", "app": "Chrome"}
    assert route("maximize o spotify").arguments == {"action": "maximize", "app": "spotify"}
    wins = [{"hwnd": 1, "pid": os.getpid(), "title": "Relatório.docx - Word", "minimized": False},
            {"hwnd": 2, "pid": os.getpid(), "title": "YouTube — Mozilla Firefox", "minimized": True}]
    monkeypatch.setattr(winapi, "list_windows", lambda: wins)
    assert apps._find_window("")["hwnd"] == 1
    assert apps._find_window("firefox")["hwnd"] == 2
    assert apps._find_window("relatorio")["hwnd"] == 1
    assert apps._find_window("photoshop") is None


def test_ui_overrides_whitelist(tmp_path):
    import json
    from sexta.config import load_settings, save_overrides
    from tests.conftest import ROOT
    uf = tmp_path / "user.toml"
    save_overrides(tmp_path / "ui_overrides.json", {"activation": {"barge_in": True, "hotkey": "x"},
                                                     "security": {"allow_admin": True}, "tts": {"speak": False}})
    raw = json.loads((tmp_path / "ui_overrides.json").read_text())
    assert raw == {"activation": {"barge_in": True}, "tts": {"speak": False}}
    raw["security"] = {"allow_admin": True}                     # adulterado à mão: ignorado ao carregar
    (tmp_path / "ui_overrides.json").write_text(json.dumps(raw))
    s = load_settings(ROOT, user_file=uf)
    assert s.activation.barge_in is True and s.tts.speak is False and s.security.allow_admin is False


async def test_daily_briefing(settings, memory, bus):
    from types import SimpleNamespace
    from sexta.tools.productivity import DailyBriefing
    settings.assistant.city = ""
    sched = ReminderScheduler(memory, bus)
    sched.add(time.time() + 60, "ligar para a Ana")
    item = SimpleNamespace(title="Manchete A", source="Fonte X", link="https://x.test/a")
    news = SimpleNamespace(last_result=[item], last_fetch=time.time())
    ctx = ToolContext(settings=settings, bus=bus, memory=memory, services={"reminders": sched, "news": news})
    r = await DailyBriefing().run(None, ctx)
    assert r.ok and "ligar para a Ana" in r.message and "Manchete A (Fonte X)" in r.message and r.untrusted
    assert r.display["kind"] == "briefing" and r.display["news"][0]["link"] == "https://x.test/a"


def test_close_current_skips_assistant(monkeypatch):
    import os
    import subprocess
    from sexta.tools import apps, winapi
    proc = subprocess.Popen(["sleep", "5"])
    try:
        wins = [{"hwnd": 1, "pid": os.getpid(), "title": "SEXTA-FEIRA", "minimized": False},   # python: protegido
                {"hwnd": 2, "pid": proc.pid, "title": "Outro app", "minimized": False}]
        monkeypatch.setattr(winapi, "list_windows", lambda: wins)
        found = apps._match_processes("atual")
        assert [p.pid for p in found] == [proc.pid]
    finally:
        proc.kill()
