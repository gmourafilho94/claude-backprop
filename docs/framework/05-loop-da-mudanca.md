# 5. O loop da mudança — expectativa, implementação, confronto, fechamento

O mecanismo do [desenho 0001](../desenho/0001-backpropagation-do-framework.md). O que ele resolve: a
auditoria de 2026-08-19 achou o framework forte em **restrição** (hooks, deny, testes) e fraco em
**intenção** — nada verificava se o diff fez o que foi pedido, e só isso.

```
pedido ──► /expectativa ──────► implementação ──► /confrontar ──────► /session-end
           qa-tester: ficha em     dono da área;      task confrontar       recusa fechar com
           docs/mudancas/ +        hook de escopo     (mecânico) +          DIVERGE sem
           testes VERMELHOS,       recusa Write fora  qa-tester: veredito   explicação escrita
           commitados ANTES        de `arquivos:`     + causa por item
           do código
```

## Quando abre ficha

| Tamanho | Ficha? |
|---|---|
| Um arquivo | Não — a expectativa vai inline no pedido ou no commit |
| Mudança média | Sim, uma |
| Contrato entre repositórios | Uma por fase, no repositório de cada fase |

## A ficha — `docs/mudancas/M-NNNN-<slug>.md`

Criada a partir de `docs/mudancas/TEMPLATE.md`. Os arquivos do loop (`TEMPLATE`, `README`, comandos, hook,
`confrontar.py`) são **idênticos byte a byte** nos 8 repositórios que têm o loop — só `session-end.md` e
`qa-tester.md` são por repositório.

### Frontmatter

| Campo | Significado | Quem lê |
|---|---|---|
| `id` | `M-NNNN`, sequencial, nunca reaproveitado | — |
| `titulo` | Uma linha, no imperativo | — |
| `origem` | ADR-NNNN, contrato `<slug>`, inbox `<slug>`, issue #N, ou "pedido do Gabriel em AAAA-MM-DD". **Sem origem não há ficha** — é trabalho do `tech-lead` | coletor |
| `status` | `expectativa` → `em-execucao` → `confrontada` → `fechada` | hook, `confrontar.py` |
| `expectativa_commit` | Hash do commit dos testes vermelhos. Prova que a expectativa veio antes do código e é a base do diff | `confrontar.py` |
| `arquivos` | Globs do que a implementação **pode** tocar. Teto, não obrigação | hook, `confrontar.py` |
| `fora_do_escopo` | Prosa | ninguém (ver lacunas) |
| `testes` | Os testes vermelhos, por caminho | `confrontar.py` |
| `artefatos` | O que precisa mudar no mesmo commit (`docs/artifacts/api.yml`…) | `confrontar.py` |
| `regras` | Números do `CLAUDE.md` que a mudança pode quebrar | qa-tester |
| `escopo_travado` | Opcional; `false` desliga o hook para esta ficha — de propósito e por escrito | hook |
| `implementacao_commit`, `confronto_commit`, `fechada_em` | Acrescentados ao fechar | coletor |

Ampliar `arquivos:` depois de começar é permitido **com o motivo escrito** — as fichas reais usam
comentário YAML dentro da lista (`# Acrescentado DEPOIS do confronto (✗1)…`).

### Corpo

- **O quê** — o comportamento esperado.
- **Por quê** — com endereço `arquivo:linha`.
- **Como** — o caminho previsto. Todo arquivo citado aqui precisa estar em `arquivos:` (é o erro `E` mais
  repetido da frota).
- **Pronto quando** — checkboxes executáveis.
- **Confronto** — preenchido pelo `qa-tester` no `/confrontar`. *Nunca por quem implementou.*

### O ciclo do `status`

| Status | Quer dizer | O hook de escopo |
|---|---|---|
| `expectativa` | Ficha e testes vermelhos escritos, nenhum código | inerte |
| `em-execucao` | Expectativa commitada; implementação em curso | **ligado** |
| `confrontada` | `## Confronto` escrito | inerte |
| `fechada` | Commits registrados. Ficha fechada é histórico: nunca se apaga | inerte |

## Passo 1 — `/expectativa <pedido>`

1. Delega **só** ao `qa-tester`, com o `subagent-checklist` colado.
2. Sem origem, ou se o pedido muda uma decisão já tomada → para: é trabalho do `tech-lead`.
3. Cria a ficha a partir do TEMPLATE e escreve os testes **vermelhos**, falhando *pelo motivo certo*.
4. **Para para aprovação.** Nenhum código de produção.
5. Aprovado: commit `test(<escopo>): a expectativa de <título>, vermelha`, grava `expectativa_commit:` e
   `status: em-execucao`. **Daqui em diante o hook de escopo está ligado.**

## Passo 2 — implementação

