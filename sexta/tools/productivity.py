"""Lembretes/temporizadores persistentes e previsão do tempo (Open-Meteo: gratuito, sem chave, CC BY 4.0)."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import time
import uuid
from typing import Any

import aiohttp
from pydantic import Field, model_validator

from .base import Args, RiskLevel, Tool, ToolContext, ToolResult
from ..net import web_session

log = logging.getLogger(__name__)

WMO = {0: "céu limpo", 1: "predominantemente limpo", 2: "parcialmente nublado", 3: "nublado", 45: "neblina",
       48: "neblina com geada", 51: "garoa fraca", 53: "garoa", 55: "garoa forte", 61: "chuva fraca", 63: "chuva",
       65: "chuva forte", 66: "chuva congelante", 67: "chuva congelante forte", 71: "neve fraca", 73: "neve",
       75: "neve forte", 80: "pancadas de chuva", 81: "pancadas de chuva fortes", 82: "pancadas violentas",
       95: "trovoadas", 96: "trovoadas com granizo", 99: "trovoadas com granizo forte"}


class ReminderScheduler:
    """Lembretes guardados no SQLite (kv 'reminders'); sobrevivem a reinícios. Disparo publica 'reminder.due'."""

    def __init__(self, memory, bus) -> None:
        self.memory = memory
        self.bus = bus
        self._task: asyncio.Task | None = None

    def all(self) -> list[dict[str, Any]]:
        return sorted(self.memory.kv_get("reminders", []), key=lambda r: r["due"])

    def _save(self, items: list[dict]) -> None:
        self.memory.kv_set("reminders", items)

    def add(self, due: float, text: str) -> dict:
        item = {"id": uuid.uuid4().hex[:6], "due": due, "text": text, "created": time.time()}
        self._save(self.all() + [item])
        return item

    def cancel(self, rid: str) -> bool:
        items = self.all()
        keep = [r for r in items if r["id"] != rid]
        self._save(keep)
        return len(keep) != len(items)

    def start(self) -> None:
        self._task = asyncio.get_running_loop().create_task(self._loop())

    async def _loop(self) -> None:
        while True:
            now = time.time()
            due = [r for r in self.all() if r["due"] <= now]
            if due:
                self._save([r for r in self.all() if r["due"] > now])
                for r in due:
                    late = now - r["due"]
                    await self.bus.publish("reminder.due", {**r, "late_seconds": round(late)})
            await asyncio.sleep(1.0)


def _fmt_due(ts: float) -> str:
    d = dt.datetime.fromtimestamp(ts)
    today = dt.date.today()
    day = "hoje" if d.date() == today else "amanhã" if d.date() == today + dt.timedelta(days=1) else d.strftime("%d/%m")
    return f"{day} às {d:%H:%M}"


class ReminderArgs(Args):
    text: str = Field(..., min_length=1, max_length=200, description="O que lembrar")
    in_minutes: float | None = Field(None, gt=0, le=60 * 24 * 30, description="Daqui a quantos minutos")
    at: str | None = Field(None, description="Horário local 'HH:MM' (hoje, ou amanhã se já passou) ou 'AAAA-MM-DD HH:MM'")

    @model_validator(mode="after")
    def _one(self):
        if (self.in_minutes is None) == (self.at is None):
            raise ValueError("Informe in_minutes OU at.")
        return self


def _parse_at(at: str) -> float:
    at = at.strip()
    now = dt.datetime.now()
    for fmt in ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"):
        try:
            return dt.datetime.strptime(at, fmt).timestamp()
        except ValueError:
            pass
    t = dt.datetime.strptime(at.replace("h", ":").rstrip(":") if ":" in at.replace("h", ":") else at + ":00", "%H:%M")
    cand = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
    if cand <= now:
        cand += dt.timedelta(days=1)
    return cand.timestamp()


class SetReminder(Tool):
    name = "set_reminder"
    description = "Cria um lembrete ou temporizador (ex.: 'me lembre em 10 minutos de tirar o café', 'às 15:30 reunião')."
    Args = ReminderArgs
    risk = RiskLevel.LOW

    async def run(self, args: ReminderArgs, ctx: ToolContext) -> ToolResult:
        try:
            due = time.time() + args.in_minutes * 60 if args.in_minutes else _parse_at(args.at or "")
        except ValueError:
            return ToolResult(False, "Não entendi o horário. Use HH:MM ou minutos.")
        item = ctx.services["reminders"].add(due, args.text)
        await ctx.bus.publish("reminders.changed", {})
        return ToolResult(True, f"Lembrete criado para {_fmt_due(due)}: {args.text}.", {"id": item["id"]})


class ListReminders(Tool):
    name = "list_reminders"
    description = "Lista os lembretes pendentes."

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        items = ctx.services["reminders"].all()
        if not items:
            return ToolResult(True, "Nenhum lembrete pendente.", {"reminders": []})
        rows = [{"id": r["id"], "quando": _fmt_due(r["due"]), "texto": r["text"]} for r in items]
        return ToolResult(True, f"{len(items)} lembrete(s).", {"reminders": rows},
                          display={"kind": "reminders", "reminders": rows})


class CancelArgs(Args):
    id: str = Field(..., min_length=3, max_length=12)


class CancelReminder(Tool):
    name = "cancel_reminder"
    description = "Cancela um lembrete pelo id (veja list_reminders)."
    Args = CancelArgs
    risk = RiskLevel.LOW

    async def run(self, args: CancelArgs, ctx: ToolContext) -> ToolResult:
        ok = ctx.services["reminders"].cancel(args.id)
        await ctx.bus.publish("reminders.changed", {})
        return ToolResult(ok, "Lembrete cancelado." if ok else "Lembrete não encontrado.")


class WeatherArgs(Args):
    city: str = Field("", max_length=80, description="Cidade; vazio = cidade configurada em [assistant] city")
    days: int = Field(1, ge=1, le=7)


class Weather(Tool):
    name = "weather"
    description = "Previsão do tempo atual e dos próximos dias para uma cidade (Open-Meteo)."
    Args = WeatherArgs

    async def run(self, args: WeatherArgs, ctx: ToolContext) -> ToolResult:
        city = args.city or getattr(ctx.settings.assistant, "city", "")
        if not city:
            return ToolResult(False, "Qual cidade? (Dica: defina [assistant] city em config/user.toml.)")
        try:
            async with web_session() as s:
                async with s.get("https://geocoding-api.open-meteo.com/v1/search",
                                 params={"name": city, "count": "1", "language": "pt", "format": "json"},
                                 timeout=aiohttp.ClientTimeout(total=6)) as r:
                    geo = (await r.json()).get("results") or []
                if not geo:
                    return ToolResult(False, f"Não encontrei a cidade '{city}'.")
                g = geo[0]
                async with s.get("https://api.open-meteo.com/v1/forecast", params={
                        "latitude": g["latitude"], "longitude": g["longitude"], "timezone": "auto",
                        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
                        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                        "forecast_days": str(args.days)}, timeout=aiohttp.ClientTimeout(total=6)) as r:
                    data = await r.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            return ToolResult(False, f"Serviço de previsão indisponível: {e or 'tempo esgotado'}")
        cur = data.get("current", {})
        daily = data.get("daily", {})
        days = [{"data": d, "condicao": WMO.get(c, "?"), "max": mx, "min": mn, "chuva_%": p}
                for d, c, mx, mn, p in zip(daily.get("time", []), daily.get("weather_code", []),
                                           daily.get("temperature_2m_max", []), daily.get("temperature_2m_min", []),
                                           daily.get("precipitation_probability_max", []))]
        place = f"{g['name']}, {g.get('admin1', '')}".strip(", ")
        msg = (f"{place}: {cur.get('temperature_2m')}°C, {WMO.get(cur.get('weather_code'), 'condição desconhecida')}, "
               f"sensação de {cur.get('apparent_temperature')}°C.")
        if days:
            msg += f" Hoje: mínima {days[0]['min']}°C, máxima {days[0]['max']}°C, chance de chuva {days[0]['chuva_%']}%."
        payload = {"place": place, "current": cur, "days": days, "source": "Open-Meteo"}
        return ToolResult(True, msg, payload, display={"kind": "weather", **payload})


class DailyBriefing(Tool):
    name = "daily_briefing"
    description = ("Resumo do dia em uma resposta: previsão do tempo (cidade configurada), lembretes de hoje e as "
                   "três principais manchetes. Use para 'resumo do dia', 'como está meu dia', 'briefing'.")

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        parts: list[str] = []
        card: dict[str, Any] = {"kind": "briefing"}
        if getattr(ctx.settings.assistant, "city", ""):
            w = await Weather().run(WeatherArgs(), ctx)
            if w.ok:
                parts.append(w.message)
                card["weather"] = w.display
        end_of_day = dt.datetime.combine(dt.date.today(), dt.time(23, 59, 59)).timestamp()
        rem = [r for r in ctx.services["reminders"].all() if r["due"] <= end_of_day] if "reminders" in ctx.services else []
        card["reminders"] = [{"quando": _fmt_due(r["due"]), "texto": r["text"]} for r in rem]
        rem_txt = "; ".join(f"{dt.datetime.fromtimestamp(r['due']):%H:%M}, {r['text']}" for r in rem)
        parts.append(f"Lembretes para hoje: {rem_txt}." if rem else "Nenhum lembrete para hoje.")
        agg = ctx.services.get("news")
        items = []
        if agg is not None:
            items = agg.last_result if agg.last_result and time.time() - agg.last_fetch < 3600 else []
            if not items:
                try:
                    items = await asyncio.wait_for(agg.collect(None, emit=False), 25)
                except (asyncio.TimeoutError, Exception):  # noqa: BLE001 — resumo segue sem notícias
                    items = []
        top = items[:3]
        card["news"] = [{"title": i.title, "source": i.source, "link": i.link} for i in top]
        if top:
            parts.append("Principais manchetes: " + " ".join(f"{n}. {i.title} ({i.source})." for n, i in enumerate(top, 1)))
        return ToolResult(True, " ".join(parts), {"news": card["news"], "reminders": card["reminders"]},
                          display=card, untrusted=bool(top))


class MorningArgs(Args):
    news_count: int = Field(4, ge=1, le=8, description="Quantas notícias incluir")


class MorningBriefing(Tool):
    name = "morning_briefing"
    description = ("Briefing apresentado na tela e narrado, cartão a cartão: agenda de hoje, clima, o que pede "
                   "atenção, mercado e principais notícias com foto. Use para 'bom dia', 'me atualize', 'briefing'.")
    Args = MorningArgs

    async def run(self, args: MorningArgs, ctx: ToolContext) -> ToolResult:
        if ctx.turn is None:
            return ToolResult(False, "O briefing visual só pode ser apresentado durante uma conversa.")
        ctx.turn.followup["morning"] = {"news_count": args.news_count}
        return ToolResult(True, "Briefing em preparação: agenda, clima, mercado e notícias serão apresentados na tela.")


TOOLS = [SetReminder(), ListReminders(), CancelReminder(), Weather(), DailyBriefing(), MorningBriefing()]
