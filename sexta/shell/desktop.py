"""Casca desktop: janela pywebview (thread principal), bandeja do sistema e atalho global.

O núcleo asyncio roda em outra thread; a comunicação é feita pelo EventBus (window.mode) e por
`asyncio.run_coroutine_threadsafe`.
"""
from __future__ import annotations

import asyncio
import logging
import sys
import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ..app import SextaApp

log = logging.getLogger(__name__)

COMPACT = (440, 640)
NORMAL = (1360, 860)


class DesktopShell:
    def __init__(self, app: "SextaApp", url: str, start_mode: str = "full") -> None:
        self.app = app
        self.url = url
        self.start_mode = start_mode
        self.window = None
        self.tray = None
        self.mode = "normal"
        self.visible = start_mode != "hidden"
        self._quitting = False
        self._lock = threading.Lock()

    # -------------------------------------------------------------- núcleo
    def _core(self, coro) -> None:
        if self.app.loop:
            asyncio.run_coroutine_threadsafe(coro, self.app.loop)

    def on_window_mode(self, topic: str, data: dict) -> None:
        mode = data.get("mode", "show")
        threading.Thread(target=self.apply_mode, args=(mode,), daemon=True).start()

    def apply_mode(self, mode: str) -> None:
        w = self.window
        if w is None:
            return
        with self._lock:
            self._apply(w, mode)

    def _apply(self, w, mode: str) -> None:
        was_hidden = not self.visible
        try:
            if mode == "show":
                w.show()
                w.restore()
            elif mode == "hide":
                w.hide()
                self.visible = False
            elif mode == "compact":
                if self.mode == "fullscreen":
                    w.toggle_fullscreen()
                w.show()
                w.resize(*COMPACT)
                w.on_top = True
                self._move_bottom_right(*COMPACT)
                self.mode = "compact"
            elif mode in ("normal", "conversation"):
                if self.mode == "fullscreen":
                    w.toggle_fullscreen()
                w.on_top = self.app.settings.ui.always_on_top
                w.resize(*NORMAL)
                w.show()
                self.mode = "normal"
            elif mode == "full":
                w.show()
                if self.mode != "fullscreen":
                    w.toggle_fullscreen()
                    self.mode = "fullscreen"
            elif mode == "toggle_full":
                w.toggle_fullscreen()
                self.mode = "normal" if self.mode == "fullscreen" else "fullscreen"
            elif mode == "pin":
                w.on_top = not w.on_top
            elif mode == "minimize":
                w.minimize()
            elif mode == "quit":
                self.quit()
            if mode in ("show", "compact", "normal", "conversation", "full"):
                self.visible = True
                if was_hidden:     # estava oculta na bandeja: a interface toca a animação de despertar
                    self.app.bus.emit("window.reveal", {"mode": mode})
            self.app.bus.emit("window.state", {"mode": self.mode, "on_top": bool(getattr(w, "on_top", False)),
                                               "visible": self.visible})
        except Exception:  # noqa: BLE001
            log.exception("Falha ao aplicar modo de janela %s", mode)

    def _move_bottom_right(self, w: int, h: int) -> None:
        try:
            import webview

            scr = webview.screens[0]
            self.window.move(scr.width - w - 24, scr.height - h - 64)
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------ bandeja
    def start_tray(self) -> None:
        try:
            import pystray
            from .icon import make_icon
            img = make_icon(64)
        except ImportError:
            log.info("pystray/Pillow ausentes: sem ícone na bandeja.")
            return
        o = self.app.orch

        def mic_label(item):
            return "Desativar microfone" if (o.voice and o.voice.enabled) else "Ativar microfone"

        menu = pystray.Menu(
            pystray.MenuItem("Abrir", lambda: self.apply_mode("show"), default=True),
            pystray.MenuItem("Ativar (escutar)", lambda: self._core(o.activate(source="tray"))),
            pystray.MenuItem(mic_label, lambda: self._core(
                self.app.set_mic(not (o.voice and o.voice.enabled)))),
            pystray.MenuItem("Parar tudo", lambda: self._core(o.stop())),
            pystray.MenuItem("Modo compacto", lambda: self.apply_mode("compact")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", lambda: self.quit()),
        )
        self.tray = pystray.Icon("sexta", img, self.app.settings.assistant.name, menu)
        self.tray.run_detached()

    # ------------------------------------------------------------- atalho
    def start_hotkey(self) -> None:
        if sys.platform != "win32":
            return
        combo = self.app.settings.activation.hotkey.lower().split("+")
        mods = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
        modmask = 0x4000  # MOD_NOREPEAT
        vk = None
        for part in combo:
            if part in mods:
                modmask |= mods[part]
            elif part == "space":
                vk = 0x20
            elif len(part) == 1:
                vk = ord(part.upper())
            elif part.startswith("f") and part[1:].isdigit():
                vk = 0x6F + int(part[1:])
        if vk is None:
            log.warning("Atalho inválido: %s", self.app.settings.activation.hotkey)
            return

        def loop() -> None:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            if not user32.RegisterHotKey(None, 1, modmask, vk):
                log.warning("Não consegui registrar o atalho global (em uso por outro programa?)")
                return
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == 0x0312:  # WM_HOTKEY
                    self._core(self.app.orch.activate(source="hotkey"))

        threading.Thread(target=loop, name="hotkey", daemon=True).start()

    # -------------------------------------------------------------- janela
    def run(self) -> None:
        import webview

        s = self.app.settings
        hidden = self.start_mode == "hidden"
        size = COMPACT if self.start_mode == "compact" else NORMAL
        self.window = webview.create_window(
            s.assistant.name, self.url, width=size[0], height=size[1], min_size=(380, 520),
            frameless=True, easy_drag=False, background_color="#03060B", on_top=s.ui.always_on_top,
            hidden=hidden, fullscreen=self.start_mode == "full_screen", text_select=True)
        self.window.events.closing += self._on_closing
        self.app.bus.subscribe("window.mode", self.on_window_mode)
        self.start_tray()
        self.start_hotkey()
        icon = self._prepare_icon()
        kw = {"icon": str(icon)} if icon else {}
        try:
            webview.start(debug=False, private_mode=False, storage_path=str(s.path("data/webview")), **kw)
        except TypeError:   # pywebview antigo sem o parâmetro icon
            webview.start(debug=False, private_mode=False, storage_path=str(s.path("data/webview")))

    def _prepare_icon(self):
        """Logo próprio na barra de tarefas: ID de aplicativo separado do Python + ícone da janela."""
        icon = None
        try:
            from .icon import save_ico
            icon = save_ico(self.app.settings.path("data/sexta.ico"))
        except Exception:  # noqa: BLE001 — sem Pillow: fica o ícone padrão
            log.info("Ícone indisponível", exc_info=True)
        if sys.platform == "win32":
            try:
                import ctypes
                # Sem isto o Windows agrupa a janela com o pythonw.exe e mostra o ícone do Python.
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SextaFeira.Assistente")
            except Exception:  # noqa: BLE001
                pass
        return icon

    def _on_closing(self) -> bool:
        if self._quitting:
            return True
        threading.Thread(target=self.apply_mode, args=("hide",), daemon=True).start()   # fechar = ocultar na bandeja
        return False

    def quit(self) -> None:
        self._quitting = True
        if self.tray:
            try:
                self.tray.stop()
            except Exception:  # noqa: BLE001
                pass
        if self.window:
            self.window.destroy()
