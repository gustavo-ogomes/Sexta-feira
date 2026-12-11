# SEXTA-FEIRA: relatório técnico completo

> Documento de consolidação do projeto, para quem vai continuar o desenvolvimento (Codex, outro agente ou
> pessoa). Reúne visão, requisitos, arquitetura, tecnologias, segurança, testes, limitações, histórico e
> próximos passos. Data de referência: **11/12/2026**. Branch de trabalho: `claude/lucid-gates-kxdqwh`
> (espelhado em `main`). Repositório: `gustavo-ogomes/Sexta-feira`.
>
> Documentos de detalhe (fonte da verdade para cada tema): `docs/01_PESQUISA_TECNICA.md`,
> `docs/02_STACK_TECNOLOGICA.md`, `docs/03_ARQUITETURA.md`, `docs/04_IDENTIDADE_E_DESIGN.md`,
> `docs/05_TESTES_E_LIMITACOES.md`, `docs/06_CATALOGO_DE_FUNCOES.md`, `docs/VOZ.md`, `docs/CEREBRO.md`, `docs/SPOTIFY.md`,
> `docs/STATUS_DO_PROJETO.md`, `docs/LOG_DE_DESENVOLVIMENTO.md`, `HANDOFF_CODEX.md`, `medias/README.md`.

---

## 1. Resumo executivo

A SEXTA-FEIRA é uma **assistente pessoal de desktop para Windows**, com voz em português do Brasil e interface
holográfica própria. A inspiração é o "assistente do Tony Stark", mas o visual é original: não usa nenhum
elemento, logo ou interface da Marvel. Ela:

- fica **em espera** e acorda pela voz. Na primeira vez após iniciar, a frase é "Sexta-feira, hora de
  trabalhar"; depois disso, basta dizer "Sexta-feira". Também acorda por atalho (Ctrl+Alt+Espaço) ou por
  texto;
- conversa usando um **modelo de linguagem trocável**: Ollama local (padrão `qwen3:8b`), qualquer API compatível
  com OpenAI, ou um **modo offline** sem IA que entende comandos diretos;
- **age no PC** por uma camada de ferramentas tipadas e auditadas (49 ferramentas): aplicativos, janelas,
  arquivos, sistema, mídia, volume, lembretes, clima, web, notícias, Spotify, memória e cérebro;
- **pede autorização específica** para qualquer ação sensível, numa tela que mostra o arquivo ou aplicativo
  afetado, o local, a operação, as consequências e os botões Autorizar e Cancelar. A autorização expira e
  nunca vale para outra ação;
- **fala com voz neural local** (Kokoro-82M, voz `pf_dora`): o texto é gerado pela IA, não há frases gravadas.
  Inclui normalização de texto pt-BR e uma cadeia de efeitos discreta;
- **apresenta notícias** num briefing narrado: a notícia atual fica no centro, com foto real, manchete,
  resumo, fonte e horário; as anteriores vão para janelas de vidro nas laterais. Distingue a data de
  publicação da data do acontecimento;
- tem **memória persistente** (SQLite + FTS5) com filtro que impede gravar senhas e dados sensíveis;
- **se adapta a cada usuário** (`[profile]`): papel, temas e fontes preferidas, mais o que o usuário mais
  pede, aprendido localmente. O perfil padrão é o do dono: assistente com foco em **finanças, bolsa, ações,
  tecnologia e IA**;
- traz **dados de mercado reais** (ações B3/EUA, índices, câmbio, cripto; Selic, IPCA e dólar do Banco
  Central), sempre com fonte e horário, e **somente leitura**;
- tem um **radar sempre ligado**: a cada 20 min monitora notícias dos temas do perfil e movimentos fortes dos
  ativos, e avisa com foto real, manchete, fonte e horário;
- tem um **"cérebro" em Markdown compatível com Obsidian**: habilidades aprendidas, temas e notas, mostrados
  num mapa neural 3D. Ela **estuda sozinha de madrugada** (pesquisa, valida e grava habilidades) e conta o
  que aprendeu quando o usuário volta.

Todo o projeto usa **somente tecnologias gratuitas**. Nada depende de serviço pago: o ElevenLabs está
desativado por padrão, com trava dupla. Nenhuma integração é simulada: o que não existe no PC aparece como
indisponível, não como um resultado inventado.

**Tamanho atual:** cerca de 7,6 mil linhas de Python em `sexta/` e cerca de 12 mil linhas somando backend,
frontend, scripts, testes e configuração. **115 testes automatizados** passando (cerca de 9 s).

---

## 2. Requisitos do usuário (resumo fiel)

| Área | Requisito |
|---|---|
| Plataforma | Windows 10/11, app de desktop, uso pessoal primeiro e qualidade de produto. |
| Estados | STANDBY (aguardando a palavra de ativação) e ACTIVE (escutando, processando, falando). |
| Ativação | 1ª vez: "SEXTA-FEIRA, HORA DE TRABALHAR"; depois, só o nome. |
| IA | Provedores trocáveis; STT e TTS separados; memória persistente. |
| Notícias | Data de publicação × data do fato; briefing narrado; notícias e imagens reais; janelas de vidro que se reorganizam, com o centro livre. |
| Automação | Windows (apps, janelas, arquivos, volume, mídia) e Spotify. |
| Custo | Apenas tecnologias gratuitas; sem créditos pagos; ElevenLabs não pode ser usado. |
| Visual | Inspirado em JARVIS/FRIDAY e nos anéis de "Era de Ultron", **sem copiar** a Marvel; vidro, HUD, holografia. |
| Cérebro | Integração com Obsidian; aprender habilidades sozinha à noite; anunciar ao acordar; mapa neural; aba de habilidades. |
| Voz | Kokoro agora; no futuro, treinar uma voz própria. Sem clonar vozes de atores ou personagens. |
| Documentação | docs 01–05, STATUS, LOG, README, HANDOFF_CODEX (12 pontos), relatórios técnicos. |

