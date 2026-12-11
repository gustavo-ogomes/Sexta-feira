@echo off
REM ============================================================================
REM  Atualizador da SEXTA-FEIRA - duplo clique NA PASTA DA VERSAO NOVA (ZIP extraido).
REM  Rapido e sem perguntas: fecha a Sexta, copia a versao nova por cima da instalada,
REM  atualiza as dependencias e reinicia em segundo plano.
REM  Mantem memoria, conversas, configuracoes, atalhos e o modelo de IA.
REM ============================================================================
call "%~dp0INSTALAR.bat" --update %*
