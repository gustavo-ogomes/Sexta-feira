"""Desinstalador da SEXTA-FEIRA (chamado pelo DESINSTALAR.bat da pasta instalada).

Remove os atalhos dela e os arquivos do programa. Pergunta à parte se a memória/conversas/configurações (data\\,
config\\user.toml, .env) devem ser apagadas — o padrão é MANTER. Só age numa pasta criada pelo instalador
(arquivo .sexta-install), nunca em outra. Não desinstala o Ollama (isso é feito em Configurações → Aplicativos).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
KEEP = {"data", ".env", "user.toml"}


def ask(q: str, default: bool) -> bool:
    try:
        ans = input(f"  {q} {'[S/n]' if default else '[s/N]'} ").strip().lower()
    except EOFError:
        return default
    return default if not ans else ans.startswith(("s", "y"))


def plan(root: Path, keep_data: bool) -> list[Path]:
    """Itens a apagar agora (o .venv fica para o fim, pois o Python em uso está nele)."""
    out = []
    for p in root.iterdir():
        if p.name in (".venv", "DESINSTALAR.bat"):   # removidos no fim (em uso neste momento)
            continue
        if keep_data and p.name in ("data", ".env"):
            continue
        if keep_data and p.name == "config":
            out += [c for c in p.iterdir() if c.name != "user.toml"]
            continue
        out.append(p)
    return out


def main() -> int:
    if not (ROOT / ".sexta-install").exists():
        print(f"  Esta pasta não é uma instalação da SEXTA-FEIRA feita pelo instalador: {ROOT}")
        print("  Nada foi removido.")
        return 1
    print("=" * 60)
    print("  Desinstalar a SEXTA-FEIRA")
    print(f"  Pasta: {ROOT}")
    print("=" * 60)
    if not ask("Remover a SEXTA-FEIRA deste computador?", default=False):
        print("  Cancelado. Nada foi alterado.")
        return 0
    keep = not ask("Apagar TAMBÉM a memória, conversas e configurações (data, user.toml, .env)?", default=False)
    from scripts.installer import stop_running
    from sexta.shell import autostart

    stop_running(ROOT)
    for p in autostart.remove():
        print(f"  atalho removido: {p}")
    for p in plan(ROOT, keep):
        try:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        except OSError as e:
            print(f"  não consegui remover {p}: {e}")
    # O .venv (com o Python em execução) e a pasta vazia são removidos logo após este processo terminar.
    if sys.platform == "win32":
        bat = Path(tempfile.gettempdir()) / "sexta_desinstalar_fim.bat"
        tail = "" if keep else f'rmdir "{ROOT}" 2>nul\r\n'
        bat.write_text(f'@echo off\r\ntimeout /t 3 /nobreak >nul\r\nrmdir /s /q "{ROOT / ".venv"}"\r\n'
                       f'del /q "{ROOT / "DESINSTALAR.bat"}" 2>nul\r\n{tail}'
                       f'del "%~f0"\r\n', encoding="oem", errors="replace")
        subprocess.Popen(["cmd", "/c", str(bat)], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                         close_fds=True)
    print("\n  SEXTA-FEIRA removida." + (f" Sua memória e configurações ficaram em: {ROOT}" if keep else ""))
    print("  O Ollama continua instalado; para removê-lo: Configurações do Windows → Aplicativos → Ollama.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