### 2.1 Regras invioláveis (segurança, dados, Git)

1. **Nenhum arquivo pessoal é modificado, movido ou excluído sem autorização explícita.** A tela mostra
   arquivo, local, operação e consequências, com botões Autorizar e Cancelar. A autorização vale só para
   aquela operação e aqueles argumentos (verificados por hash); consentimento antigo não conta.
2. **O modelo de linguagem nunca executa comandos arbitrários.** Não existe ferramenta de shell. Há só
   ferramentas tipadas, argumentos validados (pydantic), logs, confirmação para ações sensíveis, privilégio
   mínimo (sem admin por padrão), proteção de credenciais e marcação de conteúdo vindo da internet como "não
   confiável" (taint). A sugestão da IA fica separada da execução e existe parada de emergência.
3. Proibido executar scripts desconhecidos, desativar antivírus, alterar configurações de segurança ou dar
   permissões irrestritas ao modelo.
4. Spotify: nada que gere custo (compras, assinaturas).
5. Memória: nada de senhas, credenciais ou dados sensíveis.
6. Git: sem `push --force`, sem reescrever histórico, sem apagar trabalho, sem descartar alterações
   desconhecidas, sem `.env` ou credenciais no repositório.

---

## 3. Arquitetura

### 3.1 Visão geral

```
┌──────────────────────────── Processo Python (asyncio) ────────────────────────────┐
│                                                                                    │
│  Microfone ─► voice/input.py ─► voice/engines.py                                   │
│               (captura, VAD,     (wake word Vosk/openWakeWord,                     │
│                endpointer)        STT faster-whisper / Vosk)                       │
│                     │                                                              │
│                     ▼                                                              │
│               core/orchestrator.py ◄──── texto digitado / atalho / UI              │
│               (máquina de estados, turnos, parada de emergência, briefing)         │
│                     │                                                              │
│                     ▼                                                              │
│               brain/agent.py ──► provedores: ollama │ openai_compat │ offline      │
│               (laço de ferramentas,   (cadeia com fallback; JSON Schema no Ollama) │
│                fala antecipada)                                                    │
│                     │ chamada de ferramenta (nome + args)                          │
│                     ▼                                                              │
│               tools/registry.py ─► validação pydantic ─► security/permissions.py   │
│                     │                 (risco, taint, confirmação, hash dos args)   │
│                     ▼                                                              │
│               tools/*.py (45 ferramentas) ─► winapi / psutil / arquivos / web …    │
│                                                                                    │
│  memory/store.py (SQLite+FTS5)   brain/vault.py (Obsidian, FTS5+grafo)             │
│  brain/skills.py + learner.py (estudo noturno)   news/aggregator.py (RSS)          │
│  tts/normalize → providers (Kokoro…) → fx → speaker (fila, trechos, barge-in)      │
│                                                                                    │
│  core/events.py (EventBus) ──► server/app.py (aiohttp: HTTP + WebSocket + token)   │
└───────────────────────────────────────────┬────────────────────────────────────────┘
                                            │ WS (eventos JSON, áudio WAV opcional)
                         shell/desktop.py ──┴─► pywebview (WebView2) + bandeja (pystray)
                                            │
                    frontend/ (HTML/CSS/JS sem build): núcleo 3D em canvas, HUD,
                    briefing, toasts, mapa neural, gavetas, sons WebAudio
```

### 3.2 Princípios

- **Assíncrono de ponta a ponta** (asyncio + aiohttp). Tudo que bloqueia (STT, TTS, SQLite pesado, psutil)
  roda em `asyncio.to_thread`.
- **Barramento de eventos** (`core/events.py`): os módulos publicam tópicos, e o servidor repassa à UI tudo
  que não começa com `ui.`, exceto `ui.layout`. Os tópicos `ui.*` vindos da UI são comandos tratados pelo
  backend (`app.py: handle_ui`).
- **Provedores trocáveis por configuração**: LLM, STT, TTS, wake word e busca web.
- **Falha graciosa**: sem microfone, funciona por texto; sem Ollama, cai no modo offline; sem Kokoro, usa
  WinRT, depois SAPI, depois só texto. A UI mostra o estado real nos chips MIC, IA, VOZ e NÚCLEO.
- **Frontend sem build** (ES modules puros), servido localmente em `127.0.0.1` em porta aleatória, com token
  na URL e no WebSocket e CSP restritiva.

### 3.3 Árvore de módulos (backend `sexta/`)

