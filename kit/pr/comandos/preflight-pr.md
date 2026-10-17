---
description: Antes de pedir revisão — uma sessão sem contexto diz se o PR está revisável e bem montado (desenho 0009)
allowed-tools: Bash, Read
argument-hint: "[<PR>]"
---

**Argumento:** $ARGUMENTS

Você **não** faz o preflight nesta sessão. Esta sessão tem o contexto do trabalho, e esse contexto é o
que esconde do autor o que o revisor não vai entender. O preflight roda numa sessão nova, que só recebe o
número do PR.

1. **O PR.** Sem argumento, use o do branch atual: `gh pr view --json number -q .number`. Sem PR aberto,
   diga isso e pare.
2. **Disparo.** Em segundo plano (leva minutos):
   `python3 .claude/pr/disparar.py preflight <n> --executar`.
   Diga ao usuário que disparou, e siga com outra coisa se houver.
3. **Relato.** Quando terminar, apresente o relato inteiro (está também em
   `.claude/reviews/pr-<n>-preflight.md`), com o custo da última linha.
4. **Correções.** Para cada item que falta:
   - **Fica na máquina** (arquivo do branch, mensagem de commit local): corrija nesta sessão, com Edit.
   - **Escreve no GitHub** (trocar a base, fechar e reabrir para disparar o CI, tirar rótulo, trocar a
     descrição, push): mostre o comando do relato e **pergunte antes**. A descrição proposta pelo relato
     vai ao usuário para ele completar o que estiver marcado `<!-- por quê -->`.
5. Depois de corrigir, rode `python3 .claude/pr/preflight_pr.py <n>` (só a mecânica, sem disparo) para
   confirmar. Um preflight completo de novo só se a forma mudou muito.

No fim, `python3 .claude/pr/disparar.py fechar <n>` remove o worktree do preflight.
