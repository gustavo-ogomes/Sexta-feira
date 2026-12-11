import datetime as dt

import numpy as np

from sexta.config import FeedCfg, FXCfg
from sexta.news.aggregator import NewsAggregator, extract_event_date, extract_og_image, parse_feed, similar
from sexta.tools.apps import AppIndex
from sexta.tools.files import build_organize_plan, find_files
from sexta.security.paths import PathGuard
from sexta.tts.fx import apply_fx, envelope
from sexta.voice.input import EndpointConfig, Endpointer
from sexta.core.persona import Persona
from sexta.config import AssistantCfg

NOW = dt.datetime(2026, 12, 11, 9, 0, tzinfo=dt.timezone.utc)
RSS = f"""<?xml version="1.0"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>t</title>
<item><title>Chuva forte atinge capital</title><link>https://a.com/1</link><pubDate>Fri, 11 Dec 2026 07:00:00 GMT</pubDate>
<description>&lt;p&gt;A tempestade de 9 de dezembro causou estragos.&lt;/p&gt;</description>
<media:content url="https://a.com/i.jpg" medium="image"/></item>
<item><title>Notícia velha</title><link>https://a.com/2</link><pubDate>Mon, 07 Dec 2026 07:00:00 GMT</pubDate></item>
<item><title>Sem data</title><link>https://a.com/3</link></item>
</channel></rss>"""


def test_parse_feed_dates_and_images():
    items = parse_feed(RSS, FeedCfg(name="F", url="u", category="nacional"), NOW, window_hours=18)
    titles = [i.title for i in items]
    assert "Notícia velha" not in titles                        # fora da janela
    first = items[0]
    assert first.image == "https://a.com/i.jpg"
    assert first.published.startswith("2026-12-11T07:00")
    assert first.event_date == "2026-12-09"                      # data do fato ≠ publicação
    assert first.summary.startswith("A tempestade")
    nodate = next(i for i in items if i.title == "Sem data")
    assert nodate.published is None


def test_rank_groups_coverage():
    a = parse_feed(RSS, FeedCfg(name="A", url="u", category="nacional"), NOW)
    b = parse_feed(RSS.replace("https://a.com/1", "https://b.com/9"), FeedCfg(name="B", url="u2", category="nacional"), NOW)
    ranked = NewsAggregator.rank(a + b)
    top = ranked[0]
    assert top.sources_count == 2 and top.extra.get("also")
    assert similar("Chuva forte atinge capital - G1", "Chuva forte atinge a capital") > 0.6


def test_event_date_and_og():
    assert extract_event_date("Reunião marcada para 15/01/2027", None) == "2027-01-15"
    assert extract_event_date("sem datas aqui", None) is None
    html = '<meta property="og:image" content="https://x.com/a.png">'
    assert extract_og_image(html) == "https://x.com/a.png"


def test_fx_and_envelope():
    sr = 22050
    t = np.arange(sr) / sr
    x = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    y = apply_fx(x, sr, FXCfg(), 0.9)
    assert y.shape == x.shape and np.max(np.abs(y)) <= 0.9 * 0.95 + 1e-3
    env = envelope(y, sr)
    assert 25 <= len(env) <= 31 and env.max() <= 1


def _frames(level, seconds, sr=16000):
    n = int(sr * 0.03)
    count = int(seconds / 0.03)
    rng = np.random.default_rng(0)
    for _ in range(count):
        yield (rng.standard_normal(n) * level * 32767).clip(-32767, 32767).astype(np.int16).tobytes()


def test_endpointer():
    ep = Endpointer(EndpointConfig(silence_seconds=0.6, start_timeout=2))
    res = None
    for f in list(_frames(0.001, 0.5)) + list(_frames(0.2, 1.0)) + list(_frames(0.001, 1.0)):
        res = ep.push(f) or res
        if res:
            break
    assert res == "done" and len(ep.audio()) > 16000 * 2 * 0.9
    ep2 = Endpointer(EndpointConfig(start_timeout=0.5))
    out = [ep2.push(f) for f in _frames(0.001, 1.0)]
    assert "timeout" in out


def test_app_index_matching():
    idx = AppIndex()
    for n in ["Visual Studio Code", "Spotify", "Google Chrome", "Microsoft Edge", "Uninstall Spotify", "Blender 4.2"]:
        idx.add(n, f"C:/x/{n}.lnk")
    assert idx.find("spotify").name == "Spotify"
    assert idx.find("chrome").name == "Google Chrome"
    assert idx.find("blender").name == "Blender 4.2"
    assert idx.resolve("vs code") == ("file", "C:/x/Visual Studio Code.lnk")
    assert idx.resolve("o spotify")[0] == "uri"
    assert idx.find("photoshop") is None


