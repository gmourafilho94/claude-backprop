---
id: M-0000
titulo: <uma linha, no imperativo>
origem: <ADR-NNNN | contrato <slug> | inbox <slug> | issue #N | pedido do Gabriel em AAAA-MM-DD>
status: expectativa
# expectativa_commit: o hash do commit `test(...)`, preenchido ao commitar a expectativa. O `# …` no
# fim de uma linha (deste campo ou de um item de `arquivos:`) é comentário e não entra no valor
# (`check_escopo_lib.valor`, item 6 do TODO, 2026-10-12). Entre aspas, o `#` é do valor.
expectativa_commit:
arquivos:                      # globs do que a implementação PODE tocar; o hook recusa o resto
  - <caminho/ou/glob/**>
fora_do_escopo:
  - <o que NÃO muda, mesmo que pareça perto>
testes:                        # os testes vermelhos que viram verdes — por nome
  - <caminho/do/teste>
artefatos:                     # o que acompanha no mesmo commit (api.yml, web.yml, catálogo…)
  - <caminho>
regras: []                     # números do CLAUDE.md que esta mudança pode quebrar
---

## O quê
O comportamento que muda, em uma frase verificável por alguém que não leu a conversa.

## Por quê
O problema, com endereço (`arquivo:linha`, ADR, achado de auditoria, inbox). Sem isto a ficha vira
lista de tarefas sem motivo.

## Como
A abordagem em poucas linhas — o suficiente para o executor não decidir arquitetura no meio.

## Pronto quando
- [ ] `<teste>` passa (estava vermelho em `expectativa_commit`)
- [ ] `<artefato>` atualizado no mesmo commit
- [ ] <o que se observa: rota responde X, tela mostra Y, job produz Z>

## Confronto
_Preenchido pelo `qa-tester` depois do diff. Nunca por quem implementou._

- `task confrontar`: CONFORME | DIVERGE (colar o relatório)
- Suíte: `<comando>` → verde? o que ficou vermelho?
- O diff faz o **O quê**? Só isso? O que entrou a mais, o que ficou de fora:
- **Veredito: CONFORME | DIVERGE** — se DIVERGE, a lista do que precisa mudar (no código ou na ficha)
- **Causa** (uma por item da lista, com a EVIDÊNCIA; sem evidência, `?`):
  - `E` expectativa — a ficha era ambígua/errada → cite a linha da ficha
  - `I` implementação — o diff desviou do que a ficha dizia → cite o hunk do diff
  - `R` regra/hook/skill — o erro era previsível e nada barrou → cite a regra/hook que deveria existir
  - `D` decisão — dependia de escolha que ninguém tinha feito → cite a pergunta sem ADR
  - `?` não sei — é resposta válida; forçar categoria é o que produz classificação inventada
  _A causa é PROPOSTA pelo qa-tester e CONFIRMADA por pessoa na sessão de manutenção; o que é
  mecânico já vem classificado pelo `task confrontar` (fora do escopo → I; teste declarado ausente → E;
  artefato parado → R)._
- Commits: `<hash>` …
