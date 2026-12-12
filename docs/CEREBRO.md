# Cérebro (Obsidian) e aprendizado autônomo

## O que é
- **Cérebro da Sexta** = um cofre Obsidian próprio em `data/cerebro/` (gravável só pela Sexta, só ali dentro).
  Abra essa pasta no Obsidian ("Abrir pasta como cofre") para ver as habilidades e o grafo nativo.
- **Seu cofre** (opcional) = `[obsidian] vault_path` em `config/user.toml`. É **somente leitura**: a Sexta pesquisa e lê
  notas (`vault_search`, `vault_read`), nunca altera, move ou apaga. `.obsidian/`, `.trash/` e `.smart-env/` são bloqueadas.
- Índice derivado (pode ser apagado e é refeito): `data/vault_index.db` (SQLite FTS5, varredura incremental a cada 2 min).

## Habilidades (skills)
- Cada habilidade é uma nota `data/cerebro/Habilidades/<id>.md`: resumo, quando usar, passos, conhecimento, temas,
  `[[relacionadas]]`, fontes, status (`nova` / `aprovada` / `desativada`), versão.
- São **conhecimento + procedimento** usando só as ferramentas autorizadas de risco baixo/médio. Nunca código, nunca
  terminal. A validação rejeita: injeção de instruções, comandos de shell/PowerShell, menos de 2 passos, ferramentas
  de alto risco ou inexistentes; links e HTML são removidos do texto.
- Aplicação: a cada pedido, as habilidades relevantes entram no prompt do modelo ("HABILIDADES APRENDIDAS").
  Se alguma ainda não foi aprovada, o turno fica "contaminado": qualquer ação pede confirmação explícita.
- `Mapa Neural.md` (índice por tema) e `Diario/AAAA-MM-DD.md` (o que ela estudou) são mantidos automaticamente.

## Estudo autônomo (noite)
- `[learning]`: ligado por padrão, janela 01:00–06:00, só com o PC ocioso há 30 min, uma sessão por noite,
  até 3 habilidades por sessão, 3 páginas por tema.
- Temas: primeiro as **lacunas** (pedidos que ela respondeu com "não sei/não consegui"), depois `interests`;
  esgotados, aprofunda as habilidades mais antigas (nova versão, mais fontes).
- Requisitos: PC ligado e **sem suspender** (Configurações → Energia → Suspensão: Nunca, durante a janela), internet e
  uma chave do Gemini ou do Groq configurada. O estudo envia as fontes públicas ao provedor de IA selecionado.
- Conteúdo da web é tratado como não confiável (delimitado no prompt; a resposta é só JSON validado).
- Quando você chama a Sexta depois disso, ela diz o que aprendeu e abre o **mapa neural** com as novas em dourado.
  Se você estiver presente quando um estudo pedido terminar ("estude sobre X"), ela avisa na hora.

## Interface
- Botão ⌬ (barra inferior) ou "mostre seu mapa neural": grafo 3D (núcleo → temas → habilidades → notas), arrastar
  gira, rolar aproxima, clique mostra detalhes.
- Aba **Habilidades** (link "habilidades" no painel de conversa, ou "quais habilidades você tem?"): lista, filtro,
  passos/fontes, Aprovar / Desativar / Ver no mapa, estado do estudo e "Estudar agora".

## Comandos de voz
"mostre seu mapa neural" · "quais habilidades você aprendeu?" · "estude sobre <tema>" · "vá estudar agora" ·
"procure nas minhas notas <assunto>".
