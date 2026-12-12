# 03 — Arquitetura

## Visão geral

Um único processo Python (asyncio) hospeda o **núcleo** do assistente. A interface é uma página web local
servida pelo próprio núcleo e exibida numa janela nativa (pywebview/WebView2). A comunicação núcleo↔UI é
um WebSocket em `127.0.0.1` protegido por token aleatório gerado a cada execução.

```
┌──────────────────────────────── processo sexta (Python) ─────────────────────────────────┐
│ shell/desktop.py (thread principal)      núcleo asyncio (thread própria)                 │
│ ├─ janela pywebview  ◄──HTTP/WS(token)──► server/app.py ◄──► EventBus ◄──► Orchestrator  │
│ ├─ bandeja (pystray)                                             │           │           │
│ └─ atalho global (RegisterHotKey)                                │      StateMachine     │
│                                                                  │           │           │
│ voice/  microfone ─► wake word ─► VAD ─► STT ────────────────────┤      Persona          │
│ tts/    Speaker ◄─ normalizador pt-BR ◄─ provedor (Kokoro/WinRT/SAPI) ◄─ efeitos         │
│ brain/  Agent ─► LLMProvider (Gemini │ Groq │ offline)                                  │
│         ├─► habilidades relevantes (SkillStore) entram no prompt                          │
│         └─► ToolRegistry ─► PermissionManager ─► tools/* ─► auditoria                     │
│ brain/  Vault (índice FTS5 + grafo) · SkillStore (notas) · Learner (estudo noturno)       │
│ memory/ SQLite WAL (conversas, memórias FTS5, auditoria, kv)                             │
│ news/   RSS + dedup + ranking + imagens      web/  busca + extração de texto             │
└──────────────────────────────────────────────────────────────────────────────────────────┘
          data/cerebro/  (cofre Obsidian da Sexta, gravável só por ela)   seu cofre (somente leitura)
```

## Estrutura de pastas

```
sexta/
  __main__.py            `python -m sexta` (--standby, --compact, --browser, --no-window, --no-voice, --port)
  app.py                 composition root: monta serviços, liga eventos, trata comandos da UI, ciclo de vida
  config.py              modelos pydantic + TOML (default/user/ui_overrides) + .env
  core/                  events.py (pub/sub) · state.py (estados) · orchestrator.py (ativação, turnos, briefing,
                         anúncio de habilidades, interrupção) · persona.py (falas) · logging_setup.py
  brain/                 agent.py (laço de tool calling) · prompts.py · providers/ (openai_compat para Gemini/Groq,
                         offline, scripted) · vault.py (índice/grafo do Obsidian) · skills.py (habilidades) ·
                         learner.py (estudo autônomo)
  tools/                 base.py · registry.py · system.py · apps.py · files.py · web.py · productivity.py ·
                         spotify.py · memory_tools.py · brain_tools.py · winapi.py (Win32 via ctypes)
  security/              permissions.py (risco, confirmações por hash, taint) · paths.py (raízes, bloqueios)
  memory/store.py        SQLite + FTS5
  news/aggregator.py     feeds, datas, deduplicação, ranking, imagens og:image
  web/search.py          busca (DuckDuckGo HTML) + extração de texto legível
  voice/                 engines.py (Vosk, openWakeWord, faster-whisper) · input.py (captura, VAD, modos)
  tts/                   providers.py (Kokoro, WinRT, SAPI, Piper, ElevenLabs-desligado, nulo) · normalize.py ·
                         fx.py (efeitos) · speaker.py (pipeline frase a frase, interrupção, envelope)
  server/app.py          aiohttp: estáticos, /ws com token, CSP
  shell/                 desktop.py (janela, bandeja, atalho) · icon.py
frontend/
  index.html · css/main.css
  js/                    app.js (orquestra a UI) · core.js (núcleo holográfico) · news.js (panorama) ·
                         briefing.js (apresentação + notificações) · brain.js (mapa neural) · ws.js
config/default.toml      padrão comentado (sobrescrito por config/user.toml)
data/ (gitignored)       sexta.db, vault_index.db, cerebro/, models/, logs/, voice_check/
scripts/                 install/run (Windows), doctor, download_models, voice_check, check_feeds, fixture_feeds,
                         create_shortcut
tests/                   pytest: unidade + integração (servidores falsos de LLM/feeds, provedor roteirizado)
```

## Comunicação entre módulos

**EventBus** (tópicos string, payload dict). Módulos publicam fatos; não chamam a UI diretamente.

| Tópico | Origem | Uso |
|---|---|---|
| `state.changed` | StateMachine | UI anima o núcleo |
| `audio.level` | AudioInput/Speaker | visualizador (limitado a ~20 Hz) |
| `wake.detected` | WakeWord | Orchestrator ativa |
| `transcript.partial/final` | STT | legenda na UI |
| `assistant.message` / `assistant.delta` | Agent | chat |
| `tool.started/finished` | Registry | cartões de tarefa |
| `confirm.request` / `confirm.resolved` | PermissionManager | diálogo de confirmação |
| `news.progress` / `news.item` / `news.done` | NewsAggregator | cartões progressivos |
| `news.briefing{stage}` / `news.focus{id,index,total}` | Orchestrator | apresentação narrada (centro/laterais) |
| `learning.started/progress/skill/finished/status` | Learner | atividade, notificações, anúncio |
| `skill.used` | Agent | contagem de uso das habilidades |
| `skills.open` / `brain.graph` / `skills.list` | ferramentas / app | aba Habilidades e mapa neural |
| `ui.layout{mode}` | ferramentas / Orchestrator | conversa · news · briefing · brain |
| `ui.*` | UI (via WS) | comandos do usuário (nunca reenviados à UI, exceto `ui.layout`) |

