# HANDOFF — continuação pelo Codex

## 1. Objetivo
Assistente pessoal de desktop para Windows ("SEXTA-FEIRA", nome definitivo proposto: ASTÉRIA) com interface
cinematográfica, ativação por voz, IA intercambiável, memória, notícias, pesquisa, automação segura do Windows e
Spotify — somente com tecnologias gratuitas. Visão completa no prompt original resumido em `docs/01`–`docs/04`.

## 2. Arquitetura
Processo Python único. Núcleo asyncio (thread própria) + servidor aiohttp em 127.0.0.1 (porta aleatória, token
por execução) que serve `frontend/` e um WebSocket. Janela pywebview (thread principal) carrega essa URL.
Módulos se comunicam pelo `EventBus` (pub/sub); `StateMachine` dirige UI e áudio. Detalhes: `docs/03_ARQUITETURA.md`.

## 3. Tecnologias
Python 3.11–3.13, aiohttp, pydantic, SQLite/FTS5, feedparser, ddgs, psutil, send2trash, pywebview, pystray,
pywin32/pycaw, sounddevice, Vosk, faster-whisper, (opcional) Piper, Kokoro, openWakeWord, trafilatura.
Frontend: HTML/CSS/JS ES modules sem build, Canvas 2D, fontes OFL embutidas. Licenças: `docs/02`.

## 4. Organização
```
sexta/app.py              composition root (monta tudo; handlers das mensagens ui.*)
sexta/__main__.py         CLI: --browser --no-window --standby --compact --no-voice --port
sexta/core/               events.py, state.py, orchestrator.py (fluxo de ativação/turnos/stop), persona.py
sexta/brain/              agent.py (laço de tool calling), prompts.py, providers/{ollama,openai_compat,offline,scripted}
sexta/tools/              base.py (Tool/RiskLevel/Confirmation), registry.py, system, apps (inclui window_control), files,
                          web, spotify, memory_tools, productivity (lembretes, clima, resumo do dia), winapi
sexta/security/           permissions.py (confirmação vinculada a hash), paths.py (PathGuard)
sexta/memory/store.py     SQLite: conversas, memórias (FTS5), auditoria, kv
sexta/news/aggregator.py  RSS → itens com datas, dedupe, relevância, imagens
sexta/web/search.py       ddgs/SearXNG, Wikipédia, leitura de páginas (anti-SSRF)
sexta/voice/              engines.py (wake/STT), input.py (microfone + Endpointer VAD)
sexta/tts/                providers.py, fx.py (DSP), speaker.py (fila, interrupção, envelope, saída local ou pela UI)
sexta/server/app.py       HTTP/WS, CSP, token
sexta/shell/desktop.py    pywebview, bandeja, RegisterHotKey, modos de janela · icon.py (ícone desenhado em código)
scripts/                  install/run .bat, doctor.py, create_shortcut.py, download_models.py, check_feeds.py, fixture_feeds.py
frontend/                 index.html, css/main.css, js/{app,core,news,ws}.js
```

## 5. Como executar
Windows: `scripts\install_windows.bat` e depois `scripts\run_windows.bat` (ou `python -m sexta`).
Desenvolvimento em qualquer SO: `python -m sexta --browser --no-voice`. Testes: `python -m pytest` (59 passando).
Diagnóstico: `python scripts/doctor.py`. Painel ⚙ "Sistema" na interface mostra o estado de cada componente.
Painel de notícias offline: `python scripts/fixture_feeds.py` + `config/user.toml` apontando os feeds para
`http://127.0.0.1:8790/<categoria>.xml` (categorias: internacional, nacional, tecnologia, ia, ciencia, economia).

## 6. Implementado
Ver tabela completa em `docs/05_TESTES_E_LIMITACOES.md` (✅ testado aqui / 🟡 implementado, validar no Windows).

## 7. Incompleto / não validado
- Nada foi executado em Windows real: janela pywebview, bandeja, atalho, SAPI, Win32 (abrir/fechar apps, mídia),
  microfone, Vosk/Whisper, Spotify e feeds reais estão implementados mas **não validados**.
