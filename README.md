# SEXTA-FEIRA — assistente pessoal inteligente para Windows

Assistente de desktop com interface holográfica, ativação por voz, IA na nuvem intercambiável, memória persistente,
um **cérebro em Obsidian que aprende habilidades sozinho**, notícias narradas, pesquisa na web, automação segura do
Windows, Spotify, lembretes e previsão do tempo.

Nome interno: **SEXTA-FEIRA** (proposta de nome definitivo: **ASTÉRIA**, ver `docs/04_IDENTIDADE_E_DESIGN.md`).

![Tela principal: núcleo holográfico, telemetria real e conversa](medias/02_tela_principal.jpg)

| Autorização de ação sensível | Mapa neural do cérebro |
|---|---|
| ![Toda ação que muda algo no PC pede autorização específica](medias/03_confirmacao.jpg) | ![Habilidades, temas e notas ligados como neurônios](medias/04_mapa_neural.jpg) |

Mais capturas em [`medias/`](medias/). Para ver o **briefing com notícias reais** (fotos e manchetes dos feeds,
narrados pela voz) e gerar capturas dele, rode `python scripts/news_live_test.py` (detalhes em `medias/README.md`).

> **Relatório técnico completo (arquitetura, tecnologias, segurança, testes, próximos passos): `docs/RELATORIO_TECNICO_COMPLETO.md`.**

> O que funciona de verdade, o que foi testado e onde: `docs/STATUS_DO_PROJETO.md` e `docs/05_TESTES_E_LIMITACOES.md`.

## Destaques

- **Feita para você** — perfil adaptativo; o padrão acompanha finanças, bolsa, tecnologia e IA. Cotações reais
  (B3, EUA, câmbio, cripto, Selic e IPCA do Banco Central) e um radar sempre ligado que avisa com foto, fonte e horário.

- **Voz em português do Brasil** — Francisca ou Antônio com Edge TTS, normalização de números e datas e
  interrupção por voz, Esc ou botão de parar. Há opções locais no Windows e no Kokoro.
- **IA intercambiável** — **Gemini na nuvem**
  com modo offline por regras quando a IA estiver indisponível. Ferramentas com argumentos validados; a IA nunca tem acesso a terminal.
- **Cérebro em Obsidian** — cofre próprio `data/cerebro` + seu cofre (somente leitura). À noite, com o PC ocioso,
  ela pesquisa, sintetiza e grava **habilidades** validadas; de manhã conta o que aprendeu e mostra o mapa neural.
- **Notícias narradas** — RSS de fontes confiáveis, deduplicação, data de publicação × data do fato; no modo
  *briefing* a notícia falada fica no centro e as anteriores viram janelas de vidro nas laterais.
- **Automação segura** — abrir/fechar apps, janelas, mídia, volume, arquivos (busca, leitura, organização), capturas
  de tela, lembretes. Ações sensíveis exigem autorização específica, com arquivo, local, operação e consequências.
- **Interface** — núcleo holográfico 3D com 9 estados, painéis de vidro, telemetria real (CPU/RAM/discos com
  histórico), notificações flutuantes, temas ciano/âmbar/carmesim, modo compacto, modo de efeitos leves.

## Instalação no Windows 10/11

