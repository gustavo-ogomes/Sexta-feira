"""Funções Win32 via ctypes (sem dependências). Em outras plataformas, levantam NotSupported."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

IS_WIN = sys.platform == "win32"


class NotSupported(RuntimeError):
    pass


# Teclas virtuais de mídia
VK = {
    "play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2,
    "volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD,
}


def press_vk(code: int, times: int = 1) -> None:
    if not IS_WIN:
        raise NotSupported("Teclas de mídia só no Windows.")
    import ctypes

    user32 = ctypes.windll.user32
    KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP = 0x1, 0x2
    for _ in range(max(1, times)):
        user32.keybd_event(code, 0, KEYEVENTF_EXTENDEDKEY, 0)
        user32.keybd_event(code, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)


def open_target(target: str) -> None:
    """Abre arquivo, atalho, pasta, URL ou URI registrada (spotify:, ms-settings:)."""
    if IS_WIN:
        os.startfile(target)  # type: ignore[attr-defined]  # noqa: S606 — alvo validado pelo chamador
    elif sys.platform == "darwin":
        subprocess.Popen(["open", target])  # noqa: S603,S607
    else:
        subprocess.Popen(["xdg-open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # noqa: S603,S607


def close_windows_of_pid(pid: int) -> int:
    """Envia WM_CLOSE para as janelas visíveis do processo (fechamento gracioso). Retorna quantas."""
    if not IS_WIN:
        raise NotSupported
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    WM_CLOSE = 0x0010
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _enum(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            wpid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
            if wpid.value == pid:
                found.append(hwnd)
        return True

    user32.EnumWindows(_enum, 0)
    for hwnd in found:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    return len(found)


def foreground_process_name() -> str:
    if not IS_WIN:
        raise NotSupported
    import ctypes
    from ctypes import wintypes

    import psutil

    hwnd = ctypes.windll.user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return psutil.Process(pid.value).name()


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def set_autostart(name: str, command: str | None) -> None:
    """command=None remove. Usa HKCU (sem privilégios de administrador)."""
    if not IS_WIN:
        raise NotSupported
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if command is None:
            try:
                winreg.DeleteValue(k, name)
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, command)


def get_autostart(name: str) -> str | None:
    if not IS_WIN:
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, name)[0]
    except FileNotFoundError:
        return None


def start_menu_dirs() -> list[Path]:
    dirs = []
    for env in ("APPDATA", "PROGRAMDATA"):
        base = os.environ.get(env)
        if base:
            dirs.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return [d for d in dirs if d.exists()]


# ------------------------------------------------------------------ janelas
SW = {"minimize": 6, "maximize": 3, "restore": 9}


def list_windows() -> list[dict]:
    """Janelas de aplicativo visíveis (ordem Z, de cima para baixo), exceto as do próprio assistente."""
    if not IS_WIN:
        raise NotSupported("Controle de janelas só no Windows.")
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    dwm = ctypes.windll.dwmapi
    me = os.getpid()
    out: list[dict] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _enum(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):   # 4 = GW_OWNER (diálogos/popups)
            return True
        cloaked = wintypes.DWORD()
        dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))  # 14 = DWMWA_CLOAKED
        if cloaked.value:
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != me and buf.value not in ("Program Manager",):
            out.append({"hwnd": int(hwnd), "pid": int(pid.value), "title": buf.value,
                        "minimized": bool(user32.IsIconic(hwnd))})
        return True

    user32.EnumWindows(_enum, 0)
    return out


def window_action(hwnd: int, action: str) -> None:
    if not IS_WIN:
        raise NotSupported
    import ctypes

    user32 = ctypes.windll.user32
    if action == "focus":
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW["restore"])
        # Truque documentado: um toque em ALT libera SetForegroundWindow para o processo atual.
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        user32.SetForegroundWindow(hwnd)
    else:
        user32.ShowWindow(hwnd, SW[action])


def show_desktop() -> None:
    """Win+D (alterna mostrar a área de trabalho)."""
    if not IS_WIN:
        raise NotSupported
    import ctypes

    user32 = ctypes.windll.user32
    user32.keybd_event(0x5B, 0, 0, 0)
    user32.keybd_event(0x44, 0, 0, 0)
    user32.keybd_event(0x44, 0, 2, 0)
    user32.keybd_event(0x5B, 0, 2, 0)


def hotkey(*vks: int) -> None:
    """Pressiona uma combinação (ex.: Win+Shift+S) com keybd_event."""
    if not IS_WIN:
        raise NotSupported
    import ctypes

    user32 = ctypes.windll.user32
    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, 2, 0)


_ES_CONTINUOUS, _ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def keep_awake(on: bool) -> bool:
    """Impede (on=True) ou volta a permitir a suspensão automática do sistema por ociosidade.
    Não altera configurações de energia: é um pedido temporário do processo (SetThreadExecutionState),
    desfeito ao chamar com False ou ao encerrar o aplicativo. A tela pode desligar normalmente."""
    if not IS_WIN:
        return False
    import ctypes

    flags = _ES_CONTINUOUS | (_ES_SYSTEM_REQUIRED if on else 0)
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))
