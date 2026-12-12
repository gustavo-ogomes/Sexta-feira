"""Pesquisa na web (ddgs | SearXNG), Wikipedia e extração de texto de páginas."""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import re
import socket
from typing import Any
from urllib.parse import quote, urlparse

import aiohttp

from ..config import WebCfg
from ..news.aggregator import UA, strip_html
from ..net import web_session

log = logging.getLogger(__name__)


class SearchUnavailable(RuntimeError):
    pass


def _is_public_host(host: str) -> bool:
    """Bloqueia SSRF: o assistente não lê endereços da rede local a pedido de conteúdo externo."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


class WebSearch:
    def __init__(self, cfg: WebCfg) -> None:
        self.cfg = cfg

    async def search(self, query: str, max_results: int | None = None, news: bool = False,
                     videos: bool = False) -> list[dict[str, Any]]:
        n = max_results or self.cfg.max_results
        backend = self.cfg.search_backend
        if videos:
            return await asyncio.to_thread(self._ddgs_videos, query, n)
        if backend == "searxng" and self.cfg.searxng_url:
            return await self._searxng(query, n, news)
        if backend == "ddgs":
            return await asyncio.to_thread(self._ddgs, query, n, news)
        raise SearchUnavailable("Nenhum mecanismo de busca configurado (web.search_backend).")

    def _ddgs(self, query: str, n: int, news: bool) -> list[dict[str, Any]]:
        try:
            from ddgs import DDGS
        except ImportError as e:
            raise SearchUnavailable("Pacote 'ddgs' não instalado (pip install ddgs).") from e
        try:
            with DDGS() as d:
                if news:
                    raw = d.news(query, region="br-pt", max_results=n)
                    return [{"title": r.get("title"), "url": r.get("url"), "snippet": r.get("body"),
                             "date": r.get("date"), "source": r.get("source"), "image": r.get("image")} for r in raw]
                raw = d.text(query, region="br-pt", max_results=n)
                return [{"title": r.get("title"), "url": r.get("href"), "snippet": r.get("body")} for r in raw]
        except Exception as e:  # noqa: BLE001 — biblioteca não oficial, várias exceções possíveis
            raise SearchUnavailable(f"Busca indisponível no momento: {e}") from e

    def _ddgs_videos(self, query: str, n: int) -> list[dict[str, Any]]:
        try:
            from ddgs import DDGS

            with DDGS() as d:
                raw = d.videos(query, region="br-pt", max_results=n)
        except Exception as e:  # noqa: BLE001
            raise SearchUnavailable(f"Busca de vídeos indisponível: {e}") from e
        return [{"title": r.get("title"), "url": r.get("content"), "snippet": r.get("description"),
                 "date": r.get("published"), "source": r.get("publisher"), "duration": r.get("duration"),
                 "image": (r.get("images") or {}).get("medium")} for r in raw]

    async def _searxng(self, query: str, n: int, news: bool) -> list[dict[str, Any]]:
        params = {"q": query, "format": "json", "language": "pt-BR"}
        if news:
            params["categories"] = "news"
        async with web_session() as s:
            async with s.get(self.cfg.searxng_url.rstrip("/") + "/search", params=params,
                             timeout=aiohttp.ClientTimeout(total=self.cfg.fetch_timeout)) as r:
                if r.status != 200:
                    raise SearchUnavailable(f"SearXNG respondeu {r.status}")
                data = await r.json()
        return [{"title": x.get("title"), "url": x.get("url"), "snippet": x.get("content"),
                 "date": x.get("publishedDate")} for x in data.get("results", [])[:n]]

    async def wikipedia(self, query: str, lang: str = "pt") -> dict[str, Any] | None:
        base = f"https://{lang}.wikipedia.org"
        async with web_session() as s:
            async with s.get(f"{base}/w/api.php", params={"action": "opensearch", "search": query, "limit": "1",
                                                          "format": "json"},
                             timeout=aiohttp.ClientTimeout(total=10)) as r:
                data = await r.json(content_type=None)
            if not data or len(data) < 2 or not data[1]:
                return None
            title = data[1][0]
            async with s.get(f"{base}/api/rest_v1/page/summary/{quote(title.replace(' ', '_'))}",
                             timeout=aiohttp.ClientTimeout(total=10)) as r:
                if r.status != 200:
                    return None
                p = await r.json()
        return {"title": p.get("title"), "summary": p.get("extract"), "url": p.get("content_urls", {})
                .get("desktop", {}).get("page"), "image": (p.get("thumbnail") or {}).get("source")}

    async def fetch_text(self, url: str, max_chars: int = 12000) -> dict[str, Any]:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise ValueError("URL inválida.")
        if not await asyncio.to_thread(_is_public_host, u.hostname):
            raise ValueError("Endereço de rede local/privado não é permitido.")
        async with web_session() as s:
            async with s.get(url, timeout=aiohttp.ClientTimeout(total=self.cfg.fetch_timeout)) as r:
                ctype = r.headers.get("Content-Type", "")
                if "html" not in ctype and "text" not in ctype:
                    raise ValueError(f"Tipo de conteúdo não suportado: {ctype}")
                raw = (await r.content.read(2_000_000)).decode(r.charset or "utf-8", "replace")
        text = None
        try:
            import trafilatura  # opcional

            text = trafilatura.extract(raw, include_comments=False, include_tables=False)
        except ImportError:
            pass
        if not text:
            m = re.search(r"<(article|main)[^>]*>(.*?)</\1>", raw, re.S | re.I)
            text = strip_html(m.group(2) if m else raw)
        title_m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
        date_m = re.search(r"(?:article:published_time|datePublished)[\"']?\s*(?:content=|:)\s*[\"']([^\"']+)",
                           raw, re.I)
        return {"url": url, "title": strip_html(title_m.group(1)) if title_m else "",
                "published": date_m.group(1) if date_m else None, "text": text[:max_chars],
                "truncated": len(text) > max_chars}
