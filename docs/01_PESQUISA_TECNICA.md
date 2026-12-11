# 01 — Pesquisa técnica e análise de viabilidade

> Projeto SEXTA-FEIRA (nome interno). Pesquisa realizada em 11/12/2026.
> Licenças marcadas com ✅ foram conferidas no metadado oficial do pacote (PyPI, `METADATA`/`License-Expression`).
> Itens marcados com ⚠️ dependem de fontes secundárias ou de termos que mudam com frequência.

## 0. Contexto do ambiente de desenvolvimento

- O desenvolvimento acontece em um contêiner Linux na nuvem; o alvo é **Windows 10/11**.
- A rede do contêiner só alcança registros de pacotes (PyPI/npm). **Não** alcança feeds RSS, Hugging Face,
  alphacephei.com, ollama.com, DuckDuckGo ou Wikipedia. Consequência: modelos de voz/LLM não puderam ser
  baixados aqui, e as integrações de rede foram testadas com *fixtures* e servidores locais simulados.
  Os testes reais dessas integrações ficam marcados como **pendentes no Windows** em `05_TESTES_E_LIMITACOES.md`.

## 1. Como um assistente pessoal funciona (pipeline de referência)

```
microfone ─► [wake word local, sempre ligado, leve]
                 │ detectou
                 ▼
            [VAD + gravação do comando] ─► [STT local] ─► texto
                                                          │
                                   ┌──────────────────────▼───────────────────────┐
                                   │ CÉREBRO (LLM intercambiável + agente)          │
                                   │  • contexto da conversa + memória relevante    │
                                   │  • escolhe ferramentas (tool calling)          │
                                   │  • camada de permissões valida/confirma        │
                                   └──────────────────────┬───────────────────────┘
                                                          ▼
                       [ferramentas: apps, arquivos, web, notícias, Spotify, sistema]
                                                          ▼
                                    resposta ─► [TTS + efeitos] ─► alto-falante
                                             └► [UI: núcleo animado, cartões, chat]
```

Princípios extraídos (Home Assistant Assist, Rhasspy, Mycroft/OVOS, Willow, projetos "Jarvis" open source):

1. **Wake word separado do STT e do LLM.** O detector roda o tempo todo e precisa custar ~1–5% de CPU.
   Só depois da ativação o áudio vai para o STT, que é mais pesado.
2. **STT por segmento, não contínuo.** O VAD corta o comando (fim de fala ≈ 0,6–0,9 s de silêncio) e
   transcreve só esse trecho.
3. **O LLM não executa nada.** Ele *propõe* chamadas de ferramenta; o runtime valida argumentos, aplica
   política de risco, pede confirmação e só então executa (*separação sugestão × execução*).
4. **Degradação elegante.** Sem LLM → roteador de intenções offline (limitado, e dito como limitado).
   Sem microfone → modo texto. Sem internet → funções locais.
5. **Estado explícito.** Uma máquina de estados única (standby, escutando, processando, pesquisando,
   falando, executando, aguardando, erro) dirige UI, áudio e lógica — evita condições de corrida.

## 2. Reconhecimento de voz (STT) em pt-BR

| Opção | Licença | Custo | Local | pt-BR | Observações |
|---|---|---|---|---|---|
| **faster-whisper** (CTranslate2) | MIT ✅ (modelos Whisper: MIT) | grátis | sim | muito bom | `small` int8 em CPU fica várias vezes acima do tempo real (⚠️ estimativas de 6–15× RTF, depende da CPU). `base` para máquinas fracas. Inclui VAD Silero. |
| **Vosk** | Apache-2.0 ✅ | grátis | sim | razoável (small-pt: WER ~33% CommonVoice) | 31 MB, streaming, muito leve; ótimo para **gramática restrita** (wake word/comandos fixos), fraco para ditado livre. Modelo grande FalaBrazil é GPLv3 (1,6 GB). |
| whisper.cpp | MIT | grátis | sim | muito bom | Alternativa a faster-whisper; exigiria binário/bindings extras. |
| Windows Speech (SAPI/WinRT) | proprietário (incluso no Windows) | grátis | sim/online | depende do pacote de idioma | Qualidade inferior; API WinRT exige pacotes extras em Python. |
| APIs em nuvem (Google, Azure, Deepgram) | proprietária | pago após limite | não | ótimo | Descartadas como base (custo + privacidade). |

