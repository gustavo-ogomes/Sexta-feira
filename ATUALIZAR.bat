@echo off
REM ============================================================================
REM  Atualizador da SEXTA-FEIRA - usa o pacote local em D:, quando disponivel.
REM  Na pasta instalada, sem pacote local, baixa a versao oficial mais recente no GitHub.
REM  Mantem memoria, conversas, chaves de API, configuracoes e atalhos.
REM ============================================================================
call "%~dp0INSTALAR.bat" --update %*
