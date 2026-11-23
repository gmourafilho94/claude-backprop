---
description: Confronta o diff com a expectativa — o qa-tester decide CONFORME ou DIVERGE
argument-hint: <id da mudança, ex.: M-0003>
---

**Mudança:** $ARGUMENTS

1. **A metade mecânica, nesta conversa:** `task confrontar $ARGUMENTS`. Cole o relatório no prompt
   abaixo. Arquivo fora do escopo, teste declarado que não existe ou artefato parado já são ✗.
   Se outra ficha já commitou depois desta, feche a janela no último commit dela:
   `task confrontar -- <id> --ate <sha>`, ou `ultimo_commit: <sha>` no frontmatter. Sem isso, o
   relatório mede até o `HEAD` e acusa os arquivos da ficha seguinte.

2. **Delegue ao `qa-tester`** — nunca a quem implementou — o confronto semântico, com o relatório
   colado, o bloco de `docs/references/subagent-checklist.md` e estas instruções. Ele roda a suíte:
   lance-o **em primeiro plano** (`run_in_background: false`) — na M-0054, o `qa-tester` do confronto
   em segundo plano teve o Bash negado na primeira chamada.
   - Rode a suíte. Os testes de `testes:` estavam vermelhos em `expectativa_commit` e agora estão
     verdes? Algum outro ficou vermelho? Algum teste foi **alterado** para passar? (isso é DIVERGE.)
   - Aplique os mutantes que a ficha pede, um de cada vez, pela licença da definição do agente
     (`.claude/agents/qa-tester.md`, «No confronto»), e relate cada um: o que mudou, quem o matou,
     e o sha256 antes e depois da restauração.
   - Leia `git diff <expectativa_commit>..HEAD` e o não commitado contra **O quê** e **Pronto quando**.
     O diff faz o pedido? **Só** o pedido? O que entrou a mais? O que ficou de fora?
   - Confira `artefatos:` e `regras:`.
   - Escreva o `## Confronto` na ficha: relatório mecânico, suíte, análise, e o veredito em uma linha —
     **CONFORME** ou **DIVERGE** + a lista do que precisa mudar (no código, ou na ficha, com motivo).
   - Para cada item do DIVERGE, proponha a **causa** (`E` expectativa · `I` implementação · `R` regra/hook
     ausente · `D` decisão não tomada · `?` não sei) **com a evidência** — linha da ficha, hunk do diff,
     regra que deveria existir, pergunta sem ADR. Sem evidência, `?`. A causa é proposta; quem confirma
     é pessoa, na sessão de manutenção. É o que roteia o ajuste: E → qa-tester, I → dono da área,
     R → `.claude/**`, D → tech-lead.
   - Mude `status:` para `confrontada`. **Não corrija código.**

3. **DIVERGE** volta ao dono da área com a lista; depois, `/confrontar` de novo. **CONFORME** →
   `/session-end`, que registra os commits na ficha e a fecha.

Sem ficha em `docs/mudancas/` com esse id, pare: a mudança começou sem expectativa — abra uma agora
com `/expectativa` e diga isso no `## Confronto` (expectativa escrita depois do diff é gentileza que
custa uma sprint).