**Decisão:** faster-whisper (`small`, int8, CPU; configurável) para comandos; Vosk como fallback leve.

## 3. Palavra de ativação

| Opção | Licença | Custo | Palavra própria | Observações |
|---|---|---|---|---|
| **Vosk com gramática restrita** | Apache-2.0 ✅ | grátis | sim, se as palavras existirem no vocabulário do modelo | Reconhecedor limitado a frases como `["sexta feira", "sexta feira hora de trabalhar", "[unk]"]`. Sem treino, funciona hoje com "sexta-feira". |
| **openWakeWord** | código Apache-2.0 ✅; **modelos pré-treinados CC BY-NC-SA 4.0** ⚠️ | grátis (uso pessoal) | sim, treinando um modelo (amostras sintéticas via TTS) | Melhor precisão para palavra única; exige treinar o nome definitivo (notebook/ferramentas da comunidade). |
| Porcupine (Picovoice) | proprietária, chave de acesso | camada gratuita restrita | sim, pelo console | Descartado como padrão: dependência de conta/chave e termos que mudam. |
| LiveKit wakeword | Apache-2.0 ⚠️ | grátis | sim (treino) | Alternativa recente baseada em openWakeWord. |

**Decisão:** interface `WakeWordEngine` com implementação padrão **Vosk-gramática** e implementação
opcional **openWakeWord** (para quando o nome definitivo tiver um modelo treinado). Atalho global
(Ctrl+Alt+Espaço) e botão na UI como "push-to-talk" sempre disponíveis.

Fluxo de ativação pedido: na primeira ativação após iniciar o app, é exigida a frase completa
"Sexta-feira, hora de trabalhar"; depois disso, só o nome. Configurável (`arming_scope = launch|day|never`).

Validação de falso positivo: Vosk retorna confiança por palavra; exigimos confiança média ≥ limiar
(configurável) e janela de *cooldown*.

## 4. Síntese de voz (TTS)

| Opção | Licença | Custo | Local | pt-BR | Observações |
|---|---|---|---|---|---|
| **Kokoro-82M** via `kokoro-onnx` — **adotado como padrão** | código MIT / modelo e vozes Apache-2.0 | grátis | sim | `pf_dora` (fem.), `pm_alex`, `pm_santa` (masc.) | Medido: RTF 0,27 em CPU (int8, 88 MB); fonemas via espeak-ng (GPL-3.0). |
| **Windows WinRT/SAPI** (vozes "Francisca", "Maria"…) | incluso no Windows | grátis | sim | sim | Reserva automática; menos natural; renderizável para WAV. |
| **Piper** (`piper-tts` 1.9) | **GPL-3.0-or-later** ✅ (código); vozes do repositório rhasspy marcadas MIT ⚠️ (cada voz tem *model card* próprio) | grátis | sim | `pt_BR-faber-medium` (masc.), outras | Rápido em CPU, natural. GPL não é problema para uso pessoal (não distribuímos binário fechado). |
| Qwen3-TTS | Apache-2.0 | grátis | sim (GPU) | sim | *Voice design* por descrição; candidato para a voz própria futura com GPU. |
| ElevenLabs | proprietária | **pago/créditos** | não | excelente | **Não usado nesta sessão** (sem créditos). Provedor implementado, desativado por padrão. |
| edge-tts | LGPL/GPL ⚠️; usa serviço não oficial da Microsoft | grátis | não | ótimo | Frágil (quebrou em out/2026, corrigido na 7.3.x). Não incluído. |
| Coqui XTTS | código MPL; **modelo CPML não comercial** | grátis p/ uso pessoal | sim (GPU recomendada) | sim, com clonagem | Clonagem só com voz própria/autorizada. Futuro. |

