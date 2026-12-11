@echo off
REM Instalação do SEXTA-FEIRA no Windows (sem privilégios de administrador).
cd /d "%~dp0\.."
where python >nul 2>nul || (echo Python 3.11+ nao encontrado. Instale em https://www.python.org/downloads/ && pause && exit /b 1)
if not exist .venv (python -m venv .venv)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || (echo Falha ao instalar dependencias. && pause && exit /b 1)
python scripts\download_models.py vosk kokoro
echo.
python scripts\doctor.py
echo.
echo Instalado. Opcional: instale o Ollama (https://ollama.com) e rode:  ollama pull qwen3:8b
echo Para iniciar: scripts\run_windows.bat
pause
