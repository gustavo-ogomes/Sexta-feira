# 02 — Stack tecnológica

Todas as tecnologias são gratuitas. Legenda de custo: **OSS** = gratuito e código aberto ·
**GRÁTIS-LIM** = gratuito com limitações · **API** = depende de serviço externo · **PESSOAL** = gratuito
para uso pessoal/não comercial.

## Núcleo (obrigatório)

| Nome | Função | Licença | Custo | Vantagens | Desvantagens | Por que | Alternativa |
|---|---|---|---|---|---|---|---|
| Python 3.11–3.13 | Linguagem do backend | PSF | OSS | Ecossistema de voz/IA, automação Windows | GIL (mitigado com threads/executors) | Todas as libs de voz/IA são Python | — |
| asyncio (stdlib) | Concorrência, barramento de eventos | PSF | OSS | Sem dependências | — | Orquestração de áudio/LLM/UI | trio |
| aiohttp 3.14 | Servidor HTTP+WebSocket local e cliente HTTP | Apache-2.0 + MIT ✅ | OSS | Um pacote para servidor e cliente | — | UI desacoplada por WebSocket | FastAPI+httpx |
| pydantic 2 | Validação de configuração e argumentos de ferramentas, geração de JSON Schema para o LLM | MIT ✅ | OSS | Schema automático p/ tool calling | — | Validação rigorosa = segurança | dataclasses + jsonschema |
| SQLite + FTS5 (stdlib) | Memória, histórico, auditoria, cache | Domínio público | OSS | Arquivo único, busca textual | Sem vetores nativos | Simples e robusto | DuckDB, Chroma |
| python-dotenv | Segredos em `.env` (fora do Git) | BSD-3 ✅ | OSS | Simples | Texto puro no disco | Padrão conhecido | keyring (Credential Manager) |
| tomllib (stdlib) | Leitura de `config/*.toml` | PSF | OSS | Legível | Escrita exige lib | Configuração humana | JSON |

## Interface

| Nome | Função | Licença | Custo | Vantagens | Desvantagens | Por que | Alternativa |
|---|---|---|---|---|---|---|---|
| pywebview 6.2 | Janela desktop (WebView2 no Windows) | BSD-3 ✅ | OSS | Frameless, on-top, fullscreen, leve | Transparência depende do backend | Visual web com shell nativo | Electron, PySide6 |
| HTML/CSS/JS (ES modules, sem build) | UI | — | OSS | Sem Node no runtime; fácil para Codex | Sem tipagem | Iteração rápida | React+Vite |
| Canvas 2D | Núcleo animado, partículas, visualizador de áudio | — | OSS | Barato, preciso | — | 60 fps com pouco custo | WebGL/three.js |
| pystray + Pillow | Ícone na bandeja | LGPL-3.0 ✅ / MIT-CMU ✅ | OSS | Simples | — | Estado standby discreto | infi.systray |
| ctypes `RegisterHotKey` | Atalho global | stdlib | OSS | Sem dependências, sem admin | Só Windows | — | `keyboard` (MIT) |
| Fontes: Rajdhani / Exo 2 / JetBrains Mono (opcional, se instaladas) | Tipografia | OFL | OSS | — | — | Fallback para Segoe UI | — |

## Voz

| Nome | Função | Licença | Custo | Vantagens | Desvantagens | Por que | Alternativa |
|---|---|---|---|---|---|---|---|
| sounddevice + numpy | Captura e reprodução de áudio | MIT ✅ / BSD-3 ✅ | OSS | PortAudio, baixa latência | — | Padrão de fato | PyAudio |
| Vosk 0.3.45 + `vosk-model-small-pt-0.3` | Wake word por gramática; STT fallback | Apache-2.0 ✅ | OSS | 31 MB, ~poucos % CPU | Só palavras do vocabulário | Wake word local sem treino | openWakeWord |
| openWakeWord 0.6 (opcional) | Wake word por modelo treinado | Apache-2.0 ✅ (código); modelos pré-treinados CC BY-NC-SA ⚠️ | OSS/PESSOAL | Precisão alta | Exige treinar o nome | Para o nome definitivo | Porcupine |
| faster-whisper 1.2 + CTranslate2 | STT dos comandos | MIT ✅ | OSS | Excelente pt-BR, VAD embutido | Download ~460 MB (`small`) | Qualidade | Vosk, whisper.cpp |
| **kokoro-onnx 0.6 + Kokoro-82M int8** | **TTS padrão** (voz `pf_dora`) | MIT ✅ (lib) / Apache-2.0 ✅ (modelo e vozes) | OSS | Natural, local, RTF ≈0,27 em CPU, 88 MB | Fonemização via espeak-ng | Melhor qualidade local sem GPU | Piper, Qwen3-TTS (GPU) |
| phonemizer + espeakng-loader | Fonemização pt-BR para o Kokoro | **GPL-3.0** ⚠️ | OSS | Pronúncia por regras | Copyleft (ok para uso pessoal) | Exigido pelo Kokoro | misaki (sem pt-BR) |
| onnxruntime | Inferência do Kokoro (CPU) | MIT ✅ | OSS | Rápido, sem GPU | ~15 MB | — | — |
| Windows WinRT (OneCore) / SAPI | TTS de reserva | incluso / PSF ✅ / MIT ✅ | OSS | Sempre presente | Menos natural | Reserva automática | — |
| Piper 1.9 (opcional) | TTS local neural | **GPL-3.0+** ✅ | OSS | Rápido, natural | GPL (ok para uso pessoal) | Qualidade local | Kokoro |
| ElevenLabs (opcional, desligado) | TTS em nuvem | proprietária | **API paga** | Qualidade excelente | Créditos (plano grátis: 10 mil caracteres/mês) | Só com autorização explícita | — |
| DSP próprio (numpy) | Efeito "levemente robótico" | do projeto | OSS | Independe do provedor | — | Identidade vocal | — |

