# 05 — Testes e limitações

Ambiente de desenvolvimento: contêiner Linux sem áudio, sem Windows e com rede restrita a registros de pacotes.
Por isso cada item abaixo diz **como** foi verificado.

## Legenda
✅ funcionando e testado aqui · 🟡 implementado, testado parcialmente (simulação local/protocolo) — **validar no Windows** ·
📝 planejado (não implementado)

## Situação por funcionalidade

| Área | Estado | Como foi verificado |
|---|---|---|
| Núcleo (eventos, estados, orquestrador, interrupção) | ✅ | pytest (`test_activation_flow`), smoke test via WebSocket |
| Interface (núcleo animado, estados, chat, telemetria, confirmação, memória, compacto) | ✅ | Chromium/Playwright, sem erros de console, capturas 1440×900 e 440×640 |
| Painel de notícias (cartões progressivos, masonry, FLIP, filtros, datas, dedupe, relevância) | ✅ com feeds locais / 🟡 feeds reais | `scripts/fixture_feeds.py` + Playwright; parsing/ranking em pytest. Endereços reais dos feeds não puderam ser acessados daqui |
| Memória (SQLite + FTS5, bloqueio de dados sensíveis, UI para ver/apagar memórias e conversas) | ✅ | pytest |
| Permissões (níveis de risco, confirmação vinculada ao hash, voz × clique, expiração, contaminação por conteúdo web) | ✅ | pytest (`test_security`, `test_agent_delete_*`, `test_web_content_taints_turn`) |
| Limites de arquivos (raízes, `..`, symlink, segredos, executáveis) | ✅ | pytest |
| Busca/organização de arquivos, lixeira | ✅ lógica / 🟡 no Windows | pytest em diretórios temporários |
| Agente com tool calling | ✅ | pytest com provedor roteirizado |
| Ollama (streaming, tools, `think:false`, `tool_name`) | 🟡 | pytest contra servidor falso que imita a API; **não houve Ollama real** |
| Provedor OpenAI-compatível | 🟡 | pytest contra servidor falso |
| Modo limitado offline (roteador pt-BR) | ✅ | pytest (11 frases do prompt original) |
| Abrir apps (Menu Iniciar + aliases), fechar apps (WM_CLOSE → terminate), URLs, pastas | 🟡 | correspondência de nomes em pytest; chamadas Win32 não executáveis aqui |
| Mídia/volume (teclas virtuais, pycaw) | 🟡 | só Windows |
| Captura de tela (Win+PrtSc / Win+Shift+S, oculta a janela antes) | 🟡 | só Windows; roteamento em pytest manual |
| Janelas: focar, minimizar, maximizar, restaurar, área de trabalho, listar (`window_control`) | ✅ correspondência / 🟡 Win32 | pytest com lista de janelas simulada |
| Spotify (PKCE + Web API; fallback `spotify:search:`) | 🟡 | não testado (sem conta/rede) |
| Pesquisa web (ddgs/SearXNG), Wikipédia, leitura de páginas (com bloqueio SSRF) | 🟡 | rede bloqueada aqui |
| Captura de microfone + VAD (Endpointer) | ✅ VAD / 🟡 captura | VAD em pytest com áudio sintético; sem PortAudio aqui |
| Wake word Vosk (gramática) / openWakeWord | 🟡 | modelos não baixáveis aqui |
| STT faster-whisper / Vosk | 🟡 | idem |
| TTS: cadeia de efeitos + envelope | ✅ | pytest |
| TTS: fallback de provedor em tempo de execução; fala frase a frase com interrupção | ✅ | pytest com provedores falsos |
| TTS: WinRT (OneCore) / SAPI / Piper / Kokoro / ElevenLabs | 🟡 | só Windows/modelos; **ElevenLabs desativado por padrão e nunca chamado** |
| Fala pela interface (WAV + envelope quando não há saída local) | ✅ caminho de código / 🟡 áudio | |
| Fala antecipada da 1ª frase durante o streaming do LLM | ✅ lógica / 🟡 com Ollama real | pytest com provedor roteirizado |
| Barge-in opcional (escuta o nome durante a fala) | ✅ lógica / 🟡 com áudio real | pytest com voz falsa; eco do alto-falante não tratado |
| Lembretes/temporizadores persistentes (disparo, cancelamento, roteador offline) | ✅ | pytest |
| Resumo do dia (`daily_briefing`) | ✅ lógica | pytest com notícias/lembretes simulados |
| Previsão do tempo (Open-Meteo) | 🟡 | sem rede externa aqui; caminho sem cidade em pytest |
| Leitura de DOCX/ODT / PDF (pypdf) | ✅ DOCX/ODT / 🟡 PDF com texto | pytest; PDF só testado com página em branco |
| Janela pywebview, bandeja, atalho global, autostart | 🟡 | só Windows |
| Kokoro (pf_dora, int8) + normalizador pt-BR | ✅ Linux / 🟡 Windows | síntese real no contêiner (RTF ≈0,36); pytest do normalizador |
| Cérebro: índice do cofre, habilidades, validação, grafo | ✅ | pytest (`tests/test_brain_learning.py`) |
| Estudo autônomo (agenda, sessão, anúncio ao acordar) | ✅ simulado / 🟡 real | provedor roteirizado + web falsa; falta Ollama + internet reais |
| Mapa neural 3D e aba Habilidades | ✅ | Playwright headless, sem erros de console |

## Desempenho (estimado, a medir no Windows)
- Standby: só captura de áudio + Vosk com gramática (esperado < 5% de um núcleo). UI oculta pausa a animação
  (`visibilitychange`).
- Interface ativa: Canvas 2D com ~200 partículas, 1 fonte de luz, sem WebGL. Medir com o Gerenciador de Tarefas.

## Limitações conhecidas
1. **Spotify só toca automaticamente com Premium** (exigência da API). Sem Premium: abre a busca no app.
2. **Wake word com nome inventado** (ex.: ASTÉRIA) exige treinar um modelo openWakeWord; o Vosk só reconhece
   palavras do vocabulário (ver `docs/VOZ.md`).
3. **ddgs é não oficial**; pode falhar. Alternativa estável: SearXNG auto-hospedado.
4. **Data do acontecimento** só é preenchida quando há data explícita no título/resumo; caso contrário "não informado".
5. Feeds do Google Notícias apontam para links de redirecionamento e quase nunca trazem imagem.
6. Modelos locais pequenos (≤4B) erram mais em tool calling; preferir Qwen3 8B.
7. Transparência real da janela não foi usada (fundo escuro opaco) por compatibilidade com WebView2.