**"Levemente robótica":** em vez de depender da voz, aplicamos uma **cadeia de efeitos DSP própria**
(numpy) sobre qualquer provedor: modulação em anel sutil, *chorus* curto, filtro passa-altas leve e
pequena reverberação metálica. Assim a identidade vocal fica consistente mesmo trocando o motor.

**Voz própria no futuro:** (a) desenhar voz no ElevenLabs *Voice Design* (sem clonar ninguém);
(b) treinar Piper/Kokoro com voz de um locutor contratado/autorizado; (c) combinar voz neutra + efeitos.
Nunca clonar atores ou personagens.

## 5. Inteligência artificial (LLM)

| Opção | Tipo | Custo | Tool calling | Observações |
|---|---|---|---|---|
| **Ollama** (MIT) + Qwen3 8B / Qwen3 4B | local | grátis | sim (nativo em `/api/chat`) | Qwen3 é a recomendação mais consistente para agentes locais ⚠️; 8B ≈ 8 GB RAM em Q4. 4B para PCs modestos. |
| LM Studio / llama.cpp server | local | grátis | via API compatível OpenAI | Mesmo provedor "OpenAI-compatível". |
| Google Gemini (API) | nuvem | camada gratuita **instável** ⚠️ (relatos de 20 req/dia no Flash em out/2026) | sim | Não confiável como base; útil como reserva. Tem endpoint compatível OpenAI. |
| Groq / OpenRouter (modelos `:free`) | nuvem | camada gratuita com limites ⚠️ | sim | Via provedor OpenAI-compatível. |

**Decisão:** camada `LLMProvider` com dois adaptadores genéricos — `ollama` (nativo) e
`openai_compat` (serve LM Studio, Groq, OpenRouter, Gemini-OpenAI) — mais `offline` (roteador de
intenções em regex/heurística para comandos essenciais, rotulado como "modo limitado").
Cadeia de fallback configurável: `["ollama", "openai_compat", "offline"]`.

Raciocínio e ferramentas: laço de agente (*ReAct* com *function calling*): até N passos, cada
chamada passa pela `PermissionManager`. O prompt de sistema instrui a reconhecer quando não sabe,
pesquisar quando a pergunta envolve fatos atuais e explicar decisões quando pedido.

## 6. Memória

- **SQLite** (domínio público, embutido no Python) com **FTS5** para busca textual.
- Tabelas: `conversations`, `messages`, `memories` (fatos/preferências, com origem e data),
  `audit_log` (operações), `news_cache`.
- Memória de longo prazo **somente com consentimento**: o LLM chama `memory_save`, que é uma
  ferramenta de risco baixo mas exibida na UI; o usuário pode listar/apagar tudo pela interface.
- Recuperação: FTS5 (BM25) sobre memórias + últimas N mensagens. Embeddings (Ollama
  `nomic-embed-text`) ficam como evolução — a interface `MemoryStore.search` já isola isso.
- Filtro de segredos: padrões de senha/token/cartão são bloqueados antes de salvar.

## 7. Pesquisa na internet, notícias e imagens

| Recurso | Opção | Licença/Custo | Observações |
|---|---|---|---|
| Busca web | **ddgs** | MIT ✅, grátis | Metabusca não oficial (DuckDuckGo/Bing/Brave…); pode quebrar ou ser limitada. |
| Busca web | SearXNG auto-hospedado | AGPL, grátis | Opcional, mais estável se o usuário hospedar. |
| Busca web | Brave Search API | ⚠️ desde fev/2026 sem plano grátis; US$5 de crédito/mês com cartão | Opcional, não padrão. |
| Conhecimento | Wikipedia REST API | grátis (CC BY-SA no conteúdo) | Resumos de verbetes. |
| Notícias | **RSS** (g1, BBC Brasil, Agência Brasil, Folha, Google Notícias, The Verge, Ars Technica, MIT Tech Review…) + `feedparser` | BSD-2 ✅, grátis | Datas de publicação vêm do feed (`published`/`updated`). |
| Imagens | `media:content`/`enclosure` do RSS → `og:image` da página | grátis | Busca de `og:image` só para os cartões exibidos, com cache. |
| Extração de texto | `trafilatura` (opcional) / extrator próprio | Apache-2.0 ✅ | Para resumir matérias. |

