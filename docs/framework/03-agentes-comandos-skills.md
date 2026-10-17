# 3. Agentes, comandos e skills

## Agentes — `.claude/agents/*.md`

Cada agente é um arquivo com frontmatter `name`, `description`, `model` e `tools`, e um corpo que diz **o
que ele edita e o que não edita**. A fronteira de edição é o ponto: é ela que dá a separação de interesses
(quem implementa não escreve o teste que confronta a implementação).

### O conjunto de referência (gateway_unifast, 11 agentes)

| Agente | Modelo | Edita | Não edita / postura |
|---|---|---|---|
| `tech-lead` | opus | `docs/adr/`, `docs/contracts/`, `docs/prd/`, `docs/arquitetura.md`, `TODO.md` | `src/` — *"Seu produto é decisão escrita, não código."* |
| `data-modeler` | opus | `*.schema.ts` (o único), migrações, `schema.yml`, `docs/domains/` | services, controllers |
| `security-auditor` | opus | só `docs/security/AAAA-MM-DD-<escopo>.md` (Write, sem Edit) | *"Você audita. Não conserta."* |
| `nest-backend` | sonnet | `src/` menos schema e specs; `api.yml` | schema sem contrato |
| `qa-tester` | sonnet | `test/`, `*.spec.ts`, `*.e2e-spec.ts`, config de teste, fichas de `docs/mudancas/` | código de produção; *"nunca confronta o que ele mesmo implementou — ele não implementa"* |
| `devops` | sonnet | Dockerfile, compose, Taskfile, `.env.example`, workflows, `docs/runbooks/`, `env.yml` | `src/` |
| `docs-writer` | sonnet | `docs/` (menos `adr/` e `contracts/`), README, CLAUDE.md, TODO.md | `src/`; confirma por grep todo caminho que cita |
| `router` | haiku | nada (Read, Grep, Glob) | só classifica e roteia |
| `python-datalake` | sonnet | o lado Nest do produtor, `queue.yml`, contrato | o repositório Python |
| `web-frontend` | sonnet | o diretório do painel, `web.yml` | `src/` do Nest |
| `impact-notifier` | sonnet | só `docs/avisos/` | inbox, repositórios consumidores, `src/`, contratos, ADRs; *"nunca pede trabalho"* |

### O conjunto mínimo (kit, 4 agentes)

`tech-lead` (opus), `implementador` (sonnet — renomeie para o papel real: `nest-backend`,
`react-frontend`…), `qa-tester` (sonnet, o único que edita teste) e `docs-writer` (sonnet). Instalações
maiores acrescentam `router`, `security-auditor` e implementadores por pilha.

### Regras do `router`

1. `;` separa tarefas.
2. Uma tarefa, um dono.
3. Duas tarefas que tocam o mesmo arquivo não rodam em paralelo.
4. Tarefa que cruza agentes ganha contrato antes (o `tech-lead` é a primeira linha).
5. Schema antes de código.
6. Endpoint novo puxa o `qa-tester`.
7. Mudança em `access/` ou `tenant/` puxa o `security-auditor`.

### Delegar a subagente