O dono da área (o implementador do repositório) faz os testes ficarem verdes. O hook de escopo recusa
qualquer escrita fora de `arquivos:`. Precisou tocar outro arquivo? **Amplie a ficha primeiro, com o
motivo** — e use Write/Edit, não Bash (ver [Lacunas](10-lacunas-conhecidas.md#escrita-por-bash)).

### O hook de escopo

`check-escopo-da-mudanca.py`, PreToolUse `Write|Edit|MultiEdit`, decide nesta ordem:

1. Ferramenta não é Write/Edit/MultiEdit → permite.
2. Nenhuma ficha `em-execucao` (com `escopo_travado` diferente de `false`) → **inerte**.
3. Caminho em `docs/mudancas/`, `TODO.md` ou `.claude/` → permite sempre.
4. Caminho casa com algum glob de `arquivos:` de **qualquer** ficha ativa (a união) → permite. Globs:
   `**/` = qualquer profundidade, `*` = um segmento, barra final = prefixo.
5. Senão → **bloqueia**, listando os globs declarados e mandando ampliar `arquivos:` com o motivo.

Suíte: `tests/escopo.sh` (12 casos, entre eles "teste não declarado é fora do escopo" e "mudança confrontada
não trava").

## Passo 3 — `/confrontar <M-id>`

### A metade mecânica — `task confrontar -- M-NNNN`

Sem id, olha todas as fichas `em-execucao` e `confrontada`.

- **Tocados** = `git status --porcelain --untracked-files=all` ∪ `git diff --name-only <expectativa_commit>..HEAD`.
- ✓ **dentro** — casa com `arquivos:`.
- ✗ **FORA do escopo** — não casa, e não é sempre-permitido nem declarado em `testes:`/`artefatos:`.
- ✗ **teste declarado ausente** no disco.
- ✗ **artefato declarado parado** (não aparece entre os tocados).

```
== M-0002-varredura-de-sessoes.md (em-execucao) desde 1cff5ef ==
  dentro do escopo: 3 arquivo(s)
    ✓ …
  FORA do escopo: 1
    ✗ apps/api/src/infra/config/ambiente.ts
  → DIVERGE (mecânico) — cada ✗ é escopo ampliado sem escrever, expectativa sem teste, ou artefato parado
```

`DIVERGE (mecânico)` sai com código 1; o caso limpo imprime `CONFORME (mecânico) — falta o veredito do
qa-tester`. O mecânico já vem classificado: **fora do escopo → `I`; teste ausente → `E`; artefato parado → `R`.**

### A metade de julgamento — o `qa-tester`

Sempre o `qa-tester`, **nunca quem implementou**. Ele:

1. Roda a suíte e confere vermelho → verde. **Teste alterado para passar = DIVERGE.**
2. Lê `git diff <expectativa_commit>..HEAD` (e o working tree) contra **O quê** e **Pronto quando**: o
   diff faz o que foi pedido? Só isso?
3. Confere `artefatos:` e `regras:`.
4. Escreve o `## Confronto` e muda para `status: confrontada`. **Não corrige código.**

### O formato do `## Confronto`

As fichas reais convergiram para quatro partes: (1) o relatório do `task confrontar`; (2) a suíte, em
tabela; (3) a análise do diff; (4) **`Veredito: CONFORME | DIVERGE`** — e, em DIVERGE, a lista numerada
de ✗ com a tabela *Causas, em uma linha cada* (`# | Item | Causa | Evidência`). Correções geram rodadas
"Re-confronto" até o **Veredito final**.

### A causa de cada ✗ — atribuição de crédito

| Causa | O erro veio de | Evidência exigida | Quem recebe o ajuste |
|---|---|---|---|
| `E` | a **expectativa** (ambígua, errada, incompleta) | a linha da ficha | `qa-tester` |
| `I` | a **implementação** desviou da ficha | o hunk do diff | o dono da área |
| `R` | faltava **regra**/hook/skill — era previsível e nada barrou | a regra que deveria existir | `.claude/**` |
| `D` | dependia de **decisão** que ninguém tinha tomado | a pergunta sem ADR | `tech-lead` / Gabriel |
| `?` | não sei | — | nada, ainda |

**Sem evidência, sem causa: vira `?`. E `?` é resposta válida** — forçar categoria produz a classificação
inventada que o desenho quer evitar. Causas compostas (`E` + `R`) aparecem quando o item tem duas raízes.
A causa é **proposta** pelo `qa-tester` e **confirmada por pessoa** na sessão de manutenção
(capítulo [9](09-medicao-e-manutencao.md)).

### Depois do veredito

- **DIVERGE** → volta ao dono da área (ou à ficha, se a causa é `E`), e reconfronta. DIVERGE reentra no
  mesmo loop.
- **CONFORME** → `/session-end`.
- Sem ficha? Abra agora e diga que foi tarde: *"expectativa escrita depois do diff é gentileza que custa
  uma sprint."*

## Passo 4 — `/session-end`

O passo 0 exige o confronto: **DIVERGE sem explicação escrita não fecha sessão.** Com a divergência
explicada, a ficha pode fechar em DIVERGE — o unifast_iam tem três assim. CONFORME → registra os commits
(expectativa, implementação, correções) e `status: fechada`. Os demais passos estão no capítulo
[3](03-agentes-comandos-skills.md#session-end--o-ritual).

A trava do `/session-end` é **prosa no comando**, não hook — não existe hook `Stop` no framework.

## Um exemplo real — fasthub_resultados M-0002

1. `/expectativa`: ficha "varredura de sessões", testes vermelhos, commit `1cff5ef`.
2. Implementação: tocou `ambiente.ts`, fora de `arquivos:` — por heredoc, que o hook não vê.
3. `task confrontar`: DIVERGE mecânico, `ambiente.ts` fora. O `qa-tester` marcou "2ª ocorrência → sinal"
   (a ficha M-0001 tinha errado igual com `api.yml`).
4. Julgamento: mais dois ✗ `I` — a guarda negativa apagaria sessões vivas; uma leitura síncrona fora do
   `.catch()` gerava unhandled rejection.
5. Correções, re-confronto, **CONFORME**. `arquivos:` ampliado com o motivo em comentário.
6. O que o loop devolveu ao framework: o `E` "a ficha exige o que ela mesma proíbe tocar" (3ª ocorrência na
   frota) e o `R` "escrita por Bash passa por baixo dos hooks" — ambos no item 8 do [`TODO.md`](../../TODO.md).
