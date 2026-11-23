---
description: Fecha a sessão — confronto, docs, TODO, artefatos e propõe o commit
---

Feche a sessão. O objetivo é que a **próxima** sessão comece sabendo o que esta descobriu.

Feche quando a feature terminar, não quando o dia acabar.

Execute na ordem:

**0. O confronto está CONFORME?** Há mudança em `docs/mudancas/` com `status: em-execucao` ou
`confrontada`? Então `task confrontar -- <id>` e o `## Confronto` escrito pelo `qa-tester` são
pré-requisito: **DIVERGE sem explicação escrita não fecha sessão.** CONFORME → registre os commits
na ficha e mude `status:` para `fechada` (confira antes que o arquivo diz `confrontada`). Mudança
que começou sem ficha: diga isso, aqui, por escrito.

**1. Leia o diff.** `git status --short` e `git diff`. Se você não consegue explicar cada arquivo
tocado, algo entrou fora de escopo — aponte isso antes de seguir.

**2. Decisões viraram ADR?** Qualquer escolha de arquitetura ou de produto desta sessão que
sobreviva à conversa precisa de ADR numerado em `docs/adr/`, indexado no README. Decisão só no
transcript morre na compactação. Delegue ao `tech-lead`. Resposta do Gabriel a uma pergunta em
aberto de ADR vira ADR nova ou fecha a pergunta no ADR que a abriu, com a data.

**3. Aprendizados viraram doc?** O que custou mais de duas ferramentas entra em `docs/`. Delegue ao
`docs-writer`, que confirma por `grep` que todo caminho citado existe.

**4. Artefatos acompanharam?** Mudou rota ou variável de ambiente → `api.yml` e `env.yml`
atualizados **com a data do topo** (regra 10).

**5. `TODO.md` atualizado.** Marque o que fechou, adicione o que apareceu, e mova para «Dívidas
conhecidas» o que você decidiu deixar para depois. Dívida não registrada é dívida que ninguém paga.

**6. Verificação.** `task check` (lint, tipos, unidade, hooks) e, se mexeu em rota,
`task test:e2e`.
Falhou? Vai para o `TODO.md` com o motivo, nunca escondido.

**7. Proponha o commit.** Conventional Commits (regra 15), uma unidade coerente por commit, mensagem
em português dizendo a consequência. Mostre a mensagem e **espere aprovação**.

Nunca `git push`. Nunca deploy. O hook bloqueia, e ele está certo.

Termine com um resumo de cinco linhas: o que mudou, o que ficou pendente, e o próximo passo óbvio
para a sessão seguinte.