- Sem Ollama real: o protocolo foi testado contra um servidor falso.
- Barge-in implementado como opção (`[activation] barge_in = true`), desligado por padrão: sem cancelamento de eco, o
  alto-falante pode atrapalhar; validar com fone de ouvido. Fala sintetizada frase a frase; botão/atalho Parar interrompe na hora.
- Previsão do tempo (Open-Meteo) e lembretes testados só com dados locais/sem rede externa.
- Sem empacotamento (PyInstaller) e sem instalador.
- Cérebro/aprendizado (`docs/CEREBRO.md`): testado com provedor roteirizado e web falsa; falta sessão real com Ollama +
  internet e a abertura de `data/cerebro` no Obsidian. Kokoro validado em Linux (RTF ≈0,36); validar no Windows.
- Kokoro depende de phonemizer/espeak-ng (GPL-3.0) — avaliar se a distribuição futura exige alternativa.

## 8. Problemas encontrados
- Contêiner de desenvolvimento sem rede externa (só PyPI/npm) e sem áudio → testes com fixtures/servidores falsos.
- Spotify: tocar via API exige Premium (fallback implementado).
- Transparência do WebView2 inconsistente entre versões → janela opaca, frameless.

## 9. Decisões pendentes (do usuário)
1. Nome definitivo (proposta ASTÉRIA) → muda `[assistant] name` e, se inventado, exige wake word treinada.
2. Voz: Kokoro aplicado (local); próximo passo pedido: treinar voz própria. ElevenLabs só se o usuário autorizar.
3. Usar Spotify Premium + app de desenvolvedor? (`docs/SPOTIFY.md`)
4. Modelo local (qwen3:8b × qwen3:4b) conforme a RAM do PC.

## 10. Primeira tarefa do Codex
Rodar no Windows: `scripts\install_windows.bat`, `ollama pull qwen3:8b`, `python scripts\doctor.py`, `python -m sexta`, e percorrer o
checklist abaixo, corrigindo o que falhar (prioridade: janela/bandeja → microfone/wake word → SAPI → apps → notícias reais):
1. Janela abre, animação de boot, chips de status corretos; ✕ oculta na bandeja; Ctrl+Alt+Espaço reabre.
2. "Sexta-feira, hora de trabalhar" ativa; depois "Sexta-feira" sozinho ativa.
3. "Traga o Chrome para frente", "Mostre a área de trabalho", "Me lembre em 1 minuto de testar" (aviso falado), "Como está o tempo em São Paulo?".
4. "Abra o Spotify", "Coloque Highway to Hell", "Mostre quanto espaço tenho no disco C", "Feche o aplicativo que está aberto" (deve pedir confirmação).
5. "Mostre as notícias" com feeds reais (`python scripts/check_feeds.py` antes; corrigir URLs quebradas em `config/default.toml`).
6. Painel ⚙ Sistema: todos os itens verdes que deveriam estar; "Resumo do dia"; histórico na gaveta Memória.
7. Notícias: "me conte as notícias" → briefing narrado (centro + laterais); clicar numa lateral relê; Esc encerra.
   Conferir sons de interface e notificações; se a janela ficar lenta, ativar "Efeitos leves" e anotar o modelo da GPU.
8. Voz: `python scripts/voice_check.py` e registrar RTF/latência em `docs/VOZ.md`.
9. Cérebro: "estude sobre organização de estudos" (Ollama + internet) → habilidade em `data/cerebro/Habilidades`, aviso
   falado e mapa neural; aba Habilidades: aprovar/desativar; abrir `data/cerebro` no Obsidian.
10. Medir CPU em standby e com a UI aberta; registrar em `docs/05`.

## 11. Último checkpoint confirmado
Ver `git log -1` na branch `claude/lucid-gates-kxdqwh` (o hash exato está em `docs/STATUS_DO_PROJETO.md`).

## 12. Sincronização remota
Push regular para `origin/claude/lucid-gates-kxdqwh` (GitHub `gustavo-ogomes/Sexta-feira`) funcionando em todos os
checkpoints. Nenhum PR foi aberto (não solicitado).
