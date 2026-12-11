@echo off
REM Desinstalador da SEXTA-FEIRA - remove atalhos e o programa; pergunta antes de apagar a memoria.
cd /d "%~dp0"
title Desinstalar SEXTA-FEIRA
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
if not exist ".venv\Scripts\python.exe" (
  echo Esta pasta nao parece uma instalacao da SEXTA-FEIRA.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "scripts\uninstall.py"
pause
