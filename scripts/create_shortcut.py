"""Cria um atalho "SEXTA-FEIRA" no Menu Iniciar (e, com --desktop, na Área de Trabalho). Só Windows.

Cria apenas o(s) arquivo(s) .lnk novos e o ícone em data/; não altera nenhum outro arquivo.
Para remover: apague o atalho normalmente (Menu Iniciar → botão direito → Abrir local do arquivo).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    if sys.platform != "win32":
        print("Somente no Windows.")
        return 1
    import win32com.client

    from sexta.shell.icon import save_ico

    ico = save_ico(ROOT / "data" / "sexta.ico")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    targets = [Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/SEXTA-FEIRA.lnk"]
    if "--desktop" in sys.argv:
        shell = win32com.client.Dispatch("WScript.Shell")
        targets.append(Path(shell.SpecialFolders("Desktop")) / "SEXTA-FEIRA.lnk")
    shell = win32com.client.Dispatch("WScript.Shell")
    for lnk in targets:
        if lnk.exists():
            print(f"Já existe (mantido sem alterações): {lnk}")
            continue
        sc = shell.CreateShortCut(str(lnk))
        sc.TargetPath = str(pythonw)
        sc.Arguments = f'"{ROOT / "run_sexta.pyw"}"'
        sc.WorkingDirectory = str(ROOT)
        sc.IconLocation = str(ico)
        sc.Description = "Assistente pessoal SEXTA-FEIRA"
        sc.save()
        print(f"Atalho criado: {lnk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
