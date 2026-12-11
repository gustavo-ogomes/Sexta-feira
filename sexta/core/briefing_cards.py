"""Cartões do briefing de "bom dia": cada um tem o que vai na tela (item) e o que é falado (speech).

Tipos: agenda (lembretes de hoje), clima (Open-Meteo), atencao (lembretes atrasados + avisos do radar),
mercado (lista de ativos + Selic), noticia (foto, manchete, fonte). Tudo vem de fontes reais; o que falhar é
simplesmente omitido (nada inventado).
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import time
from typing import Any

log = logging.getLogger(__name__)


def _br(v: float, nd: int = 2) -> str:
    return f"{v:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


async def _agenda(services: dict[str, Any], title: str) -> dict[str, Any] | None:
    rem = services.get("reminders")
    if rem is None:
        return None
    now = time.time()
    end = dt.datetime.combine(dt.date.today(), dt.time(23, 59, 59)).timestamp()
    today = sorted((r for r in rem.all() if now - 3600 <= r["due"] <= end), key=lambda r: r["due"])
    rows = [{"hora": dt.datetime.fromtimestamp(r["due"]).strftime("%H:%M"), "texto": r["text"]} for r in today]
    if rows:
        speech = (f"Na agenda de hoje, {len(rows)} compromisso{'s' if len(rows) > 1 else ''}: "
                  + "; ".join(f"às {x['hora']}, {x['texto']}" for x in rows[:3]) + ".")
    else:
        speech = f"A agenda de hoje está livre, {title}."
    return {"item": {"id": "c-agenda", "kind": "agenda", "category_label": "Agenda · hoje",
                     "title": "Agenda livre" if not rows else f"{len(rows)} compromisso(s) hoje", "rows": rows},
            "speech": speech}


async def _clima(settings, services, ctx_factory) -> dict[str, Any] | None:
    if not getattr(settings.assistant, "city", ""):
        return None
    from ..tools.productivity import Weather, WeatherArgs
    try:
        res = await asyncio.wait_for(Weather().run(WeatherArgs(), ctx_factory()), 10)
    except (asyncio.TimeoutError, Exception):  # noqa: BLE001
        return None
    if not res.ok or not res.display:
        return None
    d = res.display
    cur = d.get("current") or {}
    day = (d.get("days") or [{}])[0]
    temp = cur.get("temperature_2m")
    speech = (f"Em {d.get('place', '').split(',')[0]}, {round(temp)} graus agora"
              + (f", máxima de {round(day['max'])} e mínima de {round(day['min'])}" if day.get("max") is not None else "")
              + (f", {day['condicao'].lower()}" if day.get("condicao") else "") + ".") if temp is not None else res.message
    return {"item": {"id": "c-clima", "kind": "clima", "category_label": "Previsão · clima",
                     "title": d.get("place", "").split(",")[0], "weather": d}, "speech": speech}


async def _atencao(services: dict[str, Any]) -> dict[str, Any] | None:
    rows = []
    rem = services.get("reminders")
    if rem is not None:
        for r in rem.all():
            if r["due"] < time.time() - 3600:
                rows.append({"titulo": "Lembrete atrasado", "texto": r["text"]})
    radar = services.get("radar")
    if radar is not None:
        for a in list(radar.recent)[:3]:
            if a["type"] == "market":
                rows.append({"titulo": "Mercado", "texto": a["text"]})
    if not rows:
        return None
    speech = f"Pedem sua atenção: " + "; ".join(r["texto"] for r in rows[:3]) + "."
    return {"item": {"id": "c-atencao", "kind": "atencao", "category_label": "Pendências",
                     "title": "Pedem sua atenção", "rows": rows[:5]}, "speech": speech}


async def _mercado(settings, services: dict[str, Any]) -> dict[str, Any] | None:
    market = services.get("market")
    if market is None or not settings.market.enabled:
        return None
    try:
        quotes, ind = await asyncio.wait_for(asyncio.gather(market.quotes(settings.market.watchlist[:6]),
                                                            market.indicators()), 12)
    except (asyncio.TimeoutError, Exception):  # noqa: BLE001
        return None
    if not quotes:
        return None
    spoken = [q.spoken() for q in quotes[:3]]
    speech = "No mercado: " + "; ".join(spoken) + "."
    if "selic" in ind:
        speech += f" A Selic está em {_br(ind['selic']['value'])}% ao ano."
    srcs = sorted({q.source for q in quotes} | ({"Banco Central do Brasil"} if ind else set()))
    return {"item": {"id": "c-mercado", "kind": "mercado", "category_label": "Mercado · agora", "title": "Mercado",
                     "quotes": [q.public() for q in quotes], "indicators": ind, "source": " · ".join(srcs)},
            "speech": speech}


async def build_cards(settings, services: dict[str, Any], persona, news_count: int = 4,
                      ctx_factory=None) -> list[dict[str, Any]]:
    if ctx_factory is None:
        from ..tools.base import ToolContext

        def ctx_factory():
            return ToolContext(settings=settings, bus=None, memory=None, services=services)

    news = services.get("news")

    async def get_news():
        if news is None:
            return []
        if news.last_result and time.time() - news.last_fetch < 1800:
            return news.last_result
        try:
            return await asyncio.wait_for(news.collect(None, emit=False), 30)
        except (asyncio.TimeoutError, Exception):  # noqa: BLE001
            return news.last_result or []

    agenda, clima, atencao, mercado, items = await asyncio.gather(
        _agenda(services, persona.title), _clima(settings, services, ctx_factory), _atencao(services),
        _mercado(settings, services), get_news())
    cards = [c for c in (agenda, clima, atencao, mercado) if c]
    top = sorted(items[: news_count * 3], key=lambda i: (not i.image, -i.relevance))[:news_count]   # preferir com foto
    top.sort(key=lambda i: -i.relevance)
    for n, it in enumerate(top):
        pub = it.public()
        pub["kind"] = "noticia"
        cards.append({"item": pub, "speech": persona.news_line(it, n, len(top))})
    return cards
