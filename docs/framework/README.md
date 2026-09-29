# O framework — referência completa

O **como trabalhamos com o Claude Code** nos repositórios de `~/repositories`: o que é cada peça, como
elas se encaixam, como se instala, como se mede e onde ainda falha. Esta pasta descreve o framework
**como ele está hoje** (levantamento de 2026-09-24, lido do disco da frota).

| Pasta irmã | Pergunta que responde |
|---|---|
| `framework/` (esta) | **O que é e como funciona?** Referência |
| [`desenho/`](../desenho/) | Por que é assim? Decisões numeradas — decisão aceita não se edita |
| [`acompanhamento/`](../acompanhamento/) | Está funcionando? Só o observável |

Quando esta referência e um desenho aceito divergirem, **o desenho vale** e esta pasta está atrasada.
Quando esta referência e o disco de um repositório divergirem, **o disco vale** — a frota muda mais rápido
que a doc; corrija aqui.

## Em uma frase

Um repositório sob o framework tem um **índice** (`CLAUDE.md`) com regras numeradas, **agentes** com escopo
fechado e modelo declarado, **comandos** que orquestram fluxos, **hooks** que bloqueiam o que não pode
acontecer, uma **porta única de comandos** (`Taskfile.yml`) e um **loop de mudança** em que a expectativa é
escrita e testada *antes* do código e confrontada *depois* — e é desse confronto que o próprio framework
aprende.

## Ordem de leitura

| # | Capítulo | Para quê |
|---|---|---|
| 1 | [Princípios](01-principios.md) | As ideias que decidem os casos que as regras não cobrem |
| 2 | [Anatomia](02-anatomia.md) | As seis camadas e as permissões — onde cada coisa mora |
| 3 | [Agentes, comandos e skills](03-agentes-comandos-skills.md) | Quem faz o quê, e os fluxos |
| 4 | [Hooks](04-hooks.md) | O catálogo dos guardrails, a biblioteca comum e a suíte |
| 5 | [O loop da mudança](05-loop-da-mudanca.md) | `/expectativa` → implementação → `/confrontar` → `/session-end` |
| 6 | [Multi-repositório](06-multi-repo.md) | Núcleo, follower e stack; contratos, inbox, avisos, cascata |
| 7 | [Instalação e o kit](07-instalacao-e-kit.md) | `task init`, o que o kit entrega e o que não entrega |
| 8 | [A frota](08-frota.md) | Quem tem o quê, repositório a repositório |
| 9 | [Medição e manutenção](09-medicao-e-manutencao.md) | Como o framework aprende: rodadas, causas, sessão de manutenção |
| 10 | [Lacunas conhecidas](10-lacunas-conhecidas.md) | Onde o mecanismo ainda não faz o que a doc promete |
| 11 | [Implantação](11-implantacao.md) | O agente opera stage: artefato, autonomia, credencial + lock-in, segredo, push |
| — | [Glossário](glossario.md) | Os termos, em uma linha cada |

Quem vai **instalar** num repositório novo: 1 → 2 → 7 → 4 → 5.
Quem vai **trabalhar** num repositório que já tem: 1 → 5 → 3.
Quem vai **mexer no framework**: tudo, e depois o [desenho 0001](../desenho/0001-backpropagation-do-framework.md).

## De onde veio

O framework adapta a palestra *"Claude Code no Matria"* (Álvaro Ferreira Pires de Paiva, meetup TI,
abril/2026) para dev solo com Claude Max (Opus + Sonnet + Haiku). A origem escrita é
`~/repositories/gateway_unifast/GUIA-IMPLEMENTACAO.md` e
`~/repositories/gateway_unifast/docs/guides/framework-e-loop-multi-repo.md`. O `gateway_unifast` é o
núcleo do FastHub e continua sendo a instalação de referência; o kit instalável mora em
`~/repositories/fast_hub_front/claude-framework/` até ser extraído para cá (item 4 do [`TODO.md`](../../TODO.md)).

## Estado (2026-09-28)

- **Instalado com o loop completo** em 8 repositórios (ver [A frota](08-frota.md)).
- **Loops fechados:** gateway_unifast (2), fast_hub_front (2), fasthub_resultados (7), unifast_iam (4).
- **Sessão de manutenção:** nenhuma ainda — adiada até uma amostra de ~10 loops (decisão de 2026-08-31).
- **Implantação** ([capítulo 11](11-implantacao.md)): o kit nasceu aqui (`kit/implantacao/`, desenhos
  0004–0007); o fasthub_resultados opera o stage pelo agente; a frota entra em ondas (todos, menos
  databricks e lucida).
- **Kit do loop:** ainda atrás das instalações; os hooks do loop, os comandos e os agentes especializados
  ainda se copiam à mão de um repositório irmão.
