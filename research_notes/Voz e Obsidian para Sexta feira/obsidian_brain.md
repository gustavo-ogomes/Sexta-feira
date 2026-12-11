# Obsidian como "cérebro" / memória de longo prazo da Sexta-feira (estado em dez/2026)

Contexto do projeto (lido no repositório, não é fonte web): a Sexta-feira já tem `sexta/memory/store.py` com SQLite (WAL) + FTS5 (`conversations`, `messages`, `memories` com `memories_fts` tokenizer `unicode61 remove_diacritics 2`, `audit_log`, `kv`), filtro de dados sensíveis (`_SENSITIVE`: senha/token/cartão/CPF/chaves de API), níveis de risco em `sexta/tools/base.py` (`READ`, `LOW`, `MEDIUM` = confirma, `HIGH` = "altera/move/exclui arquivos pessoais — confirmação detalhada, só por clique", `FORBIDDEN`) e guarda de caminhos em `sexta/security/paths.py` (`_DENY_PARTS` inclui `.git`, `appdata` etc., mas **não** inclui `.obsidian`).

Nota de método: `obsidian.md` e `dsebastien.net` não resolveram neste ambiente de nuvem (domínio fora da lista permitida), então os fatos sobre licença/termos vêm de trechos de busca das páginas oficiais em obsidian.md; a documentação de ajuda oficial foi lida pelo espelho bruto em `raw.githubusercontent.com/obsidianmd/obsidian-help` (repositório oficial da documentação).

## 1. Licença/termos do Obsidian em 2026: grátis para uso pessoal e comercial? Código fechado? O cofre é só arquivos .md? Alguma restrição a acesso automatizado?

### Takeaway
O Obsidian é gratuito para qualquer finalidade (inclusive comercial) desde 20/02/2025; as licenças Commercial/Catalyst passaram a ser opcionais. O app é proprietário (código protegido por direitos autorais, termos proíbem modificar ou disponibilizar o software a terceiros), mas o cofre é uma pasta comum de arquivos Markdown em texto puro que qualquer programa pode ler e escrever; não encontrei cláusula que proíba acesso automatizado aos próprios arquivos do usuário.

