# PROJETO SEXTA-FEIRA — Dossiê completo para revisão (Codex)

Documento único que reúne TUDO: objetivo, regras do usuário, tecnologias, arquitetura, histórico das sessões,
problemas encontrados e correções, limitações conhecidas e pontos a revisar. Gerado a partir dos documentos do
repositório (`docs/`) + resumo desta última fase. Repositório: `gustavo-ogomes/Sexta-feira` (branch `main`).

## 0. Como revisar (pedido ao revisor)
1. Ler as seções 1–3 (requisitos e regras de segurança obrigatórias) antes do código.
2. Conferir se o código respeita as regras: nenhuma ação em arquivo pessoal sem confirmação específica; o LLM nunca
   executa terminal livre (só ferramentas registradas em `sexta/tools/`, validadas, com log e confirmação);
   sem privilégio de administrador; segredos só no `.env` (fora do Git).
3. Rodar: `python -m venv .venv && .venv\Scripts\pip install -r requirements.txt && .venv\Scripts\python -m pytest -q`
   (esperado: 134 testes passando) e `python scripts/doctor.py`.
4. Pontos que NÃO puderam ser testados ao vivo no ambiente de desenvolvimento (rede bloqueada): voz Edge real
   (speech.platform.bing.com), chamadas reais ao Gemini/Groq, feeds de notícias, cotações (Yahoo/brapi/BCB),
   download de modelos (alphacephei/huggingface), Spotify, e toda a parte Windows (pywebview/winforms, atalhos,
   WinRT/SAPI, automação). Foram testados com servidores/objetos falsos e áudio gerado localmente.

## 1. Objetivo
Assistente pessoal de desktop para Windows inspirado em JARVIS/FRIDAY (visual ORIGINAL, sem marcas da Marvel).
Estados STANDBY/ACTIVE; ativação "SEXTA-FEIRA, HORA DE TRABALHAR" (1ª vez) e depois só "Sexta-feira";
LLM/STT/TTS intercambiáveis; memória persistente; notícias com data de publicação e data do fato; automação do
Windows e Spotify; somente tecnologias gratuitas; nenhuma integração simulada.

## 2. Regras obrigatórias do usuário (literais)
- "NENHUM ARQUIVO PESSOAL PODERÁ SER MODIFICADO, MOVIDO OU EXCLUÍDO SEM MINHA AUTORIZAÇÃO EXPLÍCITA." Tela com:
  arquivo afetado, localização, operação, consequências, botão autorizar, botão cancelar. Autorização específica
  por operação; consentimento antigo não vale para ações futuras.
- "O assistente não deverá simplesmente executar qualquer comando de terminal recebido de um modelo de linguagem."
  Ferramentas autorizadas, validação, logs, confirmação, privilégio mínimo, sem admin, proteção de credenciais,
  proteção contra comandos maliciosos vindos da internet, separação sugestão/execução, parada de emergência.
  Não executar scripts desconhecidos, não desativar antivírus, não alterar segurança, não dar permissões irrestritas.
- Git: sem `push --force`, sem reescrever histórico, sem apagar trabalho, sem `.env`/credenciais no Git.
- ElevenLabs: não usar créditos pagos nem depender dele. Não clonar vozes de atores/personagens.
- Spotify: não automatizar compras/assinaturas.
- Memória: não armazenar senhas/credenciais/dados sensíveis.

## 3. Última fase (sessão 05, partes finais) — resumo
- **Voz:** Edge TTS neural online gratuita (edge-tts + decodificação MP3 com PyAV), só vozes pt-BR monolíngues
  (Francisca padrão, Antônio) — as "Multilingual" misturavam fonética de espanhol; presets de efeito
  "ia_acolhedora/holograma/natural/personalizado" sem modulação em anel (soava metálica); síntese paralela (4),
  corte de silêncio, cache de frases curtas (`data/tts_cache`), pré-aquecimento das saudações; reservas WinRT/
  Kokoro/SAPI. Gemini TTS opcional (não está mais na reserva automática para não gastar a cota do cérebro).
- **Cérebro:** cadeia `gemini → groq → ollama → openai_compat → offline` (`sexta/app.py:build_providers`).
  `CloudProvider` (`sexta/brain/providers/openai_compat.py`) usa o endpoint compatível com OpenAI:
  Gemini `https://generativelanguage.googleapis.com/v1beta/openai` (GEMINI_API_KEY; modelos gemini-flash-latest →
  gemini-2.5-flash → gemini-flash-lite-latest → gemini-2.5-flash-lite) e Groq `https://api.groq.com/openai/v1`
  (GROQ_API_KEY; openai/gpt-oss-120b → llama-3.3-70b-versatile → openai/gpt-oss-20b). Em 404/429/5xx tenta o
  próximo modelo e lembra o que funcionou; 400/401/403 sem menção a modelo e erro de rede passam ao próximo
  provedor. Motivo da escolha: Ollama não funcionou no PC do usuário; Gemini tem chave grátis sem cartão e aguenta
  as ~49 ferramentas; Groq grátis tem ~8k tokens/min (apertado com as ferramentas), por isso é reserva.
- **Chave pela interface:** tópico `ui.apikey` aceita só GEMINI_API_KEY/GROQ_API_KEY, valida formato
  (`[A-Za-z0-9_.-]{8,200}`), grava só essa linha no `.env` local (`write_env_key`), atualiza `os.environ`, reescolhe
  o provedor; o status expõe apenas booleano "configurada". O instalador pergunta a chave (não no `--update`).
- **Retomada após interrupção:** "pode continuar" retoma o restante da fala (`CONTINUE_RE`, TTL 15 min).
- **Segundo plano:** instância única (`data/instance.json` + `POST /api/control` local com token), janela abre só
  ao chamar (animação "Despertando"), auto-ocultar após 3 min, início com o Windows por atalho na pasta Startup
  (`--standby`), AppUserModelID próprio + logo na barra de tarefas.
- **Instalação:** `INSTALAR.bat` (acha/valida um python.exe real ou baixa o Python 3.12 oficial) →
  `scripts/installer.py` (só biblioteca padrão; copia para %LOCALAPPDATA%\Programs\SEXTA-FEIRA preservando
  data/.env/user.toml, cria venv, pip, modelos, Ollama opcional, atalhos). `ATUALIZAR.bat` = `--update` sem
  perguntas. `DESINSTALAR.bat` → `scripts/uninstall.py` (mantém dados do usuário).
- **Problemas desta fase e correções:**
  1. INSTALAR.bat falhava com "Unable to create process using ...\Python311\py" (lançador `py -3.13` apontando para
     instalação inexistente) → sub-rotina `:try` que testa cada candidato; `py` só para descobrir `sys.executable`.
  2. Fala lenta/atraso entre frases → paralelismo, cache, trim de silêncio, pausas menores.
  3. Mistura com espanhol → removidas vozes Multilingual (remapeadas para Francisca).
  4. Interrupção via `task.cancel` perdia o restante → tratamento de `CancelledError` no Speaker/orquestrador.
  5. Tema ainda claro → fundo `#010720/#041040`.
  6. Ollama não funcionou no PC → cérebro na nuvem gratuito (acima).
- **Testes:** 134 passando (pytest, ~17 s); compileall Python 3.11 OK; checagem de sintaxe JS OK.

## 4. Pontos sugeridos para análise crítica
- Robustez do `CloudProvider` (classificação de erros HTTP, timeouts, chamadas de ferramentas no formato do
  Gemini-OpenAI, `tool_call_id` em mensagens de ferramenta, limites de tokens com 49 ferramentas).
- Segurança: rota `/api/control` e WebSocket da UI (só localhost + token), `write_env_key`, `PathGuard`,
  `PermissionManager`, ferramentas que tocam arquivos/processos.
- Instalador no Windows real (caminhos com espaços/acentos, antivírus, Python da Microsoft Store).
- Concorrência asyncio (tarefas canceladas, Speaker paralelo, EventBus entre threads/pywebview).
- Qualidade da fala (normalizador pt-BR, divisão de frases, cache).

---
# ANEXOS — documentos completos do repositório


---

# ANEXO: `README.md`

## SEXTA-FEIRA — assistente pessoal inteligente para Windows

Assistente de desktop com interface holográfica, ativação por voz, IA local intercambiável, memória persistente,
um **cérebro em Obsidian que aprende habilidades sozinho**, notícias narradas, pesquisa na web, automação segura do
Windows, Spotify, lembretes e previsão do tempo. 100 % tecnologias gratuitas; nada depende de serviço pago.

Nome interno: **SEXTA-FEIRA** (proposta de nome definitivo: **ASTÉRIA**, ver `docs/04_IDENTIDADE_E_DESIGN.md`).

![Tela principal: núcleo holográfico, telemetria real e conversa](medias/02_tela_principal.jpg)

| Autorização de ação sensível | Mapa neural do cérebro |
|---|---|
| ![Toda ação que muda algo no PC pede autorização específica](medias/03_confirmacao.jpg) | ![Habilidades, temas e notas ligados como neurônios](medias/04_mapa_neural.jpg) |

Mais capturas em [`medias/`](medias/). Para ver o **briefing com notícias reais** (fotos e manchetes dos feeds,
narrados pela voz) e gerar capturas dele, rode `python scripts/news_live_test.py` (detalhes em `medias/README.md`).

> **Relatório técnico completo (arquitetura, tecnologias, segurança, testes, próximos passos): `docs/RELATORIO_TECNICO_COMPLETO.md`.**

> O que funciona de verdade, o que foi testado e onde: `docs/STATUS_DO_PROJETO.md` e `docs/05_TESTES_E_LIMITACOES.md`.

### Destaques

- **Feita para você** — perfil adaptativo; o padrão acompanha finanças, bolsa, tecnologia e IA. Cotações reais
  (B3, EUA, câmbio, cripto, Selic e IPCA do Banco Central) e um radar sempre ligado que avisa com foto, fonte e horário.

- **Voz natural e local** — Kokoro-82M (voz `pf_dora`) gera a fala a partir do texto que a IA produz, sem frases
  gravadas; normalizador pt-BR (números, horas, R$, siglas), fala trecho a trecho com a 1ª oração em ~1 s,
  interrupção imediata ("pare", Esc, ■). Reservas automáticas: vozes do Windows (WinRT/SAPI).
