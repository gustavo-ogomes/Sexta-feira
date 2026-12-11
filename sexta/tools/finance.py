"""Ferramentas de mercado e radar (somente leitura: cotações públicas, nunca operações)."""
from __future__ import annotations

from pydantic import Field

from .base import Args, NoArgs, RiskLevel, Tool, ToolContext, ToolResult


class QuoteArgs(Args):
    symbols: list[str] = Field(..., min_length=1, max_length=12,
                               description="Ativos: tickers (PETR4, NVDA, ^BVSP, USDBRL=X, BTC-USD) ou nomes "
                                           "(ibovespa, dólar, petrobras, nvidia, bitcoin)")


class MarketQuote(Tool):
    name = "market_quote"
    description = ("Cotação real e atual de ações (B3 e EUA), índices, câmbio e cripto, com variação do dia, "
                   "fonte e horário. Use para qualquer pergunta sobre preço de ativo.")
    Args = QuoteArgs
    risk = RiskLevel.READ

    async def run(self, args: QuoteArgs, ctx: ToolContext) -> ToolResult:
        market = ctx.services["market"]
        quotes = await market.quotes(args.symbols)
        prof = ctx.services.get("profile")
        if prof:
            prof.record(*args.symbols)
        if not quotes:
            err = "; ".join(f"{k}: {v}" for k, v in market.errors.items()) or "sem resposta"
            return ToolResult(False, f"Não consegui obter as cotações agora ({err}).")
        lines = [q.spoken() for q in quotes]
        srcs = sorted({q.source for q in quotes})
        missing = len(args.symbols) - len(quotes)
        msg = ". ".join(lines) + f". Fonte: {', '.join(srcs)}." + (f" {missing} ativo(s) sem dados." if missing else "")
        data = {"quotes": [q.public() for q in quotes]}
        return ToolResult(True, msg, data, display={"kind": "market", **data})


class MarketOverview(Tool):
    name = "market_overview"
    description = ("Panorama do mercado: lista de ativos acompanhados pelo usuário + indicadores oficiais do "
                   "Banco Central (Selic, IPCA, dólar). Use para 'como está o mercado/bolsa hoje'.")
    Args = NoArgs
    risk = RiskLevel.READ

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        market = ctx.services["market"]
        quotes = await market.quotes(ctx.settings.market.watchlist)
        ind = await market.indicators()
        if not quotes and not ind:
            return ToolResult(False, "Sem dados de mercado agora (verifique a conexão).")
        parts = [q.spoken() for q in quotes[:6]]
        for key in ("selic", "ipca_12m"):
            if key in ind:
                i = ind[key]
                parts.append(f"{i['label']}: {str(i['value']).replace('.', ',')}{i['unit'].replace('% a.a.', '% ao ano')}")
        srcs = sorted({q.source for q in quotes} | ({"Banco Central do Brasil"} if ind else set()))
        data = {"quotes": [q.public() for q in quotes], "indicators": ind}
        return ToolResult(True, ". ".join(parts) + f". Fontes: {', '.join(srcs)}.", data,
                          display={"kind": "market", **data})


class RadarStatus(Tool):
    name = "radar_status"
    description = ("O que o radar encontrou: notícias recentes dos temas do usuário (finanças, tecnologia, IA…) e "
                   "movimentos fortes de ativos, com fontes. Use para 'o que há de novo?', 'alguma novidade?'.")
    Args = NoArgs
    risk = RiskLevel.READ

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        radar = ctx.services.get("radar")
        if radar is None:
            return ToolResult(False, "O radar está desligado.")
        st = radar.status()
        if not st["recent"]:
            return ToolResult(True, "Nada relevante no radar desde a última verificação.", st)
        lines = []
        for a in st["recent"][:5]:
            if a["type"] == "news":
                it = a["item"]
                lines.append(f"{it['title']} ({it['source']})")
            else:
                lines.append(a["text"])
        news = [a["item"] for a in st["recent"] if a["type"] == "news"][:5]
        return ToolResult(True, "No radar: " + "; ".join(lines) + ".", st, display={"kind": "radar", "news": news})


TOOLS = [MarketQuote(), MarketOverview(), RadarStatus()]
