# Status do projeto

**Última atualização:** 11/12/2026 (sessão 05)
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
**Voz padrão: Kokoro** (`pf_dora`, int8, local) com normalizador de texto pt-BR (números, horas, R$, siglas).
**Cérebro Obsidian** (`docs/CEREBRO.md`): cofre próprio `data/cerebro`, cofre do usuário somente leitura, índice FTS5,
habilidades aprendidas sozinha (estudo noturno na web, validadas), aplicadas no prompt, anúncio ao acordar,
mapa neural 3D e aba Habilidades; 5 ferramentas novas (`vault_search`, `vault_read`, `list_skills`,
`show_brain_map`, `study_now`); 70 testes.
Futuro (pedido do usuário): treinar um modelo de voz próprio.
**Continuação da sessão 03:** briefing de notícias narrado (notícia no centro, anteriores em janelas de vidro nas
laterais, clique para reouvir), notificações flutuantes, HUD com painéis de vidro, grade holográfica, moldura e
leituras reais, gráfico de CPU/RAM, sons de interface sintetizados, modo de efeitos leves; voz com 1ª oração
antecipada e pausas naturais; bancada `scripts/voice_check.py`; estudo com saída estruturada (Ollama) e opção
`keep_awake`; doctor ampliado; documentação revisada (README com capturas, arquitetura, stack, voz, pesquisa); boot cinematográfico; leitura natural de datas/moedas/URLs; 100 testes.

**Sessão 04:** perfil adaptativo (finanças, bolsa, tecnologia, IA), cotações e indicadores reais (Yahoo, brapi,
Banco Central), radar sempre ligado com avisos ilustrados, 13 feeds novos, núcleo com 14 anéis animados,
catálogo de funções (`docs/06`); 112 testes. Pendente: validar mercado e feeds ao vivo no PC.

**Sessão 04 (cont.):** visual azul com grade, núcleo de fios de energia, rotina de "bom dia" com cartões narrados em
fileira; 115 testes.

## Sessão 05
Voz neural online gratuita (Edge: Francisca/Antônio) com timbre "IA acolhedora" (sem modulação em anel, que soava metálica) e voz Gemini opcional; tema azul mais escuro; cérebro Ollama automático (escolhe o modelo instalado, liga o servidor oculto, pré-carrega o modelo); retomada após interrupção ("pode continuar"); segundo plano com instância única, animação de despertar, auto-ocultar e início com o Windows; instalador de 1 clique (`INSTALAR.bat` + `scripts/installer.py`, sem admin) e desinstalador; 126 testes.

**Sessão 05 (cont.):** fala sem atrasos — trechos sintetizados em paralelo (até 4 requisições), silêncio do motor cortado, pausas menores, cache de frases curtas e pré-carregamento das saudações; só vozes pt-BR puras (as "Multilingual" liam trechos com fonética de espanhol): padrão Francisca, ritmo 1,06; logo próprio (barra de tarefas com ID de aplicativo próprio, bandeja, atalhos e aba); `ATUALIZAR.bat` (atualização rápida sem perguntas, preserva memória, configurações, atalhos e modelo); 130 testes.

## Cérebro na nuvem (sessão 05, cont.)
- Cadeia: Gemini (grátis) → Groq (grátis, reserva) → Ollama → API compatível → offline. Chave em ⚙ Sistema ou no `.env`.

## Próximas tarefas
1. **Próxima tarefa exata:** no Windows, duplo clique em `INSTALAR.bat` → dizer "Sexta-feira, hora de trabalhar" →
   ouvir a voz nova (Sistema → Voz/Timbre → testar) → `python scripts\doctor.py` na pasta instalada → corrigir
   cada falha apontada → `python scripts\news_live_test.py` (notícias reais + capturas em `medias/`) →
   `python -m sexta` e percorrer o checklist de `HANDOFF_CODEX.md` §10.
2. No Windows: abrir `data/cerebro` no Obsidian; com Ollama ativo, "estude sobre organização de estudos" e conferir habilidade, anúncio e mapa (ver `docs/CEREBRO.md`).
3. Decisão do usuário: nome definitivo; depois, treinar voz própria.
4. Validar barge-in com fone e a fala antecipada com Ollama real; PyInstaller.

## Último commit
Ver `git log -1` (atualizado a cada checkpoint).