- **IA intercambiável** — **Gemini na nuvem (grátis, chave em https://aistudio.google.com/apikey — cole em ⚙ Sistema)**
  → Groq (reserva grátis) → Ollama local → qualquer API compatível com OpenAI → modo offline por regras. Ferramentas com argumentos validados; a IA nunca tem acesso a terminal.
- **Cérebro em Obsidian** — cofre próprio `data/cerebro` + seu cofre (somente leitura). À noite, com o PC ocioso,
  ela pesquisa, sintetiza e grava **habilidades** validadas; de manhã conta o que aprendeu e mostra o mapa neural.
- **Notícias narradas** — RSS de fontes confiáveis, deduplicação, data de publicação × data do fato; no modo
  *briefing* a notícia falada fica no centro e as anteriores viram janelas de vidro nas laterais.
- **Automação segura** — abrir/fechar apps, janelas, mídia, volume, arquivos (busca, leitura, organização), capturas
  de tela, lembretes. Ações sensíveis exigem autorização específica, com arquivo, local, operação e consequências.
- **Interface** — núcleo holográfico 3D com 9 estados, painéis de vidro, telemetria real (CPU/RAM/discos com
  histórico), notificações flutuantes, temas ciano/âmbar/carmesim, modo compacto, modo de efeitos leves.

### Instalação (Windows 10/11) — 1 clique

1. Baixe o ZIP do projeto e extraia em qualquer pasta.
2. Dê **duplo clique em `INSTALAR.bat`**. Ele:
   - encontra o Python 3.11–3.13 (ignorando o atalho falso da Microsoft Store) ou baixa o oficial do python.org e
     instala só para o seu usuário;
   - copia a Sexta para `%LOCALAPPDATA%\Programs\SEXTA-FEIRA` (numa atualização, **mantém** memória e configurações);
   - instala as dependências e os modelos de voz (Vosk para a ativação, Whisper para entender a fala);
   - instala o **Ollama** (cérebro de IA local e gratuito) — pergunta antes — e baixa um modelo Qwen adequado à RAM;
   - cria os atalhos (Menu Iniciar e Inicialização do Windows) e inicia a Sexta **em segundo plano**.
3. Pronto: nada aparece na tela. Diga **"Sexta-feira, hora de trabalhar"** e o painel abre com a animação de
   despertar. Depois, basta "Sexta-feira". Também: **Ctrl+Alt+Espaço**, ícone na bandeja ou Menu Iniciar.

Sem administrador, sem alterar Registro, antivírus ou políticas de segurança. Para remover: Menu Iniciar →
**Desinstalar SEXTA-FEIRA** (pergunta se a memória deve ser mantida; o padrão é manter).

**Atualizar:** extraia o ZIP da versão nova e dê duplo clique em **`ATUALIZAR.bat`** (sem perguntas; mantém
memória, configurações, atalhos e o modelo de IA).

Instalação manual (desenvolvimento): `py -3.11 -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt`,
`.venv\Scripts\python scripts\download_models.py vosk whisper` e `.venv\Scripts\python -m sexta`.

**Voz:** neural online gratuita (Francisca ou Antônio, vozes pt-BR da leitura em voz alta do Edge) com o timbre
**"IA acolhedora"** — presença, calor e um brilho digital sutil, sem som metálico. Troque voz e timbre em
Sistema → Ajustes; sem internet ela cai para a voz do Windows/Kokoro.

### Comandos de exemplo

| Diga ou digite | O que acontece |
|---|---|
| "Me conte as notícias" | Briefing narrado, uma notícia por vez no centro da tela |
| "Mostre as notícias de tecnologia" | Panorama em cartões, filtrável |
| "Como está o tempo em Curitiba?" | Previsão (Open-Meteo, sem chave) |
| "Me lembre em 20 minutos de tirar o bolo" | Lembrete persistente com aviso falado |
| "Coloque Highway to Hell" | Spotify (API com Premium, ou busca no app) |
| "Traga o Chrome para frente" / "Mostre a área de trabalho" | Controle de janelas |
| "Encontre o PDF que eu salvei ontem" | Busca nas pastas permitidas |
| "Estude sobre fotografia noturna" | Sessão de estudo agora; avisa quando aprender |
| "Mostre seu mapa neural" / "Quais habilidades você tem?" | Mapa 3D / aba Habilidades |
| "Procure nas minhas notas orçamento" | Busca no seu cofre Obsidian (só leitura) |

### Execução

| Comando | Efeito |
|---|---|
| `python -m sexta` | Janela desktop (pywebview) + bandeja + atalho global |
| `python -m sexta --standby` | Inicia oculto na bandeja, aguardando a palavra de ativação |
| `python -m sexta --compact` | Janela compacta sempre visível |
| `python -m sexta --browser --no-voice` | Interface no navegador (desenvolvimento em qualquer SO) |
| `python scripts/doctor.py` | Diagnóstico de dependências, microfone, modelos, voz e Ollama |
| `python scripts/voice_check.py` | Bancada de voz: RTF, latência, níveis e WAVs de um corpus pt-BR |
| `python scripts/create_shortcut.py [--desktop]` | Atalho com ícone no Menu Iniciar (e na Área de Trabalho) |
| `python scripts/check_feeds.py` | Verifica os feeds de notícias |
| `python scripts/download_models.py vosk kokoro [whisper piper]` | Baixa modelos locais |
| `python -m pytest` | Testes automatizados (99) |

### Configuração

- `config/default.toml` — padrão versionado e comentado. Personalize em `config/user.toml`, só com as chaves que
  mudam (ex.: `[assistant] name = "ASTÉRIA"`, `[obsidian] vault_path = "D:/Notas"`, `[learning] interests = [...]`).
- `.env` — segredos (copie de `.env.example`). Nunca vai para o Git.
- Pastas que o assistente pode procurar/ler: `[security] allowed_roots`.
- Painel ⚙ **Sistema**: diagnóstico ao vivo, falar/silenciar, barge-in, tema, efeitos leves.

### Segurança

- A IA **não** tem shell/terminal e não executa scripts. Cada ação é uma ferramenta com argumentos validados
  (pydantic), nível de risco e registro em auditoria.
- Arquivos pessoais: mover, renomear e excluir exigem **autorização por clique** mostrando arquivo, local, operação e
  consequências; vale só para aquela operação (vínculo por hash). Exclusão vai para a Lixeira.
- Conteúdo da web e de habilidades ainda não aprovadas "contamina" o turno: qualquer ação passa a pedir confirmação.
- O cérebro só grava dentro de `data/cerebro`; seu cofre é somente leitura; `.obsidian/` é bloqueada.
- Sem créditos pagos: ElevenLabs fica desligado por padrão (dupla trava); nada de compras no Spotify.
- "Pare", Esc ou ■ interrompem fala, ferramenta e confirmações pendentes imediatamente.

### Estrutura

```
sexta/        núcleo Python: core (orquestrador, estados, persona), brain (agente, provedores, cérebro, aprendizado),
              tools (ferramentas), security, memory, news, web, voice, tts, server, shell
frontend/     interface sem build (HTML/CSS/JS, Canvas 2D; fontes OFL embutidas)
config/       configuração padrão comentada
scripts/      instalação, diagnóstico, modelos, bancada de voz, feeds
tests/        pytest (unidade e integração com servidores falsos)
docs/         pesquisa, stack, arquitetura, design, testes, status, log, voz, cérebro, Spotify, ADRs
```

### Documentação

| Documento | Conteúdo |
|---|---|
| `docs/01_PESQUISA_TECNICA.md` | Pesquisa e viabilidade (voz, IA, memória, Windows, riscos) com fontes |
| `docs/02_STACK_TECNOLOGICA.md` | Tecnologias, versões, licenças e requisitos de máquina |
| `docs/03_ARQUITETURA.md` | Módulos, fluxo de dados, protocolo UI↔núcleo, estados, segurança |
| `docs/04_IDENTIDADE_E_DESIGN.md` | Nome, personalidade, linguagem visual |
| `docs/05_TESTES_E_LIMITACOES.md` | Matriz de testes, medições e limitações conhecidas |
| `docs/VOZ.md` · `docs/CEREBRO.md` · `docs/SPOTIFY.md` | Guias específicos |
| `docs/STATUS_DO_PROJETO.md` · `docs/LOG_DE_DESENVOLVIMENTO.md` · `HANDOFF_CODEX.md` | Estado, histórico e passagem de bastão |

### Licenças

Código do projeto para uso pessoal. Dependências com licenças permissivas (MIT/Apache/BSD/OFL), exceto
`phonemizer`/espeak-ng (GPL-3.0), usados pelo Kokoro para fonemização — sem impacto no uso pessoal; avaliar antes de
qualquer distribuição. Detalhes em `docs/02_STACK_TECNOLOGICA.md`.


---

# ANEXO: `docs/STATUS_DO_PROJETO.md`

## Status do projeto

**Última atualização:** 11/12/2026 (sessão 05)
**Etapa atual:** 6–7 (integrações, testes e refinamento)
**Branch:** `claude/lucid-gates-kxdqwh` · **Sincronização remota:** push OK em todos os checkpoints

### Etapas concluídas
1. Pesquisa técnica (`docs/01`) · 2. Stack (`docs/02`) · 3. Arquitetura (`docs/03`) · 4. Identidade e design (`docs/04`)
5. Núcleo do aplicativo (primeira versão executável) · 6. Integrações principais (parcialmente validadas — ver `docs/05`)

### Funcionalidades implementadas
Interface cinematográfica (núcleo animado com 9 estados, boot, chat, telemetria, notícias em cartões, confirmação,
memória/auditoria, modo compacto) · orquestrador com ativação em 2 fases e interrupção · agente com tool calling e
fallback de provedores (Ollama → OpenAI-compat → offline) · memória SQLite/FTS5 · permissões por risco · 39 ferramentas
(sistema, apps, arquivos incl. leitura de PDF/DOCX/ODT, web, notícias, Spotify, memória, UI, lembretes/temporizadores,
previsão do tempo Open-Meteo, controle de janelas, resumo do dia, captura de tela) · voz (Vosk/openWakeWord/faster-whisper/VAD) · TTS (WinRT padrão → SAPI → nulo; Piper/Kokoro;
ElevenLabs desligado; efeitos; fala frase a frase com fallback em tempo de execução) · casca desktop (pywebview, bandeja,
atalho) · 59 testes.

### Em desenvolvimento / pendente
Validação no Windows (tudo marcado 🟡 em `docs/05`) · barge-in (opcional, validar) · empacotamento (PyInstaller).

### Problemas conhecidos
Ver `docs/05_TESTES_E_LIMITACOES.md` → "Limitações conhecidas".

### Alterações desde o último checkpoint
Voz WinRT (vozes OneCore) como padrão; fallback de TTS em tempo de execução; wake word volta a escutar após respostas
digitadas; lembretes/temporizadores persistentes (`set_reminder`, `list_reminders`, `cancel_reminder`) com aviso falado;
`weather` (Open-Meteo, sem chave); leitura de PDF (pypdf opcional)/DOCX/ODT; fala sintetizada frase a frase; cartões de
clima/lembretes na UI; barge-in opcional (`[activation] barge_in`); painel "Sistema" (⚙) com diagnóstico ao vivo e ajustes
(falar/silenciar, barge-in; "salvar como padrão" grava só essas chaves em `data/ui_overrides.json`); roteador offline
preserva acentos; `window_control`, `screenshot`, `daily_briefing`; histórico de conversas na gaveta Memória;
`scripts/doctor.py` e `scripts/create_shortcut.py`; ícone próprio; correção do alvo de "feche o aplicativo atual"; fala antecipada da 1ª frase
(`[llm] early_speech`); 59 testes.

### Sessão 03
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

### Sessão 05
Voz neural online gratuita (Edge: Francisca/Antônio) com timbre "IA acolhedora" (sem modulação em anel, que soava metálica) e voz Gemini opcional; tema azul mais escuro; cérebro Ollama automático (escolhe o modelo instalado, liga o servidor oculto, pré-carrega o modelo); retomada após interrupção ("pode continuar"); segundo plano com instância única, animação de despertar, auto-ocultar e início com o Windows; instalador de 1 clique (`INSTALAR.bat` + `scripts/installer.py`, sem admin) e desinstalador; 126 testes.

**Sessão 05 (cont.):** fala sem atrasos — trechos sintetizados em paralelo (até 4 requisições), silêncio do motor cortado, pausas menores, cache de frases curtas e pré-carregamento das saudações; só vozes pt-BR puras (as "Multilingual" liam trechos com fonética de espanhol): padrão Francisca, ritmo 1,06; logo próprio (barra de tarefas com ID de aplicativo próprio, bandeja, atalhos e aba); `ATUALIZAR.bat` (atualização rápida sem perguntas, preserva memória, configurações, atalhos e modelo); 130 testes.

### Cérebro na nuvem (sessão 05, cont.)
- Cadeia: Gemini (grátis) → Groq (grátis, reserva) → Ollama → API compatível → offline. Chave em ⚙ Sistema ou no `.env`.

### Próximas tarefas
1. **Próxima tarefa exata:** no Windows, duplo clique em `INSTALAR.bat` → dizer "Sexta-feira, hora de trabalhar" →
   ouvir a voz nova (Sistema → Voz/Timbre → testar) → `python scripts\doctor.py` na pasta instalada → corrigir
   cada falha apontada → `python scripts\news_live_test.py` (notícias reais + capturas em `medias/`) →
   `python -m sexta` e percorrer o checklist de `HANDOFF_CODEX.md` §10.
2. No Windows: abrir `data/cerebro` no Obsidian; com Ollama ativo, "estude sobre organização de estudos" e conferir habilidade, anúncio e mapa (ver `docs/CEREBRO.md`).
3. Decisão do usuário: nome definitivo; depois, treinar voz própria.
4. Validar barge-in com fone e a fala antecipada com Ollama real; PyInstaller.

### Último commit
Ver `git log -1` (atualizado a cada checkpoint).


---

# ANEXO: `docs/RELATORIO_TECNICO_COMPLETO.md`

## SEXTA-FEIRA: relatório técnico completo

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

### 1. Resumo executivo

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

### 2. Requisitos do usuário (resumo fiel)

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

#### 2.1 Regras invioláveis (segurança, dados, Git)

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

### 3. Arquitetura

#### 3.1 Visão geral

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

#### 3.2 Princípios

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

#### 3.3 Árvore de módulos (backend `sexta/`)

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

#### 3.4 Frontend (`frontend/`)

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

#### 3.5 Fluxos principais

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

#### 3.6 Eventos (barramento → UI)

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

### 4. Tecnologias

#### 4.1 Núcleo e bibliotecas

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

#### 4.2 Voz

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

#### 4.3 IA

| Provedor | Detalhe |
|---|---|
| Ollama (padrão) | `qwen3:8b` (recomendado na pesquisa: bom em pt-BR e em tool calling, roda em 8 GB de VRAM ou em CPU, mais lento); `keep_alive=15m`; `format` com JSON Schema para saídas estruturadas. |
| OpenAI-compatível | Qualquer endpoint (Groq, LM Studio, vLLM…); a chave fica em `OPENAI_COMPAT_API_KEY` no `.env`. |
| Offline | Roteador determinístico: horas, lembretes, apps, volume, mídia, notícias, clima, sistema, arquivos, cérebro, Spotify; explica que está em "modo limitado" para o resto. |

#### 4.4 Cérebro / Obsidian

- O cérebro fica em `data/cerebro/` (abra no Obsidian com "Abrir pasta como cofre"): `Habilidades/`,
  `Temas/`, `Diário/`, `Mapa.md`.
- O cofre do usuário (`obsidian.vault_path`) é **somente leitura**, com pastas excluíveis.
- O Obsidian é gratuito, inclusive para uso comercial (verificado na pesquisa). O formato é Markdown com
  frontmatter e wikilinks.

#### 4.5 Notícias

16 feeds por padrão: g1 (geral, mundo, tecnologia, economia, pop, ciência e saúde), Agência Brasil, BBC
News Brasil, Tecnoblog, The Verge, MIT Technology Review e Google Notícias (mundo, ciência, IA, negócios,
entretenimento). Imagens: a maior `media:content` ou `media:thumbnail`, depois `enclosure`, depois `<img>` no
corpo, depois `og:image` da página. Miniaturas da BBC são pedidas em 976 px. A coleta respeita o proxy do
sistema (`sexta/net.py`).

---

### 5. Ferramentas (49) e níveis de risco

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

### 6. Segurança e privacidade (resumo técnico)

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

### 7. Dados e armazenamento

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

### 8. Instalação e execução (Windows)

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

#### 8-A. Segundo plano e voz (sessão 05)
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

### 9. Qualidade: testes e medições

#### 9.1 Suíte automatizada (115 testes, cerca de 9 s): `python -m pytest`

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

#### 9.2 Verificações de ponta a ponta (contêiner Linux)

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

#### 9.3 Bugs encontrados e corrigidos nas últimas rodadas

- `confirm.resolved` gerava `UnboundLocalError` quando a confirmação era cancelada. Agora nega por padrão.
- O encerramento fechava o SQLite com um turno em andamento. Agora cancela e aguarda o turno antes.
- "Como está o sistema" não era roteado. Rota ampliada e testada.
- O texto do boot se sobrepunha ao rótulo de estado. Corrigido com revelação escalonada.
- TDZ em `briefing` no `setLayout`; o evento `ui.skills.open` era bloqueado (renomeado para `skills.open`);
  BM25 com idf≈0 em corpus pequeno (relevância passou a usar sobreposição de termos); o learner deixava
  `running=True` num retorno antecipado; cálculo da noite-alvo do keep-awake; régua do HUD sobre o texto;
  timeouts do clima reduzidos (10 → 6 s).

---

### 10. Limitações conhecidas e riscos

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

### 10-A. Perfil, mercado e radar (detalhes)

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

### 10-B. Visual "blueprint" e rotina de bom dia (referência em vídeo do usuário)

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

### 11. Histórico (resumo por sessão)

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

### 12. Próximos passos (ordem recomendada para o Codex)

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

#### 12.1 Regras para quem continuar

- Manter as regras do §2.1 sem exceção. Toda nova ferramenta deve ter `Args` (pydantic), `risk`,
  `confirmation()` quando o risco for MEDIUM ou maior, e teste.
- Não criar ferramenta de shell genérica. Não tocar em antivírus, firewall ou UAC.
- Antes de cada commit: `python -m pytest` e (se possível) `py -3.11 -m compileall -q sexta scripts tests`.
- Atualizar `docs/STATUS_DO_PROJETO.md` e `docs/LOG_DE_DESENVOLVIMENTO.md` a cada checkpoint.
- Não usar créditos pagos (ElevenLabs etc.) nem clonar vozes de terceiros.


---

# ANEXO: `docs/LOG_DE_DESENVOLVIMENTO.md`

## Log de desenvolvimento

### Sessão 01 — 11/12/2026 (interrompida por limite de uso)
- Pesquisa técnica (voz, wake word, LLM, memória, notícias, Windows, Spotify) e verificação de licenças nos
  metadados do PyPI → `docs/01`, `docs/02`.
- Decisões: Python asyncio + aiohttp; UI web local (HTML/CSS/Canvas) em pywebview; Vosk-gramática para wake
  word; faster-whisper para STT; SAPI/Piper/Kokoro para TTS + DSP próprio; Ollama/OpenAI-compat/offline.
- Arquitetura (`docs/03`) e identidade/design "Observatório", nome proposto ASTÉRIA (`docs/04`).
- Código: config, EventBus, StateMachine, memória SQLite/FTS5, PathGuard, PermissionManager, registro de
  ferramentas, ferramentas de sistema/apps/arquivos.
- Descoberta: a rede do contêiner só alcança PyPI/npm — integrações de rede testadas com servidores locais.
- Descoberta: Spotify exige Premium para tocar via API (e para o dono do app em Development Mode desde 2026).

### Sessão 02 — 11/12/2026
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

### Sessão 03 — 11/12/2026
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

#### Sessão 03 (continuação) — 11/12/2026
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


---

# ANEXO: `docs/01_PESQUISA_TECNICA.md`

## 01 — Pesquisa técnica e análise de viabilidade

> Projeto SEXTA-FEIRA (nome interno). Pesquisa realizada em 11/12/2026.
> Licenças marcadas com ✅ foram conferidas no metadado oficial do pacote (PyPI, `METADATA`/`License-Expression`).
> Itens marcados com ⚠️ dependem de fontes secundárias ou de termos que mudam com frequência.

### 0. Contexto do ambiente de desenvolvimento

- O desenvolvimento acontece em um contêiner Linux na nuvem; o alvo é **Windows 10/11**.
- A rede do contêiner só alcança registros de pacotes (PyPI/npm). **Não** alcança feeds RSS, Hugging Face,
  alphacephei.com, ollama.com, DuckDuckGo ou Wikipedia. Consequência: modelos de voz/LLM não puderam ser
  baixados aqui, e as integrações de rede foram testadas com *fixtures* e servidores locais simulados.
  Os testes reais dessas integrações ficam marcados como **pendentes no Windows** em `05_TESTES_E_LIMITACOES.md`.

### 1. Como um assistente pessoal funciona (pipeline de referência)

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

### 2. Reconhecimento de voz (STT) em pt-BR

| Opção | Licença | Custo | Local | pt-BR | Observações |
|---|---|---|---|---|---|
| **faster-whisper** (CTranslate2) | MIT ✅ (modelos Whisper: MIT) | grátis | sim | muito bom | `small` int8 em CPU fica várias vezes acima do tempo real (⚠️ estimativas de 6–15× RTF, depende da CPU). `base` para máquinas fracas. Inclui VAD Silero. |
| **Vosk** | Apache-2.0 ✅ | grátis | sim | razoável (small-pt: WER ~33% CommonVoice) | 31 MB, streaming, muito leve; ótimo para **gramática restrita** (wake word/comandos fixos), fraco para ditado livre. Modelo grande FalaBrazil é GPLv3 (1,6 GB). |
| whisper.cpp | MIT | grátis | sim | muito bom | Alternativa a faster-whisper; exigiria binário/bindings extras. |
| Windows Speech (SAPI/WinRT) | proprietário (incluso no Windows) | grátis | sim/online | depende do pacote de idioma | Qualidade inferior; API WinRT exige pacotes extras em Python. |
| APIs em nuvem (Google, Azure, Deepgram) | proprietária | pago após limite | não | ótimo | Descartadas como base (custo + privacidade). |

**Decisão:** faster-whisper (`small`, int8, CPU; configurável) para comandos; Vosk como fallback leve.

### 3. Palavra de ativação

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

### 4. Síntese de voz (TTS)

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

### 5. Inteligência artificial (LLM)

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

### 6. Memória

- **SQLite** (domínio público, embutido no Python) com **FTS5** para busca textual.
- Tabelas: `conversations`, `messages`, `memories` (fatos/preferências, com origem e data),
  `audit_log` (operações), `news_cache`.
- Memória de longo prazo **somente com consentimento**: o LLM chama `memory_save`, que é uma
  ferramenta de risco baixo mas exibida na UI; o usuário pode listar/apagar tudo pela interface.
- Recuperação: FTS5 (BM25) sobre memórias + últimas N mensagens. Embeddings (Ollama
  `nomic-embed-text`) ficam como evolução — a interface `MemoryStore.search` já isola isso.
- Filtro de segredos: padrões de senha/token/cartão são bloqueados antes de salvar.

### 7. Pesquisa na internet, notícias e imagens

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

### 8. Automação do Windows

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

### 9. Spotify — limitação importante ⚠️

- `PUT /v1/me/player/play` **exige Spotify Premium** (documentação oficial).
- Desde **fev/mar 2026**, apps em *Development Mode* exigem que **o dono do app tenha Premium**, 1 Client ID
  e até 5 usuários de teste (fontes secundárias).
- Portanto, implementamos três níveis honestos:
  1. **Premium + app configurado (OAuth PKCE):** busca a faixa e toca via API no dispositivo ativo.
  2. **Sem API:** abre o app com `spotify:search:<consulta>` (o usuário vê a busca; não toca sozinho).
  3. **Experimental (opcional, desligado por padrão):** após abrir a busca, automação de UI para
     iniciar o primeiro resultado — frágil, depende do layout do app.
- Nenhuma ação de compra/assinatura é automatizada.

### 10. Interface desktop

| Opção | Prós | Contras |
|---|---|---|
| **pywebview (BSD-3 ✅) + HTML/CSS/Canvas** | Python único no backend; WebView2 já vem no Windows 10/11; visual web de alto nível; frameless/on-top; sem etapa de build | Transparência real no WebView2 só nas versões 6.x ⚠️ |
| PySide6/QML (LGPL) | Nativo, animações QML fortes | Curva de QML, visual menos flexível, binário grande |
| Electron | Visual web, ecossistema | ~150 MB+ RAM extra, exige Node + ponte com Python |
| Tauri | Leve | Exige Rust + sidecar Python; complexidade de build |

**Decisão:** backend Python (asyncio + aiohttp) servindo a UI em `127.0.0.1` e WebSocket com token;
janela via pywebview. A mesma UI abre em qualquer navegador para desenvolvimento/testes (Playwright).

### 11. Riscos e mitigação

| Risco | Mitigação |
|---|---|
| Wake word com falsos positivos | Gramática restrita + limiar de confiança + cooldown + indicador visual + mute |
| LLM local lento em CPU | Modelos 4B, *streaming* de texto, respostas curtas por voz, offline router para comandos simples |
| Prompt injection via web | Conteúdo web marcado como não confiável; ferramentas de risco médio/alto sempre pedem confirmação; sem shell genérico |
| APIs gratuitas mudam | Provedores plugáveis, cadeia de fallback, nenhuma dependência obrigatória paga |
| Feeds RSS mudam de endereço | Lista em configuração editável + verificação de saúde (`scripts/check_feeds.py`) |
| Consumo em standby | Só wake word ativo; UI escondida não renderiza animações (`visibilitychange`) |

### 12. Atualização da pesquisa (sessão 03, dez/2026)

Relatório completo de voz e Obsidian: `reports/Voz e Obsidian para Sexta feira.md`. Novos pontos verificados:

| Tema | Achado | Decisão no projeto |
|---|---|---|
| Saída estruturada no Ollama | `/api/chat` aceita `format` com JSON Schema completo; a resposta vem em `message.content` e deve ser validada; também via `response_format` na rota compatível com OpenAI; a nuvem do Ollama não suporta. ([docs](https://docs.ollama.com/capabilities/structured-outputs), [blog](https://ollama.com/blog/structured-outputs)) | O estudo autônomo envia `SKILL_SCHEMA` quando o provedor é Ollama; a validação própria continua obrigatória. |
| Modelo local para pt-BR + ferramentas | Sem benchmark público específico de *tool calling* em português; avaliações gerais apontam Qwen3 8B/14B como mais consistentes, Gemma grande demais para 8 GB. ([Docker](https://www.docker.com/blog/local-llm-tool-calling-a-practical-evaluation/)) | Mantido `qwen3:8b` (4B em PCs modestos); validar no Windows com as frases de `tests/test_routes.py`. |
| Manter o PC acordado à noite | `SetThreadExecutionState(ES_CONTINUOUS \| ES_SYSTEM_REQUIRED)` adia a suspensão por ociosidade sem mudar o plano de energia; sem `ES_CONTINUOUS` só reinicia o timer; em *Modern Standby* na bateria o pedido pode ser ignorado. ([Microsoft](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate), [energia](https://learn.microsoft.com/windows/win32/power/about-power-management)) | Opção `[learning] keep_awake` (desligada por padrão), ativa só de 3 h antes da janela até o fim do estudo. |
| Vidro (`backdrop-filter`) no WebView2 | WebView2 renderiza com GPU por padrão e a Microsoft recomenda animar via CSS; sem aceleração (ex.: área de trabalho remota) o desfoque fica lento. ([WebView2](https://learn.microsoft.com/microsoft-edge/webview2/concepts/performance)) | Animações em CSS/Canvas; opção "Efeitos leves" e suporte a `prefers-reduced-motion`. |
| Obsidian | Gratuito inclusive para uso comercial desde 20/02/2025; cofre = pasta de Markdown; plugin Local REST API (MIT) desnecessário para leitura local. | Cérebro = pasta própria lida/escrita direto em disco; índice FTS5 próprio; nenhum plugin obrigatório. |
| Inteligibilidade da voz | Teste automático de ida e volta (TTS → STT) exige modelos de STT; servidores de modelos bloqueados no ambiente de desenvolvimento. | Bancada `scripts/voice_check.py` mede desempenho e níveis; teste de ida e volta fica para o Windows. |

#### Voz própria — caminho técnico recomendado

1. **Voz original e autorizada:** locutor contratado com consentimento por escrito, ou voz sintética desenhada
   (sem imitar pessoas ou personagens).
2. **Dados:** 1–3 h de fala pt-BR limpa (22,05 kHz, mono, sem música/ruído), frases variadas cobrindo números,
   siglas e entonação de perguntas; transcrição revisada.
3. **Modelo:** Piper (VITS) — treino oficial a partir de um *checkpoint* pt-BR existente (ajuste fino, horas em
   GPU de consumo) e exportação ONNX; alternativa com GPU: Qwen3-TTS (Apache-2.0).
4. **Integração:** o pipeline já aceita qualquer provedor `synthesize(texto) → (float32, sr)`; basta apontar `voice`
   para o novo `.onnx` e rodar `scripts/voice_check.py` para comparar RTF e níveis com o Kokoro.



---

# ANEXO: `docs/02_STACK_TECNOLOGICA.md`

## 02 — Stack tecnológica

Todas as tecnologias são gratuitas. Legenda de custo: **OSS** = gratuito e código aberto ·
**GRÁTIS-LIM** = gratuito com limitações · **API** = depende de serviço externo · **PESSOAL** = gratuito
para uso pessoal/não comercial.

### Núcleo (obrigatório)

| Nome | Função | Licença | Custo | Vantagens | Desvantagens | Por que | Alternativa |
|---|---|---|---|---|---|---|---|
| Python 3.11–3.13 | Linguagem do backend | PSF | OSS | Ecossistema de voz/IA, automação Windows | GIL (mitigado com threads/executors) | Todas as libs de voz/IA são Python | — |
| asyncio (stdlib) | Concorrência, barramento de eventos | PSF | OSS | Sem dependências | — | Orquestração de áudio/LLM/UI | trio |
| aiohttp 3.14 | Servidor HTTP+WebSocket local e cliente HTTP | Apache-2.0 + MIT ✅ | OSS | Um pacote para servidor e cliente | — | UI desacoplada por WebSocket | FastAPI+httpx |
| pydantic 2 | Validação de configuração e argumentos de ferramentas, geração de JSON Schema para o LLM | MIT ✅ | OSS | Schema automático p/ tool calling | — | Validação rigorosa = segurança | dataclasses + jsonschema |
| SQLite + FTS5 (stdlib) | Memória, histórico, auditoria, cache | Domínio público | OSS | Arquivo único, busca textual | Sem vetores nativos | Simples e robusto | DuckDB, Chroma |
| python-dotenv | Segredos em `.env` (fora do Git) | BSD-3 ✅ | OSS | Simples | Texto puro no disco | Padrão conhecido | keyring (Credential Manager) |
| tomllib (stdlib) | Leitura de `config/*.toml` | PSF | OSS | Legível | Escrita exige lib | Configuração humana | JSON |

### Interface

| Nome | Função | Licença | Custo | Vantagens | Desvantagens | Por que | Alternativa |
|---|---|---|---|---|---|---|---|
| pywebview 6.2 | Janela desktop (WebView2 no Windows) | BSD-3 ✅ | OSS | Frameless, on-top, fullscreen, leve | Transparência depende do backend | Visual web com shell nativo | Electron, PySide6 |
| HTML/CSS/JS (ES modules, sem build) | UI | — | OSS | Sem Node no runtime; fácil para Codex | Sem tipagem | Iteração rápida | React+Vite |
| Canvas 2D | Núcleo animado, partículas, visualizador de áudio | — | OSS | Barato, preciso | — | 60 fps com pouco custo | WebGL/three.js |
| pystray + Pillow | Ícone na bandeja | LGPL-3.0 ✅ / MIT-CMU ✅ | OSS | Simples | — | Estado standby discreto | infi.systray |
| ctypes `RegisterHotKey` | Atalho global | stdlib | OSS | Sem dependências, sem admin | Só Windows | — | `keyboard` (MIT) |
| Fontes: Rajdhani / Exo 2 / JetBrains Mono (opcional, se instaladas) | Tipografia | OFL | OSS | — | — | Fallback para Segoe UI | — |

### Voz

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

### Inteligência e dados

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

### Windows e sistema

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

### Requisitos de máquina estimados (Windows)

- Mínimo (modo SAPI + Vosk + LLM em nuvem/offline): 4 GB RAM, CPU dual-core.
- Recomendado (faster-whisper small + Ollama Qwen3 8B + Kokoro): 16 GB RAM, CPU 6+ núcleos; GPU opcional
  (acelera o Ollama). Kokoro sozinho: ~300 MB de RAM, RTF ≈0,27 (medido em CPU de servidor, 4 vCPU).
- Interface: WebView2 com aceleração de GPU (padrão). Sem GPU (ex.: área de trabalho remota), ative
  "Efeitos leves" no painel Sistema — o desfoque de vidro (`backdrop-filter`) é composto na GPU.


---

# ANEXO: `docs/03_ARQUITETURA.md`

## 03 — Arquitetura

### Visão geral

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
│ brain/  Agent ─► LLMProvider (Ollama │ OpenAI-compat │ offline)                          │
│         ├─► habilidades relevantes (SkillStore) entram no prompt                          │
│         └─► ToolRegistry ─► PermissionManager ─► tools/* ─► auditoria                     │
│ brain/  Vault (índice FTS5 + grafo) · SkillStore (notas) · Learner (estudo noturno)       │
│ memory/ SQLite WAL (conversas, memórias FTS5, auditoria, kv)                             │
│ news/   RSS + dedup + ranking + imagens      web/  busca + extração de texto             │
└──────────────────────────────────────────────────────────────────────────────────────────┘
          data/cerebro/  (cofre Obsidian da Sexta, gravável só por ela)   seu cofre (somente leitura)
```

### Estrutura de pastas

```
sexta/
  __main__.py            `python -m sexta` (--standby, --compact, --browser, --no-window, --no-voice, --port)
  app.py                 composition root: monta serviços, liga eventos, trata comandos da UI, ciclo de vida
  config.py              modelos pydantic + TOML (default/user/ui_overrides) + .env
  core/                  events.py (pub/sub) · state.py (estados) · orchestrator.py (ativação, turnos, briefing,
                         anúncio de habilidades, interrupção) · persona.py (falas) · logging_setup.py
  brain/                 agent.py (laço de tool calling) · prompts.py · providers/ (ollama, openai_compat,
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

### Comunicação entre módulos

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

### Protocolo UI ↔ núcleo (WebSocket JSON)

`{"type": "<tópico>", "data": {...}}`. A UI envia: `ui.hello{token}`, `ui.text{text}`, `ui.ptt{active}`,
`ui.stop`, `ui.mic{enabled}`, `ui.confirm{id, approved}`, `ui.news{categories?}`, `ui.memory.list`,
`ui.memory.delete{id}`, `ui.window{mode}`, `ui.open_url{url}` (só http/https), `ui.status`, `ui.setting{key,value}`,
`ui.history.*`, `ui.brain.graph{highlight}`, `ui.skills.list`, `ui.skills.status{id,status}`, `ui.study.now`. O núcleo envia os tópicos da tabela acima
mais `hello.ok{identity, config pública, estado}`.

### Máquina de estados

```
STANDBY ──wake/ptt/texto──► LISTENING ──fim de fala──► PROCESSING ──┬─► SPEAKING ──► AWAITING ──(timeout)──► STANDBY
   ▲                            ▲                                   ├─► SEARCHING ──► PROCESSING
   │                            └──────────── follow-up ◄───────────┤
   │                                                                ├─► EXECUTING ──► PROCESSING
   └──────────────── ui.stop (de qualquer estado) / erro recuperado ◄┴─► ERROR
```

`ui.stop`/comando "pare" cancela: tarefa do agente (asyncio cancel), fala em andamento, busca de notícias,
e nega confirmações pendentes.

### Fluxo do agente com segurança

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

### Cérebro e aprendizado autônomo

```
Learner (a cada 5 min) ── janela noturna + PC ocioso + IA real? ──► tópicos (lacunas → interesses → aprofundar)
   └─► web.search ─► fetch_text (≤3 páginas, conteúdo marcado como não confiável)
       └─► LLM sem ferramentas, saída JSON (schema no Ollama) ─► SkillStore.validate (injeção, ≥2 passos,
           só ferramentas read/low/medium, links removidos) ─► nota em data/cerebro/Habilidades ─► Mapa Neural.md
           └─► kv "learning_unannounced" ─► na próxima ativação: fala + ui.layout{brain, highlight}
Agent (cada pedido) ─► SkillStore.relevant (BM25 + sobreposição de termos) ─► bloco no prompt
                      └─ habilidade "nova" (não aprovada) ⇒ turno contaminado ⇒ ações pedem confirmação
```

### Apresentação de notícias (briefing)

`present_news` (ferramenta) marca `turn.followup`; após a frase de introdução o Orchestrator publica
`news.briefing{start, items}` e, para cada notícia, `news.focus` seguido da narração (`Persona.news_line`). A UI
(`briefing.js`) centraliza a notícia em foco e acomoda as anteriores em duas colunas laterais com transições FLIP;
"pare"/Esc interrompe e encerra a apresentação.

### Persistência

`data/sexta.db` (SQLite WAL): `conversations`, `messages`, `memories` + `memories_fts`, `audit_log`,
`kv` (estado como "armado", lembretes, lacunas e fila de anúncios do estudo, usos de habilidades).
`data/vault_index.db`: índice derivado das notas (pode ser apagado). `data/cerebro/`: cofre Obsidian da Sexta
(Habilidades/, Diario/, Mapa Neural.md). Logs em `data/logs/`. Modelos em `data/models/`.

### Execução em segundo plano

- Inicia com o Windows (opcional, `HKCU\...\Run`, `pythonw -m sexta --standby`).
- Em standby: janela oculta (não destruída — reabre instantaneamente), animações pausadas pela
  `visibilitychange`, só captura + wake word ativos.
- Bandeja: abrir, mutar microfone, parar, sair. Atalho global: Ctrl+Alt+Espaço (configurável).

### Extensibilidade

Novas integrações = um módulo em `sexta/tools/` que define ferramentas (`Tool` + modelo pydantic de
argumentos + nível de risco) e é registrado em `tools/__init__.py`. Novos provedores de voz/LLM implementam
as interfaces base e são selecionados por configuração — nada no restante do sistema muda.


---

# ANEXO: `docs/04_IDENTIDADE_E_DESIGN.md`

## 04 — Identidade e design

### 1. Nome definitivo — pesquisa e proposta

Critérios: (1) original, sem colidir com assistentes conhecidos (Alexa, Siri, Cortana, Bixby, JARVIS,
FRIDAY, EDITH, KAREN); (2) 3–4 sílabas e fonética incomum em conversas do dia a dia (menos falsos
positivos na palavra de ativação); (3) pronúncia natural em português; (4) transmite inteligência,
sofisticação e personalidade; (5) funciona como nome feminino, na linha de SEXTA-FEIRA.

| Nome | Sílabas | Significado / narrativa | Wake word | Riscos |
|---|---|---|---|---|
| **ASTÉRIA** ⭐ recomendado | 4 (as-té-ri-a) | Titânide grega das estrelas cadentes e dos **oráculos noturnos** — a IA que vigia o mundo enquanto o senhor dorme e entrega o resumo ao amanhecer. Ecoa "*star*" sem copiar ninguém. | Excelente: rara na fala cotidiana | Nome usado por algumas empresas pequenas (sem conflito para uso pessoal) |
| NOEMA | 3 (no-e-ma) | "Objeto do pensamento" (filosofia grega/Husserl) — intelecto puro | Boa | Nome de uma revista |
| VÉSPER | 2 (vés-per) | Estrela da tarde (Vênus) — elegante, clássica | Média (curta) | Personagem Vesper Lynd |
| TÉSSERA | 3 (tés-se-ra) | Peça de mosaico; cada tarefa é uma peça do todo | Boa | Sonoridade menos calorosa |
| ÓRBITA | 3 | Tudo gira em torno do usuário | Fraca: palavra comum | Falsos positivos |

**Proposta:** **ASTÉRIA** — *Assistente Sintética de Tarefas, Execução, Raciocínio e Inteligência Autônoma*.
O nome fica em `config/default.toml` (`assistant.name`) e a UI/persona leem dali. Até a decisão do usuário,
o nome exibido continua **SEXTA-FEIRA**.

Observação técnica: a wake word padrão (Vosk-gramática) só reconhece palavras do vocabulário do modelo.
"Sexta" e "feira" existem; um nome inventado como "Astéria" exigirá (a) um modelo treinado no openWakeWord
(amostras sintéticas por TTS, procedimento documentado em `HANDOFF_CODEX.md`) ou (b) aproximação por
palavras do vocabulário. A arquitetura já suporta as duas.

### 2. Direção de arte — "Observatório"

Conceito: a interface é um **observatório pessoal**. O assistente é uma estrela artificial no centro de
um instrumento óptico; anéis de calibração, marcações angulares e constelações de dados orbitam ao redor.
Evita deliberadamente o vocabulário visual dos filmes (reator arco, HUD vermelho/dourado, hexágonos do
J.A.R.V.I.S.): aqui a referência é instrumentação astronômica e cartografia celeste.

#### Paleta

| Token | Cor | Uso |
|---|---|---|
| `--bg-0` | `#03060B` | fundo profundo |
| `--bg-1` | `#07101A` | camadas/painéis |
| `--glass` | `rgba(120,200,255,0.06)` | painéis translúcidos |
| `--line` | `rgba(140,220,255,0.18)` | contornos finos |
| `--cyan` | `#41E3FF` | cor primária (escuta, presença) |
| `--ice` | `#E6FAFF` | texto principal, núcleo |
| `--blue` | `#2C7BFF` | profundidade, gradientes |
| `--amber` | `#FFB547` | processando / atenção |
| `--violet` | `#A18BFF` | executando tarefa |
| `--mint` | `#4DFFC3` | sucesso / pesquisando |
| `--red` | `#FF4D64` | erro / ação destrutiva |

#### Tipografia (embutida, OFL)

- **Rajdhani** — títulos, rótulos e números (técnica, condensada).
- **Exo 2** — texto corrido.
- **JetBrains Mono** — telemetria e registros.

#### Núcleo — a "estrela"

Desenhado em Canvas 2D com mistura aditiva:
1. **Coroa**: halo radial que respira.
2. **Fotosfera**: esfera com gradiente e ruído angular (borda viva), reage ao nível de áudio.
3. **Anel de onda**: 128 raios que formam um contorno vivo da voz (microfone ao escutar, TTS ao falar).
4. **Anéis de calibração**: 3 anéis com marcações (5°/15°/45°), arcos segmentados que giram em
   velocidades e sentidos distintos.
5. **Satélites**: pontos que orbitam em elipses inclinadas (pseudo-3D).
6. **Campo estelar** de fundo com paralaxe leve e grade polar tênue.

| Estado | Cor | Comportamento |
|---|---|---|
| Standby | ciano escuro | respiração lenta (6 s), anéis quase parados, brilho baixo |
| Escutando | ciano | anel de onda segue o microfone, anéis se aproximam |
| Processando | âmbar | arcos acelerados, núcleo pulsa em 1,2 Hz |
| Pesquisando | menta | varredura de radar circular + satélites acelerados |
| Falando | gelo/ciano | núcleo e onda seguem a amplitude da fala |
| Executando | violeta | segmentos "carregam" em sequência |
| Aguardando | branco suave | pulso lento, anel externo pontilhado |
| Erro | vermelho | *glitch* (deslocamento e tremor) por 1,5 s |

#### Layout adaptativo

- **Conversa (padrão):** núcleo central; legenda abaixo; chat em painel de vidro à direita; telemetria
  compacta à esquerda; barra superior (identidade, relógio, data, chips de microfone/IA/rede/voz);
  barra inferior (entrada de texto, microfone, parar).
- **Notícias:** o núcleo encolhe e sobe para o canto superior; cartões surgem em cascata numa grade
  *masonry* que se reorganiza com animação FLIP (sem sobreposição); filtros por categoria.
- **Compacto:** janela pequena sempre no topo — núcleo, legenda, entrada.
- **Confirmação:** painel modal com borda âmbar/vermelha, detalhando arquivo, local, operação,
  consequências; botões Autorizar / Cancelar; expira em 60 s (nega por padrão).
- **Inicialização:** linhas de calibração desenham os anéis, contagem de módulos ("VOZ · MEMÓRIA ·
  REDE · FERRAMENTAS"), a estrela acende, saudação.

#### Desempenho

- `requestAnimationFrame` com teto de 60 fps; pausa total quando a janela fica oculta.
- `devicePixelRatio` limitado a 2; contagem de partículas proporcional à área.
- Opção `reduce_motion` (respeita `prefers-reduced-motion`).

### 3. Personalidade

- Trata o usuário por "senhor" (configurável: `assistant.user_title`).
- Tom: competente, calmo, levemente espirituoso; frases curtas por voz, detalhes na tela.
- Consciência de contexto: horário (madrugada/manhã/tarde/noite), tempo desde a última interação,
  pendências (notícias já pré-carregadas).
- Honestidade: diz quando não sabe, quando está em modo limitado e quando uma ação não foi concluída.
- Exemplo de despertar (de manhã, após >6 h sem uso): "Estou aqui, senhor. Enquanto o senhor dormia, o
  mundo não parou. Quer que eu apresente as principais notícias da noite?"


---

# ANEXO: `docs/05_TESTES_E_LIMITACOES.md`

## 05 — Testes e limitações

Ambiente de desenvolvimento: contêiner Linux sem áudio, sem Windows e com rede restrita a registros de pacotes.
Por isso cada item abaixo diz **como** foi verificado. Suíte automatizada: **115 testes** (`python -m pytest`, ~9 s),
compilação verificada também em Python 3.11 (`python3.11 -m compileall sexta scripts tests`).

### Legenda
✅ funcionando e testado aqui · 🟡 implementado, testado parcialmente (simulação local/protocolo) — **validar no Windows** ·
📝 planejado (não implementado)

### Situação por funcionalidade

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
| Modo limitado offline (roteador pt-BR) | ✅ | pytest parametrizado (`tests/test_routes.py`, 25 frases + frase desconhecida) |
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
| Kokoro (pf_dora, int8) + normalizador pt-BR | ✅ Linux / 🟡 Windows | bancada `scripts/voice_check.py`: 12 frases, RTF mediano 0,27, sem clipping; pytest do normalizador |
| 1ª oração falada antes + pausas naturais entre trechos | ✅ | pytest (`test_split_sentences_speaks_first_clause_early`) e bancada (1º trecho 2,4 s → 1,3 s) |
| Briefing de notícias (foco central, janelas laterais, interrupção) | ✅ | pytest (ordem de `news.focus`, narração) + Playwright com Kokoro real tocando pela interface |
| Notificações flutuantes (habilidade, estudo, lembrete, notícias) | ✅ | Playwright |
| Saída estruturada no estudo (JSON Schema → Ollama) | ✅ protocolo / 🟡 Ollama real | pytest contra servidor falso |
| Manter acordado durante o estudo (`keep_awake`) | ✅ agenda / 🟡 Win32 | pytest da janela de horário; chamada Win32 só no Windows |
| Cérebro: índice do cofre, habilidades, validação, grafo | ✅ | pytest (`tests/test_brain_learning.py`) |
| Estudo autônomo (agenda, sessão, anúncio ao acordar) | ✅ simulado / 🟡 real | provedor roteirizado + web falsa; falta Ollama + internet reais |
| Mapa neural 3D e aba Habilidades | ✅ | Playwright headless, sem erros de console |

### Desempenho
| Medição | Resultado | Onde |
|---|---|---|
| Síntese Kokoro int8 (RTF mediano) | 0,27 | CPU Linux 4 vCPU, sem GPU |
| Interface (Chromium headless, sem GPU) | 37–44 fps com núcleo + painéis de vidro | Playwright |
| Mapa neural (≈100 nós, 270 sinapses) | layout instantâneo; animação fluida | Playwright |
| Standby (esperado) | < 5 % de um núcleo: captura + Vosk com gramática; UI oculta pausa animações | **medir no Windows** |

### Limitações conhecidas
1. **Spotify só toca automaticamente com Premium** (exigência da API). Sem Premium: abre a busca no app.
2. **Wake word com nome inventado** (ex.: ASTÉRIA) exige treinar um modelo openWakeWord; o Vosk só reconhece
   palavras do vocabulário (ver `docs/VOZ.md`).
3. **ddgs é não oficial**; pode falhar. Alternativa estável: SearXNG auto-hospedado.
4. **Data do acontecimento** só é preenchida quando há data explícita no título/resumo; caso contrário "não informado".
5. Feeds do Google Notícias apontam para links de redirecionamento e quase nunca trazem imagem.
6. Modelos locais pequenos (≤4B) erram mais em tool calling; preferir Qwen3 8B.
7. Transparência real da janela não foi usada (fundo escuro opaco) por compatibilidade com WebView2.
8. **Estudo autônomo exige o PC ligado e acordado**, internet e Ollama; com o PC suspenso nada acontece
   (opção `keep_awake` ajuda apenas se o PC ainda estiver ligado no início da noite).
9. **Habilidades aprendidas vêm da web**: são validadas (sem comandos, só ferramentas de risco baixo/médio) e,
   até serem aprovadas, qualquer ação sugerida por elas pede confirmação — mas o conteúdo pode estar incorreto.
10. **Kokoro depende de espeak-ng (GPL-3.0)** para fonemas; pronúncia de nomes estrangeiros pode sair aportuguesada.



---

# ANEXO: `docs/06_CATALOGO_DE_FUNCOES.md`

## 06 · Catálogo de funções: rumo a um JARVIS/FRIDAY real

Este documento lista o que um assistente no nível dos filmes faz, traduzido para funções viáveis, gratuitas e
seguras num PC com Windows. Cada função traz o seu estado no projeto.

Legenda:
- ✅ **implementado**: código + testes neste repositório;
- 🟡 **parcial**;
- 🔜 **planejado**, com a abordagem já escolhida.

Toda ação que altera algo continua passando pela camada de ferramentas com autorização (`docs/03` §segurança).

### 1. Presença e interação

| Função | Estado | Como |
|---|---|---|
| Sempre em espera, acorda pelo nome; frase completa na 1ª vez | ✅ | Vosk (gramática) / openWakeWord |
| Conversa por voz natural, com interrupção ("pare") | ✅ | faster-whisper + Kokoro; parada de emergência |
| Fala antecipada (começa a responder antes de terminar de pensar) | ✅ | 1ª oração sintetizada primeiro |
| Personalidade consistente (tratamento, tom, humor leve) | ✅ | `persona.py` + prompt |
| Avisos proativos sem interromper | ✅ | Toasts de vidro; fala só quando ociosa (`radar.speak_alerts`) |
| Interface holográfica com núcleo e anéis animados | ✅ | Canvas 2D: esfera geodésica + 14 anéis independentes (segmentos, réguas, blocos de dados, arcos que respiram, nós em órbita) |
| Reconhecimento de quem fala (voz do dono) | 🔜 | Embeddings de locutor (ex.: modelo ECAPA em ONNX), localmente |
| Visão (o que está na tela / câmera) | 🔜 | Captura de tela já existe; descrever exige um modelo multimodal local (ex.: Qwen-VL via Ollama) |

### 2. Adaptação ao usuário

| Função | Estado | Como |
|---|---|---|
| Perfil declarado: papel, foco, temas, fontes preferidas | ✅ | `[profile]` (`sexta/profile.py`) |
| Aprende com o uso o que o usuário mais pede | ✅ | Contadores com meia-vida de 30 dias, locais (kv); só temas, nunca conteúdo |
| Notícias reordenadas pela afinidade com o perfil | ✅ | `NewsAggregator.personalize` |
| Perfil no raciocínio da IA | ✅ | Bloco "Perfil do usuário" no prompt |
| Memória de preferências e fatos autorizados | ✅ | SQLite + FTS5, com filtro de dados sensíveis |
| Rotinas por horário (manhã = briefing, noite = resumo) | 🟡 | `daily_briefing` + anúncio ao acordar; agenda configurável 🔜 |
| Vários perfis (mais de um usuário no PC) | 🔜 | Um `user.toml` por conta do Windows (já é por usuário) |

### 3. Informação real, sempre com fonte

| Função | Estado | Como |
|---|---|---|
| Notícias de várias fontes com foto original, manchete, fonte e hora | ✅ | 29 feeds RSS; maior imagem do feed ou `og:image` |
| Data de publicação × data do fato | ✅ | `extract_event_date` |
| Mesma notícia em várias fontes = mais confiável | ✅ | Agrupamento por similaridade + "confirmado por K fontes" |
| Briefing narrado (notícia no centro, as anteriores nas laterais) | ✅ | `present_news` |
| Pesquisa na web e leitura de páginas | ✅ | ddgs / SearXNG + trafilatura (conteúdo marcado como não confiável) |
| Clima | ✅ | Open-Meteo (gratuito, sem chave) |
| Checagem de fatos com várias fontes | 🔜 | Busca cruzada + citação lado a lado |

### 4. Finanças e mercado (somente leitura)

| Função | Estado | Como |
|---|---|---|
| Cotação de ações B3/EUA, índices, câmbio e cripto, com variação, fonte e horário | ✅ | `market_quote` (Yahoo v8 → brapi como reserva) |
| Panorama do mercado + Selic, IPCA e dólar oficiais | ✅ | `market_overview` (Banco Central SGS, ODbL: fonte sempre citada) |
| Alerta de movimento forte em ativos da lista durante o pregão | ✅ | Radar (`alert_move_pct`, uma vez por ativo/dia/faixa) |
| Notícias de mercado priorizadas (InfoMoney, Money Times, Exame, g1 Economia…) | ✅ | Categoria `mercado` |
| Agenda de resultados e dividendos | 🔜 | Fonte gratuita a definir (CVM/RI das empresas) |
| Carteira pessoal (preço médio, posição) | 🔜 | Arquivo local criptografado ou só tickers, por escolha do usuário. Nunca credenciais de corretora. |
| Operar, comprar ou vender | ❌ **não será feito** | Regra do projeto: nada que gere custo ou risco financeiro |

### 5. Monitoramento contínuo ("sempre ligada")

| Função | Estado | Como |
|---|---|---|
| Radar dos temas do perfil (finanças, tecnologia, IA) a cada 20 min | ✅ | `sexta/radar.py`, coleta sem afetar o briefing |
| Aviso com foto, manchete, fonte e "há N h"; clique abre a matéria | ✅ | `radar.alert` → toast com imagem |
| Horário de silêncio | ✅ | `quiet_hours` |
| "O que há de novo?" | ✅ | `radar_status` |
| Estudo autônomo noturno (aprende habilidades) | ✅ | `learner.py` + cérebro Obsidian |
| Vigiar páginas específicas (preço de produto, lançamento) | 🔜 | Ferramenta `watch_page` com diff do texto |

### 6. Ações no computador

| Função | Estado | Como |
|---|---|---|
| Abrir/fechar apps, janelas, pastas, URLs | ✅ | Fechar pede autorização |
| Arquivos: buscar, ler, criar, mover, organizar, apagar (Lixeira) | ✅ | PathGuard + autorização por operação |
| Sistema: CPU/RAM/disco, processos, volume, mídia, captura de tela | ✅ | psutil, pycaw, teclas de mídia |
| Lembretes | ✅ | Agendador persistente |
| Spotify | ✅ | OAuth PKCE, sem compras |
| Iniciar com o Windows | ✅ | Pede autorização |
| Agenda (calendário) | 🔜 | Arquivo ICS local, ou Google/Outlook via OAuth somente leitura |
| E-mail (ler e resumir) | 🔜 | IMAP somente leitura, com senha de app guardada no Cofre de Credenciais do Windows |
| Resumo de documentos (PDF/Word) | 🟡 | Leitura de PDF já existe; resumo depende do LLM |
| Automação de rotinas ("modo trabalho": abre apps, playlist, foco) | 🔜 | Macros declarativas com as ferramentas existentes, com autorização por etapa |
| Casa inteligente | 🔜 | Home Assistant local (API REST com token no `.env`) |

### 7. Raciocínio

| Função | Estado | Como |
|---|---|---|
| Planejar várias etapas e escolher a opção de menor risco e menos passos | ✅ | Prompt + laço de ferramentas (até 6 passos) |
| Saídas estruturadas confiáveis | ✅ | JSON Schema no `format` do Ollama |
| Modo sem IA (comandos diretos) | ✅ | Roteador offline com 31 rotas testadas |
| Habilidades aprendidas aplicadas às respostas | ✅ | Habilidades aprovadas entram no prompt |
| Autoavaliação (verificar o resultado antes de responder) | 🟡 | Verifica o retorno de cada ferramenta; crítica explícita 🔜 |

### Fontes usadas na pesquisa desta etapa

- Banco Central (SGS: Selic 432, IPCA 433/13522, dólar 1; incluir data final evita HTTP 406; licença ODbL):
  https://www.tabnews.com.br/SidneyBissoli/series-do-banco-central-como-consultar-o-sgs-a-focus-e-a-ptax-sem-cair-nas-armadilhas
- brapi (cotações B3; sem token só alguns papéis; dados com atraso):
  https://brapi.dev/blog/brasil-api-vs-brapi-apis-dados-brasil ·
  https://brapi.dev/blog/alternativa-investing-com-api-acoes-brasileiras
- Yahoo Finance, endpoint de gráfico v8 (sem chave, não oficial; v7/quote quebrado em 2026):
  https://docs.rs/crate/digdigdig3/0.2.3/source/src/l1/free/yahoo/README.md ·
  https://dev.to/avabuildsdata/how-to-get-historical-stock-data-from-yahoo-finance-without-paying-for-an-api-key-5ein


---

# ANEXO: `docs/CEREBRO.md`

## Cérebro (Obsidian) e aprendizado autônomo

### O que é
- **Cérebro da Sexta** = um cofre Obsidian próprio em `data/cerebro/` (gravável só pela Sexta, só ali dentro).
  Abra essa pasta no Obsidian ("Abrir pasta como cofre") para ver as habilidades e o grafo nativo.
- **Seu cofre** (opcional) = `[obsidian] vault_path` em `config/user.toml`. É **somente leitura**: a Sexta pesquisa e lê
  notas (`vault_search`, `vault_read`), nunca altera, move ou apaga. `.obsidian/`, `.trash/` e `.smart-env/` são bloqueadas.
- Índice derivado (pode ser apagado e é refeito): `data/vault_index.db` (SQLite FTS5, varredura incremental a cada 2 min).

### Habilidades (skills)
- Cada habilidade é uma nota `data/cerebro/Habilidades/<id>.md`: resumo, quando usar, passos, conhecimento, temas,
  `[[relacionadas]]`, fontes, status (`nova` / `aprovada` / `desativada`), versão.
- São **conhecimento + procedimento** usando só as ferramentas autorizadas de risco baixo/médio. Nunca código, nunca
  terminal. A validação rejeita: injeção de instruções, comandos de shell/PowerShell, menos de 2 passos, ferramentas
  de alto risco ou inexistentes; links e HTML são removidos do texto.
- Aplicação: a cada pedido, as habilidades relevantes entram no prompt do modelo ("HABILIDADES APRENDIDAS").
  Se alguma ainda não foi aprovada, o turno fica "contaminado": qualquer ação pede confirmação explícita.
- `Mapa Neural.md` (índice por tema) e `Diario/AAAA-MM-DD.md` (o que ela estudou) são mantidos automaticamente.

### Estudo autônomo (noite)
- `[learning]`: ligado por padrão, janela 01:00–06:00, só com o PC ocioso há 30 min, uma sessão por noite,
  até 3 habilidades por sessão, 3 páginas por tema.
- Temas: primeiro as **lacunas** (pedidos que ela respondeu com "não sei/não consegui"), depois `interests`;
  esgotados, aprofunda as habilidades mais antigas (nova versão, mais fontes).
- Requisitos: PC ligado e **sem suspender** (Configurações → Energia → Suspensão: Nunca, durante a janela), internet e
  um modelo real (Ollama). Sem IA real (roteador offline) o estudo é adiado.
- Conteúdo da web é tratado como não confiável (delimitado no prompt; a resposta é só JSON validado).
- Quando você chama a Sexta depois disso, ela diz o que aprendeu e abre o **mapa neural** com as novas em dourado.
  Se você estiver presente quando um estudo pedido terminar ("estude sobre X"), ela avisa na hora.

### Interface
- Botão ⌬ (barra inferior) ou "mostre seu mapa neural": grafo 3D (núcleo → temas → habilidades → notas), arrastar
  gira, rolar aproxima, clique mostra detalhes.
- Aba **Habilidades** (link "habilidades" no painel de conversa, ou "quais habilidades você tem?"): lista, filtro,
  passos/fontes, Aprovar / Desativar / Ver no mapa, estado do estudo e "Estudar agora".

### Comandos de voz
"mostre seu mapa neural" · "quais habilidades você aprendeu?" · "estude sobre <tema>" · "vá estudar agora" ·
"procure nas minhas notas <assunto>".


---

# ANEXO: `docs/VOZ.md`

## Voz — arquitetura, medições e próximos passos

### Componentes (independentes e trocáveis)

| Componente | Interface | Implementações | Configuração |
|---|---|---|---|
| Palavra de ativação | `voice/engines.py: WakeEngine.feed(pcm) -> frase` | `VoskWake` (padrão), `OpenWakeWordEngine` | `[activation] wake_engine` |
| Reconhecimento (STT) | `STTEngine.transcribe(pcm) -> texto` | `FasterWhisperSTT` (padrão), `VoskSTT` | `[stt] engine/model` |
| Síntese (TTS) | `tts/providers.py: TTSProvider.synthesize(texto) -> (float32, sr)` | **`KokoroTTS` (padrão)**, `WinRtTTS`, `SapiTTS`, `PiperTTS`, `ElevenLabsTTS` (desligado), `NullTTS` | `[tts] provider/fallback/voice` |

### Pipeline de fala

```
texto da IA ─► split_sentences (1ª oração curta → começa a falar cedo; demais agrupadas até ~180 caracteres)
            ─► normalize_pt (horas, datas, R$/US$/€ e "mi/bi", °C, unidades, siglas, abreviações, URLs → domínio)
            ─► provedor (Kokoro; se falhar em execução, passa ao próximo da cadeia sem perder a fala)
            ─► fx.py (passa-altas · anel sutil · chorus · reverb metálica curta · normalização de pico)
            ─► pausa natural entre trechos (0,12 s após vírgula, 0,22 s após ponto)
            ─► reprodução local (sounddevice) ou na interface (WAV via WebSocket), com envelope para animar o núcleo
```

Enquanto um trecho toca, o próximo já está sendo sintetizado. Com `[llm] early_speech = true`, a 1ª frase da
resposta é falada assim que chega pelo streaming do modelo. "Pare", Esc ou ■ interrompem na hora; com
`[activation] barge_in = true` dizer o nome durante a fala também interrompe (recomendado com fone).

### Medições (bancada `scripts/voice_check.py`)

Kokoro-82M int8, voz `pf_dora`, efeitos ligados, CPU de servidor Linux (4 vCPU, sem GPU) — 11/12/2026:

| Métrica | Valor |
|---|---|
| RTF mediano (tempo de síntese ÷ duração do áudio) | **0,27** (≈3,7× mais rápido que o tempo real) |
| Latência até o 1º trecho | 0,5 s (frase curta) · ~0,9–1,3 s (frase longa, com divisão na 1ª oração) |
| Pico / RMS | −1,4 dBFS / −20 a −23 dBFS · sem clipping em 12 frases |
| Aquecimento (1ª síntese após iniciar) | ~0,5 s |

Rode no Windows para obter os números da sua máquina: `python scripts/voice_check.py` (relatório e WAVs em
`data/voice_check/`). Opções: `--voice pm_alex`, `--provider winrt`, `--no-fx`. ElevenLabs nunca é usado pela bancada.

Não foi possível medir inteligibilidade automática (STT de ida e volta) neste ambiente: os servidores dos modelos
de reconhecimento estão bloqueados aqui. No Windows, com o modelo do faster-whisper baixado, esse teste pode ser
acrescentado à bancada.

### Trocar de voz

- Kokoro (padrão): `voice = "pf_dora"` (feminina), `"pm_alex"` ou `"pm_santa"` (masculinas); `rate` ajusta a
  velocidade. `python scripts/download_models.py kokoro` baixa o modelo int8 (`--full` para o fp32, 310 MB).
- WinRT: vozes modernas do Windows (Configurações → Hora e idioma → Fala); `voice = "Francisca"` ou parte do nome.
- SAPI: `voice = "Maria"` (ou parte do nome de qualquer voz instalada).
- Piper: `pip install piper-tts` → `download_models.py piper` → `provider = "piper"`.
- Timbre: `[tts.fx]` (`enabled = false` desliga os efeitos; `ring_mix`, `chorus_mix`, `reverb_mix` dosam).

### ElevenLabs (só com autorização explícita)

Desligado por dupla trava (`elevenlabs_enabled = false` e chave ausente). Plano grátis: 10 mil caracteres/mês,
insuficiente para uso diário. Se um dia for autorizado: criar voz original por *Voice Design* (sem clonar
pessoas/personagens), preferir `eleven_flash_v2_5` (metade do custo por caractere) e manter `kokoro` como reserva.

### Wake word com o nome definitivo

- Nome comum do português (no vocabulário do Vosk): basta mudar `short_phrase`.
- "Astéria" ou outro nome inventado: treinar um modelo openWakeWord (amostras sintéticas por TTS + ruído) e
  configurar `wake_engine = "openwakeword"`, `openwakeword_model = "data/models/asteria.onnx"`. Os modelos
  pré-treinados do openWakeWord são CC BY-NC-SA (uso pessoal ok).

### Próximos passos

1. **Voz própria (pedido do usuário):** ajuste fino (*fine-tuning*) de um modelo aberto com uma voz original e
   autorizada. Caminho sugerido: gerar/gravar 1–3 h de áudio limpo pt-BR com consentimento → treinar Piper
   (VITS, ferramentas oficiais, GPU recomendada) ou adaptar estilo no Kokoro (vetores de voz) → exportar ONNX →
   novo `voice` sem mudar o resto do pipeline. Detalhes em `docs/01_PESQUISA_TECNICA.md` §4.
2. Medir latência real (ativação → 1ª palavra) no Windows e ajustar `silence_seconds`.
3. Cancelamento de eco (AEC) para barge-in confiável sem fone.


---

# ANEXO: `docs/SPOTIFY.md`

## Spotify

### Sem configuração (funciona já)
"Coloque Highway to Hell" → o assistente abre o app do Spotify na busca `spotify:search:highway to hell`.
Ele **não** consegue iniciar a faixa sozinho nesse modo (limitação honesta — não há API oficial sem login).

### Com a Web API (tocar automaticamente) — exige Spotify Premium
1. Acesse developer.spotify.com/dashboard → *Create app* (gratuito; o dono do app precisa ser Premium desde 2026).
2. Redirect URI: `http://127.0.0.1:8765/callback` · APIs: *Web API*.
3. Copie o **Client ID** (não há segredo: usamos PKCE) para `config/user.toml`:
   ```toml
   [spotify]
   client_id = "SEU_CLIENT_ID"
   ```
4. Diga/digite "conecte o Spotify" (ferramenta `spotify_connect`) e autorize no navegador.
   O token fica em `data/spotify_token.json` (fora do Git).
5. "Coloque Highway to Hell" → busca a faixa e toca no dispositivo ativo; se nenhum estiver ativo, abre o app
   e tenta de novo.

Nada é comprado ou assinado automaticamente. Escopos usados: leitura/controle de reprodução.


---

# ANEXO: árvore de arquivos versionados

```
.env.example
.gitattributes
.gitignore
ATUALIZAR.bat
DESINSTALAR.bat
HANDOFF_CODEX.md
INSTALAR.bat
LICENSE
README.md
config/default.toml
docs/01_PESQUISA_TECNICA.md
docs/02_STACK_TECNOLOGICA.md
docs/03_ARQUITETURA.md
docs/04_IDENTIDADE_E_DESIGN.md
docs/05_TESTES_E_LIMITACOES.md
docs/06_CATALOGO_DE_FUNCOES.md
docs/CEREBRO.md
docs/LOG_DE_DESENVOLVIMENTO.md
docs/RELATORIO_TECNICO_COMPLETO.md
docs/SPOTIFY.md
docs/STATUS_DO_PROJETO.md
docs/VOZ.md
frontend/css/main.css
frontend/fonts/OFL-Exo2.txt
frontend/fonts/OFL-JetBrainsMono.txt
frontend/fonts/OFL-Rajdhani.txt
frontend/fonts/exo-2-latin-300-normal.woff2
frontend/fonts/exo-2-latin-400-normal.woff2
frontend/fonts/exo-2-latin-500-normal.woff2
frontend/fonts/jetbrains-mono-latin-400-normal.woff2
frontend/fonts/jetbrains-mono-latin-500-normal.woff2
frontend/fonts/rajdhani-latin-400-normal.woff2
frontend/fonts/rajdhani-latin-500-normal.woff2
frontend/fonts/rajdhani-latin-600-normal.woff2
frontend/fonts/rajdhani-latin-700-normal.woff2
frontend/index.html
frontend/js/app.js
frontend/js/brain.js
frontend/js/briefing.js
frontend/js/core.js
frontend/js/news.js
frontend/js/sfx.js
frontend/js/ws.js
medias/01_inicializacao.jpg
medias/02_tela_principal.jpg
medias/03_confirmacao.jpg
medias/04_mapa_neural.jpg
medias/05_habilidades.jpg
medias/06_tema_escuro.png
medias/07_ajustes_de_voz.png
medias/08_despertar.png
medias/09_logo.png
medias/README.md
pytest.ini
reports/Voz e Obsidian para Sexta feira.md
requirements-dev.txt
requirements-optional.txt
requirements.txt
research_notes/Voz e Obsidian para Sexta feira/obsidian_brain.md
research_notes/Voz e Obsidian para Sexta feira/tts_cloud_realtime.md
research_notes/Voz e Obsidian para Sexta feira/tts_local_open.md
run_sexta.pyw
scripts/check_feeds.py
scripts/create_shortcut.py
scripts/doctor.py
scripts/download_models.py
scripts/fixture_feeds.py
scripts/install_windows.bat
scripts/installer.py
scripts/news_live_test.py
scripts/run_windows.bat
scripts/uninstall.py
scripts/voice_check.py
sexta/__init__.py
sexta/__main__.py
sexta/app.py
sexta/brain/__init__.py
sexta/brain/agent.py
sexta/brain/learner.py
sexta/brain/prompts.py
sexta/brain/providers/__init__.py
sexta/brain/providers/base.py
sexta/brain/providers/offline.py
sexta/brain/providers/ollama.py
sexta/brain/providers/openai_compat.py
sexta/brain/providers/scripted.py
sexta/brain/skills.py
sexta/brain/vault.py
sexta/config.py
sexta/core/__init__.py
sexta/core/briefing_cards.py
sexta/core/events.py
sexta/core/logging_setup.py
sexta/core/orchestrator.py
sexta/core/persona.py
sexta/core/state.py
sexta/finance/__init__.py
sexta/finance/market.py
sexta/memory/__init__.py
sexta/memory/store.py
sexta/net.py
sexta/news/__init__.py
sexta/news/aggregator.py
sexta/profile.py
sexta/radar.py
sexta/security/__init__.py
sexta/security/paths.py
sexta/security/permissions.py
sexta/server/__init__.py
sexta/server/app.py
sexta/shell/__init__.py
sexta/shell/autostart.py
sexta/shell/desktop.py
sexta/shell/icon.py
sexta/shell/instance.py
sexta/tools/__init__.py
sexta/tools/apps.py
sexta/tools/base.py
sexta/tools/brain_tools.py
sexta/tools/files.py
sexta/tools/finance.py
sexta/tools/memory_tools.py
sexta/tools/productivity.py
sexta/tools/registry.py
sexta/tools/spotify.py
sexta/tools/system.py
sexta/tools/web.py
sexta/tools/winapi.py
sexta/tts/__init__.py
sexta/tts/cache.py
sexta/tts/fx.py
sexta/tts/normalize.py
sexta/tts/providers.py
sexta/tts/speaker.py
sexta/voice/__init__.py
sexta/voice/engines.py
sexta/voice/input.py
sexta/web/__init__.py
sexta/web/search.py
tests/conftest.py
tests/test_brain.py
tests/test_brain_learning.py
tests/test_finance_radar.py
tests/test_memory.py
tests/test_news_voice_tools.py
tests/test_productivity.py
tests/test_providers_orchestrator.py
tests/test_routes.py
tests/test_security.py
tests/test_voice_install.py
```

# ANEXO: histórico de commits

```
89bea81 Cérebro na nuvem gratuito: Gemini como principal, Groq de reserva, chave pela interface
259aed0 faster speech, pt-BR-only voices, app logo and ATUALIZAR.bat
4abbbc6 installer: run a real, tested python.exe instead of the py launcher
9ade6b4 voice, background mode and one-click installer
499f8f1 ui: blue blueprint theme, energy-strand core and narrated good-morning routine
89d0172 profile, real market data and always-on radar; animated ring crown on the core
73ce081 docs: complete technical report (architecture, stack, security, tests, roadmap)
2ec54ca news: real-news live test with screenshots, clean photo cards, proxy-aware web access; medias folder
f619e36 docs: log boot sequence and news-reading normalization; 100 tests
ea766d4 ui: empty-state for activity, keep state label clear of ring ticks; quieter phonemizer log
85cac1f tts: read dates, foreign currency, mi/bi scales, signed numbers and URLs naturally
71ffa83 ui: cinematic boot with aligned diagnostics, progress bar and staged reveal
24f9936 weather: shorter network timeouts so the daily briefing never stalls
e505f09 docs: status, log and handoff for briefing/HUD/voice work
a46e1c4 doctor: Kokoro model, brain, user vault and nightly study checks
92242cb ui: synthesized interface sound cues (listen, alert, confirm, learn), toggle in Sistema
3fbb010 briefing: click a side window to bring it back to the center and hear it again
ccba89a docs: professional README with screenshots, architecture (brain, briefing), stack licenses, voice measurements, research update
84cbd46 news panorama: glass cards
cf0a037 ui: light-effects mode and reduced-motion support
bca6d23 learner: Ollama structured output schema; opt-in keep-awake before/during nightly study
befc2a8 voice: bench script, first-clause early chunk, natural pauses; offline route tests
1600d51 HUD: glass panels with brackets, holo grid, frame readouts, CPU/RAM sparkline
9451bf7 news briefing: narrated center stage with glass windows docking to the sides; floating toasts
d454c62 prompt: describe brain tools to the model
0a6a99f checkpoint: learner scheduling fixes, brain docs
6d5272f checkpoint: neural map overlay, skills tab, learning announcements
7913b9f checkpoint: Obsidian brain, skill store and autonomous learner (backend)
8934768 checkpoint: Kokoro (pf_dora, int8) as default voice with pt-BR text normalizer
ec4f1ab checkpoint: holographic neural-sphere core with color themes; voice and Obsidian research report; block Obsidian internals
d0dc158 ui: inline favicon
5613219 checkpoint: early speech of the first streamed sentence without repetition
eb747d3 docs: exact next task and expanded Windows checklist
d8a4fd0 fix: never target the assistant's own process when closing apps; test fixed
7256e3e fix: 'close the current app' targets the topmost non-assistant window
5b0519d docs: handoff structure and commands updated
c4be8dd checkpoint: original app icon and Start Menu shortcut script
559aafc checkpoint: conversation history viewer with per-conversation delete
22e91e1 checkpoint: screenshot tool via native Windows shortcuts; size cap for document reading
01e91c4 checkpoint: read-only environment doctor script, run after install
9e2fe93 checkpoint: clickable status chips and Spotify connect button in system panel
109e14b fix(ui): clamp stage caption to three lines
4e3263a checkpoint: daily briefing (weather, today's reminders, top headlines)
21d86af checkpoint: save panel settings as defaults via whitelisted ui_overrides.json
048dfa4 checkpoint: window_control tool (focus, minimize, maximize, show desktop, list)
5d16da5 fix: sturdier WinRT audio buffer copy and 8-bit WAV decoding
9633ece checkpoint: system status drawer with session toggles; offline router keeps accents
623d8a2 checkpoint: optional barge-in (wake word interrupts speech)
e2c79d2 docs: status, handoff, log and test table for reminders, weather, documents and voice pipeline
9ed4b9d checkpoint: PDF/DOCX/ODT reading and sentence-pipelined speech
ff2b11b checkpoint: reminders, timers and weather tools with UI cards and tests
ad1dfe5 checkpoint: WinRT voice provider, TTS runtime fallback, wake listening after replies
1109963 checkpoint: automated tests, documentation, Windows scripts and model downloader
d79a470 checkpoint: cinematic desktop interface, animated core, news dashboard and fixture feeds
28e8bfd checkpoint: brain, voice, tts, news, web, spotify, orchestrator, server and desktop shell
31865fb checkpoint: core config, event bus, state machine, memory, permissions and automation tools
897aec7 checkpoint: initial architecture and technical research
fd74fde Initial commit
```