**Datas:** o cartão mostra **data de publicação** (do feed) e **data do acontecimento** apenas se
extraída explicitamente (ex.: LLM ou padrão "nesta segunda (dd/mm)"); caso contrário, "não informada".
Notícias com publicação mais antiga que a janela pedida (padrão: 24 h / "última noite") são descartadas
ou marcadas como "antiga". Itens sem data são marcados "data desconhecida" e vão para o fim.

**Limites de requisição:** cache por feed (TTL 15 min), `If-Modified-Since`/`ETag`, máximo de
requisições paralelas, deduplicação por URL/título normalizado, `og:image` só sob demanda.

## 8. Automação do Windows

| Função | Abordagem | Licença |
|---|---|---|
| Abrir apps | Indexar atalhos `.lnk` do Menu Iniciar (usuário + todos) + aliases + `os.startfile`; URIs (`spotify:`, `ms-settings:`) | stdlib |
| Processos/fechar | `psutil` (listar), fechamento gracioso com `WM_CLOSE` (pywin32) antes de `terminate` | BSD-3 ✅ / PSF ✅ |
| Disco/CPU/RAM | `psutil` | BSD-3 ✅ |
| Volume | `pycaw` (absoluto) com fallback por teclas de mídia (`SendInput`) | MIT ✅ |
| Mídia (play/pause/próxima) | teclas de mídia virtuais via `ctypes` (`keybd_event`) | stdlib |
| Janelas | pywin32 (`EnumWindows`, `SetForegroundWindow`) | PSF ✅ |
| Arquivos | `os.scandir` limitado a raízes permitidas; lixeira com `send2trash` | BSD-3 ✅ |
| Inicialização com Windows | `HKCU\...\Run` via `winreg` (sem admin) | stdlib |
| Atalho global | `RegisterHotKey` via `ctypes` (sem dependências) | stdlib |
| Bandeja | `pystray` + Pillow | LGPL-3.0 ✅ (uso como biblioteca) / MIT-CMU ✅ |

## 9. Spotify — limitação importante ⚠️

- `PUT /v1/me/player/play` **exige Spotify Premium** (documentação oficial).
- Desde **fev/mar 2026**, apps em *Development Mode* exigem que **o dono do app tenha Premium**, 1 Client ID
  e até 5 usuários de teste (fontes secundárias).
- Portanto, implementamos três níveis honestos:
  1. **Premium + app configurado (OAuth PKCE):** busca a faixa e toca via API no dispositivo ativo.
  2. **Sem API:** abre o app com `spotify:search:<consulta>` (o usuário vê a busca; não toca sozinho).
  3. **Experimental (opcional, desligado por padrão):** após abrir a busca, automação de UI para
     iniciar o primeiro resultado — frágil, depende do layout do app.
- Nenhuma ação de compra/assinatura é automatizada.

## 10. Interface desktop

| Opção | Prós | Contras |
|---|---|---|
| **pywebview (BSD-3 ✅) + HTML/CSS/Canvas** | Python único no backend; WebView2 já vem no Windows 10/11; visual web de alto nível; frameless/on-top; sem etapa de build | Transparência real no WebView2 só nas versões 6.x ⚠️ |
| PySide6/QML (LGPL) | Nativo, animações QML fortes | Curva de QML, visual menos flexível, binário grande |
| Electron | Visual web, ecossistema | ~150 MB+ RAM extra, exige Node + ponte com Python |
| Tauri | Leve | Exige Rust + sidecar Python; complexidade de build |

**Decisão:** backend Python (asyncio + aiohttp) servindo a UI em `127.0.0.1` e WebSocket com token;
janela via pywebview. A mesma UI abre em qualquer navegador para desenvolvimento/testes (Playwright).

## 11. Riscos e mitigação

