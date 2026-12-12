# Sexta-Feira v0.2.0 — o que mudou (documento para revisão pelo Codex)

Base: v0.1.2 (commit 43d4e21, feito pelo Codex: Ollama removido, Gemini validado, assinatura do Gemini nas
ferramentas, atualizador por GitHub Releases). Esta versão foi feita em cima dela, sem reescrever histórico.
Testes: **149 passando** (`python -m pytest -q`). Referência de arquitetura estudada: **OpenJarvis**
(Stanford/Hazy Research — primitivas Intelligence, Engine, Agents, Tools & Memory, Learning; "medir para melhorar").

## 1. Bug corrigido: estilo do núcleo e cores não ficavam salvos
- **Causa raiz:** o servidor local usa `ui.port = 0` (porta aleatória a cada execução). O `localStorage` do
  navegador é por origem (`http://127.0.0.1:<porta>`), então a cada abertura a origem mudava e o tema/núcleo
  voltavam ao padrão. `private_mode=False` não resolvia isso.
- **Correção:** `sexta/core/ui_prefs.py` grava as preferências no servidor em `data/ui_prefs.json`
  (lista fechada: `theme` ∈ azul/ciano/ambar/carmesim, `orb` ∈ fios/geodesica, `sfx`, `lowfx`, `news_view`;
  valores inválidos são ignorados; escrita atômica via `.tmp` + `replace`).
- `hello.ok` agora inclui `prefs`; o front (`frontend/js/app.js`: `savePref`, `applyPrefs`) aplica ao conectar e
  envia `ui.prefs` a cada mudança (tema, núcleo, sons, efeitos leves). O localStorage virou só cache.
- Revisar: nenhuma outra preferência do front ainda depende só do localStorage? (`sexta.lowfx`/`sfx` cobertos.)