Toda delegação cola no prompt o bloco de `docs/references/subagent-checklist.md` (as regras que os hooks
fariam cumprir), e o loop principal roda `task test` e lê `git diff` depois. O motivo e a controvérsia
sobre hooks em subagente estão em [Lacunas](10-lacunas-conhecidas.md#hooks-e-subagentes).

## Comandos — `.claude/commands/*.md`

### O loop da mudança

Detalhados no capítulo [5](05-loop-da-mudanca.md).

| Comando | Em uma linha |
|---|---|
| `/expectativa <pedido>` | O `qa-tester` escreve a ficha e os testes vermelhos, antes de qualquer código |
| `/confrontar <M-id>` | `task confrontar` (mecânico) + o `qa-tester` julga o diff contra a ficha e atribui causa |
| `/session-end` | O ritual de fechamento: confronto, diff, ADR, docs, artefatos, TODO, build/test, commit proposto |

### `/session-end` — o ritual

*"Feche quando a feature terminar, não quando o dia acabar."*

0. **Confronto.** Com ficha `em-execucao` ou `confrontada`, o confronto é pré-requisito. *"DIVERGE sem
   explicação escrita não fecha sessão."* CONFORME → registra os commits, `status: fechada`.
1. **Ler o diff** (`git status --short`, `git diff`). Se não consegue explicar cada arquivo, algo saiu do
   escopo.
2. **Decisão vira ADR** (delega ao `tech-lead`).
3. **Aprendizado vira doc** (`docs-writer`, com os caminhos verificados por grep).
4. **Artefatos regenerados** (`task artifacts:all`, onde existe).
5. **`TODO.md` atualizado**, com "Dívidas conhecidas".
6. **`task build` + `task test`.**
7. **Commit proposto em Conventional Commits, e espera aprovação.** Nunca push. Fecha com um resumo de 5
   linhas.

### Fluxos

| Comando | Fases e pontos de parada |
|---|---|
| `/flow-feature` | 1 `tech-lead` (contrato/ADR) · 1b `qa-tester` (expectativa) · 2 `data-modeler` · 3 implementador (`task build` verde) · 4 `qa-tester` (`task test` verde) · 5 `security-auditor` (`SEM ACHADO CRÍTICO`) · 5b `qa-tester` (confronto) · 6 `docs-writer`. Parada após cada fase; `task test` no loop principal |
| `/flow-bugfix` | reproduzir → teste que falha → causa raiz (*"se sua frase tem 'provavelmente', volte"*) → bug de isolamento passa antes pelo auditor → correção pelo dono → verificar → registrar (*"bug que virou guardrail não volta"*) |
| `/flow-tenant-audit` (`/flow-scope-audit`) | `task audit:*`, auditor, cenário concreto por achado, severidade Crítico/Alto/Médio/Baixo. *"Todo achado crítico vira guardrail"*: o hook muda e ganha caso na suíte |

### O PR próprio (kit, desenho 0009)

Para o **autor** do PR; o revisor usa o `/review-pr`. Os dois primeiros rodam numa sessão própria,
disparada por `claude -p`, porque o contexto de quem fez o trabalho é a interferência.

| Comando | Em uma linha |
|---|---|
| `/preflight-pr [<n>]` | Uma sessão sem contexto diz se o PR está revisável e bem montado: forma (`pr-forma`, haiku), mecânica (`preflight_pr.py`) e o relato (`pr-relator`, sonnet). Não julga o código |
| `/resolve-pr <n>` | Uma sessão por rodada tria (`pr-triador`, haiku; na dúvida, C), planeja (`pr-planejador`, opus), aplica (`pr-escritor`, sonnet) e **para** antes do push; retoma com as respostas C e o aval. Fecha só as threads do autor; o merge é do usuário |
| `/watch-pr` | Em `/loop`: revisão nova → resolve; CI vermelho ou conflito → preflight; aprovado → avisa com o merge; commit no PR de outro → sugere o `--check` |

### Utilitários

| Comando | Para quê |
|---|---|
| `/route` | Tabela do `router` (tarefa → dono → ordem), e para para aprovação |
| `/grill-me <artefato>` | Revisão adversarial de um rascunho: ambiguidade, casos de borda, isolamento (*"'filtra por tenant' não é resposta"*), o que falta, reversibilidade em unidades reais, contradição com ADRs. Veredito **PRONTO** ou **VOLTA**. *"Não seja gentil."* |
| `/vote` | Quatro agentes em paralelo sobre um enunciado neutro, no máximo 3 alternativas (~50–100k tokens). *"Onde eles divergem é onde está a decisão."* Oferece registrar ADR |
| `/contract-new` | Cria `docs/contracts/rascunhos/<slug>.md`: toda fase com dono `agente@repo` e critério verificável por máquina, "Fora do escopo" preenchido, zero `TODO`/`a definir`/`etc.` |

## Skills — `.claude/skills/`

Conhecimento reusável, sem persona. O núcleo tem 4 (`nestjs-fasthub-patterns`, `mongo-multitenant`,
`rbac-grants`, `llm-tenant-isolation`); LeadsHug tem 2, caderno.familia tem 1; o kit não traz nenhuma, de
propósito — skill nasce do padrão que se repetiu **no** repositório, não de template.

Critério para criar: o mesmo conhecimento explicado duas vezes em prompts ou docs. Critério para apagar:
ninguém leu em 30 dias.
