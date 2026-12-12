"""Agregador de notícias via RSS/Atom.

- Busca feeds em paralelo (limite de concorrência), com cache em memória (TTL) e ETag/Last-Modified.
- Normaliza itens, remove duplicatas (URL e título normalizado), filtra pela janela de tempo.
- Distingue DATA DE PUBLICAÇÃO (do feed) e DATA DO ACONTECIMENTO (só se explícita no texto).
- Classifica por relevância: recência + cobertura por várias fontes + presença de imagem.
- Publica progresso e itens no EventBus para a UI montar os cartões progressivamente.
"""
from __future__ import annotations

import asyncio
import calendar
import datetime as dt
import hashlib
import html
import logging
import re
import time
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any

import aiohttp

from ..config import FeedCfg, NewsCfg
from ..core.events import EventBus
from ..net import web_session

log = logging.getLogger(__name__)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SextaFeira/0.1 (assistente pessoal; leitor RSS)"

CATEGORY_LABELS = {
    "internacional": "Internacional", "nacional": "Nacional", "tecnologia": "Tecnologia",
    "ia": "Inteligência Artificial", "ciencia": "Ciência", "economia": "Economia",
    "entretenimento": "Entretenimento", "geral": "Geral", "mercado": "Mercado", "financas": "Finanças",
    "busca": "Busca",
}

