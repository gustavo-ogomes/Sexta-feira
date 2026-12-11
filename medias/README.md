# Mídias da Sexta-feira

Capturas reais da interface (1600×900, escala 2), geradas a partir do próprio aplicativo rodando — nada montado
em editor de imagem.

| Arquivo | O que mostra |
|---|---|
| `01_inicializacao.jpg` | Sequência de inicialização: diagnóstico de cada subsistema e barra de progresso. |
| `02_tela_principal.jpg` | Tela principal após alguns comandos: núcleo holográfico, telemetria real (CPU, RAM, discos), atividade e conversa. |
| `03_confirmacao.jpg` | Autorização de ação sensível: aplicativo, processos, consequência, **Cancelar**/**Autorizar** e prazo (expira = negado). |
| `04_mapa_neural.jpg` | Mapa neural do cérebro (habilidades, temas e notas do Obsidian ligados como neurônios). |
| `05_habilidades.jpg` | Aba de habilidades aprendidas no estudo autônomo, com revisão e aprovação. |
| `06_tema_escuro.png` | Tema azul-escuro com grade e núcleo de fios de energia (padrão). |
| `07_ajustes_de_voz.png` | Painel Sistema: escolha da voz neural, do timbre ("IA acolhedora") e "iniciar com o Windows". |
| `09_logo.png` | Logo da Sexta em 256, 128, 48, 32 e 16 px (versão simplificada nos tamanhos pequenos). |
| `08_despertar.png` | Animação de despertar quando o painel é chamado a partir da bandeja (segundo plano). |

## Notícias reais

O briefing de notícias usa os feeds RSS configurados (g1, Agência Brasil, BBC Brasil, Tecnoblog, The Verge, MIT
Technology Review, Google Notícias…), com a **foto original da matéria**, manchete, resumo, fonte e horário.
Para testar com as notícias do momento e gravar as capturas aqui:

```bat
python scripts\news_live_test.py            :: com voz
python scripts\news_live_test.py --mudo     :: só a tela
```

Para capturas automáticas, instale uma vez: `pip install playwright` e `playwright install chromium`.
As imagens saem como `medias/noticias_reais_AAAAMMDD_HHMM_NN.png` e o relatório (feeds que responderam, cada
imagem validada) em `reports/noticias_reais_AAAA-MM-DD.md`. Sem Playwright, o script abre o navegador para você
acompanhar ao vivo.
