# Log de desenvolvimento

## Sessão 01 — 11/12/2026 (interrompida por limite de uso)
- Pesquisa técnica (voz, wake word, LLM, memória, notícias, Windows, Spotify) e verificação de licenças nos
  metadados do PyPI → `docs/01`, `docs/02`.
- Decisões: Python asyncio + aiohttp; UI web local (HTML/CSS/Canvas) em pywebview; Vosk-gramática para wake
  word; faster-whisper para STT; SAPI/Piper/Kokoro para TTS + DSP próprio; Ollama/OpenAI-compat/offline.
- Arquitetura (`docs/03`) e identidade/design "Observatório", nome proposto ASTÉRIA (`docs/04`).
- Código: config, EventBus, StateMachine, memória SQLite/FTS5, PathGuard, PermissionManager, registro de
  ferramentas, ferramentas de sistema/apps/arquivos.
- Descoberta: a rede do contêiner só alcança PyPI/npm — integrações de rede testadas com servidores locais.
- Descoberta: Spotify exige Premium para tocar via API (e para o dono do app em Development Mode desde 2026).

## Sessão 02 — 11/12/2026
- Retomada pelo estado do Git (trabalho não commitado da sessão 01 salvo em checkpoint).
- Implementados: ferramentas web/notícias/memória/Spotify, agregador RSS (datas, dedupe, relevância, og:image),
  busca web com bloqueio SSRF, provedores Ollama/OpenAI-compat/offline, agente com tool calling, persona,
  TTS (SAPI/Piper/Kokoro/ElevenLabs desligado + FX), voz (Vosk/openWakeWord/faster-whisper, VAD), orquestrador,
  servidor WebSocket com token e CSP, casca desktop (pywebview, bandeja, atalho global), interface completa.
- Interface verificada no Chromium (sem erros de console); painel de notícias testado com feeds locais fictícios.
- Correções: masonry com altura colapsada (`align-items: start`), CSP bloqueando imagens http, normalização de
  hífen no roteador offline, disco "C" fora do Windows.
- 43 testes automatizados passando.
- Voz WinRT (vozes neurais/OneCore do Windows) como padrão, SAPI como reserva; troca automática de provedor se a
  síntese falhar; fala sintetizada frase a frase (o próximo trecho é gerado enquanto o atual toca).
- Lembretes/temporizadores persistentes no SQLite com aviso falado; previsão do tempo via Open-Meteo (gratuito, sem
  chave); leitura de PDF (pypdf, opcional), DOCX e ODT (só texto, nunca macros; proteção contra zip bomb).
- Correção: roteador offline confundia "lembre-me às 15:30" com memória.
- Barge-in opcional: durante a fala escuta só a palavra de ativação (desligado se o texto contém o próprio nome).
- Painel "Sistema" na interface: estado de cada provedor de IA, microfone, wake word, STT, voz, Spotify, notícias,
  lembretes e pastas permitidas; ajustes só da sessão (sem gravar arquivos). Verificado no Chromium sem erros.
- `window_control` (Win32 via ctypes): focar/minimizar/maximizar/restaurar janela de um app, Win+D, listar janelas
  (títulos tratados como conteúdo não confiável).
- Ajustes do painel podem ser salvos em `data/ui_overrides.json` (lista fechada de chaves; qualquer outra chave
  adicionada à mão é ignorada ao carregar — o painel não consegue, por exemplo, ligar `allow_admin`).
- `daily_briefing` ("resumo do dia"): tempo + lembretes de hoje + 3 manchetes, com cartão na interface.
- Código verificado também com `python3.11 -m compileall` (versão mínima suportada).
- `scripts/doctor.py`: diagnóstico somente leitura (Python, dependências, microfone, Vosk, Whisper, vozes, Ollama,
  pastas, Spotify), chamado ao fim do instalador. Chips de IA/voz abrem o painel Sistema; botão "conectar Spotify".
- `screenshot` usa os atalhos nativos do Windows (o assistente não grava arquivos); limite de 60 MB para PDF/DOCX.
- Histórico de conversas na gaveta Memória: listar, abrir (somente leitura) e apagar conversa a conversa.
- Ícone próprio desenhado em código (bandeja e atalho); `scripts/create_shortcut.py` cria atalho no Menu Iniciar
  (não sobrescreve atalho existente).