| Risco | Mitigação |
|---|---|
| Wake word com falsos positivos | Gramática restrita + limiar de confiança + cooldown + indicador visual + mute |
| LLM local lento em CPU | Modelos 4B, *streaming* de texto, respostas curtas por voz, offline router para comandos simples |
| Prompt injection via web | Conteúdo web marcado como não confiável; ferramentas de risco médio/alto sempre pedem confirmação; sem shell genérico |
| APIs gratuitas mudam | Provedores plugáveis, cadeia de fallback, nenhuma dependência obrigatória paga |
| Feeds RSS mudam de endereço | Lista em configuração editável + verificação de saúde (`scripts/check_feeds.py`) |
| Consumo em standby | Só wake word ativo; UI escondida não renderiza animações (`visibilitychange`) |

## 12. Atualização da pesquisa (sessão 03, dez/2026)

Relatório completo de voz e Obsidian: `reports/Voz e Obsidian para Sexta feira.md`. Novos pontos verificados:

| Tema | Achado | Decisão no projeto |
|---|---|---|
| Saída estruturada no Ollama | `/api/chat` aceita `format` com JSON Schema completo; a resposta vem em `message.content` e deve ser validada; também via `response_format` na rota compatível com OpenAI; a nuvem do Ollama não suporta. ([docs](https://docs.ollama.com/capabilities/structured-outputs), [blog](https://ollama.com/blog/structured-outputs)) | O estudo autônomo envia `SKILL_SCHEMA` quando o provedor é Ollama; a validação própria continua obrigatória. |
| Modelo local para pt-BR + ferramentas | Sem benchmark público específico de *tool calling* em português; avaliações gerais apontam Qwen3 8B/14B como mais consistentes, Gemma grande demais para 8 GB. ([Docker](https://www.docker.com/blog/local-llm-tool-calling-a-practical-evaluation/)) | Mantido `qwen3:8b` (4B em PCs modestos); validar no Windows com as frases de `tests/test_routes.py`. |
| Manter o PC acordado à noite | `SetThreadExecutionState(ES_CONTINUOUS \| ES_SYSTEM_REQUIRED)` adia a suspensão por ociosidade sem mudar o plano de energia; sem `ES_CONTINUOUS` só reinicia o timer; em *Modern Standby* na bateria o pedido pode ser ignorado. ([Microsoft](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate), [energia](https://learn.microsoft.com/windows/win32/power/about-power-management)) | Opção `[learning] keep_awake` (desligada por padrão), ativa só de 3 h antes da janela até o fim do estudo. |
| Vidro (`backdrop-filter`) no WebView2 | WebView2 renderiza com GPU por padrão e a Microsoft recomenda animar via CSS; sem aceleração (ex.: área de trabalho remota) o desfoque fica lento. ([WebView2](https://learn.microsoft.com/microsoft-edge/webview2/concepts/performance)) | Animações em CSS/Canvas; opção "Efeitos leves" e suporte a `prefers-reduced-motion`. |
| Obsidian | Gratuito inclusive para uso comercial desde 20/02/2025; cofre = pasta de Markdown; plugin Local REST API (MIT) desnecessário para leitura local. | Cérebro = pasta própria lida/escrita direto em disco; índice FTS5 próprio; nenhum plugin obrigatório. |
| Inteligibilidade da voz | Teste automático de ida e volta (TTS → STT) exige modelos de STT; servidores de modelos bloqueados no ambiente de desenvolvimento. | Bancada `scripts/voice_check.py` mede desempenho e níveis; teste de ida e volta fica para o Windows. |

### Voz própria — caminho técnico recomendado

1. **Voz original e autorizada:** locutor contratado com consentimento por escrito, ou voz sintética desenhada
   (sem imitar pessoas ou personagens).
2. **Dados:** 1–3 h de fala pt-BR limpa (22,05 kHz, mono, sem música/ruído), frases variadas cobrindo números,
   siglas e entonação de perguntas; transcrição revisada.
3. **Modelo:** Piper (VITS) — treino oficial a partir de um *checkpoint* pt-BR existente (ajuste fino, horas em
   GPU de consumo) e exportação ONNX; alternativa com GPU: Qwen3-TTS (Apache-2.0).
4. **Integração:** o pipeline já aceita qualquer provedor `synthesize(texto) → (float32, sr)`; basta apontar `voice`
   para o novo `.onnx` e rodar `scripts/voice_check.py` para comparar RTF e níveis com o Kokoro.

