"""Pesquisa avançada: notícias por assunto, pesquisa aprofundada com fontes, câmbio, cálculo, conversões e dados
públicos do Brasil (feriados, CEP). Somente leitura; todo conteúdo externo é marcado como não confiável."""
from __future__ import annotations

import ast
import asyncio
import datetime as dt
import math
import operator
import re

import aiohttp
from pydantic import Field

from ..net import web_session
from ..news.aggregator import search_topic
from ..web.search import SearchUnavailable
from .base import Args, RiskLevel, Tool, ToolContext, ToolResult


# ------------------------------------------------------------------------------------------- notícias por assunto
class NewsSearchArgs(Args):
    query: str = Field(..., min_length=2, max_length=200, description="Assunto, pessoa, empresa, time, etc.")
    hours: int = Field(72, ge=6, le=720, description="Janela em horas (72 = últimos 3 dias)")
    count: int = Field(8, ge=1, le=15)


class NewsSearch(Tool):
    name = "news_search"
    description = ("Busca as notícias mais recentes sobre um ASSUNTO específico (ex.: 'Petrobras', 'eleições', "
                   "'Copa', 'OpenAI'), com data de publicação e, quando explícita, a data do fato. Use em vez de "
                   "get_news quando o usuário perguntar por um tema.")
    Args = NewsSearchArgs
    risk = RiskLevel.READ

    async def run(self, args: NewsSearchArgs, ctx: ToolContext) -> ToolResult:
        await ctx.bus.publish("activity", {"kind": "searching", "text": f"Notícias sobre: {args.query}"})
        agg = ctx.services["news"]
        items = await search_topic(agg, args.query, args.hours, args.count)
        if len(items) < 3 and ctx.services.get("web"):
            try:
                extra = await ctx.services["web"].search(args.query, args.count, news=True)
            except SearchUnavailable:
                extra = []
            known = {i.link for i in items}
            more = [{"title": r.get("title"), "url": r.get("url"), "source": r.get("source"),
                     "published": r.get("date"), "summary": (r.get("snippet") or "")[:220]}
                    for r in extra if r.get("url") not in known]
        else:
            more = []
        if not items and not more:
            return ToolResult(False, f"Não encontrei notícias recentes sobre '{args.query}'.")
        if items:      # mostra no painel de notícias (cartões), sem trocar o resultado geral guardado
            await ctx.bus.publish("ui.layout", {"mode": "news", "categories": []})
            await ctx.bus.publish("news.done", {"items": [i.public() for i in items], "errors": {}, "topic": args.query,
                                                "fetched_at": dt.datetime.now().astimezone().isoformat()})
        rows = [{"title": i.title, "url": i.link, "source": i.source, "published": i.published,
                 "event_date": i.event_date, "age_hours": i.age_hours, "summary": i.summary[:220],
                 "also_reported_by": i.extra.get("also", [])} for i in items] + more
        rows = rows[: args.count]
        display = {"kind": "search", "query": f"Notícias: {args.query}",
                   "results": [{"title": r["title"], "url": r["url"], "snippet": r.get("summary"),
                                "date": r.get("published"), "source": r.get("source")} for r in rows]}
        return ToolResult(True, f"{len(rows)} notícia(s) sobre '{args.query}' (últimas {args.hours} h). Informe a "
                                "data de publicação e, se houver, a data do fato.", {"news": rows},
                          display=display, untrusted=True)


# ---------------------------------------------------------------------------------------- pesquisa aprofundada
class ResearchArgs(Args):
    question: str = Field(..., min_length=3, max_length=300)
    sources: int = Field(4, ge=2, le=6, description="Quantas páginas ler")


