# 06 · Catálogo de funções: rumo a um JARVIS/FRIDAY real

Este documento lista o que um assistente no nível dos filmes faz, traduzido para funções viáveis, gratuitas e
seguras num PC com Windows. Cada função traz o seu estado no projeto.

Legenda:
- ✅ **implementado**: código + testes neste repositório;
- 🟡 **parcial**;
- 🔜 **planejado**, com a abordagem já escolhida.

Toda ação que altera algo continua passando pela camada de ferramentas com autorização (`docs/03` §segurança).

## 1. Presença e interação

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

## 2. Adaptação ao usuário

| Função | Estado | Como |
|---|---|---|
| Perfil declarado: papel, foco, temas, fontes preferidas | ✅ | `[profile]` (`sexta/profile.py`) |
| Aprende com o uso o que o usuário mais pede | ✅ | Contadores com meia-vida de 30 dias, locais (kv); só temas, nunca conteúdo |
| Notícias reordenadas pela afinidade com o perfil | ✅ | `NewsAggregator.personalize` |
| Perfil no raciocínio da IA | ✅ | Bloco "Perfil do usuário" no prompt |
| Memória de preferências e fatos autorizados | ✅ | SQLite + FTS5, com filtro de dados sensíveis |
| Rotinas por horário (manhã = briefing, noite = resumo) | 🟡 | `daily_briefing` + anúncio ao acordar; agenda configurável 🔜 |
| Vários perfis (mais de um usuário no PC) | 🔜 | Um `user.toml` por conta do Windows (já é por usuário) |

## 3. Informação real, sempre com fonte

| Função | Estado | Como |
|---|---|---|
| Notícias de várias fontes com foto original, manchete, fonte e hora | ✅ | 29 feeds RSS; maior imagem do feed ou `og:image` |
| Data de publicação × data do fato | ✅ | `extract_event_date` |
| Mesma notícia em várias fontes = mais confiável | ✅ | Agrupamento por similaridade + "confirmado por K fontes" |
| Briefing narrado (notícia no centro, as anteriores nas laterais) | ✅ | `present_news` |
| Pesquisa na web e leitura de páginas | ✅ | ddgs / SearXNG + trafilatura (conteúdo marcado como não confiável) |
| Clima | ✅ | Open-Meteo (gratuito, sem chave) |
| Checagem de fatos com várias fontes | 🔜 | Busca cruzada + citação lado a lado |

## 4. Finanças e mercado (somente leitura)

| Função | Estado | Como |
|---|---|---|
| Cotação de ações B3/EUA, índices, câmbio e cripto, com variação, fonte e horário | ✅ | `market_quote` (Yahoo v8 → brapi como reserva) |
| Panorama do mercado + Selic, IPCA e dólar oficiais | ✅ | `market_overview` (Banco Central SGS, ODbL: fonte sempre citada) |
| Alerta de movimento forte em ativos da lista durante o pregão | ✅ | Radar (`alert_move_pct`, uma vez por ativo/dia/faixa) |
| Notícias de mercado priorizadas (InfoMoney, Money Times, Exame, g1 Economia…) | ✅ | Categoria `mercado` |
| Agenda de resultados e dividendos | 🔜 | Fonte gratuita a definir (CVM/RI das empresas) |
| Carteira pessoal (preço médio, posição) | 🔜 | Arquivo local criptografado ou só tickers, por escolha do usuário. Nunca credenciais de corretora. |
| Operar, comprar ou vender | ❌ **não será feito** | Regra do projeto: nada que gere custo ou risco financeiro |

## 5. Monitoramento contínuo ("sempre ligada")

| Função | Estado | Como |
|---|---|---|
| Radar dos temas do perfil (finanças, tecnologia, IA) a cada 20 min | ✅ | `sexta/radar.py`, coleta sem afetar o briefing |
| Aviso com foto, manchete, fonte e "há N h"; clique abre a matéria | ✅ | `radar.alert` → toast com imagem |
| Horário de silêncio | ✅ | `quiet_hours` |
| "O que há de novo?" | ✅ | `radar_status` |
| Estudo autônomo noturno (aprende habilidades) | ✅ | `learner.py` + cérebro Obsidian |
| Vigiar páginas específicas (preço de produto, lançamento) | 🔜 | Ferramenta `watch_page` com diff do texto |

## 6. Ações no computador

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

## 7. Raciocínio

| Função | Estado | Como |
|---|---|---|
| Planejar várias etapas e escolher a opção de menor risco e menos passos | ✅ | Prompt + laço de ferramentas (até 6 passos) |
| Saídas estruturadas confiáveis | ✅ | JSON Schema no `format` do Ollama |
| Modo sem IA (comandos diretos) | ✅ | Roteador offline com 31 rotas testadas |
| Habilidades aprendidas aplicadas às respostas | ✅ | Habilidades aprovadas entram no prompt |
| Autoavaliação (verificar o resultado antes de responder) | 🟡 | Verifica o retorno de cada ferramenta; crítica explícita 🔜 |

## Fontes usadas na pesquisa desta etapa

- Banco Central (SGS: Selic 432, IPCA 433/13522, dólar 1; incluir data final evita HTTP 406; licença ODbL):
  https://www.tabnews.com.br/SidneyBissoli/series-do-banco-central-como-consultar-o-sgs-a-focus-e-a-ptax-sem-cair-nas-armadilhas
- brapi (cotações B3; sem token só alguns papéis; dados com atraso):
  https://brapi.dev/blog/brasil-api-vs-brapi-apis-dados-brasil ·
  https://brapi.dev/blog/alternativa-investing-com-api-acoes-brasileiras
- Yahoo Finance, endpoint de gráfico v8 (sem chave, não oficial; v7/quote quebrado em 2026):
  https://docs.rs/crate/digdigdig3/0.2.3/source/src/l1/free/yahoo/README.md ·
  https://dev.to/avabuildsdata/how-to-get-historical-stock-data-from-yahoo-finance-without-paying-for-an-api-key-5ein
