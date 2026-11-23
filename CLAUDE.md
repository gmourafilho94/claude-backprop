# claude-orchestrator — CLAUDE.md

Este arquivo é lido no boot de toda sessão. Ele é o **índice**; os outros arquivos são o conteúdo.

## O que é

O repositório que **possui o framework** de trabalho com o Claude Code usado nos demais repositórios
de `~/repositories` (no GitHub: `gmourafilho94/claude-backprop`). Aqui vive o *como trabalhamos* —
desenho, acompanhamento e, em breve, o kit instalável. O domínio de cada produto continua no
repositório dele: este não é dono de código de produto, de contrato de produto nem de deploy.

**Estado (2026-08-25):** o desenho 0001 (backpropagation: expectativa → diff → causa → ajuste) está
aceito e **instalado** em gateway_unifast, fast_hub_front, fast_api_data_processor e LeadsHug. Nenhum
loop fechou ainda — o livro de treino (`## Confronto` das fichas) está vazio. **2026-11-23:** o kit-base foi
colhido da frota para `kit/base/` (versão em `framework.json`), e o desenho 0011 (proposto) faz da manutenção
uma promoção, por diff kit × instalação.

## Mapa

| Caminho | O que é |
|---|---|
| `docs/README.md` | Índice das categorias — comece aqui |
| `docs/framework/` | A referência do framework como ele está hoje — comece pelo `README.md` dela |
| `docs/desenho/` | As decisões de desenho do framework, numeradas. Decisão aceita não se edita; muda por decisão nova |
| `docs/acompanhamento/` | Onde se mede se o desenho funciona nos casos reais (FastHub, LeadsHug) — só o observável |
| `kit/` | O kit — `kit/base/` (o mecanismo do 0001, com `MANIFESTO.md`), `kit/implantacao/` (0004, 0010) e `kit/pr/` (0009); instala nos repositórios por sessão lá, nunca por escrita daqui. `task kit:test` |
| `TODO.md` | A fila deste repositório, em ordem |
| `Taskfile.yml` · `scripts/` | `task rodada:capturar -- <repo> [M-NNNN]` lê ficha, git, inbox e transcrição do repo alvo (**só leitura**) e faz append em `docs/acompanhamento/rodadas.csv`; `task rodada:ver` resume o que há para debater; `task rodada:test` |
| `~/repositories/gateway_unifast/GUIA-IMPLEMENTACAO.md` e `docs/guides/framework-e-loop-multi-repo.md` | A origem do framework e o loop multi-repo — leitura obrigatória antes de mexer no desenho |
| `~/repositories/LeadsHug/.claude/` · `caderno.familia/.claude/` | As instalações mais completas — a matéria-prima do kit |

## As regras deste repositório

1. **Aqui se decide o framework, não o produto.** Regra de domínio (tenancy, papel, fila) mora no
   repositório dela; aqui mora o mecanismo (agente, hook, comando, template, métrica).
2. **Toda decisão de desenho vira `docs/desenho/NNNN-*.md`** com contexto, decisão, consequências,
   alternativas rejeitadas e **como verificar**. Desenho sem verificação é intenção.
3. **Só o observável entra no acompanhamento.** Git, hooks, `task confrontar` são observação; o
   `## Confronto` e a `causa:` são relato — e são lidos como relato.
4. **Nada aqui escreve nos outros repositórios.** Mudança no framework chega neles por instalação
   explícita (`task atualizar`, no futuro) e commit **lá**, revisado.
5. **Conventional Commits; nunca `git push` sem pedido explícito do Gabriel.** Docs em pt-BR.

> Regra escrita = regra seguida. Se o Claude quebrou uma regra, não é falha dele — é lacuna aqui
> ou ausência de hook bloqueante. (Este repositório ainda não tem hooks — item 2 do TODO.)

> A coleta é mecânica, o debate é humano: `task rodada:capturar` registra o observável; a sessão de
> manutenção lê `task rodada:ver` e discute só achados — como estão os repositórios e o produto.

## Como trabalhamos

Os três princípios do gateway valem aqui. Fim de sessão: o ritual do `/session-end` — diff lido,
decisão virou desenho, aprendizado virou doc, `TODO.md` atualizado, commit proposto e aprovado.
