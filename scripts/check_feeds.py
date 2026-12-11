"""Verifica a saúde dos feeds RSS configurados (status, itens recentes, datas). Uso: python scripts/check_feeds.py"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sexta.config import load_settings  # noqa: E402
from sexta.core.events import EventBus  # noqa: E402
from sexta.news.aggregator import NewsAggregator  # noqa: E402


async def main() -> None:
    s = load_settings()
    agg = NewsAggregator(s.news, EventBus())
    agg.cfg.fetch_images = False
    import aiohttp

    async with aiohttp.ClientSession() as session:
        for f in s.news.feeds:
            items = await agg._fetch_feed(session, f, __import__("datetime").datetime.now(__import__("datetime").timezone.utc))
            err = agg.errors.get(f.name)
            mark = "✗" if err else ("!" if not items else "✓")
            print(f"{mark} [{f.category:14}] {f.name:34} {len(items):2d} recentes  {err or ''}")
            for it in items[:2]:
                print(f"      · {it.published or 'sem data'} — {it.title[:90]}")


if __name__ == "__main__":
    asyncio.run(main())