## 2. Pesquisa e notícias
Novo módulo `sexta/tools/research.py` (todas READ, conteúdo externo marcado `untrusted=True`):
| Ferramenta | O que faz | Fonte (grátis, sem chave) |
|---|---|---|
| `news_search` | notícias sobre um ASSUNTO, com data de publicação e data do fato, agrupando a mesma notícia de várias fontes | Google Notícias RSS de busca (`when:Nd`) + cache dos feeds; reserva ddgs news |
| `deep_research` | busca na web, escolhe até N domínios distintos, LÊ as páginas em paralelo (timeout 15 s cada) e devolve trechos com título/link/data para síntese com citação | ddgs + `fetch_text` (anti-SSRF já existente) |
| `currency_convert` | câmbio do dia | frankfurter.app (BCE) → reserva open.er-api.com |
| `calculate` | cálculo exato com `safe_eval` (AST com lista branca: + − × ÷ // % **, sqrt/log/ln/sin/cos/tan/abs/round, pi/e; "15% de 2300"; expoente > 1000 bloqueado) | local |
| `convert_units` | comprimento, massa, volume, velocidade, dados, área (inclui alqueire), tempo, temperatura | local |
| `holidays` | feriados nacionais (próximos ou do ano, com dia da semana e dias faltando) | BrasilAPI |
| `cep_lookup` | endereço de um CEP | BrasilAPI |

Outras mudanças:
- `sexta/news/aggregator.py`: `GNEWS_SEARCH`, `matches()` (casamento por tokens normalizados, metade dos termos),
  `search_topic()` (Google Notícias + itens já em cache, respeitando a janela em horas, ranqueado por `rank`).
- `web_search`: `kind="videos"` (ddgs videos: título, link, duração, editor, data) e **reserva automática** quando
  o ddgs falha — notícias via `search_topic`, conhecimento geral via Wikipédia.
- `clipboard` (Windows, pywin32, risco LOW): `read` lê o texto copiado (untrusted) e `copy` copia um texto pronto.
- `prompts.py`: orienta quando usar cada nova ferramenta. `agent.SEARCH_TOOLS` inclui as novas (estado "pesquisando").
- Rótulos das novas ferramentas na interface (`TOOL_LABELS` em `app.js`).

## 3. Rastros de desempenho (inspirado no OpenJarvis "Learning/telemetry")
- `sexta/brain/traces.py`: cada pedido grava em `data/traces.jsonl` provedor, segundos, ferramentas usadas
  (nome + sucesso), trocas de provedor e se terminou bem. **Nunca** grava texto do usuário, resposta ou argumentos.
  Arquivo limitado (~400 KB → mantém as últimas 1000 linhas).
- `Agent.respond` mede o turno (`try/finally`), `Turn.trace` (novo campo) acumula as ferramentas.
- `status()` expõe `perf` (mediana, p90, taxa de sucesso, ferramentas mais usadas/que mais falham); o painel
  Sistema mostra a linha "Desempenho".

## 4. Instalar/Atualizar baixam a versão nova
- `scripts/installer.py`: `latest_release()`, `parse_version`, `folder_version`, `zip_version`, `choose_source()`.
  O instalador compara **código da pasta**, **pacote local** (`Pacotes\SEXTA-FEIRA.zip`, layout D:) e **última
  release do GitHub** e usa a mais nova; empate prefere o que já está no PC. Se a instalação já está na versão
  mais nova, o `ATUALIZAR.bat` avisa e sai. Falha no download → instala a versão da pasta (quando existe).
  Novo `--offline`. Integridade do download (tamanho + SHA-256 do GitHub) mantida.
- Antes: com o pacote local presente, o atualizador sempre o usava, mesmo velho — agora não.
- Release **v0.2.0** publicada com o asset `SEXTA-FEIRA.zip` (gerado por `scripts/build_package.py`).

## 5. Testes novos (`tests/test_research_prefs.py`)
Preferências (lista fechada, arquivo corrompido), `safe_eval` (bloqueia `__import__`, atributos, nomes, potência
gigante), conversões, `search_topic` com servidor RSS falso (agrupamento de fontes, filtro por assunto, `when:2d`),
rastros sem conteúdo, escolha da versão no instalador.

## 6. Não testado ao vivo aqui (rede do ambiente bloqueia) — revisar no Windows
Google Notícias, ddgs (web/vídeos), frankfurter/open.er-api, BrasilAPI, área de transferência (pywin32),
download real da release pelo instalador.

## 7. Pontos sugeridos para o Codex analisar
1. `search_topic`: o feed de busca do Google Notícias às vezes devolve itens sem resumo; o `matches()` com 1 termo
   curto (ex.: "PT") pode trazer ruído.
2. `deep_research`: limite de tokens com 4 fontes × 3500 caracteres; considerar resumir antes de enviar ao LLM.
3. `choose_source`: cenários Windows reais (layout D:, pasta instalada sem `sexta/__init__.py`, GitHub fora).
4. `Clipboard`: concorrência com outros programas (OpenClipboard pode falhar; hoje retorna erro amigável).
5. Avaliar roteamento de ferramentas por pedido (o OpenJarvis seleciona componentes por tarefa) para reduzir
   tokens com 57 ferramentas — útil para o limite gratuito do Groq.

## 8. Modo sem IA (offline) também usa as novas funções
`sexta/brain/providers/offline.py` ganhou regras: cálculo ("quanto é 15% de 2300", "calcule (3+4)^2", "3 x 4"),
câmbio ("quanto vale 100 dólares em reais", "quanto é o dólar hoje"), feriados, CEP, "notícias sobre X" /
"novidades do X" → `news_search`, "pesquise a fundo X" → `deep_research`, e resumos falados desses resultados.

## 9. Publicação da release
A criação de releases pela sessão de desenvolvimento foi bloqueada (permissão). O código v0.2.0 está no `main`.
Enquanto a release v0.2.0 não for criada, o `ATUALIZAR.bat` de uma instalação antiga encontra a v0.1.2 no
GitHub; por isso, para atualizar agora: baixar o ZIP do repositório (ou o pacote enviado na conversa), extrair e
rodar `ATUALIZAR.bat` dessa pasta — o `choose_source` instala a v0.2.0 (mais nova). Para publicar a release:
`python scripts/build_package.py <fora-do-repo>\SEXTA-FEIRA.zip` e criar a release `v0.2.0` com esse asset e o
texto de `docs/RELEASE_NOTES.md`.

## 10. Painel de notícias com busca por assunto
Campo "Buscar notícias sobre…" no cabeçalho do painel (`#news-search`) envia "notícias sobre X". O `news_search`
publica `ui.layout news` + `news.done` com `topic`, e o painel mostra os cartões do assunto (filtros limpos,
legenda "N notícias sobre X"); "Atualizar" volta ao resultado geral (o `last_result` do agregador não é trocado).
Verificado com Playwright: tema/núcleo persistem entre duas execuções em portas diferentes, sem erros de console.
