# SEXTA-FEIRA — assistente pessoal inteligente para Windows

Assistente de desktop com interface cinematográfica, núcleo animado, ativação por voz, IA intercambiável
(local via Ollama ou APIs compatíveis), memória persistente, notícias, pesquisa na web, automação segura do
Windows, Spotify, lembretes e previsão do tempo. Tudo com tecnologias gratuitas. Nome interno: **SEXTA-FEIRA** (proposta definitiva:
**ASTÉRIA**, ver `docs/04_IDENTIDADE_E_DESIGN.md`).

> Estado atual e o que funciona de verdade: `docs/STATUS_DO_PROJETO.md` e `docs/05_TESTES_E_LIMITACOES.md`.

## Instalação (Windows 10/11)

1. Instale **Python 3.11–3.13** (marque "Add to PATH").
2. Execute `scripts\install_windows.bat` (cria `.venv`, instala dependências, baixa o modelo Vosk pt de 31 MB).
3. **IA local (recomendado):** instale o [Ollama](https://ollama.com) e rode `ollama pull qwen3:8b`
   (PCs com menos de 16 GB de RAM: `qwen3:4b` e ajuste `[llm.ollama] model` em `config/user.toml`).
   Sem Ollama, o assistente funciona em **modo limitado** (comandos diretos, sem conversa livre).
4. Inicie com `scripts\run_windows.bat` (ou `python -m sexta`).

Primeira ativação: diga **"Sexta-feira, hora de trabalhar"** (depois, só "Sexta-feira"), ou use
**Ctrl+Alt+Espaço**, o botão de microfone ou digite na barra inferior.

## Execução

| Comando | Efeito |
|---|---|
| `python -m sexta` | Janela desktop (pywebview) + bandeja + atalho global |
| `python -m sexta --standby` | Inicia oculto na bandeja, aguardando a palavra de ativação |
| `python -m sexta --compact` | Janela compacta sempre visível |
| `python -m sexta --browser` | Interface no navegador (desenvolvimento) |
| `python -m sexta --no-window --no-voice` | Só o núcleo (testes) |
| `python scripts/create_shortcut.py [--desktop]` | Cria atalho com ícone no Menu Iniciar (e na Área de Trabalho) |
| `python scripts/doctor.py` | Diagnóstico: dependências, microfone, modelos, voz, Ollama (só lê, não altera nada) |
| `python -m pytest` | Testes automatizados (59) |
| `python scripts/check_feeds.py` | Verifica os feeds de notícias |
| `python scripts/download_models.py vosk whisper piper kokoro` | Baixa modelos locais |
| `python scripts/fixture_feeds.py` | Feeds RSS de teste (dados fictícios) para testar o painel offline |

## Configuração

- `config/default.toml` — padrão versionado (comentado). Para personalizar, crie `config/user.toml` só com as
  chaves que mudam (ex.: `[assistant] name = "ASTÉRIA"`).
- `.env` — segredos (copie de `.env.example`). Nunca vai para o Git.
- Pastas que o assistente pode procurar/ler: `[security] allowed_roots`.

## Estrutura

```
sexta/        núcleo Python (core, brain, tools, security, memory, news, web, voice, tts, server, shell)
frontend/     interface (HTML/CSS/JS sem build; Canvas 2D; fontes OFL embutidas)
config/       configuração padrão
scripts/      instalação, execução, modelos, verificação de feeds, feeds de teste
tests/        pytest
docs/         pesquisa, stack, arquitetura, design, testes/limitações, status, log, voz, Spotify
```

## Documentação

`docs/01_PESQUISA_TECNICA.md` · `docs/02_STACK_TECNOLOGICA.md` · `docs/03_ARQUITETURA.md` ·
`docs/04_IDENTIDADE_E_DESIGN.md` · `docs/05_TESTES_E_LIMITACOES.md` · `docs/VOZ.md` · `docs/CEREBRO.md` · `docs/SPOTIFY.md` ·
`HANDOFF_CODEX.md`

## Segurança (resumo)

Sem shell/terminal para a IA. Toda ação passa por uma ferramenta com argumentos validados e nível de risco.
Fechar apps e criar arquivos pedem confirmação; mover/renomear/excluir arquivos pedem confirmação detalhada
**só por clique**, válida para aquela operação exata; exclusão vai para a Lixeira. Conteúdo da web é tratado
como não confiável. Tudo é auditado (gaveta "memória" → registro de operações). Esc/■/"pare" interrompem tudo.