## Protocolo UI ↔ núcleo (WebSocket JSON)

`{"type": "<tópico>", "data": {...}}`. A UI envia: `ui.hello{token}`, `ui.text{text}`, `ui.ptt{active}`,
`ui.stop`, `ui.mic{enabled}`, `ui.confirm{id, approved}`, `ui.news{categories?}`, `ui.memory.list`,
`ui.memory.delete{id}`, `ui.window{mode}`, `ui.open_url{url}` (só http/https), `ui.status`, `ui.setting{key,value}`,
`ui.history.*`, `ui.brain.graph{highlight}`, `ui.skills.list`, `ui.skills.status{id,status}`, `ui.study.now`. O núcleo envia os tópicos da tabela acima
mais `hello.ok{identity, config pública, estado}`.

## Máquina de estados

```
STANDBY ──wake/ptt/texto──► LISTENING ──fim de fala──► PROCESSING ──┬─► SPEAKING ──► AWAITING ──(timeout)──► STANDBY
   ▲                            ▲                                   ├─► SEARCHING ──► PROCESSING
   │                            └──────────── follow-up ◄───────────┤
   │                                                                ├─► EXECUTING ──► PROCESSING
   └──────────────── ui.stop (de qualquer estado) / erro recuperado ◄┴─► ERROR
```

`ui.stop`/comando "pare" cancela: tarefa do agente (asyncio cancel), fala em andamento, busca de notícias,
e nega confirmações pendentes.

## Fluxo do agente com segurança

1. Agent monta mensagens: sistema (persona + regras + data/hora local) + memórias relevantes (FTS) +
   histórico recente + entrada.
2. Provider retorna texto e/ou `tool_calls`.
3. Para cada chamada: Registry valida argumentos com pydantic → PermissionManager decide:
   - `READ` (consultas): executa.
   - `LOW` (abrir app/URL, mídia, salvar memória): executa e registra.
   - `MEDIUM` (fechar app, criar arquivos, autostart): **confirmação**.
   - `HIGH` (mover/renomear/excluir arquivos pessoais): **confirmação detalhada** (arquivo, local,
     operação, consequências). Autorização vale **uma vez**, vinculada ao hash dos argumentos.
   - `FORBIDDEN`: nunca (shell arbitrário, admin, segurança do sistema).
   - Se o turno contém conteúdo da web (não confiável), ações ≥ LOW que não foram pedidas
     explicitamente exigem confirmação ("taint" de procedência).
4. Resultado volta ao LLM como mensagem `tool`; limite de passos (padrão 6) e de tempo.
5. AuditLog registra: ferramenta, argumentos, decisão, resultado resumido, horário.

## Cérebro e aprendizado autônomo

```
Learner (a cada 5 min) ── janela noturna + PC ocioso + IA real? ──► tópicos (lacunas → interesses → aprofundar)
   └─► web.search ─► fetch_text (≤3 páginas, conteúdo marcado como não confiável)
       └─► LLM sem ferramentas, saída JSON pedida ao provedor ─► SkillStore.validate (injeção, ≥2 passos,
           só ferramentas read/low/medium, links removidos) ─► nota em data/cerebro/Habilidades ─► Mapa Neural.md
           └─► kv "learning_unannounced" ─► na próxima ativação: fala + ui.layout{brain, highlight}
Agent (cada pedido) ─► SkillStore.relevant (BM25 + sobreposição de termos) ─► bloco no prompt
                      └─ habilidade "nova" (não aprovada) ⇒ turno contaminado ⇒ ações pedem confirmação
```

## Apresentação de notícias (briefing)

`present_news` (ferramenta) marca `turn.followup`; após a frase de introdução o Orchestrator publica
`news.briefing{start, items}` e, para cada notícia, `news.focus` seguido da narração (`Persona.news_line`). A UI
(`briefing.js`) centraliza a notícia em foco e acomoda as anteriores em duas colunas laterais com transições FLIP;
"pare"/Esc interrompe e encerra a apresentação.

## Persistência

`data/sexta.db` (SQLite WAL): `conversations`, `messages`, `memories` + `memories_fts`, `audit_log`,
`kv` (estado como "armado", lembretes, lacunas e fila de anúncios do estudo, usos de habilidades).
`data/vault_index.db`: índice derivado das notas (pode ser apagado). `data/cerebro/`: cofre Obsidian da Sexta
(Habilidades/, Diario/, Mapa Neural.md). Logs em `data/logs/`. Modelos em `data/models/`.

## Execução em segundo plano

- Inicia com o Windows (opcional, `HKCU\...\Run`, `pythonw -m sexta --standby`).
- Em standby: janela oculta (não destruída — reabre instantaneamente), animações pausadas pela
  `visibilitychange`, só captura + wake word ativos.
- Bandeja: abrir, mutar microfone, parar, sair. Atalho global: Ctrl+Alt+Espaço (configurável).

## Extensibilidade

Novas integrações = um módulo em `sexta/tools/` que define ferramentas (`Tool` + modelo pydantic de
argumentos + nível de risco) e é registrado em `tools/__init__.py`. Novos provedores de voz/LLM implementam
as interfaces base e são selecionados por configuração — nada no restante do sistema muda.
