---
description: Escuta os PRs abertos do usuário e dispara o comando certo até a parada (desenho 0009)
allowed-tools: Bash, Read
argument-hint: "[intervalo, padrão 10m]"
---

**Argumento:** $ARGUMENTS

Rode isto como `/loop <intervalo> /watch-pr` (padrão: 10 min). Cada volta:

1. `python3 .claude/pr/pr_estado.py --json`. Ele lê os PRs abertos em que o usuário é autor ou
   revisor, compara com a leitura anterior (`.claude/reviews/watch-estado.json`) e imprime um evento por
   linha, já com a ação. A primeira volta só grava a base de comparação.
2. Para cada evento, a ação:

   | Ação | O que fazer |
   |---|---|
   | `resolve` | revisão nova no PR do usuário: siga o `/resolve-pr <n>` até a parada e avise |
   | `preflight` | CI vermelho ou conflito no PR do usuário: siga o `/preflight-pr <n>` e avise |
   | `avisar_merge` | aprovado e sem conflito: avise com o `comando` do evento. Não mescle |
   | `sugerir_check` | commit novo no PR de outro que o usuário revisa: avise e sugira o `/review-pr --check`. Não rode, porque ele fecha threads no PR de outra pessoa |

3. Sem evento, uma linha curta: "sem evento (N PRs acompanhados)".

Regras da vigia:
- **Nada sai da máquina pela vigia.** Push, resposta em thread, fechamento de thread, issue e merge
  continuam pedindo o aval do usuário, como nos comandos que ela chama.
- **Um disparo por PR de cada vez.** Se o `/resolve-pr` daquele PR está em curso (o lock é dele), o evento
  espera a próxima volta.
- Avise de um jeito que o usuário veja de fora (ele pode estar acompanhando pelo tmux ou pelo celular): uma
  linha por evento, com o número do PR e o que foi disparado.