- Correção: "feche o aplicativo que está aberto" mirava a própria janela do assistente; agora usa a janela de app
  mais à frente que não é o assistente (processo próprio excluído por PID).
- Fala antecipada: a 1ª frase é falada assim que chega pelo streaming do modelo; o restante depois, sem repetir
  (`[llm] early_speech = true`). Listas e código esperam a resposta inteira.
- 58 testes automatizados passando.

## Sessão 03 — 11/12/2026
- Pesquisa aprofundada de voz (local, nuvem, speech-to-speech) e de Obsidian como memória:
  `reports/Voz e Obsidian para Sexta feira.md` (notas em `research_notes/`).
- Núcleo visual reformulado: esfera neural holográfica 3D (nós, filamentos e pulsos de dados que percorrem a rede),
  esfera interna contrarrotativa, anéis giroscópicos inclinados com contas de luz, escala graduada numerada, arcos
  com colchetes, anel de voz radial e leitura real do nível de áudio. Temas de cor: ciano, âmbar e carmesim (painel ⚙).
- Segurança: pastas internas do Obsidian (`.obsidian`, `.trash`, `.smart-env`) bloqueadas no PathGuard.
- Kokoro (pf_dora, modelo int8) como voz padrão; normalizador pt-BR para a leitura (números, horas, dinheiro, siglas).
- Cérebro Obsidian: `sexta/brain/vault.py` (índice FTS5 + grafo), `skills.py` (habilidades como notas, validação contra
  injeção/ferramentas de risco), `learner.py` (estudo noturno: lacunas → interesses → aprofundar), ferramentas do cérebro,
  habilidades no prompt (não aprovadas exigem confirmação), anúncio ao acordar + mapa neural 3D (`frontend/js/brain.js`),
  aba Habilidades. Guia: `docs/CEREBRO.md`.
- 70 testes automatizados passando.

### Sessão 03 (continuação) — 11/12/2026
- Notícias: ferramenta `present_news` e `Orchestrator.present_news` — narração item a item (`Persona.news_line`:
  título, essência do resumo, fonte, há quanto tempo, confirmações), eventos `news.briefing`/`news.focus`;
  `frontend/js/briefing.js` posiciona a notícia em foco no centro e acomoda as anteriores em colunas laterais
  (vidro, transições de 1 s, "a seguir"); clique numa lateral traz de volta e relê (`ui.news.read`).
- Notificações flutuantes de vidro (habilidade nova, estudo, lembrete, notícias atualizadas, autorização).
- HUD: painéis de vidro com colchetes e numeração, grade holográfica, moldura com leituras reais (sessão, fps,
  enlace, modo), histórico de CPU/RAM; sons de interface por WebAudio; modo "efeitos leves" e reduced-motion.
- Voz: 1º trecho = 1ª oração quando a frase é longa (latência do 1º áudio de 2,4 s → 1,3 s na bancada), pausas
  de 0,12/0,22 s entre trechos; `scripts/voice_check.py` (RTF mediano 0,27, sem clipping).
- Estudo: `format` com JSON Schema no Ollama; `keep_awake` opcional via `SetThreadExecutionState`.
- Testes: roteador offline parametrizado (25 frases), briefing, esquema estruturado, agenda de keep-awake — 99 testes.
- Inicialização cinematográfica: diagnóstico alinhado em colunas, barra de progresso com percentual e revelação
  escalonada (painéis/barra/entrada só aparecem ao fim do boot; antes o texto se sobrepunha ao rótulo de estado).
- Leitura de notícias: datas (`11/12/2026` → "11 de dezembro de 2026"; `até 15/12` só com contexto de data),
  `US$`/`€`, escalas `mi`/`bi`/`tri`, sinal `+`, URLs lidas pelo domínio; frase "economia" adicionada à bancada
  de voz (RTF 0,23, pico −1,4 dBFS, sem clipping). 100 testes; E2E com Kokoro real sem erros.
- Documentação: README profissional com capturas (`medias/`), arquitetura atualizada, stack com licenças,
  `docs/VOZ.md` com medições e caminho para voz própria, pesquisa atualizada com fontes.