| Módulo | Linhas | Responsabilidade |
|---|---:|---|
| `__main__.py` | 87 | CLI: `python -m sexta` (opções de voz, modo, porta). |
| `app.py` | 431 | Composição: cria serviços, provedores, servidor, voz, tarefas; trata comandos `ui.*`; encerramento ordenado. |
| `config.py` | 279 | Dataclasses de configuração; `config/default.toml` + `config/user.toml` + `.env`. |
| `net.py` | 17 | `web_session()`: aiohttp com `trust_env` (proxy do sistema) e User-Agent. |
| `profile.py` | 120 | Perfil adaptativo: palavras-chave, categorias e fontes do perfil + uso aprendido (meia-vida de 30 dias); afinidade 0..1; bloco do prompt. |
| `radar.py` | 150 | Monitoramento contínuo: notícias do perfil (sem tocar no cache do briefing), movimentos de ativos no pregão, horário de silêncio, `radar.alert`/`radar.market`. |
| `finance/market.py` | 230 | Cotações (Yahoo v8 → brapi como reserva), indicadores do BCB SGS, apelidos ("dólar", "petrobras"…), horário da B3. |
| `core/orchestrator.py` | 412 | Estados, ativação, turnos (`Turn`), stop/barge-in, follow-up, briefing de notícias, replay. |
| `core/state.py` | 65 | Enum de estados (BOOTING, STANDBY, LISTENING, PROCESSING, SEARCHING, SPEAKING, AWAITING…). |
| `core/persona.py` | 101 | Frases da persona: saudação por horário, `news_line`, ordinais, encerramento, anúncio do que aprendeu. |
| `core/events.py` | 60 | EventBus assíncrono (assinantes por tópico e `*`). |
| `brain/agent.py` | 149 | Laço LLM ↔ ferramentas (até `max_steps`), fala antecipada da 1ª frase, resumo de resultados. |
| `brain/prompts.py` | 45 | Prompt de sistema (persona, regras de segurança, uso do cérebro). |
| `brain/providers/*` | 435 | `ollama` (chat + tools + `format` JSON Schema), `openai_compat`, `offline` (roteador por regex com 25+ rotas testadas), `scripted` (testes). |
| `brain/vault.py` | 313 | Índice do cofre Obsidian e do cérebro: FTS5 + grafo de wikilinks; só leitura no cofre do usuário. |
| `brain/skills.py` | 257 | Habilidades como notas Markdown com frontmatter; status (nova/aprovada/desativada); relevância (BM25 + sobreposição de termos). |
| `brain/learner.py` | 281 | Estudo autônomo noturno: janela de horário, ociosidade, temas, pesquisa web, síntese com esquema JSON, validação, gravação, anúncio; `keep_awake` opcional. |
| `memory/store.py` | 219 | Conversas, mensagens, memórias (FTS5), lembretes; filtro de dados sensíveis. |
| `news/aggregator.py` | 340 | RSS concorrente, janela de horas, deduplicação, agrupamento multi-fonte, ranking, data do fato × publicação, imagens (mídia RSS, enclosure, `<img>`, og:image). |
| `security/permissions.py` | 126 | PermissionManager: risco × taint → confirmação; futuro com timeout; hash dos argumentos; cancelamento. |
| `security/paths.py` | 85 | PathGuard: raízes permitidas, bloqueio de symlink/escape, pastas de sistema proibidas. |
| `server/app.py` | 130 | aiohttp: arquivos estáticos, WebSocket com token, CSP, filtro de tópicos. |
| `shell/desktop.py`, `icon.py` | 221 | Janela pywebview (WebView2), bandeja, atalho global, modos full/compact/hidden. |
| `tools/*` | 2 335 | 45 ferramentas (ver §5). |
| `tts/*` | 710 | Normalização pt-BR, provedores, efeitos, Speaker (fila, trechos, pausas, sink "ui"). |
| `voice/*` | 375 | Captura (sounddevice), VAD por energia, endpointer, wake word, STT. |
| `web/search.py` | 125 | Busca (ddgs/SearXNG), leitura de página (trafilatura), Wikipedia. |

### 3.4 Frontend (`frontend/`)

| Arquivo | Papel |
|---|---|
| `index.html` | Estrutura: boot, topo com chips, painel Sistema, núcleo, painel Conversa, barra de entrada, briefing, toasts, cérebro, gavetas, confirmação, configurações. `meta referrer=no-referrer`. |
| `css/main.css` | Tema escuro ciano/gelo; painéis de vidro (`backdrop-filter`), colchetes e numeração, grade holográfica, moldura HUD, animações (panelIn, sheen, toastIn), `body.lowfx`, `prefers-reduced-motion`. |
| `js/core.js` | Núcleo holográfico em canvas 2D: esfera de malha geodésica, anéis segmentados (estilo próprio inspirado em Ultron), réguas graduadas, partículas, reação ao nível de áudio, layouts conversation/news/briefing/brain. |
| `js/app.js` | Estado da UI, WebSocket, chat com streaming, legendas, confirmação, atividade, telemetria (CPU/RAM em sparkline de 60 pontos), HUD (sessão, FPS, enlace, modo), boot cinematográfico, atalhos (Esc). |
| `js/briefing.js` | Classe `Briefing`: notícia em foco no centro, janelas acomodadas em duas colunas laterais (modos full/compact/mini), barra de progresso, "a seguir", clique para reouvir; classe `Toasts` (até 4, barra de vida, pausa ao passar o mouse). |
| `js/brain.js` | Mapa neural 3D (camadas núcleo → temas → habilidades → notas), rótulos sem sobreposição, foco em itens novos. |
| `js/news.js` | Gaveta de notícias (cartões com foto real; sem foto, cartão só de texto). |
| `js/sfx.js` | Sons sintetizados por WebAudio (wake, heard, confirm, alert, error, toast, focus, learn), ligáveis. |
| `js/ws.js` | Cliente WebSocket com reconexão. |

### 3.5 Fluxos principais

**Ativação e turno de voz**
1. STANDBY: a wake word (Vosk com gramática restrita, ou openWakeWord) detecta "sexta feira". Na 1ª vez,
   exige a frase completa (`arming_scope = "launch"`).
2. LISTENING: o endpointer grava até 0,8 s de silêncio (máximo de 15 s); o STT (faster-whisper `small` int8)
   transcreve.
3. PROCESSING: o `Orchestrator` cria um `Turn` (com `cancel`, `tainted` e `followup`) e chama
   `agent.respond`.
4. O agente consulta o LLM, que pode pedir ferramentas. O `registry` valida os argumentos e o
   `PermissionManager` decide entre executar direto ou pedir confirmação.
5. SPEAKING: o `Speaker` divide o texto em trechos (a 1ª oração é antecipada se a frase tiver mais de 64
   caracteres) e sintetiza o próximo trecho enquanto toca o atual, com pausas de 0,12 s ou 0,22 s.
6. Follow-up: continua escutando por 8 s sem wake word. Depois disso, AWAITING ou STANDBY.
7. **Parada de emergência**: "pare", "cancela", o botão ■ ou Esc cancelam o turno, a fala e as confirmações
   pendentes (que contam como negadas).

**Ferramenta sensível (exemplo: `delete_file`)**
`LLM → delete_file{path}` → `PathGuard` (dentro das raízes permitidas, sem symlink de escape) → risco HIGH →
`confirm.request` (UI mostra arquivo, local, operação, consequência, prazo) → usuário clica Autorizar (risco
HIGH **não** aceita confirmação por voz) → o hash dos argumentos é conferido de novo → envio à Lixeira
(`send2trash`) → log e `confirm.resolved`.