MONTHS = {"janeiro": 1, "fevereiro": 2, "marco": 3, "março": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
          "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}


@dataclass
class NewsItem:
    id: str
    title: str
    link: str
    source: str
    category: str
    published: str | None            # ISO 8601 (UTC) — data de publicação informada pelo feed
    event_date: str | None = None     # data do acontecimento, apenas quando explícita no texto
    summary: str = ""
    image: str | None = None
    relevance: float = 0.0
    sources_count: int = 1
    age_hours: float | None = None
    stale: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def public(self) -> dict[str, Any]:
        d = asdict(self)
        d["category_label"] = CATEGORY_LABELS.get(self.category, self.category.title())
        return d


def strip_html(text: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\s[-–|]\s[^-–|]{2,40}$", "", t)          # remove " - Fonte" (Google Notícias)
    return re.sub(r"[^a-z0-9 ]+", "", t).strip()


def _tokens(t: str) -> set[str]:
    return {w for w in norm_title(t).split() if len(w) > 3}


def similar(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def extract_event_date(text: str, published: dt.datetime | None) -> str | None:
    """Procura uma data explícita (dd/mm[/aaaa] ou 'dd de mês [de aaaa]') diferente da publicação."""
    ref_year = (published or dt.datetime.now(dt.timezone.utc)).year
    cands: list[dt.date] = []
    for d, m, y in re.findall(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text):
        try:
            yy = int(y) + (2000 if y and len(y) == 2 else 0) if y else ref_year
            cands.append(dt.date(yy, int(m), int(d)))
        except ValueError:
            continue
    for d, mname, y in re.findall(r"\b(\d{1,2})\s+de\s+([a-zç]+)(?:\s+de\s+(\d{4}))?", text.lower()):
        m = MONTHS.get(mname)
        if not m:
            continue
        try:
            cands.append(dt.date(int(y) if y else ref_year, m, int(d)))
        except ValueError:
            continue
    if not cands:
        return None
    pub_date = published.date() if published else None
    for c in cands:
        if c != pub_date and (pub_date is None or abs((c - pub_date).days) <= 400):
            return c.isoformat()
    return None


def _entry_datetime(entry: Any) -> dt.datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            try:
                return dt.datetime.fromtimestamp(calendar.timegm(st), tz=dt.timezone.utc)
            except (OverflowError, ValueError):
                continue
    return None


def _upscale(url: str) -> str:
    """Pede a versão grande de miniaturas conhecidas (a notícia em foco ocupa o centro da tela)."""
    url = re.sub(r"(ichef\.bbci\.co\.uk/(?:ace/(?:standard|ws)|news))/\d{2,4}/", r"\1/976/", url)
    return url


def _entry_image(entry: Any) -> str | None:
    """Melhor imagem do item: a maior entre media:content/thumbnail, depois enclosure, depois <img> no corpo."""
    cands: list[tuple[int, str]] = []
    for key, bonus in (("media_content", 1), ("media_thumbnail", 0)):
        for m in entry.get(key) or []:
            url = m.get("url")
            if url and (m.get("medium") in (None, "image") or re.search(r"\.(jpe?g|png|webp|gif)", url, re.I)):
                try:
                    w = int(m.get("width") or 0)
                except ValueError:
                    w = 0
                cands.append((w * 2 + bonus, url))
    if cands:
        return _upscale(max(cands)[1])
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image"):
            return _upscale(link.get("href"))
    raw = entry.get("summary", "") or ""
    for c in entry.get("content") or []:
        raw += c.get("value", "")
    m = re.search(r"<img[^>]+src=[\"']([^\"']+)[\"']", raw, re.I)
    return _upscale(html.unescape(m.group(1))) if m else None


def parse_feed(content: bytes | str, feed: FeedCfg, now: dt.datetime | None = None,
               window_hours: float = 18, per_feed: int = 8) -> list[NewsItem]:
    import feedparser

    now = now or dt.datetime.now(dt.timezone.utc)
    parsed = feedparser.parse(content)
    items: list[NewsItem] = []
    for e in parsed.entries:
        title = strip_html(e.get("title", ""))
        link = e.get("link", "")
        if not title or not link:
            continue
        pub = _entry_datetime(e)
        age = (now - pub).total_seconds() / 3600 if pub else None
        stale = age is not None and age > window_hours
        if age is not None and age < -2:     # data no futuro: feed com fuso errado; trata como desconhecida
            pub, age = None, None
        summary = strip_html(e.get("summary", ""))[:420]
        source = feed.name
        src = e.get("source")
        if isinstance(src, dict) and src.get("title"):
            source = f"{src['title']} (via {feed.name})"
        items.append(NewsItem(
            id=hashlib.sha1(link.encode()).hexdigest()[:12], title=title, link=link, source=source,
            category=feed.category, published=pub.isoformat() if pub else None,
            event_date=extract_event_date(f"{title}. {summary}", pub), summary=summary, image=_entry_image(e),
            age_hours=round(age, 1) if age is not None else None, stale=stale))
    fresh = [i for i in items if not i.stale]
    return fresh[:per_feed]


OG_RE = re.compile(r"<meta[^>]+(?:property|name)=[\"'](?:og:image|twitter:image)[\"'][^>]*>", re.I)
CONTENT_RE = re.compile(r"content=[\"']([^\"']+)[\"']", re.I)


def extract_og_image(page: str) -> str | None:
    for tag in OG_RE.findall(page[:300_000]):
        m = CONTENT_RE.search(tag)
        if m and m.group(1).startswith("http"):
            return html.unescape(m.group(1))
    return None


class NewsAggregator:
    def __init__(self, cfg: NewsCfg, bus: EventBus) -> None:
        self.cfg = cfg
        self.bus = bus
        self._cache: dict[str, tuple[float, list[NewsItem]]] = {}
        self._validators: dict[str, dict[str, str]] = {}
        self._raw: dict[str, bytes] = {}
        self._img_cache: dict[str, str | None] = {}
        self.last_result: list[NewsItem] = []
        self.last_fetch: float = 0.0
        self.errors: dict[str, str] = {}
        # Afinidade com o perfil do usuário (0..1); definida pelo app a partir de [profile]. Reordena o ranking.
        self.affinity: Any = None

    def feeds_for(self, categories: list[str] | None) -> list[FeedCfg]:
        if not categories:
            return list(self.cfg.feeds)
        cats = {c.lower() for c in categories}
        return [f for f in self.cfg.feeds if f.category.lower() in cats]

    async def _fetch_feed(self, session: aiohttp.ClientSession, feed: FeedCfg, now: dt.datetime) -> list[NewsItem]:
        cached = self._cache.get(feed.url)
        if cached and time.time() - cached[0] < self.cfg.cache_minutes * 60:
            return cached[1]
        headers = {"User-Agent": UA, **self._validators.get(feed.url, {})}
        try:
            async with session.get(feed.url, headers=headers, timeout=aiohttp.ClientTimeout(total=12)) as r:
                if r.status == 304 and feed.url in self._raw:
                    body = self._raw[feed.url]
                elif r.status == 200:
                    body = await r.read()
                    self._raw[feed.url] = body
                    v = {}
                    if r.headers.get("ETag"):
                        v["If-None-Match"] = r.headers["ETag"]
                    if r.headers.get("Last-Modified"):
                        v["If-Modified-Since"] = r.headers["Last-Modified"]
                    self._validators[feed.url] = v
                else:
                    raise aiohttp.ClientResponseError(r.request_info, (), status=r.status, message=r.reason or "")
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            self.errors[feed.name] = str(e) or type(e).__name__
            log.warning("Feed %s indisponível: %s", feed.name, e)
            return cached[1] if cached else []
        items = await asyncio.to_thread(parse_feed, body, feed, now, self.cfg.window_hours, self.cfg.per_feed)
        self.errors.pop(feed.name, None)
        self._cache[feed.url] = (time.time(), items)
        return items

    async def _og_image(self, session: aiohttp.ClientSession, url: str) -> str | None:
        if url in self._img_cache:
            return self._img_cache[url]
        img = None
        try:
            async with session.get(url, headers={"User-Agent": UA}, timeout=aiohttp.ClientTimeout(total=8)) as r:
                if r.status == 200 and "html" in r.headers.get("Content-Type", ""):
                    img = extract_og_image((await r.content.read(300_000)).decode("utf-8", "replace"))
        except (aiohttp.ClientError, asyncio.TimeoutError, UnicodeError):
            img = None
        self._img_cache[url] = img
        return img

    @staticmethod
    def rank(items: list[NewsItem]) -> list[NewsItem]:
        # Agrupa por similaridade de título: cobertura por várias fontes = mais relevante.
        groups: list[list[NewsItem]] = []
        for it in items:
            for g in groups:
                if similar(g[0].title, it.title) >= 0.6:
                    g.append(it)
                    break
            else:
                groups.append([it])
        out: list[NewsItem] = []
        for g in groups:
            best = max(g, key=lambda i: (bool(i.image), len(i.summary)))
            best.sources_count = len({i.source for i in g})
            if len(g) > 1:
                best.extra["also"] = sorted({i.source for i in g if i is not best})[:4]
            age = best.age_hours if best.age_hours is not None else 24
            recency = max(0.0, 1.0 - age / 24)
            best.relevance = round(min(1.0, 0.45 * recency + 0.35 * min(1, (best.sources_count - 1) / 2)
                                       + 0.1 * bool(best.image) + 0.1 * bool(best.summary)), 2)
            if best.published is None:
                best.relevance = round(best.relevance * 0.5, 2)
            out.append(best)
        return sorted(out, key=lambda i: (-i.relevance, i.age_hours if i.age_hours is not None else 999))

    def personalize(self, items: list[NewsItem]) -> list[NewsItem]:
        if not self.affinity:
            return items
        for i in items:
            a = float(self.affinity(i) or 0)
            if a:
                i.extra["afinidade"] = round(a, 2)
                i.relevance = round(min(1.0, i.relevance + 0.3 * a), 2)
        return sorted(items, key=lambda i: (-i.relevance, i.age_hours if i.age_hours is not None else 999))

    async def collect(self, categories: list[str] | None = None, *, emit: bool = True,
                      session: aiohttp.ClientSession | None = None, store: bool = True) -> list[NewsItem]:
        feeds = self.feeds_for(categories)
        now = dt.datetime.now(dt.timezone.utc)
        own = session is None
        session = session or web_session()
        sem = asyncio.Semaphore(max(1, self.cfg.concurrency))
        seen_links: set[str] = set()
        seen_titles: set[str] = set()
        collected: list[NewsItem] = []
        try:
            if emit:
                await self.bus.publish("news.progress", {"stage": "start", "feeds": len(feeds)})

            async def one(feed: FeedCfg) -> None:
                async with sem:
                    items = await self._fetch_feed(session, feed, now)
                fresh = []
                for it in items:
                    nt = norm_title(it.title)
                    if it.link in seen_links or nt in seen_titles:
                        continue
                    seen_links.add(it.link)
                    seen_titles.add(nt)
                    collected.append(it)
                    fresh.append(it)
                if emit:
                    await self.bus.publish("news.progress", {"stage": "feed", "feed": feed.name, "count": len(fresh),
                                                             "error": self.errors.get(feed.name)})
                    for it in fresh[:3]:
                        await self.bus.publish("news.item", it.public())

            await asyncio.gather(*(one(f) for f in feeds))
            ranked = self.personalize(self.rank(collected))[: self.cfg.max_items]
            if self.cfg.fetch_images:
                missing = [i for i in ranked[:18] if not i.image and "news.google.com" not in i.link]

                async def img(i: NewsItem) -> None:
                    async with sem:
                        i.image = await self._og_image(session, i.link)
                    if i.image and emit:
                        await self.bus.publish("news.update", {"id": i.id, "image": i.image})

                await asyncio.gather(*(img(i) for i in missing))
        finally:
            if own:
                await session.close()
        if store:
            self.last_result = ranked
            self.last_fetch = time.time()
        if emit:
            await self.bus.publish("news.done", {"items": [i.public() for i in ranked], "errors": self.errors,
                                                 "fetched_at": dt.datetime.now().astimezone().isoformat()})
        return ranked


GNEWS_SEARCH = "https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419"


def matches(item: NewsItem, query: str) -> bool:
    q = _tokens(query) or {w for w in norm_title(query).split() if len(w) > 1}
    if not q:
        return False
    text = _tokens(f"{item.title} {item.summary}") | set(norm_title(f"{item.title} {item.summary}").split())
    return len(q & text) >= max(1, (len(q) + 1) // 2)


async def search_topic(agg: NewsAggregator, query: str, hours: float = 72, limit: int = 10,
                       session: aiohttp.ClientSession | None = None) -> list[NewsItem]:
    """Notícias sobre um ASSUNTO: Google Notícias (busca RSS, com data) + o que já está no cache dos feeds.

    Mantém a distinção entre data de publicação e data do fato; ordena por relevância e recência.
    """
    from urllib.parse import quote_plus

    days = max(1, int(round(hours / 24)))
    feed = FeedCfg(name="Google Notícias", url=GNEWS_SEARCH.format(q=quote_plus(f"{query} when:{days}d")),
                   category="busca")
    now = dt.datetime.now(dt.timezone.utc)
    own = session is None
    session = session or web_session()
    items: list[NewsItem] = []
    try:
        try:
            async with session.get(feed.url, headers={"User-Agent": UA}, timeout=aiohttp.ClientTimeout(total=12)) as r:
                if r.status == 200:
                    body = await r.read()
                    items = await asyncio.to_thread(parse_feed, body, feed, now, hours, limit * 3)
                else:
                    agg.errors[feed.name] = f"HTTP {r.status}"
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            agg.errors[feed.name] = str(e) or type(e).__name__
    finally:
        if own:
            await session.close()
    pool = list(agg.last_result) + [i for _, lst in agg._cache.values() for i in lst]
    seen = {norm_title(i.title) for i in items}
    for it in pool:
        nt = norm_title(it.title)
        if nt not in seen and matches(it, query) and (it.age_hours is None or it.age_hours <= hours):
            seen.add(nt)
            items.append(it)
    return NewsAggregator.rank(items)[:limit]
