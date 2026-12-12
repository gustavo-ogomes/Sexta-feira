"""Ferramentas de pesquisa, leitura de páginas e notícias. Todo conteúdo externo é marcado como não confiável."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from ..news.aggregator import CATEGORY_LABELS
from ..web.search import SearchUnavailable
from .base import Args, RiskLevel, Tool, ToolContext, ToolResult


class SearchArgs(Args):
    query: str = Field(..., min_length=2, max_length=300)
    kind: Literal["web", "news", "videos"] = "web"
    max_results: int = Field(6, ge=1, le=10)


class WebSearchTool(Tool):
    name = "web_search"
    description = ("Pesquisa informações atuais na internet. Use para fatos recentes, preços, eventos, ou quando "
                   "não tiver certeza. kind='news' busca notícias com data; kind='videos' busca vídeos (YouTube etc.).")
    Args = SearchArgs

    async def run(self, args: SearchArgs, ctx: ToolContext) -> ToolResult:
        await ctx.bus.publish("activity", {"kind": "searching", "text": f"Pesquisando: {args.query}"})
        try:
            results = await ctx.services["web"].search(args.query, args.max_results, news=args.kind == "news",
                                                       videos=args.kind == "videos")
        except SearchUnavailable as e:
            results = await self._fallback(args, ctx)
            if not results:
                return ToolResult(False, str(e))
        if not results:
            return ToolResult(True, "A busca não retornou resultados.", {"results": []})
        return ToolResult(True, f"{len(results)} resultado(s) para '{args.query}'.", {"results": results},
                          display={"kind": "search", "query": args.query, "results": results}, untrusted=True)


    @staticmethod
    async def _fallback(args: SearchArgs, ctx: ToolContext) -> list[dict]:
        """Busca principal fora do ar: notícias pelo Google Notícias (RSS); conhecimento geral pela Wikipédia."""
        from ..news.aggregator import search_topic

        try:
            if args.kind == "news" and ctx.services.get("news"):
                items = await search_topic(ctx.services["news"], args.query, 168, args.max_results)
                return [{"title": i.title, "url": i.link, "snippet": i.summary[:220], "date": i.published,
                         "source": i.source} for i in items]
            page = await ctx.services["web"].wikipedia(args.query)
            return [{"title": page["title"], "url": page["url"], "snippet": (page["summary"] or "")[:400]}] if page else []
        except Exception:  # noqa: BLE001 — reserva da reserva: sem resultado
            return []


class UrlArgs(Args):
    url: str = Field(..., max_length=2000)


class ReadWebpage(Tool):
    name = "read_webpage"
    description = "Lê o texto principal de uma página da web (para resumir ou verificar uma fonte)."
    Args = UrlArgs

    async def run(self, args: UrlArgs, ctx: ToolContext) -> ToolResult:
        try:
            page = await ctx.services["web"].fetch_text(args.url)
        except (ValueError, OSError) as e:
            return ToolResult(False, f"Não consegui ler a página: {e}")
        except Exception as e:  # noqa: BLE001 — erros de rede variados
            return ToolResult(False, f"Falha de rede ao ler a página: {e}")
        return ToolResult(True, f"Página lida: {page['title'][:100]}", page, untrusted=True)


class WikiArgs(Args):
    query: str = Field(..., min_length=2, max_length=200)


class Wikipedia(Tool):
    name = "wikipedia"
    description = "Resumo de um verbete da Wikipédia em português (conhecimento geral, não notícias)."
    Args = WikiArgs

    async def run(self, args: WikiArgs, ctx: ToolContext) -> ToolResult:
        try:
            page = await ctx.services["web"].wikipedia(args.query)
        except Exception as e:  # noqa: BLE001
            return ToolResult(False, f"Wikipédia indisponível: {e}")
        if not page:
            return ToolResult(False, "Nenhum verbete encontrado.")
        return ToolResult(True, page["title"], page, display={"kind": "wiki", **page}, untrusted=True)


NewsCategory = Literal["internacional", "nacional", "tecnologia", "ia", "ciencia", "economia", "mercado", "entretenimento"]


class NewsArgs(Args):
    categories: list[NewsCategory] = Field(default_factory=list, description="Vazio = todas as categorias")
    show_dashboard: bool = Field(True, description="Exibir o painel de cartões na interface")


class GetNews(Tool):
    name = "get_news"
    description = ("Reúne as principais notícias recentes de fontes confiáveis (RSS) e exibe o painel de cartões. "
                   "Use quando o usuário pedir notícias, manchetes ou o resumo da noite/do dia.")
    Args = NewsArgs
    risk = RiskLevel.READ

    async def run(self, args: NewsArgs, ctx: ToolContext) -> ToolResult:
        agg = ctx.services["news"]
        if args.show_dashboard:
            await ctx.bus.publish("ui.layout", {"mode": "news", "categories": args.categories})
        if args.categories and ctx.services.get("profile"):
            ctx.services["profile"].record(*args.categories)
        items = await agg.collect(args.categories or None, emit=args.show_dashboard)
        if not items:
            errs = len(agg.errors)
            return ToolResult(False, "Não consegui obter notícias agora" + (f" ({errs} fonte(s) com erro)." if errs
                                                                           else "."))
        brief = [{"title": i.title, "source": i.source, "category": CATEGORY_LABELS.get(i.category, i.category),
                  "published": i.published, "event_date": i.event_date, "summary": i.summary[:220],
                  "also_reported_by": i.extra.get("also", [])} for i in items[:12]]
        return ToolResult(True, f"{len(items)} notícias reunidas de {len(agg.feeds_for(args.categories or None))} "
                                f"fontes.", {"top": brief, "window_hours": agg.cfg.window_hours}, untrusted=True)


class PresentArgs(Args):
    categories: list[str] = Field(default_factory=list, description="Categorias (vazio = todas)")
    count: int = Field(5, ge=1, le=8, description="Quantas notícias apresentar")


class PresentNews(Tool):
    name = "present_news"
    description = ("Apresenta as principais notícias uma a uma, falando sobre cada uma com o cartão em destaque no centro "
                   "da tela. Use quando o usuário pedir para contar, ler, apresentar ou resumir as notícias em voz.")
    Args = PresentArgs
    risk = RiskLevel.READ

    async def run(self, args: PresentArgs, ctx: ToolContext) -> ToolResult:
        if ctx.turn is None:
            return ToolResult(False, "Apresentação indisponível fora de uma conversa.")
        ctx.turn.followup["present_news"] = {"categories": args.categories, "count": args.count}
        if args.categories and ctx.services.get("profile"):
            ctx.services["profile"].record(*args.categories)
        return ToolResult(True, "Apresentação das notícias preparada; ela começa logo após esta resposta. "
                                "Responda apenas com uma frase curta de introdução, sem listar notícias.")


TOOLS = [WebSearchTool(), ReadWebpage(), Wikipedia(), GetNews(), PresentNews()]
