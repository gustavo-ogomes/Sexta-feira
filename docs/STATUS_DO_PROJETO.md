# Status do projeto

**Última atualização:** 11/12/2026 (sessão 02)
**Etapa atual:** 6–7 (integrações, testes e refinamento)
**Branch:** `claude/lucid-gates-kxdqwh` · **Sincronização remota:** push OK em todos os checkpoints

## Etapas concluídas
1. Pesquisa técnica (`docs/01`) · 2. Stack (`docs/02`) · 3. Arquitetura (`docs/03`) · 4. Identidade e design (`docs/04`)
5. Núcleo do aplicativo (primeira versão executável) · 6. Integrações principais (parcialmente validadas — ver `docs/05`)

## Funcionalidades implementadas
Interface cinematográfica (núcleo animado com 9 estados, boot, chat, telemetria, notícias em cartões, confirmação,
memória/auditoria, modo compacto) · orquestrador com ativação em 2 fases e interrupção · agente com tool calling e
fallback de provedores (Ollama → OpenAI-compat → offline) · memória SQLite/FTS5 · permissões por risco · 32 ferramentas
(sistema, apps, arquivos, web, notícias, Spotify, memória, UI) · voz (Vosk/openWakeWord/faster-whisper/VAD) ·
TTS (SAPI/Piper/Kokoro/ElevenLabs desligado + efeitos) · casca desktop (pywebview, bandeja, atalho) · 43 testes.

## Em desenvolvimento / pendente
Validação no Windows (tudo marcado 🟡 em `docs/05`) · barge-in · streaming de TTS · leitura de PDF/DOCX · empacotamento.

## Problemas conhecidos
Ver `docs/05_TESTES_E_LIMITACOES.md` → "Limitações conhecidas".

## Alterações desde o último checkpoint
Testes (43), documentação final (README, HANDOFF, 05, VOZ, SPOTIFY), scripts Windows, download de modelos,
verificação de feeds, requirements.

## Próximas tarefas
1. Validar no Windows (checklist em `HANDOFF_CODEX.md` §10).
2. Voz definitiva (ElevenLabs/Kokoro) e nome definitivo.
3. Barge-in e TTS por frase; leitura de PDF; PyInstaller.

## Último commit
Ver `git log -1` (atualizado a cada checkpoint).