class DeepResearch(Tool):
    name = "deep_research"
    description = ("Pesquisa aprofundada: busca na web, LÊ as melhores páginas em paralelo e devolve trechos com "
                   "título, link e data de cada fonte, para responder com comparação e citação das fontes. Use para "
                   "perguntas complexas, comparações, 'pesquise a fundo', compras, tutoriais.")
    Args = ResearchArgs
    risk = RiskLevel.READ

    async def run(self, args: ResearchArgs, ctx: ToolContext) -> ToolResult:
        web = ctx.services["web"]
        await ctx.bus.publish("activity", {"kind": "searching", "text": f"Pesquisando a fundo: {args.question}"})
        try:
            results = await web.search(args.question, max(6, args.sources + 3))
        except SearchUnavailable as e:
            return ToolResult(False, str(e))
        seen_hosts: set[str] = set()
        picked = []
        for r in results:
            host = re.sub(r"^www\.", "", (r.get("url") or "").split("/")[2] if "//" in (r.get("url") or "") else "")
            if host and host not in seen_hosts and not host.endswith(("youtube.com", "facebook.com", "instagram.com")):
                seen_hosts.add(host)
                picked.append(r)
        picked = picked[: args.sources + 2]

        async def read(r: dict) -> dict | None:
            try:
                page = await asyncio.wait_for(web.fetch_text(r["url"], max_chars=3500), 15)
            except Exception:  # noqa: BLE001 — página fora do ar, bloqueada, não-HTML...
                return None
            if len(page.get("text") or "") < 200:
                return None
            return {"title": page.get("title") or r.get("title"), "url": r["url"], "published": page.get("published"),
                    "excerpt": page["text"]}

        await ctx.bus.publish("activity", {"kind": "reading", "text": f"Lendo {len(picked)} fontes"})
        pages = [p for p in await asyncio.gather(*(read(r) for r in picked)) if p][: args.sources]
        if not pages:
            return ToolResult(True, "Não consegui ler as páginas; seguem só os resumos da busca.",
                              {"results": results}, untrusted=True)
        return ToolResult(True, f"{len(pages)} fonte(s) lidas. Responda sintetizando, apontando divergências e "
                                "citando as fontes pelo nome do site.", {"sources": pages},
                          display={"kind": "search", "query": args.question,
                                   "results": [{"title": p["title"], "url": p["url"], "snippet": p["excerpt"][:200],
                                                "date": p["published"]} for p in pages]}, untrusted=True)


# --------------------------------------------------------------------------------------------------- câmbio
class FxArgs(Args):
    amount: float = Field(1, ge=0, le=1e12)
    from_currency: str = Field(..., min_length=3, max_length=3, description="Código ISO, ex.: USD")
    to_currency: str = Field("BRL", min_length=3, max_length=3)


class CurrencyConvert(Tool):
    name = "currency_convert"
    description = "Converte valores entre moedas com a cotação de referência do dia (USD, EUR, BRL, GBP, JPY...)."
    Args = FxArgs
    risk = RiskLevel.READ

    async def run(self, args: FxArgs, ctx: ToolContext) -> ToolResult:
        a, b = args.from_currency.upper(), args.to_currency.upper()
        rate, date, src = None, None, None
        async with web_session() as s:
            for url, kind in ((f"https://api.frankfurter.app/latest?from={a}&to={b}", "ecb"),
                              (f"https://open.er-api.com/v6/latest/{a}", "er")):
                try:
                    async with s.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            continue
                        d = await r.json(content_type=None)
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                    continue
                if kind == "ecb" and b in (d.get("rates") or {}):
                    rate, date, src = d["rates"][b], d.get("date"), "Banco Central Europeu (frankfurter.app)"
                    break
                if kind == "er" and b in (d.get("rates") or {}):
                    rate, src = d["rates"][b], "open.er-api.com"
                    date = (d.get("time_last_update_utc") or "")[:16]
                    break
        if rate is None:
            return ToolResult(False, f"Não consegui a cotação {a}/{b} agora.")
        value = args.amount * rate
        return ToolResult(True, f"{args.amount:,.2f} {a} = {value:,.2f} {b} (taxa {rate:.4f}, {date}, {src}).",
                          {"rate": rate, "value": round(value, 4), "date": date, "source": src})


