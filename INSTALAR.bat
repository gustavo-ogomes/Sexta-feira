@echo off
setlocal EnableExtensions EnableDelayedExpansion
REM ============================================================================
REM  Instalador da SEXTA-FEIRA - duplo clique para instalar ou atualizar.
REM  Sem administrador. Use o ZIP da versao mais recente publicado no GitHub.
REM  Em D:\Sexta-Feira, os atalhos da pasta principal usam o pacote local.
REM ============================================================================
cd /d "%~dp0"
title Instalador SEXTA-FEIRA
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
set "PYEXE="

echo.
echo  ==========================================================
echo    SEXTA-FEIRA - instalador
echo  ==========================================================
echo.
echo  Procurando o Python 3.11, 3.12 ou 3.13...

REM Cada candidato e TESTADO de verdade (roda e tem versao 3.11-3.13) antes de ser usado.
REM 1) Pastas padrao de instalacao do python.org
for %%V in (313 312 311) do (
  if not defined PYEXE if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" call :try "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
  if not defined PYEXE if exist "%ProgramFiles%\Python%%V\python.exe" call :try "%ProgramFiles%\Python%%V\python.exe"
)

REM 2) Inicializador "py": so pergunta o caminho REAL do python.exe e usa esse caminho
if not defined PYEXE (
  for %%V in (3.13 3.12 3.11) do (
    if not defined PYEXE (
      for /f "usebackq delims=" %%P in (`py -%%V -c "import sys; print(sys.executable)" 2^>nul`) do (
        if not defined PYEXE call :try "%%P"
      )
    )
  )
)

REM 3) "python" no PATH, ignorando o atalho falso da Microsoft Store (WindowsApps)
if not defined PYEXE (
  for /f "delims=" %%P in ('where python 2^>nul') do (
    if not defined PYEXE (
      echo %%P | find /i "WindowsApps" >nul
      if errorlevel 1 call :try "%%P"
    )
  )
)

REM 4) Nenhum encontrado: baixa o instalador OFICIAL do python.org e instala so para este usuario
if not defined PYEXE (
  echo  Python nao encontrado. Vou baixar o Python 3.12 oficial de python.org - cerca de 25 MB.
  set "PYSETUP=%TEMP%\python-3.12.10-amd64.exe"
  curl.exe -L --fail -o "!PYSETUP!" "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
  if errorlevel 1 (
    echo  Falha ao baixar o Python. Verifique a internet ou instale manualmente em https://www.python.org/downloads/
    pause
    exit /b 1
  )
  echo  Instalando o Python 3.12 so para o seu usuario - sem administrador...
  "!PYSETUP!" /quiet InstallAllUsers=0 PrependPath=0 Include_launcher=1 InstallLauncherAllUsers=0 Include_test=0
  del "!PYSETUP!" >nul 2>nul
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" call :try "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)

if not defined PYEXE (
  echo  Nao consegui encontrar nem instalar o Python. Instale o Python 3.12 em https://www.python.org/downloads/
  pause
  exit /b 1
)

echo  Usando: "%PYEXE%"
echo.
"%PYEXE%" "%~dp0scripts\installer.py" %*
set "CODE=%ERRORLEVEL%"
echo.
if not "%CODE%"=="0" echo  A instalacao terminou com erro. Tire um print desta janela para pedir ajuda.
pause
exit /b %CODE%

REM ---------------------------------------------------------------------------
REM :try CAMINHO  -> define PYEXE se o Python existir, executar e for 3.11 a 3.13
:try
"%~1" -c "import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>nul && set "PYEXE=%~1"
exit /b 0
