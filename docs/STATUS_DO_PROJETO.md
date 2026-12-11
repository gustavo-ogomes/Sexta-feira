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
fallback de provedores (Ollama → OpenAI-compat → offline) · memória SQLite/FTS5 · permissões por risco · 39 ferramentas
(sistema, apps, arquivos incl. leitura de PDF/DOCX/ODT, web, notícias, Spotify, memória, UI, lembretes/temporizadores,
previsão do tempo Open-Meteo, controle de janelas, resumo do dia, captura de tela) · voz (Vosk/openWakeWord/faster-whisper/VAD) · TTS (WinRT padrão → SAPI → nulo; Piper/Kokoro;
ElevenLabs desligado; efeitos; fala frase a frase com fallback em tempo de execução) · casca desktop (pywebview, bandeja,
atalho) · 59 testes.

## Em desenvolvimento / pendente
Validação no Windows (tudo marcado 🟡 em `docs/05`) · barge-in (opcional, validar) · empacotamento (PyInstaller).

## Problemas conhecidos
Ver `docs/05_TESTES_E_LIMITACOES.md` → "Limitações conhecidas".

## Alterações desde o último checkpoint
Voz WinRT (vozes OneCore) como padrão; fallback de TTS em tempo de execução; wake word volta a escutar após respostas
digitadas; lembretes/temporizadores persistentes (`set_reminder`, `list_reminders`, `cancel_reminder`) com aviso falado;
`weather` (Open-Meteo, sem chave); leitura de PDF (pypdf opcional)/DOCX/ODT; fala sintetizada frase a frase; cartões de
clima/lembretes na UI; barge-in opcional (`[activation] barge_in`); painel "Sistema" (⚙) com diagnóstico ao vivo e ajustes
(falar/silenciar, barge-in; "salvar como padrão" grava só essas chaves em `data/ui_overrides.json`); roteador offline
preserva acentos; `window_control`, `screenshot`, `daily_briefing`; histórico de conversas na gaveta Memória;
`scripts/doctor.py` e `scripts/create_shortcut.py`; ícone próprio; correção do alvo de "feche o aplicativo atual"; fala antecipada da 1ª frase
(`[llm] early_speech`); 59 testes.

## Sessão 03
Núcleo holográfico 3D com temas (ciano/âmbar/carmesim); relatório de voz e Obsidian em `reports/`.
Decisão pendente do usuário: voz (Kokoro já pronto × Qwen3-TTS com GPU × Pocket TTS) e integração com Obsidian.

## Próximas tarefas
1. **Próxima tarefa exata:** no Windows, rodar `scripts\install_windows.bat` → `python scripts\doctor.py` → corrigir
   cada falha apontada → `python -m sexta` e percorrer o checklist de `HANDOFF_CODEX.md` §10.
2. Decisões do usuário: voz definitiva (ElevenLabs/Kokoro) e nome definitivo.
3. Validar barge-in com fone e a fala antecipada com Ollama real; PyInstaller.

## Último commit
Ver `git log -1` (atualizado a cada checkpoint).
