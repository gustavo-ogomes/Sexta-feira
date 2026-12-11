"""Radar: a Sexta fica sempre ligada acompanhando os temas do usuário (notícias + mercado).

A cada `poll_minutes`:
- coleta as categorias priorizadas do perfil (sem mexer no briefing em cache), pontua cada notícia nova pela
  afinidade com o perfil e avisa as melhores (`radar.alert`): foto original, manchete, fonte e horário;
- durante o pregão, confere a lista de ativos e avisa movimentos acima de `alert_move_pct` (`radar.market`),
  uma vez por ativo/dia/faixa de movimento.
Nada é inventado: sem internet o radar fica quieto e registra o erro. Avisos respeitam o horário de silêncio.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import time
from collections import deque
from typing import Any

from .config import Settings
from .core.events import EventBus
from .finance.market import MarketData, Quote, b3_open
from .profile import UserProfile

log = logging.getLogger(__name__)


def _in_quiet(now: dt.datetime, spec: str) -> bool:
    try:
        a, b = (dt.time.fromisoformat(x.strip()) for x in spec.split("-"))
    except ValueError:
        return False
    t = now.time()
    return (a <= t < b) if a < b else (t >= a or t < b)


class Radar:
    def __init__(self, settings: Settings, bus: EventBus, news: Any, market: MarketData, profile: UserProfile,
                 memory: Any = None) -> None:
        self.s = settings
        self.bus = bus
        self.news = news
        self.market = market
        self.profile = profile
        self.memory = memory
        self.recent: deque[dict[str, Any]] = deque(maxlen=40)
        self._seen: set[str] = set(memory.kv_get("radar.seen", []) if memory else [])
        self._moves: dict[str, int] = {}
        self._task: asyncio.Task | None = None
        self.last_run = 0.0
        self.last_error = ""
        self.speak: Any = None          # callback opcional (texto) → fala, definido pelo app

    def start(self) -> None:
        if self.s.radar.enabled and self._task is None:
            self._task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        await asyncio.sleep(45)          # deixa o app terminar de subir
        while True:
            try:
                await self.cycle()
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 — o radar nunca derruba o app
                self.last_error = str(e) or type(e).__name__
                log.exception("Radar: ciclo falhou")
            await asyncio.sleep(max(5.0, self.s.radar.poll_minutes) * 60)

    # ------------------------------------------------------------------ ciclo
    async def cycle(self, now: dt.datetime | None = None) -> list[dict[str, Any]]:
        now = now or dt.datetime.now().astimezone()
        quiet = _in_quiet(now, self.s.radar.quiet_hours)
        alerts = await self._news_cycle(quiet)
        if self.s.market.enabled:
            alerts += await self._market_cycle(quiet, now)
        self.last_run = time.time()
        return alerts

    async def _news_cycle(self, quiet: bool) -> list[dict[str, Any]]:
        cats = self.s.profile.focus_categories or None
        items = await self.news.collect(cats, emit=False, store=False)
        fresh = []
        for it in items:
            if it.id in self._seen or (it.age_hours is not None and it.age_hours > 12):
                continue
            aff = self.profile.affinity(it)
            score = round(0.6 * aff + 0.4 * it.relevance, 3)
            if score >= self.s.radar.min_score:
                fresh.append((score, it))
        self._seen.update(it.id for it in items)
        if self.memory:
            self.memory.kv_set("radar.seen", list(self._seen)[-800:])
        fresh.sort(key=lambda x: (-x[0], not x[1].image))
        out = []
        for score, it in fresh[: self.s.radar.max_alerts_per_cycle]:
            alert = {"type": "news", "score": score, "matched": self.profile.matches(f"{it.title} {it.summary}"),
                     "item": it.public(), "at": dt.datetime.now().astimezone().isoformat()}
            self.recent.appendleft(alert)
            out.append(alert)
            if not quiet:
                await self.bus.publish("radar.alert", alert)
        if out and not quiet and self.s.radar.speak_alerts and self.speak:
            it = out[0]["item"]
            await self.speak(f"No radar: {it['title']}. Fonte: {it['source']}.")
        return out

    async def _market_cycle(self, quiet: bool, now: dt.datetime) -> list[dict[str, Any]]:
        if not b3_open(now.astimezone(dt.timezone(dt.timedelta(hours=-3)))):
            return []
        quotes = await self.market.quotes(self.s.market.watchlist)
        return [a for q in quotes if (a := await self._check_move(q, quiet, now))]

    async def _check_move(self, q: Quote, quiet: bool, now: dt.datetime) -> dict[str, Any] | None:
        if q.change_pct is None:
            return None
        step = self.s.market.alert_move_pct
        band = int(abs(q.change_pct) // step) if step > 0 else 0
        key = f"{q.symbol}:{now.date()}"
        if band < 1 or self._moves.get(key, 0) >= band:
            return None
        self._moves[key] = band
        alert = {"type": "market", "quote": q.public(), "text": q.spoken(), "at": now.isoformat()}
        self.recent.appendleft(alert)
        if not quiet:
            await self.bus.publish("radar.market", alert)
        return alert

    def status(self) -> dict[str, Any]:
        return {"enabled": self.s.radar.enabled, "last_run": self.last_run, "error": self.last_error,
                "recent": list(self.recent)[:12], "interests": self.s.profile.interests,
                "watchlist": self.s.market.watchlist}
