"""Atalhos do Windows da própria SEXTA-FEIRA: Menu Iniciar, Área de Trabalho e Inicialização (segundo plano).

Só cria/remove os arquivos .lnk DELA (nome fixo "SEXTA-FEIRA*.lnk"); não toca em nenhum outro atalho,
não usa o Registro e não exige administrador. O atalho de Inicialização abre a Sexta oculta, na bandeja
(`--standby`), esperando "Sexta-feira, hora de trabalhar".

Uso pelo instalador:  python -m sexta.shell.autostart install [--desktop] [--no-startup] [--keep]
                      python -m sexta.shell.autostart remove
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

NAME = "SEXTA-FEIRA"
ROOT = Path(__file__).resolve().parents[2]


def _programs() -> Path:
    return Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def startup_dir() -> Path:
    return _programs() / "Startup"


def startup_link() -> Path:
    return startup_dir() / f"{NAME}.lnk"


def start_menu_link() -> Path:
    return _programs() / f"{NAME}.lnk"


def uninstall_link() -> Path:
    return _programs() / f"Desinstalar {NAME}.lnk"


def desktop_link() -> Path:
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / f"{NAME}.lnk"


def pythonw(root: Path = ROOT) -> Path:
    venv = root / ".venv" / "Scripts" / "pythonw.exe"
    if venv.is_file():
        return venv
    return Path(sys.executable).with_name("pythonw.exe")


def _ps_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def create_shortcut(lnk: Path, target: Path, args: str, workdir: Path, icon: Path | None, desc: str) -> None:
    lnk.parent.mkdir(parents=True, exist_ok=True)
    try:
        import win32com.client

        shell = win32com.client.Dispatch("WScript.Shell")
        sc = shell.CreateShortCut(str(lnk))
        sc.TargetPath, sc.Arguments, sc.WorkingDirectory, sc.Description = str(target), args, str(workdir), desc
        if icon and icon.is_file():
            sc.IconLocation = str(icon)
        sc.save()
        return
    except ImportError:
        pass
    # Sem pywin32: o mesmo objeto COM via PowerShell -Command (não altera política de execução nem nada do sistema).
    cmd = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({_ps_quote(str(lnk))});"
           f"$s.TargetPath={_ps_quote(str(target))};$s.Arguments={_ps_quote(args)};"
           f"$s.WorkingDirectory={_ps_quote(str(workdir))};$s.Description={_ps_quote(desc)};"
           + (f"$s.IconLocation={_ps_quote(str(icon))};" if icon and icon.is_file() else "") + "$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _icon(root: Path) -> Path | None:
    try:
        from .icon import save_ico

        return save_ico(root / "data" / "sexta.ico")
    except Exception:  # noqa: BLE001 — sem Pillow: atalho com o ícone do Python
        return None


def is_enabled() -> bool:
    return sys.platform == "win32" and startup_link().is_file()


def set_enabled(enabled: bool, root: Path = ROOT) -> bool:
    """Liga/desliga "iniciar com o Windows" (só o atalho próprio na pasta Inicialização)."""
    if sys.platform != "win32":
        return False
    lnk = startup_link()
    try:
        if enabled:
            create_shortcut(lnk, pythonw(root), f'"{root / "run_sexta.pyw"}" --standby', root, _icon(root),
                            "SEXTA-FEIRA em segundo plano")
        elif lnk.is_file():
            lnk.unlink()
        return True
    except Exception:  # noqa: BLE001
        log.exception("Falha ao alterar a inicialização com o Windows")
        return False


def install(root: Path = ROOT, desktop: bool = False, startup: bool = True) -> list[Path]:
    made: list[Path] = []
    ico = _icon(root)
    pyw = pythonw(root)
    create_shortcut(start_menu_link(), pyw, f'"{root / "run_sexta.pyw"}"', root, ico, "Assistente pessoal SEXTA-FEIRA")
    made.append(start_menu_link())
    unin = root / "DESINSTALAR.bat"
    if unin.is_file():
        create_shortcut(uninstall_link(), unin, "", root, ico, "Remove a SEXTA-FEIRA deste computador")
        made.append(uninstall_link())
    if desktop:
        create_shortcut(desktop_link(), pyw, f'"{root / "run_sexta.pyw"}"', root, ico, "Assistente pessoal SEXTA-FEIRA")
        made.append(desktop_link())
    if startup and set_enabled(True, root):
        made.append(startup_link())
    return made


def remove() -> list[Path]:
    gone = []
    for lnk in (start_menu_link(), uninstall_link(), desktop_link(), startup_link()):
        if lnk.is_file():
            lnk.unlink()
            gone.append(lnk)
    return gone


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if sys.platform != "win32":
        print("Somente no Windows.")
        return 1
    if argv[:1] == ["remove"]:
        for p in remove():
            print(f"  removido: {p}")
        return 0
    if argv[:1] == ["install"]:
        if "--keep" in argv:       # atualização: recria só o que já existia (ícone novo), sem mudar escolhas
            desktop, startup = desktop_link().is_file(), startup_link().is_file()
        else:
            desktop, startup = "--desktop" in argv, "--no-startup" not in argv
        for p in install(ROOT, desktop=desktop, startup=startup):
            print(f"  atalho: {p}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