- **Notícias reais e mídias:** `scripts/news_live_test.py` (coleta real, valida cada imagem, narra o briefing,
  captura telas em `medias/` com Playwright e grava relatório); cartões sem véu/fundo colorido — foto original e
  manchete; sem foto, o cartão é só texto; miniaturas da BBC pedidas em 976 px; maior imagem do feed escolhida;
  `referrer` desligado para fotos de CDNs com bloqueio de hotlink. Acesso à internet com `trust_env` (proxy do
  sistema) em `sexta/net.py`. Pasta `medias/` com capturas reais.
- **Correções achadas nas capturas:** "como está o sistema" não era entendido (rota ampliada); cancelar uma
  confirmação pendente gerava `UnboundLocalError` (agora nega por padrão); encerrar o app com turno em andamento
  gravava em banco já fechado (turno é encerrado antes). 103 testes.
- Ambiente de nuvem sem acesso aos sites de notícias (bloqueio de rede): teste ao vivo validado com feed local,
  execução real fica para o PC do usuário.
- **Sessão 04:** `sexta/profile.py` (perfil + uso aprendido), `sexta/finance/market.py` (Yahoo v8, brapi,
  BCB SGS), `sexta/radar.py` (monitoramento contínuo), ferramentas `market_quote`, `market_overview`,
  `radar_status`; rotas offline (cotação, bolsa, Selic, novidades); notícias personalizadas pela afinidade;
  13 feeds de mercado, IA e tecnologia; toasts com foto; cartão de cotações; 14 anéis animados no núcleo;
  `docs/06_CATALOGO_DE_FUNCOES.md`. 112 testes. Rede do contêiner bloqueia as fontes: validação ao vivo no PC.
- **Sessão 04 (cont.):** a partir do vídeo de referência do usuário: tema azul com grade, núcleo de fios de
  energia, rotina de bom dia (`morning_briefing`) com cartões de agenda, clima, atenção, mercado e notícias que
  passam pelo centro e se alinham numa fileira; 115 testes.
- **Sessão 05:** voz neural online gratuita (Edge: Thalita/Francisca/Antônio) com timbre "IA acolhedora" (sem modulação em anel, que soava metálica) e voz Gemini opcional; tema azul mais escuro; cérebro Ollama automático (escolhe o modelo instalado, liga o servidor oculto, pré-carrega o modelo); retomada após interrupção ("pode continuar"); segundo plano com instância única, animação de despertar, auto-ocultar e início com o Windows; instalador de 1 clique (`INSTALAR.bat` + `scripts/installer.py`, sem admin) e desinstalador; 126 testes. A voz Edge não pôde ser ouvida ao vivo aqui (rede do contêiner bloqueia
  `speech.platform.bing.com`): decodificação, fallback e timbre testados com áudio real gerado localmente.
- **Sessão 05 (cont.):** fala sem atrasos — trechos sintetizados em paralelo (até 4 requisições), silêncio do motor cortado, pausas menores, cache de frases curtas e pré-carregamento das saudações; só vozes pt-BR puras (as "Multilingual" liam trechos com fonética de espanhol): padrão Francisca, ritmo 1,06; logo próprio (barra de tarefas com ID de aplicativo próprio, bandeja, atalhos e aba); `ATUALIZAR.bat` (atualização rápida sem perguntas, preserva memória, configurações, atalhos e modelo); 130 testes.
- **Sessão 05 (cérebro na nuvem):** o Ollama não funcionou no PC do usuário; novo cérebro principal **Gemini (Google AI Studio, chave gratuita sem cartão)** pelo endpoint compatível com OpenAI, com troca automática de modelo (flash-latest → 2.5-flash → flash-lite) em 404/429; **Groq** como reserva grátis (limite de ~8k tokens/min, apertado para 49 ferramentas); depois Ollama e offline. Chave colada em ⚙ Sistema (lista fechada GEMINI/GROQ, gravada só no `.env` local, status mostra só "configurada"); instalador pergunta a chave; Gemini saiu da reserva da voz para não gastar a cota do cérebro; 134 testes. Chamadas reais à API não testadas aqui (rede do contêiner).
