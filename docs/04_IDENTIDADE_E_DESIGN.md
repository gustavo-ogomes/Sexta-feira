# 04 — Identidade e design

## 1. Nome definitivo — pesquisa e proposta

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

## 2. Direção de arte — "Observatório"

Conceito: a interface é um **observatório pessoal**. O assistente é uma estrela artificial no centro de
um instrumento óptico; anéis de calibração, marcações angulares e constelações de dados orbitam ao redor.
Evita deliberadamente o vocabulário visual dos filmes (reator arco, HUD vermelho/dourado, hexágonos do
J.A.R.V.I.S.): aqui a referência é instrumentação astronômica e cartografia celeste.

### Paleta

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

### Tipografia (embutida, OFL)

- **Rajdhani** — títulos, rótulos e números (técnica, condensada).
- **Exo 2** — texto corrido.
- **JetBrains Mono** — telemetria e registros.

### Núcleo — a "estrela"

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

### Layout adaptativo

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

### Desempenho

- `requestAnimationFrame` com teto de 60 fps; pausa total quando a janela fica oculta.
- `devicePixelRatio` limitado a 2; contagem de partículas proporcional à área.
- Opção `reduce_motion` (respeita `prefers-reduced-motion`).

## 3. Personalidade

- Trata o usuário por "senhor" (configurável: `assistant.user_title`).
- Tom: competente, calmo, levemente espirituoso; frases curtas por voz, detalhes na tela.
- Consciência de contexto: horário (madrugada/manhã/tarde/noite), tempo desde a última interação,
  pendências (notícias já pré-carregadas).
- Honestidade: diz quando não sabe, quando está em modo limitado e quando uma ação não foi concluída.
- Exemplo de despertar (de manhã, após >6 h sem uso): "Estou aqui, senhor. Enquanto o senhor dormia, o
  mundo não parou. Quer que eu apresente as principais notícias da noite?"
