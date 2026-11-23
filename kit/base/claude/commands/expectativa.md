---
description: Abre uma mudança — o qa-tester escreve a expectativa (ficha + testes vermelhos) ANTES de qualquer código
argument-hint: <pedido, com origem: ADR, contrato, inbox ou issue>
---

**Pedido:** $ARGUMENTS

Delegue ao `qa-tester` — e só a ele — a **expectativa** desta mudança. Ele não escreve código de
produção; é isso que o torna o dono certo. Cole no prompt o bloco de
`docs/references/subagent-checklist.md` e estas instruções. Ele roda `task`: lance-o **em primeiro
plano** (`run_in_background: false`) — na M-0054, um `qa-tester` em segundo plano ficou sem Bash.

1. Leia o pedido e a origem (ADR, contrato, inbox, issue). Se a origem não existe ou o pedido muda
   uma decisão, **pare**: isso é `tech-lead`, não expectativa.
2. Crie `docs/mudancas/M-NNNN-<slug>.md` a partir de `TEMPLATE.md` (id sequencial). Preencha **O quê**,
   **Por quê**, **Como**, `arquivos:` (globs — só o que a implementação pode tocar), `fora_do_escopo:`,
   `artefatos:`, `regras:`, e **Pronto quando** em termos que alguém roda e vê passar.
3. Escreva os **testes vermelhos** — o comportamento pedido, falhando **pelo motivo certo** (mostre a
   saída da falha). Liste-os em `testes:`. Teste que já passa não testa a mudança.
4. Mostre a ficha e a saída vermelha. **Pare e espere aprovação** — é o ponto onde o pedido é
   confirmado, e ler dez testes custa um minuto.

Depois de aprovado, **nesta conversa**: commit `test(<escopo>): a expectativa de <título>, vermelha`,
grave o hash em `expectativa_commit:` e mude `status:` para `em-execucao`. A partir daí o hook
`check-escopo-da-mudanca` recusa escrita fora de `arquivos:`. Implemente pelo dono da área (ou no loop
principal). Ao terminar: `/confrontar M-NNNN`.