1. Baixe [SEXTA-FEIRA.zip](https://github.com/gustavo-ogomes/Sexta-feira/releases/latest/download/SEXTA-FEIRA.zip)
   na [página de versões](https://github.com/gustavo-ogomes/Sexta-feira/releases/latest).
2. Clique com o botão direito no ZIP e selecione **Extrair tudo**. Abra a pasta extraída e execute **`INSTALAR.bat`**.
   Na primeira instalação, mantenha a conexão com a internet para baixar as dependências e os modelos de voz.
   O instalador usa o Python 3.11–3.13 ou instala o Python para o seu usuário quando necessário.
3. Para testar conversa livre, crie sua própria chave no [Google AI Studio](https://aistudio.google.com/apikey).
   Abra **Sistema → Chave Gemini**, cole a chave e clique em **salvar**. A Sexta confirma a aceitação da chave
   pelo Google antes de salvá-la. Se o Google rejeitar a chave anterior, crie outra e repita esse passo.
4. Abra **SEXTA-FEIRA** pelo Menu Iniciar ou pressione **Ctrl + Alt + Espaço**. Para testar a ativação por voz,
   diga **“Sexta-feira, hora de trabalhar”**. Nas ativações seguintes, basta **“Sexta-feira”**.
5. Digite **“Que horas são?”** para testar um comando básico. Com uma chave configurada, peça
   **“Explique em duas frases como funciona um arco-íris.”** para testar conversa livre.

O aplicativo inicia em segundo plano. O instalador costuma usar `%LOCALAPPDATA%\Programs\SEXTA-FEIRA` e funciona
com uma conta comum do Windows. Para desinstalar, use **Desinstalar SEXTA-FEIRA** no Menu Iniciar.

### Como atualizar

A partir da v0.2.0, o **`ATUALIZAR.bat`** e o **`INSTALAR.bat`** comparam as versões disponíveis — o código da
pasta, o pacote local (`Pacotes\SEXTA-FEIRA.zip`) e a última release do GitHub — e instalam a **mais nova**
(o download do GitHub é conferido por tamanho e SHA-256). Sem internet, usam o que está no PC; `--offline` força isso. Para atualizar de uma versão anterior, baixe o ZIP mais recente,
extraia em uma pasta separada e execute **`ATUALIZAR.bat`** nessa pasta.
A atualização preserva a memória, as configurações, a chave do Gemini e os atalhos.

### Versão local para desenvolvimento

Se você mantém o projeto em `D:\Sexta-Feira`, os atalhos de instalação e atualização da pasta principal usam
`Pacotes\SEXTA-FEIRA.zip`. Para recriar esse pacote a partir de `Codigo`, execute
`python scripts\build_package.py` na pasta do código.

Para executar a partir do código, crie um ambiente com `py -3.11 -m venv .venv`, instale as dependências com
`.venv\Scripts\python -m pip install -r requirements.txt` e inicie com `.venv\Scripts\python -m sexta`.

## Comandos de exemplo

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

## Execução

| Comando | Efeito |
|---|---|
| `python -m sexta` | Janela desktop (pywebview) + bandeja + atalho global |
| `python -m sexta --standby` | Inicia oculto na bandeja, aguardando a palavra de ativação |
| `python -m sexta --compact` | Janela compacta sempre visível |
| `python -m sexta --browser --no-voice` | Interface no navegador (desenvolvimento em qualquer SO) |
| `python scripts/doctor.py` | Diagnóstico de dependências, microfone, voz e chaves de IA |
| `python scripts/voice_check.py` | Bancada de voz: RTF, latência, níveis e WAVs de um corpus pt-BR |
| `python scripts/create_shortcut.py [--desktop]` | Atalho com ícone no Menu Iniciar (e na Área de Trabalho) |
| `python scripts/check_feeds.py` | Verifica os feeds de notícias |
| `python scripts/download_models.py vosk kokoro [whisper piper]` | Baixa modelos locais |
| `python -m pytest` | Testes automatizados |

## Configuração

- `config/default.toml` — padrão versionado e comentado. Personalize em `config/user.toml`, só com as chaves que
  mudam (ex.: `[assistant] name = "ASTÉRIA"`, `[obsidian] vault_path = "D:/Notas"`, `[learning] interests = [...]`).
- `.env` — segredos (copie de `.env.example`). Nunca vai para o Git.
- Pastas que o assistente pode procurar/ler: `[security] allowed_roots`.
- Painel ⚙ **Sistema**: diagnóstico ao vivo, falar/silenciar, barge-in, tema, efeitos leves.

## Segurança

- A IA **não** tem shell/terminal e não executa scripts. Cada ação é uma ferramenta com argumentos validados
  (pydantic), nível de risco e registro em auditoria.
- Arquivos pessoais: mover, renomear e excluir exigem **autorização por clique** mostrando arquivo, local, operação e
  consequências; vale só para aquela operação (vínculo por hash). Exclusão vai para a Lixeira.
- Conteúdo da web e de habilidades ainda não aprovadas "contamina" o turno: qualquer ação passa a pedir confirmação.
- O cérebro só grava dentro de `data/cerebro`; seu cofre é somente leitura; `.obsidian/` é bloqueada.
- Sem créditos pagos: ElevenLabs fica desligado por padrão (dupla trava); nada de compras no Spotify.
- "Pare", Esc ou ■ interrompem fala, ferramenta e confirmações pendentes imediatamente.

## Estrutura

```
sexta/        núcleo Python: core (orquestrador, estados, persona), brain (agente, provedores, cérebro, aprendizado),
              tools (ferramentas), security, memory, news, web, voice, tts, server, shell
frontend/     interface sem build (HTML/CSS/JS, Canvas 2D; fontes OFL embutidas)
config/       configuração padrão comentada
scripts/      instalação, diagnóstico, modelos, bancada de voz, feeds
tests/        pytest (unidade e integração com servidores falsos)
docs/         pesquisa, stack, arquitetura, design, testes, status, log, voz, cérebro, Spotify, ADRs
```

## Documentação

| Documento | Conteúdo |
|---|---|
| `docs/01_PESQUISA_TECNICA.md` | Pesquisa e viabilidade (voz, IA, memória, Windows, riscos) com fontes |
| `docs/02_STACK_TECNOLOGICA.md` | Tecnologias, versões, licenças e requisitos de máquina |
| `docs/03_ARQUITETURA.md` | Módulos, fluxo de dados, protocolo UI↔núcleo, estados, segurança |
| `docs/04_IDENTIDADE_E_DESIGN.md` | Nome, personalidade, linguagem visual |
| `docs/05_TESTES_E_LIMITACOES.md` | Matriz de testes, medições e limitações conhecidas |
| `docs/VOZ.md` · `docs/CEREBRO.md` · `docs/SPOTIFY.md` | Guias específicos |
| `docs/STATUS_DO_PROJETO.md` · `docs/LOG_DE_DESENVOLVIMENTO.md` · `HANDOFF_CODEX.md` | Estado, histórico e passagem de bastão |

## Licenças

Código do projeto para uso pessoal. Dependências com licenças permissivas (MIT/Apache/BSD/OFL), exceto
`phonemizer`/espeak-ng (GPL-3.0), usados pelo Kokoro para fonemização — sem impacto no uso pessoal; avaliar antes de
qualquer distribuição. Detalhes em `docs/02_STACK_TECNOLOGICA.md`.
