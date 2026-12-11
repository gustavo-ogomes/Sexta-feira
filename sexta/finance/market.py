"""Dados de mercado reais e gratuitos, sempre com fonte e horário.

Fontes (sem custo):
- **Yahoo Finance, endpoint de gráfico v8** (`query1.finance.yahoo.com/v8/finance/chart/<símbolo>`): ações da B3
  (sufixo .SA), EUA, índices (^BVSP, ^GSPC, ^IXIC), câmbio (USDBRL=X) e cripto (BTC-USD). Não oficial e sem
  chave: pode mudar ou limitar acesso, por isso há fallback.
- **brapi.dev** (fallback para a B3): sem token aceita poucos papéis; com `BRAPI_TOKEN` no `.env` (plano
  gratuito) cobre todos. Dados com atraso.
- **Banco Central do Brasil, SGS** (oficial): Selic meta (432), IPCA mensal (433), IPCA 12 meses (13522),
  dólar comercial venda (1). Licença ODbL: sempre citar "Banco Central do Brasil (SGS)".

Nada aqui compra, vende ou opera: é somente leitura de cotações públicas.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

import aiohttp

from ..net import web_session

log = logging.getLogger(__name__)

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=5d&interval=1d"
BRAPI = "https://brapi.dev/api/quote/{sym}"
SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados/ultimos/{n}?formato=json"

# Nomes falados → símbolo do Yahoo
ALIASES = {
    "ibovespa": "^BVSP", "ibov": "^BVSP", "bolsa": "^BVSP", "b3": "^BVSP",
    "dolar": "USDBRL=X", "dólar": "USDBRL=X", "euro": "EURBRL=X", "libra": "GBPBRL=X",
    "bitcoin": "BTC-USD", "btc": "BTC-USD", "ethereum": "ETH-USD", "eth": "ETH-USD",
    "s&p": "^GSPC", "s&p 500": "^GSPC", "sp500": "^GSPC", "nasdaq": "^IXIC", "dow jones": "^DJI", "dow": "^DJI",
    "petrobras": "PETR4", "vale": "VALE3", "itau": "ITUB4", "itaú": "ITUB4", "bradesco": "BBDC4",
    "banco do brasil": "BBAS3", "ambev": "ABEV3", "weg": "WEGE3", "magalu": "MGLU3", "nubank": "NU",
    "nvidia": "NVDA", "microsoft": "MSFT", "apple": "AAPL", "google": "GOOGL", "alphabet": "GOOGL",
    "amazon": "AMZN", "meta": "META", "tesla": "TSLA", "amd": "AMD", "intel": "INTC", "tsmc": "TSM",
    "ouro": "GC=F", "petroleo": "BZ=F", "petróleo": "BZ=F",
}
NAMES = {"^BVSP": "Ibovespa", "USDBRL=X": "Dólar", "EURBRL=X": "Euro", "GBPBRL=X": "Libra", "BTC-USD": "Bitcoin",
         "ETH-USD": "Ethereum", "^GSPC": "S&P 500", "^IXIC": "Nasdaq", "^DJI": "Dow Jones", "GC=F": "Ouro",
         "BZ=F": "Petróleo Brent"}
B3_RE = re.compile(r"^[A-Z]{4}\d{1,2}[A-Z]?$")          # PETR4, BOVA11, TAEE11, SANB11F…

INDICATORS = {"selic": (432, "Selic meta", "% a.a."), "ipca_mes": (433, "IPCA no mês", "%"),
              "ipca_12m": (13522, "IPCA em 12 meses", "%"), "dolar_bcb": (1, "Dólar comercial (venda)", "R$")}


@dataclass
class Quote:
    symbol: str
    name: str
    price: float
    change_pct: float | None
    currency: str
    time: str                    # ISO do último negócio/fechamento
    source: str
    url: str
    previous_close: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def public(self) -> dict[str, Any]:
        return asdict(self)

    def spoken(self) -> str:
        cur = {"BRL": "reais", "USD": "dólares", "EUR": "euros"}.get(self.currency, self.currency)
        val = f"{self.price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        pts = self.symbol.startswith("^")
        ch = "" if self.change_pct is None else (
            f", {'alta' if self.change_pct >= 0 else 'queda'} de {abs(self.change_pct):.2f}%".replace(".", ","))
        return f"{self.name}: {val}{' pontos' if pts else ' ' + cur}{ch}"


def normalize_symbol(text: str) -> str:
    """'petrobras' → 'PETR4', 'petr4' → 'PETR4', 'dólar' → 'USDBRL=X', 'nvda' → 'NVDA'."""
    t = text.strip()
    low = t.lower()
    if low in ALIASES:
        return ALIASES[low]
    return t.upper()


def yahoo_symbol(sym: str) -> str:
    return f"{sym}.SA" if B3_RE.match(sym) else sym


def parse_yahoo_chart(data: dict[str, Any], sym: str) -> Quote | None:
    res = ((data or {}).get("chart") or {}).get("result") or []
    if not res:
        return None
    meta = res[0].get("meta") or {}
    price = meta.get("regularMarketPrice")
    if price is None:
        return None
    closes = [c for c in (((res[0].get("indicators") or {}).get("quote") or [{}])[0].get("close") or []) if c]
    prev = meta.get("chartPreviousClose") if len(closes) < 2 else closes[-2]
    if meta.get("previousClose"):
        prev = meta["previousClose"]
    ts = meta.get("regularMarketTime")
    when = dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat() if ts else ""
    change = round((price - prev) / prev * 100, 2) if prev else None
    name = NAMES.get(sym) or meta.get("shortName") or meta.get("longName") or sym
    return Quote(sym, name, float(price), change, meta.get("currency") or "", when, "Yahoo Finance",
                 f"https://finance.yahoo.com/quote/{yahoo_symbol(sym)}", prev)


def parse_brapi(data: dict[str, Any], sym: str) -> Quote | None:
    res = (data or {}).get("results") or []
    if not res:
        return None
    r = res[0]
    price = r.get("regularMarketPrice")
    if price is None:
        return None
    return Quote(sym, r.get("shortName") or r.get("longName") or sym, float(price), r.get("regularMarketChangePercent"),
                 r.get("currency") or "BRL", str(r.get("regularMarketTime") or ""), "brapi.dev (B3)",
                 f"https://brapi.dev/quote/{sym}", r.get("regularMarketPreviousClose"))


def parse_sgs(data: list[dict[str, str]]) -> tuple[str, float] | None:
    """[{"data": "10/12/2026", "valor": "15.00"}] → ("2026-12-10", 15.0)."""
    if not data:
        return None
    last = data[-1]
    try:
        d, m, y = last["data"].split("/")
        return f"{y}-{m}-{d}", float(last["valor"].replace(",", "."))
    except (KeyError, ValueError):
        return None


class MarketData:
    def __init__(self, cache_seconds: int = 60) -> None:
        self.cache_seconds = cache_seconds
        self._cache: dict[str, tuple[float, Any]] = {}
        self.errors: dict[str, str] = {}

    def _cached(self, key: str) -> Any:
        hit = self._cache.get(key)
        return hit[1] if hit and time.time() - hit[0] < self.cache_seconds else None

    async def _json(self, session: aiohttp.ClientSession, url: str, **kw: Any) -> Any:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=8), **kw) as r:
            if r.status != 200:
                raise RuntimeError(f"HTTP {r.status}")
            return await r.json(content_type=None)

    async def quote(self, symbol: str, session: aiohttp.ClientSession | None = None) -> Quote | None:
        sym = normalize_symbol(symbol)
        if (hit := self._cached("q:" + sym)) is not None:
            return hit
        own = session is None
        session = session or web_session()
        q = None
        try:
            try:
                q = parse_yahoo_chart(await self._json(session, YAHOO.format(sym=yahoo_symbol(sym))), sym)
            except (aiohttp.ClientError, asyncio.TimeoutError, RuntimeError, ValueError) as e:
                self.errors["yahoo"] = str(e) or type(e).__name__
            if q is None and B3_RE.match(sym):
                token = os.environ.get("BRAPI_TOKEN", "")
                try:
                    q = parse_brapi(await self._json(session, BRAPI.format(sym=sym),
                                                     params={"token": token} if token else None), sym)
                except (aiohttp.ClientError, asyncio.TimeoutError, RuntimeError, ValueError) as e:
                    self.errors["brapi"] = str(e) or type(e).__name__
        finally:
            if own:
                await session.close()
        if q:
            self._cache["q:" + sym] = (time.time(), q)
        return q

    async def quotes(self, symbols: list[str]) -> list[Quote]:
        async with web_session() as s:
            res = await asyncio.gather(*(self.quote(x, s) for x in symbols), return_exceptions=True)
        return [q for q in res if isinstance(q, Quote)]

    async def indicators(self) -> dict[str, dict[str, Any]]:
        """Selic, IPCA e dólar oficiais do Banco Central."""
        if (hit := self._cached("bcb")) is not None:
            return hit
        out: dict[str, dict[str, Any]] = {}
        async with web_session() as s:
            for key, (code, label, unit) in INDICATORS.items():
                try:
                    parsed = parse_sgs(await self._json(s, SGS.format(code=code, n=1)))
                except (aiohttp.ClientError, asyncio.TimeoutError, RuntimeError, ValueError) as e:
                    self.errors["bcb"] = str(e) or type(e).__name__
                    continue
                if parsed:
                    out[key] = {"label": label, "value": parsed[1], "unit": unit, "date": parsed[0],
                                "source": "Banco Central do Brasil (SGS)",
                                "url": f"https://www3.bcb.gov.br/sgspub/consultarvalores/telaCvsSelecionarSeries.paint?serie={code}"}
        if out:
            self._cache["bcb"] = (time.time() + 3600 * 5, out)   # indicadores mudam pouco: ~6 h de cache
        return out


def b3_open(now: dt.datetime | None = None) -> bool:
    """Pregão regular da B3 (aprox.: dias úteis, 10h–17h, horário de Brasília)."""
    now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
    return now.weekday() < 5 and 10 <= now.hour < 17