# --------------------------------------------------------------------------------------------- calculadora
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg,
        ast.UAdd: operator.pos}
_FUNCS = {"sqrt": math.sqrt, "raiz": math.sqrt, "log": math.log10, "ln": math.log, "sin": math.sin,
          "cos": math.cos, "tan": math.tan, "abs": abs, "round": round, "arredondar": round}
_CONST = {"pi": math.pi, "e": math.e}


def safe_eval(expr: str) -> float:
    """Avalia SÓ aritmética (sem nomes arbitrários, atributos ou chamadas fora da lista)."""
    expr = expr.replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", ".")
    expr = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*(?:de|of)\s*", r"(\1/100)*", expr)
    expr = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", expr)
    tree = ast.parse(expr, mode="eval")

    def ev(n: ast.AST) -> float:
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            left, right = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("expoente grande demais")
            return _OPS[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Name) and n.id in _CONST:
            return _CONST[n.id]
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords
                and len(n.args) <= 2):
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ValueError("expressão não permitida")

    return ev(tree)


class CalcArgs(Args):
    expression: str = Field(..., min_length=1, max_length=200, description="Ex.: '15% de 2300', '(3+4)^2', 'sqrt(2)'")


class Calculate(Tool):
    name = "calculate"
    description = "Calcula expressões matemáticas com exatidão (porcentagens, potências, raízes). Use em vez de calcular de cabeça."
    Args = CalcArgs
    risk = RiskLevel.READ

    async def run(self, args: CalcArgs, ctx: ToolContext) -> ToolResult:
        try:
            v = safe_eval(args.expression)
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, TypeError) as e:
            return ToolResult(False, f"Não consegui calcular: {e}")
        txt = f"{v:,.6f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"
        return ToolResult(True, f"{args.expression} = {txt}", {"result": v})


# ------------------------------------------------------------------------------------------------ unidades
_UNITS: dict[str, tuple[str, float]] = {
    "mm": ("len", 0.001), "cm": ("len", 0.01), "m": ("len", 1), "km": ("len", 1000), "in": ("len", 0.0254),
    "pol": ("len", 0.0254), "ft": ("len", 0.3048), "pe": ("len", 0.3048), "yd": ("len", 0.9144), "mi": ("len", 1609.344),
    "mg": ("mass", 1e-6), "g": ("mass", 0.001), "kg": ("mass", 1), "t": ("mass", 1000), "lb": ("mass", 0.45359237),
    "oz": ("mass", 0.028349523),
    "ml": ("vol", 0.001), "l": ("vol", 1), "m3": ("vol", 1000), "gal": ("vol", 3.785411784), "xicara": ("vol", 0.24),
    "km/h": ("speed", 1 / 3.6), "m/s": ("speed", 1), "mph": ("speed", 0.44704), "no": ("speed", 0.514444),
    "b": ("data", 1), "kb": ("data", 1e3), "mb": ("data", 1e6), "gb": ("data", 1e9), "tb": ("data", 1e12),
    "kib": ("data", 1024), "mib": ("data", 1024 ** 2), "gib": ("data", 1024 ** 3),
    "m2": ("area", 1), "km2": ("area", 1e6), "ha": ("area", 1e4), "alqueire": ("area", 24200), "acre": ("area", 4046.8564),
    "s": ("time", 1), "min": ("time", 60), "h": ("time", 3600), "dia": ("time", 86400), "semana": ("time", 604800),
}
_TEMP = {"c", "f", "k"}


def convert(value: float, a: str, b: str) -> float:
    a, b = a.lower().strip().rstrip("."), b.lower().strip().rstrip(".")
    a, b = a.replace("°", ""), b.replace("°", "")
    if a in _TEMP and b in _TEMP:
        c = value if a == "c" else (value - 32) * 5 / 9 if a == "f" else value - 273.15
        return c if b == "c" else c * 9 / 5 + 32 if b == "f" else c + 273.15
    if a not in _UNITS or b not in _UNITS or _UNITS[a][0] != _UNITS[b][0]:
        raise ValueError(f"não sei converter {a} para {b}")
    return value * _UNITS[a][1] / _UNITS[b][1]


