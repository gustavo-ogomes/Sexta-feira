"""Teste ao vivo do briefing com notícias REAIS (feeds de config/default.toml + config/user.toml).

O que faz:
  1. Coleta as notícias reais agora (mesmo código que o assistente usa) e mede cada feed.
  2. Confere cada imagem: baixa o começo do arquivo e verifica se é mesmo uma imagem (tipo e tamanho).
  3. Abre a interface e pede "me conte as notícias": a notícia narrada vai ao centro, as anteriores às laterais.
  4. Com Playwright instalado, salva capturas em medias/noticias_reais_*.png; sem ele, abre o navegador para
     você acompanhar.
  5. Grava o relatório em reports/noticias_reais_AAAA-MM-DD.md.

Uso (na raiz do projeto, com o ambiente ativado):
    python scripts/news_live_test.py              # com a voz configurada
    python scripts/news_live_test.py --mudo       # sem áudio (só a tela)
    pip install playwright && playwright install chromium   # opcional, para as capturas automáticas

Não altera sua memória nem seu cérebro: usa uma pasta temporária. Nada é enviado a lugar nenhum além dos
próprios sites de notícias (leitura de RSS e das imagens).
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import os
import sys
import tempfile
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sexta.app import Options, SextaApp  # noqa: E402
from sexta.config import load_settings  # noqa: E402
from sexta.net import web_session  # noqa: E402

MEDIAS = ROOT / "medias"
REPORTS = ROOT / "reports"


async def check_image(session, url: str) -> tuple[bool, str]:
    if not url:
        return False, "sem imagem"
    if url.startswith("data:"):
        return True, "embutida"
    try:
        import aiohttp
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as r:
            head = await r.content.read(2048)
            ctype = r.headers.get("Content-Type", "")
            size = r.headers.get("Content-Length", "?")
            ok = r.status == 200 and (ctype.startswith("image/") or head[:4] in (b"\xff\xd8\xff\xe0", b"\x89PNG")
                                      or head[:3] == b"\xff\xd8\xff" or head[8:12] == b"WEBP")
            return ok, f"HTTP {r.status} · {ctype or '?'} · {size} bytes"
    except Exception as e:   # noqa: BLE001 — relatório: registra qualquer falha de rede
        return False, f"{type(e).__name__}: {e}"[:120]


async def shots(url: str, app: SextaApp, stamp: str, out: list[Path]) -> None:
    """Capturas automáticas durante o briefing (se Playwright estiver instalado)."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        exe = os.environ.get("SEXTA_CHROMIUM")   # opcional: navegador já instalado em outro caminho
        browser = await p.chromium.launch(executable_path=exe) if exe else await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        await page.goto(url)
        await asyncio.sleep(4)
        await app.orch.handle_text("me conte as notícias")
        task = app.orch._task or asyncio.create_task(asyncio.sleep(0))
        seen = -1
        t0 = time.time()
        while time.time() - t0 < 240 and not task.done():
            idx = await page.evaluate("document.querySelectorAll('#briefing .gwin.docked').length")
            if idx != seen and await page.evaluate("!!document.querySelector('#briefing .gwin.focus')"):
                seen = idx
                await asyncio.sleep(1.6)   # deixa a transição terminar
                path = MEDIAS / f"noticias_reais_{stamp}_{idx + 1:02d}.png"
                await page.screenshot(path=str(path))
                out.append(path)
            await asyncio.sleep(0.4)
        await task
        await asyncio.sleep(2)
        path = MEDIAS / f"noticias_reais_{stamp}_fim.png"
        await page.screenshot(path=str(path))
        out.append(path)
        await browser.close()


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mudo", action="store_true", help="sem áudio")
    ap.add_argument("--quantidade", type=int, default=5, help="notícias no briefing (1–8)")
    ap.add_argument("--sem-capturas", action="store_true", help="não usar Playwright; abre o navegador")
    a = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="sexta_news_"))
    s = load_settings(ROOT)
    s.memory.db_path = str(tmp / "memoria.db")
    s.obsidian.brain_path = str(tmp / "cerebro")
    s.obsidian.index_path = str(tmp / "indice.db")
    s.ui.port = 0
    if a.mudo:
        s.tts.provider, s.tts.fallback = "null", []

    app = SextaApp(s, Options(voice=False, prefetch=False, telemetry=False))
    await app.start()
    news = app.services["news"]
    lines = [f"# Teste ao vivo de notícias — {dt.datetime.now():%Y-%m-%d %H:%M}", ""]
    try:
        t0 = time.time()
        items = await news.collect(None, emit=False)
        took = time.time() - t0
        feeds = news.feeds_for(None)
        ok_feeds = [f.name for f in feeds if f.name not in news.errors]
        print(f"Feeds: {len(ok_feeds)}/{len(feeds)} responderam · {len(items)} notícias · {took:.1f} s")
        lines += [f"**Feeds:** {len(ok_feeds)}/{len(feeds)} responderam · **notícias:** {len(items)} · "
                  f"**tempo de coleta:** {took:.1f} s", ""]
        if news.errors:
            lines += ["## Feeds com falha", ""] + [f"- {k}: `{v[:140]}`" for k, v in news.errors.items()] + [""]
        if not items:
            print("Nenhuma notícia: verifique a conexão (veja os erros acima).")
            lines.append("Nenhuma notícia obtida.")
            return 1

        top = items[:max(1, min(8, a.quantidade))]
        lines += ["## Notícias do briefing", "", "| # | Fonte | Manchete | Publicado | Imagem |", "|---|---|---|---|---|"]
        good = 0
        async with web_session() as sess:
            for n, it in enumerate(top, 1):
                ok, info = await check_image(sess, it.image or "")
                good += ok
                print(f" {n}. [{it.source}] {it.title[:80]}\n    imagem: {'OK' if ok else 'FALHA'} — {info}")
                title = it.title.replace("|", "/")
                lines.append(f"| {n} | {it.source} | [{title}]({it.link}) | {it.published[:16]} | "
                             f"{'✔' if ok else '✘'} {info} |")
        lines += ["", f"**Imagens válidas:** {good}/{len(top)}", ""]
        news.last_result = items
        news.last_fetch = time.time()

        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M")
        captured: list[Path] = []
        use_pw = not a.sem_capturas
        if use_pw:
            try:
                import playwright  # noqa: F401
            except ImportError:
                use_pw = False
                print("Playwright não instalado: abrindo o navegador (capturas manuais).")
        if use_pw:
            MEDIAS.mkdir(exist_ok=True)
            await shots(app.server.url, app, stamp, captured)
            lines += ["## Capturas", ""] + [f"![{p.stem}](../medias/{p.name})" for p in captured]
            print("Capturas:", *[str(p.relative_to(ROOT)) for p in captured], sep="\n  ")
        else:
            webbrowser.open(app.server.url)
            await asyncio.sleep(4)
            await app.orch.handle_text("me conte as notícias")
            if app.orch._task:
                await app.orch._task
            await asyncio.sleep(3)
        return 0
    finally:
        REPORTS.mkdir(exist_ok=True)
        rep = REPORTS / f"noticias_reais_{dt.date.today():%Y-%m-%d}.md"
        rep.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("Relatório:", rep.relative_to(ROOT))
        await app.shutdown()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