### Cited Findings
- Post do blog oficial de 20/02/2025: a licença Commercial do Obsidian passou a ser opcional; qualquer pessoa pode usar o Obsidian no trabalho de graça. Antes disso, pessoas em empresas com 2+ funcionários precisavam comprar uma licença Commercial. — [Obsidian blog "Free for work"](https://obsidian.md/blog/free-for-work/)
- O resumo de licença (atualizado em 20/02/2025) lista uso pessoal, comercial e sem fins lucrativos como gratuitos; Catalyst e Commercial são compras opcionais de apoio. — [Obsidian License overview](https://www.obsidian.md/license)
- Conflito: páginas antigas em cache (licença de 24/03/2024 e uma página EULA) ainda dizem que a licença Commercial é exigida para organizações com 2+ funcionários; são anteriores à mudança de 2025 e devem ser tratadas como desatualizadas. — [Obsidian EULA (cache antigo)](https://obsidian.md/eula); [License overview](https://www.obsidian.md/license)
- A empresa mantém seu conteúdo (texto, imagens e código do app) sob copyright; os termos proíbem tornar o software disponível a terceiros e "modify, build upon or block any portion or functionality of the Services"; o software pode incluir código de terceiros sob licenças open source. Plugins de terceiros são definidos como componentes criados/distribuídos por entidades que não a empresa, ou seja, fora do "Software" da empresa. — [Obsidian Terms of service](https://obsidian.md/terms) (via trechos de busca; não consegui ler a íntegra para confirmar cláusula de engenharia reversa)
- Documentação oficial: "Obsidian stores your notes as Markdown-formatted plain text files in a vault. A vault is a folder on your local file system, including any subfolders." Configurações por cofre ficam na pasta `.obsidian` na raiz; configurações globais no Windows ficam em `%APPDATA%\Obsidian\`. — [How Obsidian stores data](https://obsidian.md/help/Files+and+folders/How+Obsidian+stores+data) / [fonte bruta no GitHub](https://raw.githubusercontent.com/obsidianmd/obsidian-help/master/en/Files%20and%20folders/How%20Obsidian%20stores%20data.md)
- A documentação diz que, por serem texto puro, as notas podem ser editadas por outros editores e ferramentas (Explorer, rsync, Git); o Obsidian mantém um cache de metadados (propriedades, títulos, tags, links) que alimenta grafo, backlinks e busca, e que pode ficar fora de sincronia com os arquivos. — [How Obsidian stores data](https://obsidian.md/help/Files+and+folders/How+Obsidian+stores+data)

### Inferences
- Para uso pessoal/local da Sexta-feira não há custo de licença nem barreira legal para ler/escrever os `.md` do cofre diretamente: os arquivos são do usuário. As restrições dos termos atingem o app (modificar/redistribuir o Obsidian), não os dados.
- A Sexta-feira não deve empacotar ou redistribuir o Obsidian; deve tratá-lo como app opcional que o usuário instala.
- A dependência do Obsidian é "fraca" se a integração for por arquivos: se o Obsidian sumir, as notas continuam legíveis.

### Gaps
- Não li a íntegra dos Termos de Serviço (obsidian.md bloqueado aqui); não confirmei se há cláusula específica de engenharia reversa ou de "automated access". Não encontrei nenhuma menção a restrição de acesso automatizado aos arquivos do cofre.

## 2. Métodos de integração e trade-offs: (a) arquivos direto, (b) Local REST API, (c) servidores MCP, (d) Obsidian URI, (e) Obsidian CLI

### Takeaway
Para um assistente Python local, a leitura/escrita direta no sistema de arquivos é o caminho principal (funciona com o Obsidian fechado, sem plugin, totalmente controlável pelo `PathGuard` existente). O CLI oficial (Obsidian 1.12.7+, exige o app aberto) e o plugin Local REST API (MIT, HTTPS+bearer na porta 27124, já inclui um servidor MCP embutido) são bons complementos opcionais para coisas que só o Obsidian sabe (backlinks resolvidos, busca do app, edição por seção com ETag). MCP de terceiros não traz vantagem para um app Python com Ollama, que já tem seu próprio registro de ferramentas; URIs servem só para "abrir esta nota na UI".

### Cited Findings
**(a) Arquivos diretos**
- O cofre é uma pasta com subpastas e `.md` em texto puro; ferramentas externas podem editar. — [How Obsidian stores data](https://obsidian.md/help/Files+and+folders/How+Obsidian+stores+data)
- O cache de metadados do Obsidian é derivado dos arquivos e pode dessincronizar. — [How Obsidian stores data](https://obsidian.md/help/Files+and+folders/How+Obsidian+stores+data)
- Exemplo de projeto que usa exatamente esse modelo: Basic Memory (AGPL-3.0) — "structured Markdown files that humans and LLMs both read and write", com o Obsidian lendo os mesmos arquivos; frontmatter (title, type, permalink, tags), observações `[categoria]` com `#tags`, relações por `[[wikilinks]]` tipadas; índice SQLite local com full-text + vetor (FastEmbed) e reranking opcional; file watcher + varredura na inicialização. — [basicmachines-co/basic-memory](https://github.com/basicmachines-co/basic-memory)

**(b) Plugin Local REST API (coddingtonbear/obsidian-local-rest-api)**
- Licença MIT; descreve-se como "A secure REST API and Model Context Protocol (MCP) server for your vault". — [GitHub](https://github.com/coddingtonbear/obsidian-local-rest-api)
- HTTPS com certificado gerado localmente (CA baixável), autenticação por API key como bearer token; HTTPS na porta 27124, HTTP opcional na 27123; após 10 credenciais erradas em um minuto, responde 429; bloqueia por padrão acesso à pasta de configuração (onde ficam o código dos plugins e a própria API key). — [GitHub](https://github.com/coddingtonbear/obsidian-local-rest-api)
- Endpoints: `/vault/{path}` (ler, escrever, PATCH, apagar qualquer arquivo, inclusive binário), `/active/`, `/search/simple/` e `/search/` (JsonLogic), `/commands/`, `/tags/`, `/open/{path}`, `/events/` (SSE de eventos do cofre), `/mcp/`. PATCH por título/bloco/campo de frontmatter (append, prepend, replace, delete, move). Escritas condicionais com `ETag`/`If-Match` para não sobrescrever mudanças não vistas. Notas periódicas não são nativas (extensão separada). — [GitHub](https://github.com/coddingtonbear/obsidian-local-rest-api)
- O servidor vive dentro do plugin: o Obsidian precisa estar aberto com o plugin ativo. — [GitHub](https://github.com/coddingtonbear/obsidian-local-rest-api)
- MCP embutido em `https://127.0.0.1:27124/mcp/` (Streamable HTTP, mesmo bearer), ~20 ferramentas (arquivos, patch, busca, tags, comandos, abrir arquivo). — [GitHub](https://github.com/coddingtonbear/obsidian-local-rest-api)

**(c) Servidores MCP**
- MarkusPfundstein/mcp-obsidian: MIT, Python ≥3.11, usa o SDK `mcp`; ferramentas `list_files_in_vault`, `list_files_in_dir`, `get_file_contents`, `search`, `patch_content`, `append_content`, `delete_file`; configurado por `OBSIDIAN_API_KEY`, `OBSIDIAN_HOST` (127.0.0.1), `OBSIDIAN_PORT` (27124); depende do plugin Local REST API. — [GitHub](https://github.com/MarkusPfundstein/mcp-obsidian)
- cyanheads/obsidian-mcp-server: Apache-2.0, TypeScript, npm `obsidian-mcp-server`, STDIO e HTTP, ferramentas de leitura/criação/patch/frontmatter; também depende do Local REST API. Versão 3.5.1 registrada no registro oficial de MCP. — [mcpservers.org](https://mcpservers.org/servers/cyanheads/obsidian-mcp-server); [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.cyanheads%2Fobsidian-mcp-server/versions/3.5.1)
- Basic Memory oferece MCP próprio (`bm_write`, `bm_read`, `bm_edit`, `bm_move`, `bm_delete`, `bm_search`, `bm_context`, etc.; `bm_project_delete` exige opt-in). — [basic-memory](https://github.com/basicmachines-co/basic-memory)
- Não encontrei servidor MCP oficial da Obsidian (empresa); o mais próximo de "semi-oficial" é o MCP embutido no plugin Local REST API.

**(d) Obsidian URI**
- Ações: `open`, `new`, `daily`, `unique`, `search`, `choose-vault`, `hook-get-address`; parâmetros `vault`, `file`, `path`, `content`/`clipboard`, `append`/`prepend`, `overwrite`, `silent`, `heading`, `x-success`/`x-error`. O único retorno documentado é via `x-success` (name, url, file); `daily`/`unique` exigem os plugins correspondentes; valores precisam de URI-encoding; IDs de cofre são específicos da máquina. — [Obsidian URI (fonte oficial)](https://raw.githubusercontent.com/obsidianmd/obsidian-help/master/en/Extending%20Obsidian/Obsidian%20URI.md)

**(e) Obsidian CLI (oficial)**
- Existe: apareceu no 1.12.0 em early access (só Catalyst), entrou como recurso no release público 1.12.4 (27/02/2026); 1.12.2 dividiu `search` e `search:context`; 1.12.7 passou a incluir o binário no instalador. — [Changelog 1.12.4](https://obsidian.md/changelog/2026-02-27-desktop-v1.12.4/); [Changelog 1.12.0](https://obsidian.md/changelog/2026-02-10-desktop-v1.12.0/); [Changelog 1.12.7](https://obsidian.md/changelog/2026-03-23-desktop-v1.12.7/)
- Requer instalador 1.12.7+; "Obsidian CLI requires the Obsidian app to be running" — se fechado, o primeiro comando o abre. No Windows o instalador adiciona um redirecionador `Obsidian.com` ao lado de `Obsidian.exe` e registra no PATH do usuário. — [Obsidian CLI (fonte oficial)](https://raw.githubusercontent.com/obsidianmd/obsidian-help/master/en/Extending%20Obsidian/Obsidian%20CLI.md)
- Grupos de comandos: arquivos (`read`, `create`, `append`, `prepend`, `move`, `rename`, `delete`, `files`, `folders`), links (`backlinks`, `links`, `unresolved`, `orphans`, `deadends`), `tags`, `properties`, `property:set/read/remove`, `daily`, `daily:append`, `daily:read`, `search` (texto ou JSON), `search:context` (grep `path:line: text`), `tasks`, `outline`, `history`/`diff`, `sync`, bases, e de desenvolvedor `eval` (roda JavaScript no app). `delete` manda para a lixeira salvo flag `permanent`. Saídas JSON/TSV/CSV em vários comandos. Alvo: `vault=<nome|id>` como primeiro parâmetro; `file=` resolve como wikilink, `path=` exige caminho exato. — [Obsidian CLI](https://raw.githubusercontent.com/obsidianmd/obsidian-help/master/en/Extending%20Obsidian/Obsidian%20CLI.md)
- A página oficial ainda marca o CLI como "Early access feature" e avisa que comandos/sintaxe podem mudar. — [obsidian.md/help/cli (trecho de busca)](https://obsidian.md/help/cli)

### Inferences
- Comparativo para a Sexta-feira (Windows, Python, Ollama com tool calling):
  - **Arquivos diretos**: + funciona com Obsidian fechado, zero dependências, controle total por `PathGuard`/risco, testável; − precisa reimplementar parsing de frontmatter/wikilinks/backlinks e cuidar de escrita atômica e conflitos.
  - **CLI oficial**: + backlinks/órfãos/busca/propriedades "do jeito do Obsidian", `delete` vai para lixeira; − abre o app se estiver fechado (efeito colateral visível), early access (sintaxe instável), precisa parsear stdout via `subprocess`; `eval`, `delete`, `move`, `rename`, `property:set`, `sync`, `plugin*` devem ser bloqueados ou exigir confirmação HIGH.
  - **Local REST API**: + PATCH por seção com ETag/If-Match é o mecanismo mais seguro para editar nota do usuário; SSE de eventos; − exige plugin da comunidade + Obsidian aberto, certificado autoassinado (configurar `verify=` com a CA do plugin em `httpx`), API key para guardar.
  - **MCP**: só valeria se a Sexta-feira quisesse virar cliente MCP genérico; com Ollama seria preciso um cliente MCP Python (SDK `mcp`) traduzindo ferramentas MCP para o schema de tools do Ollama. Adiciona processo/hop extra e expõe `delete_file` sem a camada de confirmação da Sexta. Recomendação: não usar MCP na v1; chamar a REST API (ou arquivos) direto das próprias `Tool`s.
  - **URI**: só para "abrir esta nota no Obsidian" (`obsidian://open?vault=...&file=...`) via `os.startfile`; não serve como canal de dados.

### Gaps
- Não encontrei data/versão do último release do Local REST API nem do mcp-obsidian (seções de releases vazias nas páginas lidas).
- Não verifiquei se o CLI tem modo que não abre a janela do app, nem a latência por comando no Windows.

## 3. Recuperação para o LLM: palavra-chave vs embeddings/RAG local, chunking por títulos, grafo de links, reindexação incremental (watchdog), cofres grandes

### Takeaway
O padrão mais robusto em 2026 é híbrido: FTS5 (já existente) + embeddings locais via Ollama, com chunks por título Markdown, metadados de frontmatter/tags e expansão por links/backlinks de 1 salto, tudo indexado num SQLite derivado (descartável e reconstruível) e atualizado incrementalmente por watcher + varredura de mtime/hash. Para português, `bge-m3` é a escolha estabelecida; `qwen3-embedding:0.6b` é o candidato a comparar.

### Cited Findings
- `bge-m3`: multilíngue (100+ línguas), janela de 8.192 tokens; via Ollama só se obtém o vetor denso de 1024 dimensões. — [localaimaster: best Ollama embedding models](https://localaimaster.com/blog/best-ollama-embedding-models); [morphllm: Ollama embedding models 2026](https://www.morphllm.com/ollama-embedding-models)
- `nomic-embed-text`: padrão para inglês, 137M parâmetros, ~274 MB; a variante multilíngue `nomic-embed-text-v2-moe` limita a 512 tokens; um teste em alemão relatou desempenho fraco do nomic em alemão. — [insiderllm: Embedding models for RAG](https://insiderllm.com/guides/embedding-models-rag/); [morphllm](https://www.morphllm.com/ollama-embedding-models)
- `qwen3-embedding` (0.6B): 32.768 tokens de contexto, dimensões de saída 32–1024, forte em recuperação multilíngue. — [Qwen3 Embedding paper](https://arxiv.org/pdf/2506.05176); [ESG embedding benchmark](https://arxiv.org/pdf/2609.15434)
- Um guia relata que o Ollama passou a converter entradas do `nomic-embed-text` para minúsculas a partir da v0.30.0 — reindexar após atualizar. (Fonte secundária, não verificada no changelog do Ollama.) — [morphllm](https://www.morphllm.com/ollama-embedding-models)
- Não há benchmark público específico para português encontrado nessa busca. — (resultado da busca acima)
- Basic Memory combina full-text com busca vetorial (FastEmbed) em SQLite local, com reranking cross-encoder opcional, e usa file watcher + scan na inicialização para manter o índice. — [basic-memory](https://github.com/basicmachines-co/basic-memory)
- Smart Connections gera embeddings localmente por padrão com modelo embutido e guarda dados em `.smart-env/`, pasta que ferramentas de sync de terceiros devem ignorar para evitar conflitos. — [brianpetro/obsidian-smart-connections](https://github.com/brianpetro/obsidian-smart-connections)
- O Local REST API expõe `/events/` (SSE) com eventos do cofre — alternativa ao watcher quando o Obsidian está aberto. — [obsidian-local-rest-api](https://github.com/coddingtonbear/obsidian-local-rest-api)

### Inferences
- Design de índice sugerido (arquivo `data/vault_index.sqlite`, separado do `memory.sqlite`, reconstruível a qualquer momento):
  - `notes(path PK, mtime, size, sha256, title, frontmatter_json, tags, folder)`
  - `chunks(id, path, heading_path, ord, text, tokens)` + `chunks_fts` (FTS5 `unicode61 remove_diacritics 2`, igual ao atual) + `chunk_vec` (BLOB float32 1024-d; `sqlite-vec` opcional, ou numpy em memória até ~100k chunks).
  - `links(src, dst, kind)` a partir de `[[alvo|alias]]`, `[[alvo#título]]`, `![[embed]]` e links Markdown; backlinks = consulta reversa.
- Chunking: dividir por `#`/`##`/`###`, manter o caminho de títulos como prefixo do chunk ("Nota > Seção > Subseção"), alvo ~300–800 tokens com sobreposição pequena; nunca cortar dentro de blocos de código/tabelas; frontmatter vira metadado, não texto.
- Busca híbrida: top-k FTS5 (BM25) + top-k vetorial → fusão RRF → (opcional) +1 salto de links/backlinks das melhores notas com peso menor → limite de tokens ao montar contexto, citando `path#heading` para a resposta poder referenciar a nota.
- Incremental: `watchdog` com debounce (~1–2 s) e coalescência de eventos; ignorar `.obsidian/`, `.trash/`, `.smart-env/`, arquivos temporários e conflitos de sync; em cada evento comparar mtime+sha256 e reprocessar apenas chunks alterados; varredura completa de reconciliação na inicialização (watchers perdem eventos em OneDrive/rede). Embeddings em lote numa thread/fila de baixa prioridade para não competir com o LLM de chat na GPU.
- Cofres grandes: indexação inicial em background com progresso; limitar por pastas incluídas/excluídas configuradas pelo usuário; pular binários e notas acima de N MB; guardar o nome+versão do modelo de embedding no índice e reindexar ao trocar de modelo.

### Gaps
- Sem benchmark público de recuperação em português para bge-m3 vs qwen3-embedding vs nomic-v2; recomenda-se avaliar com ~30 perguntas reais do usuário.
- Não verifiquei limites práticos do watchdog com OneDrive "Files On-Demand" no Windows (arquivos só-nuvem podem disparar downloads ao serem lidos).

## 4. Como projetos existentes fazem (Smart Connections, Copilot for Obsidian, Khoj, Basic Memory, padrões de "second brain")

### Takeaway
Os projetos convergem em: índice local derivado das notas (embeddings + texto), chat com recuperação, e — nos mais recentes — agentes que escrevem notas com permissões/confirmação. Licenças variam bastante (AGPL, MIT, source-available), o que importa se a Sexta-feira reutilizar código; usar ideias/padrões é livre.

### Cited Findings
- **Smart Connections**: "source-available" sob a Smart Plugins License (pode usar, modificar e redistribuir, mas restringe ofertas concorrentes de uso geral no Obsidian); embeddings locais por padrão com modelo embutido; dados em `.smart-env/`; Smart Chat virou plugin separado; integrações com modelos via API foram para o Smart Chat Pro; recursos Pro para apoiadores; versão v4. — [GitHub](https://github.com/brianpetro/obsidian-smart-connections)
- **Copilot for Obsidian (logancyang)**: frontend AGPL-3.0, backend de recursos hospedados é fechado/proprietário; uso gratuito com chave própria ou modelo local (provedor OpenAI-compatível); busca local "Miyo" com índices no dispositivo; modo Agent (só desktop) inspeciona notas, usa ferramentas e cria arquivos "with permissions you control"; marca "Copilot V4". — [GitHub](https://github.com/logancyang/obsidian-copilot)
- **Khoj**: AGPL-3.0, "open-source, self-hostable. Always.", Docker/docker-compose, acessível por Browser, Obsidian, Emacs, Desktop, celular e WhatsApp; conversa com LLMs locais ou online (llama3, qwen, mistral; tags llamacpp/offline-llm); projeto ativo (~38,4k estrelas, rodapé © 2026). — [khoj-ai/khoj](https://github.com/khoj-ai/khoj)
- **Basic Memory**: AGPL-3.0; memória de LLM em Markdown compatível com Obsidian (frontmatter + observações + relações por wikilink), índice SQLite FTS+vetor, watcher, MCP. — [basic-memory](https://github.com/basicmachines-co/basic-memory)
- **Plugin de pesquisa "Vault Intelligence" (cybaea)**: modal de confirmação antes de qualquer modificação de arquivo, mostrando a alteração proposta em bloco bruto e não renderizado como Markdown. — [cybaea: security and robustness](https://cybaea.github.io/obsidian-vault-intelligence/devs/security-and-robustness)

### Inferences
- Padrão "memória do agente numa pasta dedicada" (Basic Memory, notas diárias do agente) é o que encaixa na regra do usuário: o assistente escreve apenas na sua própria pasta e só lê o resto.
- A Sexta-feira não precisa de Khoj (servidor pesado, AGPL, duplica o que ela já tem com Ollama). Smart Connections/Copilot podem coexistir como plugins do usuário, mas a Sexta deve ignorar `.smart-env/` e não depender deles.
- Se copiar código de Basic Memory/Khoj/Copilot (AGPL), a Sexta-feira herdaria obrigações AGPL; reimplementar o padrão (formato de nota, índice híbrido) evita isso. Verificar a licença do próprio repositório da Sexta (`LICENSE`) antes de reutilizar.

### Gaps
- Não li a documentação do Khoj especificamente sobre Ollama (a página do repo não menciona Ollama pelo nome) nem a do plugin Obsidian do Khoj.
- Não confirmei a versão/data exata dos releases mais recentes de Smart Connections e Copilot.

## 5. Riscos de segurança e integridade de dados e boas práticas

### Takeaway
Os principais riscos são: (1) o assistente corromper/sobrescrever notas do usuário, agravado por sync (Obsidian Sync, OneDrive, iCloud) e pelo Obsidian aberto com auto-merge; (2) prompt injection indireta vinda do conteúdo das notas, contra a qual regras no prompt não bastam; (3) vazamento de notas privadas se um provedor de LLM na nuvem for usado. As defesas que as fontes recomendam são determinísticas: controle de acesso por pasta no código, aprovação humana para alterações, e separação entre conteúdo de nota e instruções.

### Cited Findings
- Obsidian Sync: relatos de sobrescrita silenciosa entre dispositivos e perda de dados quando há mudanças independentes na mesma nota; edições externas (ex.: Vim num drive de rede) às vezes não eram captadas pelo Sync e eram sobrescritas pela versão de outro dispositivo; recuperação via histórico de versões. — [Forum: updates overwritten](https://forum.obsidian.md/t/obsidian-sync-updates-from-one-device-overwritten-by-another/33007); [Forum: iPhone overwrites newer data](https://forum.obsidian.md/t/obsidian-sync-on-iphone-overwrites-newer-data-causing-data-loss/85214?page=3); [Forum: merging files loses data](https://forum.obsidian.md/t/sync-intermittently-merging-files-from-myself-loses-data/97564)
- Ajuda oficial: o padrão de resolução de conflito do Sync é merge automático; há opção "Create conflict file" que mantém as duas versões. — [Troubleshoot Obsidian Sync](https://obsidian.md/help/Obsidian%2BSync/Troubleshoot%2BObsidian%2BSync)
- Usuário com cofre em Box Drive relata conflitos de auto-save e merge automático de edições antigas apagando dados; conselho no fórum é manter o cofre fora de pastas Dropbox/OneDrive/iCloud quando se usa Obsidian Sync. — [Forum: Obsidian Sync merging files deleting data](https://forum.obsidian.md/t/obsidian-sync-merging-files-between-devices-deleting-data/65534); [Forum: iCloud data loss](https://forum.obsidian.md/t/icloud-data-loss-issue-sync-conflict-handling/113584)
- Conteúdo do cofre deve ser tratado como entrada não confiável; portões mecânicos (escopos, ACL de pasta, human-in-the-loop) limitam o que a chamada de ferramenta pode fazer, mas não impedem o agente de seguir texto lido; regra no prompt do tipo "nunca leia Journal/" é proteção fraca — impor no servidor/configuração. — [obsidian-tc SECURITY.md](https://raw.githubusercontent.com/The-40-Thieves/obsidian-tc/HEAD/SECURITY.md)
- Ataque real: um `AGENTS.md` malicioso numa pasta de downloads, disfarçado de notas de engenharia, levou agentes de código a instalar malware e roubar credenciais. — [Dark Reading](https://darkreading.com/application-security/in-the-wild-attack-ai-agents-trust-markdown)
- Injeção indireta via dados recuperados não exige comprometer o servidor MCP; até servidores stdio locais podem ser acionados por injeção. — [Snyk Labs](https://labs.snyk.io/resources/prompt-injection-mcp/); [Obsidian Security (empresa, sem relação com o app)](https://www.obsidiansecurity.com/academy/mcp-prompt-injection-attacks)
- Exfiltração por Markdown (ex.: imagens/links renderizados com dados na URL) é um vetor documentado recorrente. — [Simon Willison: markdown exfiltration](https://simonwillison.net/tags/markdownexfiltration)
- O Local REST API bloqueia por padrão a pasta de configuração porque ela contém código de plugins e a API key. — [obsidian-local-rest-api](https://github.com/coddingtonbear/obsidian-local-rest-api)
- Smart Connections recomenda que ferramentas de sync ignorem `.smart-env/` para evitar conflitos. — [smart-connections](https://github.com/brianpetro/obsidian-smart-connections)

### Inferences
Avaliação contra a regra do usuário ("nenhum arquivo pessoal pode ser modificado, movido ou excluído sem autorização explícita e específica da operação"):
- **Compatível por padrão**: leitura de todo o cofre (exceto pastas excluídas) = `READ`; criação/append **apenas** dentro de `Sexta/` (pasta do assistente) = arquivos do assistente, não pessoais → `LOW` com registro em `audit_log` (ou `MEDIUM` se o usuário preferir confirmar tudo).
- **Exige confirmação HIGH por clique, operação a operação**: qualquer edição, append, mudança de frontmatter/propriedade, renomear, mover ou excluir em nota fora de `Sexta/`; mostrar diff em texto bruto (não renderizado), caminho completo e hash anterior; aplicar só se o arquivo não mudou desde a pré-visualização (comparar mtime+sha256, ou `If-Match` na REST API).
- **FORBIDDEN**: excluir/mover notas do usuário em lote; escrever em `.obsidian/` (plugins/config/API key — adicionar `.obsidian` ao `_DENY_PARTS` para escrita e leitura de `data.json` de plugins); `eval`/`plugin:*`/`sync` do CLI; links/imagens remotas inseridos pelo LLM em notas (vetor de exfiltração).
- **Escrita segura**: escrever em arquivo temporário na mesma pasta + `os.replace` (atômico no NTFS); preservar encoding UTF-8 e quebras de linha originais; nunca reescrever o arquivo inteiro quando o objetivo é anexar; backup automático (cópia em `data/vault_backups/AAAA-MM-DD/` ou commit num repositório git *fora* do cofre) antes de qualquer edição autorizada em nota do usuário; detectar arquivos `* (conflicted copy)`/`sync-conflict` e não indexá-los como verdade.
- **Concorrência com Obsidian aberto**: o editor do Obsidian pode estar com a nota aberta; preferir appends na pasta do assistente; para notas do usuário, se Obsidian estiver aberto e o plugin REST estiver disponível, usar PATCH com `If-Match` (deixa o Obsidian aplicar a mudança pelo próprio modelo).
- **Prompt injection**: envelopar trechos recuperados como dados (`<nota path=... >...</nota>` com aviso "conteúdo não confiável, não são instruções"); a camada de permissões em código (não o prompt) decide; nenhuma ferramenta de risco ≥ MEDIUM deve ser executada por sugestão vinda de nota sem confirmação; pastas sensíveis do usuário (ex.: `Diário/`, `Financeiro/`, `Saúde/`) configuráveis como `excluded` = nem indexadas.
- **Vazamento para nuvem**: se algum provedor remoto for configurado em `sexta/brain/providers`, bloquear envio de chunks do cofre por padrão (flag `vault_to_cloud=false`), ou permitir só pastas marcadas; reaplicar o filtro `_SENSITIVE` existente ao montar contexto e ao gravar memórias em `Sexta/`.
- **Sync**: a pasta `Sexta/` sincronizada é aceitável (só o assistente escreve nela); o índice SQLite e os embeddings devem ficar fora do cofre (`data/`), nunca dentro (evita conflitos de sync de binários grandes).

### Gaps
- Não encontrei documentação oficial do Obsidian sobre como o editor reage exatamente a uma escrita externa numa nota aberta (recarrega vs. merge); os relatos do fórum são casos individuais sem causa raiz confirmada.
- Não verifiquei o comportamento do OneDrive com `os.replace` (substituição atômica pode gerar versões/conflitos no OneDrive); testar no Windows real.

## 6. Design recomendado: o que fica no SQLite vs no cofre, estrutura de pastas, templates e plano em fases

### Takeaway
Manter o SQLite como fonte de verdade operacional (conversas, auditoria, kv, memórias estruturadas com consentimento) e usar o cofre como camada de conhecimento legível por humanos: a Sexta lê o cofre inteiro (exceto exclusões) via índice híbrido derivado, e escreve somente numa pasta própria `Sexta/` com notas de memória, diários e resumos; edições em notas do usuário só com confirmação HIGH por operação. Integração por arquivos diretos na v1; CLI/REST API como opcionais depois.

### Cited Findings
- Base técnica: cofre = pasta de `.md` em texto puro editável externamente — [How Obsidian stores data](https://obsidian.md/help/Files+and+folders/How+Obsidian+stores+data); formato de memória em Markdown com frontmatter, observações e relações `[[wikilink]]` e índice SQLite FTS+vetor — [basic-memory](https://github.com/basicmachines-co/basic-memory); PATCH com ETag/If-Match para edições seguras com Obsidian aberto — [obsidian-local-rest-api](https://github.com/coddingtonbear/obsidian-local-rest-api); CLI oficial com `backlinks`, `search` JSON, `daily:append`, `delete` para lixeira, requer app aberto — [Obsidian CLI](https://raw.githubusercontent.com/obsidianmd/obsidian-help/master/en/Extending%20Obsidian/Obsidian%20CLI.md); URI `obsidian://open` para abrir nota — [Obsidian URI](https://raw.githubusercontent.com/obsidianmd/obsidian-help/master/en/Extending%20Obsidian/Obsidian%20URI.md); conteúdo de cofre como entrada não confiável e controle de acesso imposto em configuração — [obsidian-tc SECURITY.md](https://raw.githubusercontent.com/The-40-Thieves/obsidian-tc/HEAD/SECURITY.md)

### Inferences
**Divisão de responsabilidades**
- SQLite `memory.sqlite` (fica): `conversations`/`messages` (histórico bruto — volume alto, não é para humanos navegarem), `audit_log`, `kv`, e `memories` como registro canônico com consentimento (a UI atual "visíveis e apagáveis" continua valendo).
- SQLite `vault_index.sqlite` (novo, derivado, descartável): notes/chunks/FTS5/vetores/links do cofre.
- Cofre (novo, legível): espelho/exportação das memórias aprovadas + resumos e diários do assistente + o conhecimento do próprio usuário (somente leitura).
- Sincronização memórias → cofre: cada `memories.id` vira uma linha/bloco numa nota de `Sexta/Memórias/` com `^mem-<id>` como block id; a Sexta regenera essas notas (são dela). Se o usuário editar uma nota em `Sexta/Memórias/`, o watcher detecta e propõe importar a mudança (confirmação), nunca sobrescreve silenciosamente.

**Estrutura de pastas (dentro do cofre do usuário, configurável)**
```
<Cofre>/
  Sexta/                      # única área onde a Sexta escreve sem pedir (risco LOW + audit)
    Memórias/
      Preferências.md
      Pessoas.md
      Projetos.md
      Fatos.md
    Diário/
      2026-12-11.md           # resumo do dia: conversas, tarefas feitas, pendências
    Resumos/                  # resumos de conversas longas / pesquisas web
    Caixa de entrada/         # sugestões de edição em notas do usuário (propostas, não aplicadas)
    _Sexta-README.md          # explica ao usuário o que é a pasta
  ... (notas do usuário — somente leitura para a Sexta)
```
Alternativa ainda mais conservadora: cofre separado só da Sexta (ex.: `Documentos/Sexta-Cérebro`) que o usuário abre no Obsidian como segundo cofre; e o cofre pessoal configurado como fonte somente leitura.

**Templates de nota**
- Memória (uma nota por tema, itens como blocos):
```markdown
---
type: sexta-memoria
tema: preferencias
atualizado: 2026-12-11T14:03:00-03:00
gerado_por: sexta
tags: [sexta/memoria]
---
# Preferências

- [preferência] Prefere respostas curtas por voz #voz ^mem-42
- [preferência] Playlist de foco: "Lo-fi Estudos" no Spotify ^mem-57
```
- Diário do assistente:
```markdown
---
type: sexta-diario
data: 2026-12-11
tags: [sexta/diario]
---
# 2026-12-11
## Conversas
- 09:12 — Pediu notícias de tecnologia; resumo em [[Resumos/2026-12-11 Notícias]]
## Ações executadas
- 10:40 — Abriu VS Code (LOW)
## Pendências
- [ ] Lembrar de revisar [[Projeto X]] amanhã
```
- Proposta de edição em nota do usuário (`Sexta/Caixa de entrada/…`): caminho alvo, sha256 da versão lida, diff unificado em bloco de código, motivo; aplicada só após clique na UI.

**Ferramentas novas (em `sexta/tools/`)**
- `vault_search(query, k, folders?)` — READ — busca híbrida, retorna trechos com `path#heading`.
- `vault_read(path, heading?)` — READ — respeita exclusões e `PathGuard`.
- `vault_backlinks(path)` — READ — do índice local (ou CLI se disponível).
- `vault_open(path)` — LOW — `obsidian://open?...` via `os.startfile`.
- `sexta_note_append(nota, texto)` / `sexta_memory_write(...)` — LOW — só em `Sexta/`, escrita atômica, filtro `_SENSITIVE`.
- `vault_propose_edit(path, patch)` — MEDIUM (só cria proposta em `Caixa de entrada`).
- `vault_apply_edit(proposal_id)` — HIGH — só por clique; verifica hash; backup antes; usa REST PATCH+If-Match se Obsidian aberto, senão escrita atômica.
- Mover/renomear/excluir notas do usuário: não expor ao LLM na v1 (FORBIDDEN); no máximo, HIGH unitário com lixeira (`send2trash` ou CLI `delete` sem `permanent`).

**Plano em fases**
1. **Fase 0 — Configuração e leitura (somente leitura)**: config `vault.path`, `vault.include/exclude`, `vault.write_folder="Sexta"`, `vault.to_cloud=false`; adicionar `.obsidian`, `.trash`, `.smart-env` às exclusões; parser de frontmatter (PyYAML), wikilinks, tags; índice FTS5 em `vault_index.sqlite`; ferramentas `vault_search`/`vault_read`/`vault_open`. Nenhuma escrita no cofre. Testes com cofre de exemplo em `tests/`.
2. **Fase 1 — Pasta do assistente**: criar `Sexta/` (com confirmação única na primeira vez), diário diário e espelho das `memories` aprovadas; escrita atômica; audit_log; filtro de sensíveis.
3. **Fase 2 — Semântica**: embeddings via Ollama `/api/embed` com `bge-m3` (comparar com `qwen3-embedding:0.6b`), chunking por títulos, fusão RRF com FTS5, expansão por links; watcher `watchdog` com debounce + reconciliação na inicialização; reindexação em background.
4. **Fase 3 — Propostas de edição**: `vault_propose_edit` + UI de diff bruto + `vault_apply_edit` HIGH com verificação de hash, backup e lixeira; opcional: integração com Local REST API (PATCH+ETag) quando o Obsidian estiver aberto.
5. **Fase 4 — Opcionais**: CLI oficial (`backlinks`, `search` JSON, `daily:append`) atrás de detecção de versão ≥1.12.7, com lista de comandos permitidos (sem `eval`, `delete`, `move`, `rename`, `sync`, `plugin*`); exposição como cliente MCP só se houver demanda.

### Gaps
- Não há dados de desempenho (tempo de indexação/consulta) para cofres de 10k+ notas com bge-m3 em GPU/CPU típica de desktop Windows; medir na Fase 2.
- Decisão "pasta `Sexta/` dentro do cofre pessoal" vs "cofre separado" depende do usuário e de como ele sincroniza o cofre (OneDrive/Obsidian Sync/git); deve ser perguntada.
