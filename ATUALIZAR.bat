@echo off
REM ============================================================================
REM  Atualizador da SEXTA-FEIRA - usa Pacotes\SEXTA-FEIRA.zip na pasta do projeto.
REM  Fecha a Sexta, carrega a versao do pacote local e reinicia em segundo plano.
REM  Mantem memoria, conversas, chaves de API, configuracoes e atalhos.
REM ============================================================================
call "%~dp0INSTALAR.bat" --update %*
