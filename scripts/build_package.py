"""Empacota o código distribuível da Sexta-Feira em um ZIP local."""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from installer import PACKAGE_NAME, SRC, app_files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=SRC.parent / "Pacotes" / PACKAGE_NAME)
    output = parser.parse_args().output.resolve()
    if output.is_relative_to(SRC):
        parser.error("Grave o pacote fora da pasta do código.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="sexta-empacotar-", dir=output.parent) as staging:
        package = Path(staging) / output.name
        with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for relative in app_files(SRC):
                archive.write(SRC / relative, relative.as_posix())
        package.replace(output)
    print(f"Pacote local: {output}")


if __name__ == "__main__":
    main()
