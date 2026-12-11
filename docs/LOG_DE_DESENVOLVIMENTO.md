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