**Briefing de notícias**
"Me conte as notícias" → `present_news` → `ui.layout{briefing}` → coleta (se o cache tiver mais de 30 min) →
`news.briefing{start, items}` → para cada item, `news.focus{id}` e a fala de `persona.news_line` ("Primeiro,
em ciência: … Publicado por X há N horas, e confirmado por mais K fontes.") → `news.briefing{end}` →
encerramento. Clicar numa janela lateral publica `ui.news.read{id}`, e ela relê a notícia.

**Estudo autônomo**
`learner._loop` verifica a cada minuto: janela 01:00–06:00, usuário ocioso há 30 min ou mais e IA
disponível. Escolhe temas (interesses, lacunas detectadas em perguntas que ela não soube responder, ou
aprofundamento das habilidades mais antigas), pesquisa até 3 páginas por tema, sintetiza com `format` em
JSON Schema (`SKILL_SCHEMA`), valida e grava uma nota com status "nova", aguardando revisão. Publica
`learning.*`. Ao acordar, anuncia ("Enquanto o senhor dormia, aprendi…") e abre o mapa neural.

### 3.6 Eventos (barramento → UI)

Para a UI: `hello.ok`, `status`, `state.changed`, `activation`, `activation.armed`, `transcript.final`,
`user.message`, `assistant.delta`, `assistant.message`, `tool.started`, `tool.finished`, `activity`,
`confirm.request`, `confirm.resolved`, `speech.start`, `speech.cancel`, `audio.level`, `voice.status`,
`voice.tts` (áudio pelo sink da UI), `system.telemetry`, `news.progress`, `news.item`, `news.update`,
`news.done`, `news.briefing`, `news.focus`, `reminder.due`, `learning.started`, `learning.progress`,
`learning.skill`, `learning.finished`, `learning.status`, `skills.list`, `skills.open`, `brain.graph`,
`brain.error`, `brain.provider`, `memory.list`, `memory.changed`, `history.messages`, `stopped`, `ui.layout`.

Comandos vindos da UI: `ui.hello`, `ui.text`, `ui.stop`, `ui.confirm`, `ui.activate`, `ui.standby`,
`ui.listen`, `ui.mic`, `ui.window`, `ui.setting`, `ui.status`, `ui.news`, `ui.news.read`, `ui.open_url`,
`ui.memory.list/delete/clear`, `ui.history.get/delete`, `ui.brain.graph`, `ui.skills.list/status`,
`ui.study.now`, `ui.spotify.connect`.

---

## 4. Tecnologias

### 4.1 Núcleo e bibliotecas

| Tecnologia | Uso | Licença |
|---|---|---|
| Python 3.11–3.13 | Linguagem (código compatível com 3.11, verificado com `compileall`) | PSF |
| asyncio + aiohttp ≥3.9 | Servidor local HTTP/WS e cliente HTTP | Apache-2.0 |
| pydantic ≥2.6 | Validação dos argumentos das ferramentas | MIT |
| pywebview ≥6 (WebView2) | Janela de desktop | BSD-3 |
| pystray, Pillow | Ícone de bandeja | LGPL-3 / HPND |
| psutil | Telemetria, processos | BSD-3 |
| send2trash | Exclusão segura (Lixeira) | BSD-3 |
| feedparser | RSS/Atom | BSD-2 |
| ddgs, trafilatura | Busca web e extração de texto | MIT / Apache-2.0 |
| numpy | Áudio (DSP dos efeitos, VAD) | BSD-3 |
| SQLite FTS5 | Memória e índice do cérebro | Domínio público |
| pywin32, pycaw, comtypes, winrt-* | APIs do Windows (janelas, volume, mídia, voz WinRT) | PSF/MIT |
| python-dotenv | `.env` local (nunca versionado) | BSD-3 |

### 4.2 Voz

| Peça | Escolha | Observações |
|---|---|---|
| TTS padrão | **Kokoro-82M** via `kokoro-onnx` (modelo int8 em `data/models/kokoro`), voz `pf_dora`, idioma `pt-br` | Apache-2.0 (modelo), MIT (runtime); usa espeak-ng/phonemizer (GPL-3, ok para uso pessoal). RTF mediano de 0,22–0,27 em CPU. |
| Fallbacks | WinRT (vozes neurais do Windows) → SAPI → texto | Sem custo. |
| Opcional | Piper (GPL-3) | Vozes pt-BR locais. |
| Bloqueado | ElevenLabs | `elevenlabs_enabled=false` + exige chave: trava dupla; o usuário proibiu usar créditos. |
| Efeitos | `tts/fx.py`: passa-altas de 110 Hz, modulação em anel sutil (32 Hz, 10%), chorus de 9 ms, reverb metálica curta, pico normalizado a −1,4 dBFS | Timbre "assistente digital" sem degradar a inteligibilidade. |
| Normalização | `tts/normalize.py`: horas, datas (`11/12/2026`), R$/US$/€, escalas mi/bi/tri, °C, unidades, siglas, abreviações, sinal +, URLs lidas pelo domínio | O espeak já lê bem números simples, percentuais e ordinais (verificado nos fonemas). |
| STT | faster-whisper `small` int8 em CPU; Vosk como alternativa | MIT / Apache-2.0. |
| Wake word | Vosk com gramática; openWakeWord para um modelo `.onnx` treinado com o nome definitivo | Apache-2.0. |
| Futuro | Voz própria: fine-tune de Kokoro/StyleTTS2 ou Piper com dataset gravado e licenciado pelo usuário | Plano em `docs/VOZ.md`. |

### 4.3 IA

| Provedor | Detalhe |
|---|---|
| Ollama (padrão) | `qwen3:8b` (recomendado na pesquisa: bom em pt-BR e em tool calling, roda em 8 GB de VRAM ou em CPU, mais lento); `keep_alive=15m`; `format` com JSON Schema para saídas estruturadas. |
| OpenAI-compatível | Qualquer endpoint (Groq, LM Studio, vLLM…); a chave fica em `OPENAI_COMPAT_API_KEY` no `.env`. |
| Offline | Roteador determinístico: horas, lembretes, apps, volume, mídia, notícias, clima, sistema, arquivos, cérebro, Spotify; explica que está em "modo limitado" para o resto. |

### 4.4 Cérebro / Obsidian

- O cérebro fica em `data/cerebro/` (abra no Obsidian com "Abrir pasta como cofre"): `Habilidades/`,
  `Temas/`, `Diário/`, `Mapa.md`.
- O cofre do usuário (`obsidian.vault_path`) é **somente leitura**, com pastas excluíveis.
- O Obsidian é gratuito, inclusive para uso comercial (verificado na pesquisa). O formato é Markdown com
  frontmatter e wikilinks.

### 4.5 Notícias

16 feeds por padrão: g1 (geral, mundo, tecnologia, economia, pop, ciência e saúde), Agência Brasil, BBC
News Brasil, Tecnoblog, The Verge, MIT Technology Review e Google Notícias (mundo, ciência, IA, negócios,
entretenimento). Imagens: a maior `media:content` ou `media:thumbnail`, depois `enclosure`, depois `<img>` no
corpo, depois `og:image` da página. Miniaturas da BBC são pedidas em 976 px. A coleta respeita o proxy do
sistema (`sexta/net.py`).

---

## 5. Ferramentas (49) e níveis de risco

| Grupo | Ferramentas (risco) |
|---|---|
| Aplicativos | `open_app` (LOW), `close_app` (MEDIUM), `window_control` (LOW), `open_url` (LOW), `browser_search` (LOW), `open_folder` (LOW), `list_installed_apps` (READ) |
| Arquivos | `find_files`, `read_file`, `file_info`, `plan_organize_folder` (READ); `create_folder`, `write_text_file` (MEDIUM); `move_file`, `delete_file`, `apply_organize_plan` (HIGH) |
| Sistema | `system_info`, `disk_usage`, `list_processes`, `get_datetime` (READ); `media_control`, `set_volume`, `screenshot` (LOW); `set_autostart` (MEDIUM) |
| Produtividade | `set_reminder`, `cancel_reminder` (LOW); `list_reminders`, `weather` (Open-Meteo), `daily_briefing` (READ) |
| Web/Notícias | `web_search`, `read_webpage`, `wikipedia`, `get_news`, `present_news` (READ) |
| Mercado/Radar | `market_quote`, `market_overview`, `radar_status` (READ): cotações públicas, nunca operações |
| Spotify | `play_music`, `spotify_connect` (LOW): OAuth PKCE, sem compras |
| Memória | `memory_search` (READ); `memory_save`, `ui_mode` (LOW); `memory_forget` (MEDIUM) |
| Cérebro | `vault_search`, `vault_read`, `list_skills`, `show_brain_map` (READ); `study_now` (LOW) |

**Política:** READ executa direto. LOW executa direto, mas pede confirmação se o turno estiver marcado como
*tainted* (conteúdo da web entrou no contexto). MEDIUM pede confirmação por clique ou voz. HIGH pede
confirmação **só por clique**. FORBIDDEN é sempre negado. Sem resposta dentro de `confirm_timeout_seconds`
(60 s), a ação é negada. Processos protegidos (sistema, antivírus, a própria Sexta) não podem ser fechados.
Não existe ferramenta de shell, de registro do Windows nem de execução de scripts.

---

## 6. Segurança e privacidade (resumo técnico)

| Ameaça | Mitigação |
|---|---|
| LLM executa comando perigoso | Não há shell. Só ferramentas tipadas; o pydantic rejeita argumentos fora do esquema. |
| Injeção de prompt vinda da web | Turno marcado como `tainted`, o que eleva LOW a "precisa confirmar"; o prompt instrui a tratar texto da web como dado. |
| Ação em arquivo pessoal | `PathGuard` (raízes permitidas, sem symlink de escape, sem pastas de sistema) + confirmação + Lixeira em vez de exclusão definitiva. |
| Troca de argumentos após confirmar | Hash `args_hash(tool, args)` conferido de novo antes de executar. |
| Confirmação "eterna" | Futuro com timeout; nenhuma autorização é reutilizada; cancelar o turno nega e limpa. |
| Outro site ou app falando com o servidor local | Bind em 127.0.0.1, porta aleatória, token obrigatório no WS, CSP restritiva, tópicos `ui.*` filtrados. |
| Vazamento de segredos | `.env` fora do Git (`.gitignore`); memória rejeita senhas, tokens e cartões (testado). |
| Privilégios | Roda como usuário comum; `allow_admin=false`; nada altera antivírus ou firewall. |
| Custos | ElevenLabs com trava dupla; Spotify sem compras; IA local por padrão. |

---

## 7. Dados e armazenamento

| Caminho | Conteúdo | Git |
|---|---|---|
| `config/default.toml` | Configuração padrão comentada | sim |
| `config/user.toml` | Ajustes do usuário (cidade, cofre, pastas) | **não** |
| `.env` | Chaves opcionais (OpenAI-compat, Spotify) | **não** (`.env.example` sim) |
| `data/sexta.db` | Memória, conversas, lembretes (SQLite WAL) | não |
| `data/cerebro/` | Cérebro em Markdown | não |
| `data/vault_index.db` | Índice FTS5 do cofre e do cérebro | não |
| `data/models/` | Kokoro, Vosk, Whisper (baixados por `scripts/download_models.py`) | não |
| `data/logs/` | Logs rotativos | não |
| `medias/` | Capturas reais da interface; capturas do teste de notícias reais | sim |
| `reports/` | Relatórios (pesquisa de voz/Obsidian, teste de notícias) | sim |

---

## 8. Instalação e execução (Windows)

**Instalador de 1 clique (sessão 05):** `INSTALAR.bat` encontra o Python 3.11–3.13 (`py -3.x`, pastas padrão,
PATH ignorando o alias `WindowsApps` da Microsoft Store) ou baixa o oficial do python.org e instala por usuário;
depois `scripts/installer.py` (só biblioteca padrão):
1. copia para `%LOCALAPPDATA%\Programs\SEXTA-FEIRA` (atualização preserva `data\`, `.env`, `config\user.toml`;
   marcador `.sexta-install`; fecha a instância aberta via `/api/control` antes);
2. `.venv` + `pip install -r requirements.txt`;
3. `download_models.py vosk whisper`;
4. Ollama oficial (`OllamaSetup.exe /VERYSILENT`, por usuário, com confirmação) e `ollama pull` do modelo por RAM
   (≥ 15 GB: `qwen3.5:9b` → `qwen3:8b` → …; senão `qwen3.5:4b` → `qwen3:4b` → `qwen3:1.7b`), gravado em
   `user.toml` só se a chave não existir; pergunta a cidade;
5. atalhos (`python -m sexta.shell.autostart install`): Menu Iniciar, Desinstalar, Inicialização (`--standby`) e,
   opcionalmente, Área de Trabalho;
6. inicia em segundo plano. `DESINSTALAR.bat` → `scripts/uninstall.py` (só age em pasta com marcador; mantém a
   memória por padrão; não remove o Ollama).

Desenvolvimento: `py -3.11 -m venv .venv` · `.venv\Scripts\python -m pip install -r requirements.txt` ·
`.venv\Scripts\python -m sexta` · `python scripts\doctor.py` · `python scripts\news_live_test.py` ·
`python scripts\voice_check.py`.

### 8-A. Segundo plano e voz (sessão 05)
- **Instância única** (`sexta/shell/instance.py`): `data/instance.json` (porta, pid, token aleatório por execução);
  `POST /api/control` aceita só `show|activate|ping|quit`, só de 127.0.0.1 e com o token. Abrir pelo Menu
  Iniciar com a Sexta rodando = mostrar o painel.
- **Despertar:** `--standby` cria a janela oculta; quando a ativação a mostra, `DesktopShell` emite
  `window.reveal` e a interface toca a sequência "Despertando" (anéis de onda + diagnóstico rápido).
  `[ui] auto_hide_minutes` (3) devolve o painel à bandeja após minutos em espera.
- **Voz:** `EdgeTTS` (`edge-tts`, MP3 decodificado com PyAV), voz padrão `pt-BR-FranciscaNeural` (vozes "Multilingual" bloqueadas: misturavam espanhol), `rate` 1,06,
  `pitch_hz = -4`; reserva automática Francisca → Gemini (se `GEMINI_API_KEY`) → WinRT → Kokoro → SAPI; após cair
  para a reserva, o Speaker tenta a principal de novo em 60 s. Timbre `sexta/tts/fx.py` por presets
  (`ia_acolhedora`, `holograma`, `natural`, `personalizado`): EQ (calor/presença/ar), compressão suave,
  duplicação curta, cintilação nos agudos e ambiência curta — sem modulação em anel.
- **Latência da fala:** trechos sintetizados em paralelo (`parallel` por provedor; Edge = 4), `trim_silence`
  no início/fim de cada trecho, pausas de 80/160 ms, cache `data/tts_cache` (frases ≤ 160 caracteres, 400
  arquivos) e `prewarm` das frases comuns da persona na inicialização.
- **Logo e atualização:** `sexta/shell/icon.py` (logo vetorial próprio, ICO multi-tamanho), `webview.start(icon=)`
  + `SetCurrentProcessExplicitAppUserModelID`; `ATUALIZAR.bat` → `installer.py --update` (sem perguntas,
  atalhos com `--keep`, não reinstala o Ollama nem baixa modelo já instalado).
- **Retomada:** o Speaker guarda o trecho não dito (`remainder`); o orquestrador guarda `resume_text` (15 min)
  e atende "pode continuar / onde você parou / o que você estava falando" sem precisar do modelo; pedido
  cortado antes da resposta é refeito.
- **Ollama:** `pick_model` (configurado → candidatos → qualquer instalado), `ollama serve` oculto se instalado e
  parado, `warmup` com `keep_alive` 30 min.

---

## 9. Qualidade: testes e medições

### 9.1 Suíte automatizada (115 testes, cerca de 9 s): `python -m pytest`

| Arquivo | Cobre |
|---|---|
| `test_security.py` | PathGuard (limites, symlink), níveis de política, clique × voz, mutação de argumentos, cancelamento de confirmação. |
| `test_memory.py` | Persistência, FTS, rejeição de dados sensíveis. |
| `test_routes.py` | 31 frases do roteador offline + frase desconhecida. |
| `test_finance_radar.py` | Parsers Yahoo/brapi/BCB no formato real, reserva da brapi, horário da B3, afinidade e adaptação do perfil, radar (sem repetição, horário de silêncio, não troca o cache). |
| `test_providers_orchestrator.py` | Cadeia de provedores, fala antecipada, ordem do briefing, replay, esquema JSON no Ollama. |
| `test_news_voice_tools.py` | Parser RSS, datas do fato, ranking, divisão de frases, normalização pt-BR (incluindo datas, moedas, URLs). |
| `test_brain.py`, `test_brain_learning.py` | Vault, habilidades, relevância, agenda do estudo, temas, keep-awake. |
| `test_productivity.py` | Lembretes, clima (parse), briefing diário. |

### 9.2 Verificações de ponta a ponta (contêiner Linux)

- **Sessão E2E com Kokoro real**: hora (cerca de 5 s), lembrete, listagem, mapa neural, habilidades, modos de
  janela, busca nas notas, resumo do dia (cerca de 18 s, dominado por rede e síntese), "pare" durante a fala,
  replay + stop, estudo sem IA. Sem erros no log.
- **Bancada de voz (13 frases)**: RTF de 0,22–0,27; 1ª frase em cerca de 0,7–1,9 s (antes da divisão em
  orações, eram 2,4 s); pico −1,4 dBFS; 0% de clipping.
- **Playwright**: boot, tela principal, confirmação, briefing (centro + laterais), toasts, mapa neural,
  habilidades; nenhum erro de console.
- **Teste de notícias**: pipeline completo validado com feed local (coleta, validação de imagem, narração,
  capturas). **A execução com feeds reais não foi possível no contêiner** (o proxy bloqueia os sites de
  notícias): deve ser feita no PC.

### 9.3 Bugs encontrados e corrigidos nas últimas rodadas

- `confirm.resolved` gerava `UnboundLocalError` quando a confirmação era cancelada. Agora nega por padrão.
- O encerramento fechava o SQLite com um turno em andamento. Agora cancela e aguarda o turno antes.
- "Como está o sistema" não era roteado. Rota ampliada e testada.
- O texto do boot se sobrepunha ao rótulo de estado. Corrigido com revelação escalonada.
- TDZ em `briefing` no `setLayout`; o evento `ui.skills.open` era bloqueado (renomeado para `skills.open`);
  BM25 com idf≈0 em corpus pequeno (relevância passou a usar sobreposição de termos); o learner deixava
  `running=True` num retorno antecipado; cálculo da noite-alvo do keep-awake; régua do HUD sobre o texto;
  timeouts do clima reduzidos (10 → 6 s).

---

## 10. Limitações conhecidas e riscos

1. **Nada foi executado ainda no Windows real** por este agente. Todo o código específico do Windows (WinRT,
   pycaw, pywin32, WebView2, atalho global) foi escrito conforme a documentação, mas precisa de validação no
   PC (checklist em `HANDOFF_CODEX.md` §10).
2. **STT e wake word não foram testados com microfone real** (o contêiner não tem áudio, e o download dos
   modelos Vosk e Whisper foi bloqueado pelo proxy).
3. **Ollama não foi testado ao vivo** (ausente no contêiner). O estudo autônomo e o modo conversa livre
   dependem dele.
4. Sem placa de vídeo, o `backdrop-filter` do WebView2 pode pesar. Existe o modo "efeitos leves" e há suporte
   a `prefers-reduced-motion`.
5. Em Modern Standby na bateria, o Windows pode ignorar o `keep_awake`.
6. Barge-in com alto-falantes (sem fone) tende a disparar com a própria voz. Por isso vem desligado por
   padrão.
7. Feeds do Google Notícias não trazem imagem (o link é um redirecionamento). Esses cartões ficam só com
   texto.
8. Spotify via API exige conta Premium para controlar a reprodução; sem ela, o app abre o Spotify e usa as
   teclas de mídia.
9. A licença GPL-3 do espeak-ng/phonemizer é adequada para uso pessoal. Para distribuir comercialmente,
   avaliar a troca do fonemizador.

---

## 10-A. Perfil, mercado e radar (detalhes)

- **Fontes de mercado:**
  - Yahoo Finance, endpoint de gráfico v8: não oficial e sem chave; pode limitar acesso (429).
  - brapi.dev, como reserva para a B3: `BRAPI_TOKEN` gratuito e opcional no `.env`.
  - Banco Central SGS: oficial; Selic 432, IPCA 433/13522, dólar 1; licença ODbL, então a fonte é sempre citada.
- **Garantias:**
  - nenhuma cotação é estimada; falhas são informadas;
  - não há compra, venda ou acesso a corretora;
  - os dados trazem um aviso de que não são recomendação de investimento.
- **Feeds novos:**
  - Mercado: InfoMoney, Money Times, Exame, Google Notícias (Ibovespa/ações; Nasdaq/S&P/Nvidia).
  - IA: TechCrunch, The Verge, MIT Technology Review, Google AI, Hugging Face.
  - Tecnologia: Ars Technica, Canaltech, Olhar Digital.
  - Total: 29 feeds.
- **Radar:**
  - roda a cada `poll_minutes`, com pontuação `0,6 × afinidade + 0,4 × relevância`, limiar `min_score`;
  - avisa no máximo 2 itens por ciclo, prefere notícias com foto e ignora notícias com mais de 12 h;
  - os IDs já vistos ficam salvos (kv) para não repetir depois de reiniciar.
- **Interface:**
  - toasts com a foto da matéria, mais fonte e idade; clique abre a matéria;
  - cartão de cotações com ▲/▼ colorido e indicadores com data;
  - núcleo com 14 anéis animados independentes; o modo efeitos leves esconde os anéis mais pesados.
- **Pendência:** os dados de mercado e os feeds não puderam ser consultados ao vivo no contêiner (rede
  bloqueada). Os parsers foram testados com respostas no formato real. Validar no PC com
  `python scripts\news_live_test.py` e perguntando "como está a bolsa hoje".

## 10-B. Visual "blueprint" e rotina de bom dia (referência em vídeo do usuário)

- **Tema `azul`** (padrão): fundo azul royal com grade de planta técnica (sprite em cache, linhas mestras a
  cada 5 células); vidro azul-marinho com borda luminosa. O tema `ciano escuro` continua disponível.
- **Núcleo `fios`** (padrão): 24 laços de energia em planos inclinados, deformados por ondas lentas, com
  centelhas percorrendo os fios. Eles vibram com o nível da voz. Os brilhos são feitos com dois traços, sem
  `shadowBlur`. A opção "Esfera geodésica com anéis" continua em Configurações → Núcleo.
- **Rotina de bom dia** (`morning_briefing`, gatilhos "bom dia", "me atualize", "briefing" ou "sim" na
  saudação):
  1. cartão central "Atualizando o radar de notícias…" com as etapas acendendo;
  2. cartões narrados um a um no centro: agenda de hoje (ou "agenda livre"), clima, "Pedem sua atenção"
     (lembretes atrasados e avisos de mercado do radar), mercado (lista de ativos e Selic) e notícias com foto;
  3. os cartões já apresentados se alinham numa fileira embaixo; no fim, todos ficam em fileira e o centro fica
     livre.
- Clicar num cartão relê aquele cartão. Cartões de fontes que falharem são omitidos.
- Arquivos: `sexta/core/briefing_cards.py` e `Orchestrator.morning`; `frontend/js/briefing.js` (`loading`,
  `renderCard` por tipo, geometria em fileira); `core.js` (`drawStrands`, `gridSprite`).
- E-mail ("Pedem sua atenção" no vídeo de referência): ainda não implementado. Planejado como IMAP somente
  leitura (`docs/06`).

## 11. Histórico (resumo por sessão)

| Sessão | Entregas |
|---|---|
| 01 | Arquitetura completa, núcleo asyncio, servidor/UI, estados, ativação, 40 ferramentas, segurança (PathGuard, PermissionManager, confirmação), memória, notícias com duas datas, Spotify, docs 01–05, HANDOFF. |
| 02 | Robustez, provedores com fallback, TTS WinRT/SAPI/Piper, doctor, instalação Windows, testes. |
| 03 | Pesquisa de voz (ElevenLabs × locais) e Obsidian; Kokoro como padrão; normalização e efeitos; anéis estilo próprio; cérebro Obsidian (vault, habilidades, learner noturno, anúncio, mapa neural 3D, aba Habilidades, 5 ferramentas). |
| 04 (cont.) | Visual no estilo da referência do usuário: tema azul com grade, núcleo de fios de energia, rotina de bom dia com cartões narrados (agenda, clima, atenção, mercado, notícias) que se alinham em fileira; 115 testes. |
| 04 | Perfil adaptativo (finanças/tecnologia/IA), mercado real (Yahoo/brapi/BCB), radar sempre ligado com avisos ilustrados, 13 feeds novos, 14 anéis animados no núcleo, catálogo de funções (`docs/06`), 112 testes. |
| 05 | voz neural online gratuita (Edge: Francisca/Antônio) com timbre "IA acolhedora" (sem modulação em anel, que soava metálica) e voz Gemini opcional; tema azul mais escuro; cérebro Ollama automático (escolhe o modelo instalado, liga o servidor oculto, pré-carrega o modelo); retomada após interrupção ("pode continuar"); segundo plano com instância única, animação de despertar, auto-ocultar e início com o Windows; instalador de 1 clique (`INSTALAR.bat` + `scripts/installer.py`, sem admin) e desinstalador; 126 testes. |
| 05 (cont.) | fala sem atrasos — trechos sintetizados em paralelo (até 4 requisições), silêncio do motor cortado, pausas menores, cache de frases curtas e pré-carregamento das saudações; só vozes pt-BR puras (as "Multilingual" liam trechos com fonética de espanhol): padrão Francisca, ritmo 1,06; logo próprio (barra de tarefas com ID de aplicativo próprio, bandeja, atalhos e aba); `ATUALIZAR.bat` (atualização rápida sem perguntas, preserva memória, configurações, atalhos e modelo); 130 testes. |
| 03 (cont.) | Briefing narrado com janelas de vidro; toasts; HUD de vidro, grade holográfica, moldura e telemetria; sons WebAudio; voz com 1ª oração antecipada e pausas; bancada de voz; JSON Schema no Ollama; keep-awake; boot cinematográfico; normalização de datas e moedas; `medias/`; teste de notícias reais; proxy do sistema; 3 bugs corrigidos; documentação profissional. |

O histórico detalhado, com cada decisão, está em `docs/LOG_DE_DESENVOLVIMENTO.md`. Os commits estão no
branch `claude/lucid-gates-kxdqwh`; o `main` foi avançado (fast-forward, sem force) até o mesmo commit.

---

## 12. Próximos passos (ordem recomendada para o Codex)

1. **No Windows:** `INSTALAR.bat` → "Sexta-feira, hora de trabalhar" → `python scripts\doctor.py` na pasta
   instalada → corrigir cada falha.
2. Percorrer o checklist de `HANDOFF_CODEX.md` §10: ativação por voz (frase completa e depois o nome),
   STT, voz Kokoro, confirmação (clique e voz), arquivos na Lixeira, volume e mídia, janelas, Spotify,
   lembretes, clima.
3. `python scripts\news_live_test.py` para validar feeds e imagens reais. Conferir as capturas em `medias/` e
   o relatório em `reports/`. Remover ou trocar feeds que falharem em `config/user.toml`.
4. Instalar o Ollama e `qwen3:8b`. Testar conversa livre, fala antecipada e "estude sobre X". Conferir a
   habilidade no mapa e no Obsidian.
5. Empacotamento: PyInstaller (one-folder) + atalho + início com o Windows (`set_autostart`, com
   confirmação).
6. Wake word dedicada: treinar o openWakeWord com o nome definitivo (proposta: ASTÉRIA; ver
   `docs/04_IDENTIDADE_E_DESIGN.md`).
7. Voz própria (pedido do usuário para depois): dataset gravado com consentimento, depois fine-tune e
   exportação para ONNX (`docs/VOZ.md`).
8. Melhorias de produto: agenda local (ICS), e-mail só leitura, resumo de PDFs, modo "foco" (Spotify +
   bloqueio de notificações), painel de logs de auditoria na UI.

### 12.1 Regras para quem continuar

- Manter as regras do §2.1 sem exceção. Toda nova ferramenta deve ter `Args` (pydantic), `risk`,
  `confirmation()` quando o risco for MEDIUM ou maior, e teste.
- Não criar ferramenta de shell genérica. Não tocar em antivírus, firewall ou UAC.
- Antes de cada commit: `python -m pytest` e (se possível) `py -3.11 -m compileall -q sexta scripts tests`.
- Atualizar `docs/STATUS_DO_PROJETO.md` e `docs/LOG_DE_DESENVOLVIMENTO.md` a cada checkpoint.
- Não usar créditos pagos (ElevenLabs etc.) nem clonar vozes de terceiros.