## Inteligência e dados

| Nome | Função | Licença | Custo | Vantagens | Desvantagens | Por que | Alternativa |
|---|---|---|---|---|---|---|---|
| Ollama + Qwen3 (4B/8B) | LLM local com tool calling e saída estruturada (`format` = JSON Schema) | MIT / Apache-2.0 | OSS | Privado, sem custo; JSON garantido no estudo | Exige RAM/CPU | Padrão local; Qwen3 8B é a escolha mais citada para pt-BR + ferramentas | Gemma (maior), LM Studio |
| Obsidian (app do usuário, opcional) | Visualizar/editar o cérebro (cofre Markdown) | proprietária, grátis inclusive comercial (desde 02/2025) | OSS-compatível | Grafo nativo, Markdown puro | App externo | Cérebro legível por humanos | qualquer editor Markdown |
| Índice próprio (SQLite FTS5) | Busca e grafo das notas | domínio público | OSS | Sem plugins nem servidor | Sem vetores | Simples, local | Local REST API plugin (MIT) |
| Provedor OpenAI-compatível | Groq, OpenRouter, Gemini, LM Studio | — | GRÁTIS-LIM / API | Troca por config | Limites mudam | Reserva | — |
| Roteador offline (do projeto) | Comandos essenciais sem LLM | do projeto | OSS | Sempre funciona | Limitado | Resiliência | — |
| feedparser 6 | RSS/Atom | BSD-2 ✅ | OSS | Robusto com datas | — | Notícias grátis | parser próprio |
| ddgs 9 (opcional) | Busca web | MIT ✅ | OSS/API não oficial | Sem chave | Pode quebrar | Busca grátis | SearXNG |
| Wikipedia REST | Resumos | conteúdo CC BY-SA | API grátis | Confiável | — | Conhecimento geral | — |
| trafilatura 2 (opcional) | Extração de texto de páginas | Apache-2.0 ✅ | OSS | Qualidade | Puxa lxml | Resumos de matérias | extrator próprio |

## Windows e sistema

| Nome | Função | Licença | Custo | Por que | Alternativa |
|---|---|---|---|---|---|
| psutil 7 | Processos, disco, CPU, RAM | BSD-3 ✅ | OSS | Padrão | WMI |
| pywin32 | Janelas, COM (SAPI), WM_CLOSE | PSF ✅ | OSS | Acesso Win32 completo | ctypes puro |
| pycaw (opcional) | Volume absoluto | MIT ✅ | OSS | Core Audio | teclas de volume |
| send2trash | Exclusão para a Lixeira | BSD-3 ✅ | OSS | Reversível | `IFileOperation` |
| winreg (stdlib) | Autostart em HKCU | PSF | OSS | Sem admin | Pasta Startup |
| logging (stdlib) + RotatingFileHandler | Logs | PSF | OSS | — | loguru |
| pytest | Testes | MIT | OSS | — | unittest |
| PyInstaller (futuro) | Executável | GPL c/ exceção de bootloader | OSS | Empacotamento | Nuitka |

## Requisitos de máquina estimados (Windows)

- Mínimo (modo SAPI + Vosk + LLM em nuvem/offline): 4 GB RAM, CPU dual-core.
- Recomendado (faster-whisper small + Ollama Qwen3 8B + Kokoro): 16 GB RAM, CPU 6+ núcleos; GPU opcional
  (acelera o Ollama). Kokoro sozinho: ~300 MB de RAM, RTF ≈0,27 (medido em CPU de servidor, 4 vCPU).
- Interface: WebView2 com aceleração de GPU (padrão). Sem GPU (ex.: área de trabalho remota), ative
  "Efeitos leves" no painel Sistema — o desfoque de vidro (`backdrop-filter`) é composto na GPU.
