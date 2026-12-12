"""Preferências visuais persistentes, pesquisa por assunto e ferramentas de cálculo/conversão."""
import datetime as dt

import pytest
from aiohttp import web

from sexta.core import ui_prefs
from sexta.news import aggregator as ag
from sexta.tools.research import convert, safe_eval


def test_ui_prefs_persist_only_allowed_values(tmp_path):
    p = tmp_path / "data" / "ui_prefs.json"
    assert ui_prefs.load(p)["theme"] == "azul"
    ui_prefs.update(p, {"theme": "carmesim", "orb": "geodesica", "sfx": False, "x": 1, "lowfx": "sim"})
    got = ui_prefs.load(p)
    assert got["theme"] == "carmesim" and got["orb"] == "geodesica" and got["sfx"] is False
    assert "x" not in got and got["lowfx"] is False
    ui_prefs.update(p, {"theme": "<script>"})
    assert ui_prefs.load(p)["theme"] == "carmesim"
    p.write_text("{corrompido", encoding="utf-8")
    assert ui_prefs.load(p) == ui_prefs.DEFAULTS


def test_safe_eval_and_units():
    assert safe_eval("15% de 2300") == pytest.approx(345)
    assert safe_eval("2^10") == 1024 and safe_eval("sqrt(16)+1,5") == pytest.approx(5.5)
    for bad in ("__import__('os')", "open('x')", "(1).__class__", "9**9**9", "a"):
        with pytest.raises((ValueError, SyntaxError)):
            safe_eval(bad)
    assert convert(0, "c", "F") == pytest.approx(32)
    assert convert(1, "GB", "MB") == pytest.approx(1000)
    with pytest.raises(ValueError):
        convert(1, "kg", "km")


RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>Petrobras anuncia novo campo - Valor</title><link>https://ex.com/a</link>
<pubDate>{d}</pubDate><description>Petrobras e pré-sal</description><source url="https://valor">Valor</source></item>
<item><title>Petrobras anuncia novo campo de petróleo - G1</title><link>https://ex.com/b</link>
<pubDate>{d}</pubDate><description>A Petrobras anunciou</description></item>
</channel></rss>"""


async def test_search_topic_uses_google_news_and_cache(monkeypatch):
    from sexta.config import NewsCfg
    from sexta.core.events import EventBus

    d = dt.datetime.now(dt.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
    seen = {}

    async def rss(request):
        seen["q"] = request.query.get("q")
        return web.Response(text=RSS.format(d=d), content_type="application/rss+xml")

    app = web.Application()
    app.router.add_get("/rss/search", rss)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    monkeypatch.setattr(ag, "GNEWS_SEARCH", f"http://127.0.0.1:{port}/rss/search?q={{q}}")
    agg = ag.NewsAggregator(NewsCfg(feeds=[]), EventBus())
    cached = ag.NewsItem(id="c", title="Petrobras reduz preço da gasolina", link="https://ex.com/c", source="X",
                         category="economia", published=None, age_hours=5)
    other = ag.NewsItem(id="o", title="Futebol: final do campeonato", link="https://ex.com/o", source="X",
                        category="geral", published=None, age_hours=5)
    agg.last_result = [cached, other]
    try:
        items = await ag.search_topic(agg, "Petrobras", hours=48, limit=5)
    finally:
        await runner.cleanup()
    assert "when:2d" in seen["q"]
    titles = [i.title for i in items]
    assert len([t for t in titles if "novo campo" in t]) == 1          # mesma notícia de 2 fontes agrupada
    assert "Petrobras reduz preço da gasolina" in titles and all("Futebol" not in t for t in titles)
    assert any(i.sources_count == 2 for i in items)


def test_traces_keep_metrics_only(tmp_path):
    from sexta.brain.traces import Traces

    t = Traces(tmp_path / "traces.jsonl")
    t.record({"provider": "Gemini", "seconds": 1.2, "ok": True, "user_text": "segredo",
              "tools": [{"name": "web_search", "ok": True, "args": {"q": "segredo"}}]})
    t.record({"provider": "Groq", "seconds": 3.0, "ok": False, "fallbacks": ["gemini"], "tools": []})
    raw = (tmp_path / "traces.jsonl").read_text(encoding="utf-8")
    assert "segredo" not in raw and raw.count("\n") == 2
    s = t.summary()
    assert s["turns"] == 2 and s["fallbacks"] == 1 and s["top_tools"] == [("web_search", 1)]


def test_installer_picks_newest_source(tmp_path):
    import zipfile

    from scripts import installer

    def tree(folder, ver):
        (folder / "sexta").mkdir(parents=True)
        (folder / "sexta" / "__init__.py").write_text(f'__version__ = "{ver}"\n', encoding="utf-8")

    src, target = tmp_path / "src", tmp_path / "app"
    tree(src, "0.2.0")
    tree(target, "0.1.2")
    (target / installer.MARKER).write_text("x")
    pkg = tmp_path / "pkg.zip"
    with zipfile.ZipFile(pkg, "w") as z:
        z.writestr("sexta/__init__.py", '__version__ = "0.1.9"\n')
    gh = {"tag_name": "v0.3.0"}
    assert installer.choose_source(src, target, pkg, True, gh) == ("github", (0, 3, 0))
    assert installer.choose_source(src, target, pkg, True, {"tag_name": "v0.2.0"})[0] == "src"   # empate: sem download
    assert installer.choose_source(src, target, pkg, True, None)[0] == "src"
    assert installer.choose_source(target, target, None, True, {"tag_name": "v0.1.2"})[0] == "current"
    assert installer.choose_source(target, target, pkg, True, None)[0] == "local"
    assert installer.choose_source(target, target, None, True, {"tag_name": "bad"})[0] == "current"


@pytest.mark.parametrize("text,tool,key,val", [
    ("quanto é 15% de 2300?", "calculate", "expression", "15% de 2300"),
    ("calcule (3+4)^2", "calculate", "expression", "(3+4)^2"),
    ("quanto vale 100 dólares em reais", "currency_convert", "from_currency", "USD"),
    ("qual o próximo feriado", "holidays", "upcoming_only", True),
    ("cep 01310-100", "cep_lookup", "cep", "01310100"),
    ("notícias sobre a Petrobras", "news_search", "query", "Petrobras"),
    ("pesquise a fundo melhores notebooks", "deep_research", "question", "melhores notebooks"),
])
def test_offline_routes_new_tools(text, tool, key, val):
    from sexta.brain.providers.offline import route

    call = route(text)
    assert call.name == tool and call.arguments[key] == val