class UnitArgs(Args):
    value: float
    from_unit: str = Field(..., max_length=12)
    to_unit: str = Field(..., max_length=12)


class ConvertUnits(Tool):
    name = "convert_units"
    description = ("Converte unidades: comprimento (mm, cm, m, km, in, ft, mi), massa (g, kg, lb, oz), volume "
                   "(ml, l, gal), velocidade (km/h, m/s, mph), dados (kb, mb, gb, gib), área (m2, ha, alqueire), "
                   "tempo (s, min, h, dia) e temperatura (c, f, k).")
    Args = UnitArgs
    risk = RiskLevel.READ

    async def run(self, args: UnitArgs, ctx: ToolContext) -> ToolResult:
        try:
            v = convert(args.value, args.from_unit, args.to_unit)
        except ValueError as e:
            return ToolResult(False, str(e))
        return ToolResult(True, f"{args.value:g} {args.from_unit} = {v:,.4f}".rstrip("0").rstrip(".") +
                          f" {args.to_unit}", {"result": v})


# ------------------------------------------------------------------------------------- dados públicos do Brasil
async def _brasilapi(path: str) -> tuple[int, object]:
    async with web_session() as s:
        async with s.get(f"https://brasilapi.com.br/api/{path}", timeout=aiohttp.ClientTimeout(total=10)) as r:
            return r.status, await r.json(content_type=None)


class HolidayArgs(Args):
    year: int = Field(0, ge=0, le=2100, description="0 = ano atual")
    upcoming_only: bool = True


class Holidays(Tool):
    name = "holidays"
    description = "Feriados nacionais do Brasil (próximos ou do ano), com dia da semana."
    Args = HolidayArgs
    risk = RiskLevel.READ

    async def run(self, args: HolidayArgs, ctx: ToolContext) -> ToolResult:
        today = dt.date.today()
        year = args.year or today.year
        try:
            st, data = await _brasilapi(f"feriados/v1/{year}")
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            return ToolResult(False, f"Serviço de feriados indisponível: {e}")
        if st != 200 or not isinstance(data, list):
            return ToolResult(False, "Serviço de feriados indisponível.")
        dias = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
        out = []
        for h in data:
            d = dt.date.fromisoformat(h["date"])
            if args.upcoming_only and year == today.year and d < today:
                continue
            out.append({"date": h["date"], "name": h["name"], "weekday": dias[d.weekday()],
                        "days_until": (d - today).days})
        return ToolResult(True, f"{len(out)} feriado(s) em {year}.", {"holidays": out})


class CepArgs(Args):
    cep: str = Field(..., pattern=r"^\d{5}-?\d{3}$")


class CepLookup(Tool):
    name = "cep_lookup"
    description = "Consulta um CEP brasileiro (rua, bairro, cidade, estado)."
    Args = CepArgs
    risk = RiskLevel.READ

    async def run(self, args: CepArgs, ctx: ToolContext) -> ToolResult:
        try:
            st, data = await _brasilapi(f"cep/v2/{args.cep.replace('-', '')}")
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            return ToolResult(False, f"Consulta de CEP indisponível: {e}")
        if st != 200 or not isinstance(data, dict):
            return ToolResult(False, "CEP não encontrado.")
        keys = ("cep", "street", "neighborhood", "city", "state")
        d = {k: data.get(k) for k in keys}
        return ToolResult(True, ", ".join(str(d[k]) for k in keys[1:] if d[k]), d)


TOOLS = [NewsSearch(), DeepResearch(), CurrencyConvert(), Calculate(), ConvertUnits(), Holidays(), CepLookup()]

