"""Ponto de entrada: python -m sexta [--browser | --no-window] [--standby] [--no-voice] [--port N].

--standby: inicia oculta (só o ícone na bandeja); o painel abre com "Sexta-feira, hora de trabalhar",
o atalho de teclado, o ícone da bandeja ou o atalho do Menu Iniciar.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import threading
import webbrowser

from .app import Options, SextaApp
from .config import load_settings

log = logging.getLogger("sexta")


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="sexta", description="Assistente pessoal SEXTA-FEIRA")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--browser", action="store_true", help="abre a interface no navegador padrão (sem pywebview)")
    g.add_argument("--no-window", action="store_true", help="só o servidor (desenvolvimento/testes)")
    p.add_argument("--standby", action="store_true", help="inicia oculto na bandeja, aguardando a ativação")
    p.add_argument("--compact", action="store_true", help="inicia no modo compacto")
    p.add_argument("--no-voice", action="store_true", help="desativa microfone/wake word")
    p.add_argument("--no-prefetch", action="store_true", help="não pré-carrega notícias")
    p.add_argument("--port", type=int, default=None)
    return p.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    settings = load_settings()
    # Instância única: já está rodando (ex.: em segundo plano desde o login)? Só pede para mostrar o painel.
    from .shell import instance

    if not args.no_window and instance.signal(settings.path("data/instance.json"), "ping" if args.standby else "show"):
        return
    if args.port is not None:
        settings.ui.port = args.port
    app = SextaApp(settings, Options(voice=not args.no_voice, prefetch=not args.no_prefetch))

    if args.browser or args.no_window:
        async def run() -> None:
            await app.start()
            print(f"\n  {settings.assistant.name} pronta: {app.server.url}\n", flush=True)
            if args.browser:
                webbrowser.open(app.server.url)
            try:
                await asyncio.Event().wait()
            finally:
                await app.shutdown()

        try:
            asyncio.run(run())
        except KeyboardInterrupt:
            pass
        return

    # Modo desktop: núcleo asyncio em thread separada; pywebview na thread principal.
    loop = asyncio.new_event_loop()
    started = threading.Event()

    def core() -> None:
        asyncio.set_event_loop(loop)
        loop.run_until_complete(app.start())
        started.set()
        loop.run_forever()

    threading.Thread(target=core, name="sexta-core", daemon=True).start()
    if not started.wait(30):
        raise SystemExit("O núcleo não iniciou em 30 s (veja data/logs/sexta.log).")
    try:
        from .shell.desktop import DesktopShell
    except ImportError as e:  # pragma: no cover
        raise SystemExit(f"Dependência da interface ausente: {e}") from e
    mode = "hidden" if args.standby else ("compact" if args.compact else settings.ui.start_mode)
    try:
        DesktopShell(app, app.server.url, mode).run()
    except ImportError:
        log.warning("pywebview indisponível; abrindo no navegador.")
        webbrowser.open(app.server.url)
        threading.Event().wait()
    finally:
        fut = asyncio.run_coroutine_threadsafe(app.shutdown(), loop)
        try:
            fut.result(5)
        except Exception:  # noqa: BLE001
            pass
        loop.call_soon_threadsafe(loop.stop)


if __name__ == "__main__":
    main()
