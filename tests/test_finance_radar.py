"""Mercado (parsers das fontes reais), perfil adaptativo e radar — sem rede (respostas gravadas no formato real)."""
import datetime as dt

import pytest

from sexta.config import load_settings
from sexta.finance.market import (MarketData, Quote, b3_open, normalize_symbol, parse_brapi, parse_sgs,
                                  parse_yahoo_chart, yahoo_symbol)
from sexta.news.aggregator import NewsItem
from sexta.profile import UserProfile
from sexta.radar import Radar, _in_quiet

YAHOO = {"chart": {"result": [{"meta": {"currency": "BRL", "symbol": "PETR4.SA", "regularMarketPrice": 38.5,
                                         "chartPreviousClose": 37.0, "regularMarketTime": 1765468800,
                                         "shortName": "PETROBRAS PN"},
                                "indicators": {"quote": [{"close": [36.9, 37.0, 37.4, 38.5]}]}}], "error": None}}


def test_symbols_and_parsers():
    assert normalize_symbol("dólar") == "USDBRL=X" and normalize_symbol("petrobras") == "PETR4"
    assert yahoo_symbol("PETR4") == "PETR4.SA" and yahoo_symbol("NVDA") == "NVDA" and yahoo_symbol("BOVA11") == "BOVA11.SA"
    q = parse_yahoo_chart(YAHOO, "PETR4")
    assert q and q.price == 38.5 and q.change_pct == pytest.approx(2.94, abs=0.01) and q.source == "Yahoo Finance"
    assert "alta de 2,94%" in q.spoken() and "38,50 reais" in q.spoken()
    assert parse_yahoo_chart({"chart": {"result": None, "error": {"code": "Not Found"}}}, "XXXX3") is None
    b = parse_brapi({"results": [{"symbol": "VALE3", "shortName": "VALE ON", "regularMarketPrice": 61.2,
                                  "regularMarketChangePercent": -1.3, "currency": "BRL"}]}, "VALE3")
    assert b and b.change_pct == -1.3 and "queda" in b.spoken()
    assert parse_sgs([{"data": "09/12/2026", "valor": "14.9"}, {"data": "10/12/2026", "valor": "15.00"}]) == ("2026-12-10", 15.0)
    assert parse_sgs([]) is None


def test_b3_hours():
    brt = dt.timezone(dt.timedelta(hours=-3))
    assert b3_open(dt.datetime(2026, 12, 11, 11, 0, tzinfo=brt))
    assert not b3_open(dt.datetime(2026, 12, 12, 11, 0, tzinfo=brt))      # sábado
    assert not b3_open(dt.datetime(2026, 12, 11, 18, 0, tzinfo=brt))


async def test_quote_falls_back_and_reports_errors(monkeypatch):
    md = MarketData()

    async def fake_json(self, session, url, **kw):
        if "yahoo" in url:
            raise RuntimeError("HTTP 429")
        return {"results": [{"regularMarketPrice": 10.0, "regularMarketChangePercent": 0.5, "currency": "BRL"}]}

    monkeypatch.setattr(MarketData, "_json", fake_json)
    q = await md.quote("ITUB4")
    assert q and q.source.startswith("brapi") and md.errors["yahoo"] == "HTTP 429"
    assert await md.quote("NVDA") is None            # fora da B3 não há fallback: nada inventado


def _item(i, title, cat="ia", source="TechCrunch — IA", img=True, age=1.0):
    return NewsItem(id=f"n{i}", title=title, link=f"https://x/{i}", source=source, category=cat, published=None,
                    summary="", image="https://img/x.jpg" if img else None, relevance=0.5, age_hours=age)


def test_profile_affinity_and_adaptation(memory):
    s = load_settings()
    p = UserProfile(s.profile, memory)
    ai = _item(1, "Nvidia apresenta novo chip para IA em data center")
    other = _item(2, "Festival de cinema anuncia programação", cat="entretenimento", source="Portal X")
    assert p.affinity(ai) > 0.6 > p.affinity(other)
    assert "Nvidia" in p.matches(ai.title)
    p.record("mercado", "PETR4", "PETR4")
    assert p.top_topics(2)[0] == "petr4"
    assert "Mais pedidos recentemente" in p.prompt_block()


async def test_radar_alerts_once_and_respects_quiet(memory, bus):
    s = load_settings()
    s.radar.min_score = 0.5
    got = []
    bus.subscribe("radar.alert", lambda t, d: got.append(d))

    class News:
        async def collect(self, cats, emit=True, store=True):
            assert store is False                    # radar nunca troca o cache do briefing
            return [_item(1, "OpenAI e Microsoft anunciam acordo de IA"), _item(2, "Receita de bolo", cat="geral",
                                                                                source="Blog", img=False)]

    class Market:
        async def quotes(self, syms):
            return [Quote("NVDA", "NVIDIA", 150.0, 4.2, "USD", "", "Yahoo Finance", "https://finance.yahoo.com/quote/NVDA")]

    s.market.alert_move_pct = 3.0
    r = Radar(s, bus, News(), Market(), UserProfile(s.profile, memory), memory)
    noon = dt.datetime(2026, 12, 11, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=-3)))
    alerts = await r.cycle(noon)
    assert [a["type"] for a in alerts] == ["news", "market"]
    assert got and got[0]["item"]["title"].startswith("OpenAI")
    assert await r.cycle(noon) == []                 # mesma notícia e mesma faixa de movimento: sem repetir
    assert _in_quiet(dt.datetime(2026, 12, 11, 23, 30), "23:00-07:00") and not _in_quiet(noon, "23:00-07:00")


async def test_morning_cards_real_sources_only(memory):
    """Cartões do bom-dia: agenda sempre; mercado e notícias só quando as fontes responderem."""
    import time as _t

    from sexta.core.briefing_cards import build_cards
    from sexta.core.persona import Persona
    from sexta.tools.productivity import ReminderScheduler

    s = load_settings()
    s.assistant.city = ""

    class Market:
        async def quotes(self, syms):
            return [Quote("^BVSP", "Ibovespa", 158000.0, 0.5, "BRL", "", "Yahoo Finance", "")]

        async def indicators(self):
            return {}

    class News:
        last_result = [_item(1, "Nvidia anuncia chip"), _item(2, "Sem foto", img=False)]
        last_fetch = _t.time()

    rem = ReminderScheduler(memory, None)
    services = {"reminders": rem, "market": Market(), "news": News()}
    cards = await build_cards(s, services, Persona(s.assistant), news_count=2)
    kinds = [c["item"]["kind"] for c in cards]
    assert kinds == ["agenda", "mercado", "noticia", "noticia"]
    assert "agenda de hoje está livre" in cards[0]["speech"]
    assert "Ibovespa" in cards[1]["speech"]
    services["market"] = None
    assert [c["item"]["kind"] for c in await build_cards(s, services, Persona(s.assistant), 1)] == ["agenda", "noticia"]
