# 03 — Arquitetura

## Visão geral

Um único processo Python (asyncio) hospeda o **núcleo** do assistente. A interface é uma página web local
servida pelo próprio núcleo e exibida numa janela nativa (pywebview/WebView2). A comunicação núcleo↔UI é
um WebSocket em `127.0.0.1` protegido por token aleatório gerado a cada execução.

```
┌──────────────────────────── processo sexta (Python) ─────────────────────────────┐
│                                                                                  │
│  shell/ (thread principal)        core/ (loop asyncio em thread própria)          │
│  ├─ pywebview window  ◄──HTTP/WS──► server/ (aiohttp)  ◄──► EventBus ◄──► Orchestrator
│  ├─ tray (pystray)                                              │          │       │
│  └─ hotkey (RegisterHotKey)                                     │          ▼       │
│                                                                 │   StateMachine   │
│   voice/ ── AudioInput ─► WakeWord ─► Listener(VAD) ─► STT ─────┤                  │
│   tts/   ◄──────────────── Speaker(provider + FX) ◄─────────────┤                  │
│   brain/ ── Agent ─► LLMProvider (ollama | openai_compat | offline)                │
│            └─► ToolRegistry ─► PermissionManager ─► tools/* ─► AuditLog           │
│   memory/ ── SQLite (conversas, memórias, auditoria, cache)                        │
│   news/ ── feeds RSS + imagens + ranking      web/ ── busca + extração             │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## Estrutura de pastas

```
sexta/                    pacote Python (nome interno)
  __main__.py             `python -m sexta` (flags: --no-window, --browser, --no-voice, --port)
  app.py                  montagem das dependências (composition root) e ciclo de vida
  config.py               modelos pydantic + carregamento TOML/.env
  core/
    events.py             EventBus assíncrono (pub/sub por tópico, sem acoplamento)
    state.py              AssistantState + StateMachine (transições válidas, histórico)
    orchestrator.py       fluxo: ativação → escuta → cérebro → fala; interrupção imediata
    persona.py            identidade, saudações por horário, frases de personalidade
    logging_setup.py      logs rotativos
  server/
    app.py                aiohttp: estáticos da UI + /ws + /api/health
    protocol.py           mensagens tipadas UI↔núcleo
  shell/
    window.py             pywebview (modo cheio/compacto/sobreposto)
    tray.py               bandeja do sistema
    hotkey.py             atalho global (Windows)
  voice/
    audio.py              captura (sounddevice) + nível RMS para a UI
    wake.py               WakeWordEngine: VoskGrammarWake, OpenWakeWordWake
    listener.py           gravação do comando com VAD por energia/Silero
    stt.py                STTEngine: FasterWhisperSTT, VoskSTT
  tts/
    base.py               TTSProvider (synthesize → PCM float32 + sample_rate)
    sapi.py, piper.py, kokoro.py, elevenlabs.py
    fx.py                 cadeia de efeitos "levemente robótica"
    speaker.py            fila de fala, reprodução, envelope de amplitude, interrupção
  brain/
    providers/base.py     LLMProvider, Message, ToolCall
    providers/ollama.py, openai_compat.py, offline.py, scripted.py (testes)
    agent.py              laço de raciocínio + tool calling + limites
    prompts.py            prompt de sistema (persona, regras de segurança, data/hora)
  tools/
    base.py               Tool, RiskLevel, ToolResult, ToolContext
    registry.py           registro, JSON Schema, despacho validado
    system.py apps.py media.py files.py web.py news.py spotify.py memory_tools.py
  security/
    permissions.py        política por risco + confirmações vinculadas a argumentos
    paths.py              raízes permitidas, caminhos proibidos, normalização
    audit.py              registro de operações (SQLite + arquivo)
  memory/store.py         SQLite + FTS5
  news/                   feeds.py, aggregator.py, images.py, dates.py
  web/                    search.py, extract.py
frontend/                 index.html, css/, js/ (núcleo, painéis, cartões, ws)
config/default.toml       configuração padrão versionada (o usuário sobrescreve em config/user.toml)
data/                     (gitignored) banco, logs, modelos baixados
scripts/                  instalação Windows, autostart, verificação de feeds, download de modelos
tests/                    pytest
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
| `ui.*` | UI (via WS) | comandos do usuário |

## Protocolo UI ↔ núcleo (WebSocket JSON)

`{"type": "<tópico>", "data": {...}}`. A UI envia: `ui.hello{token}`, `ui.text{text}`, `ui.ptt{active}`,
`ui.stop`, `ui.mic{enabled}`, `ui.confirm{id, approved}`, `ui.news{categories?}`, `ui.memory.list`,
`ui.memory.delete{id}`, `ui.window{mode}`, `ui.open_url{url}`. O núcleo envia os tópicos da tabela acima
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

## Persistência

`data/sexta.db` (SQLite WAL): `conversations`, `messages`, `memories` + `memories_fts`, `audit_log`,
`kv` (estado como "armado" e última execução). Logs em `data/logs/`. Modelos em `data/models/`.

## Execução em segundo plano

- Inicia com o Windows (opcional, `HKCU\...\Run`, `pythonw -m sexta --standby`).
- Em standby: janela oculta (não destruída — reabre instantaneamente), animações pausadas pela
  `visibilitychange`, só captura + wake word ativos.
- Bandeja: abrir, mutar microfone, parar, sair. Atalho global: Ctrl+Alt+Espaço (configurável).

## Extensibilidade

Novas integrações = um módulo em `sexta/tools/` que define ferramentas (`Tool` + modelo pydantic de
argumentos + nível de risco) e é registrado em `tools/__init__.py`. Novos provedores de voz/LLM implementam
as interfaces base e são selecionados por configuração — nada no restante do sistema muda.