def test_find_and_organize(tmp_path):
    home = tmp_path / "home"
    (home / "Docs").mkdir(parents=True)
    (home / "Docs" / "Relatório Final.pdf").write_text("x")
    (home / "Docs" / "foto.jpg").write_text("x")
    (home / "Docs" / ".env").write_text("SECRET")
    g = PathGuard([str(home)])
    res, _ = find_files(g, "relatorio", None, [], "", 10)
    assert [r["name"] for r in res] == ["Relatório Final.pdf"]
    res, _ = find_files(g, "", 1, [".jpg"], "", 10)
    assert [r["name"] for r in res] == ["foto.jpg"]
    assert not find_files(g, "env", None, [], "", 10)[0]          # segredos invisíveis
    plan = build_organize_plan(g, str(home / "Docs"))
    cats = {p["category"] for p in plan}
    assert cats == {"Documentos", "Imagens"}
    assert (home / "Docs" / "foto.jpg").exists()                  # plano não altera nada


def test_persona_greeting():
    p = Persona(AssistantCfg())
    text, offer = p.greeting(dt.datetime(2026, 12, 11, 8, 0), None, False)
    assert offer and "notícias" in text and "senhor" in text
    text, offer = p.greeting(dt.datetime(2026, 12, 11, 2, 0), 10, True)
    assert not offer and "Estou aqui" in text


async def test_speaker_falls_back_on_failure(settings, bus):
    from sexta.tts.providers import NullTTS, TTSProvider
    from sexta.tts.speaker import Speaker

    class Broken(TTSProvider):
        name = "broken"

        def synthesize(self, text):
            raise RuntimeError("motor quebrado")

    class Tone(TTSProvider):
        name = "tone"

        def synthesize(self, text):
            return (np.sin(np.arange(2205) / 3) * 0.3).astype(np.float32), 22050

    sp = Speaker(settings, bus)
    sp.chain = [Broken(), Tone(), NullTTS()]
    sp.provider = sp.chain[0]
    events = []
    bus.subscribe("*", lambda t, d: events.append(t))
    assert await sp.say("olá")
    assert sp.provider.name == "tone" and "speech.error" in events and "speech.start" in events


async def test_speaker_streams_sentences_and_stops(settings, bus):
    import asyncio as _a
    from sexta.tts.providers import TTSProvider
    from sexta.tts.speaker import Speaker

    said = []

    class Tone(TTSProvider):
        name = "tone"

        def synthesize(self, text):
            said.append(text)
            return (np.sin(np.arange(4410) / 3) * 0.3).astype(np.float32), 22050

    sp = Speaker(settings, bus)
    sp.chain = [Tone()]
    sp.provider = sp.chain[0]
    sp.sink = "ui"
    starts = []
    bus.subscribe("speech.start", lambda t, d: starts.append(d["text"]))
    text = "Primeira frase bem completa para começar. " + " ".join(f"Frase número {i} da resposta longa." for i in range(12))
    assert await sp.say(text)
    assert len(starts) >= 2 and " ".join(starts) == text
    starts.clear()
    task = _a.ensure_future(sp.say(text))
    await _a.sleep(0.1)
    sp.stop()
    assert await task is False and len(starts) == 1


def test_normalize_pt():
    from sexta.tts.normalize import normalize_pt, number_words
    assert number_words(1250) == "mil duzentos e cinquenta"
    assert number_words(2_000_000) == "dois milhões"
    assert normalize_pt("Custa R$ 10,50") == "Custa dez reais e cinquenta centavos"
    assert normalize_pt("São 15:30.") == "São quinze e trinta."
    assert normalize_pt("Faz 25°C") == "Faz 25 graus Celsius"
    assert normalize_pt("O Sr. Silva tem 16 GB de RAM") == "O senhor Silva tem 16 gigabytes de ram"


def test_split_sentences_speaks_first_clause_early():
    from sexta.tts.speaker import split_sentences
    parts = split_sentences("Em São Paulo faz 23 °C agora, com máxima de 28 °C e 40% de chance de chuva. Leve guarda-chuva.")
    assert parts[0] == "Em São Paulo faz 23 °C agora," and "".join(parts).replace(" ", "").endswith("guarda-chuva.")
    assert split_sentences("Bom dia, senhor. Estou aqui.") == ["Bom dia, senhor. Estou aqui."]
    assert split_sentences("O valor é R$ 3.499,90 hoje e amanhã será o mesmo valor de sempre, sem mudança.")[0].startswith("O valor é R$ 3.499,90 hoje")


def test_normalize_pt_news_patterns():
    from sexta.tts.normalize import normalize_pt as n
    assert n("Dia 11/12/2026") == "Dia 11 de dezembro de 2026"
    assert n("até 15/12") == "até 15 de dezembro"
    assert n("placar 3/2") == "placar 3/2"                       # sem contexto de data: intocado
    assert n("US$ 3 bi") == "3 bilhões de dólares"
    assert n("R$ 2,5 bi") == "2,5 bilhões de reais"
    assert n("PIB +2,1%") == "PIB mais 2,1%"
    assert n("veja https://www.g1.globo.com/a/b") == "veja g1 ponto globo ponto com"
