"""Inicializador sem console (Windows): pythonw run_sexta.pyw [--standby]."""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from sexta.__main__ import main  # noqa: E402

main()
