# 2. Anatomia — as seis camadas

Fonte: GUIA §3, *"Anatomia — as seis camadas"*.

```
CLAUDE.md            → o índice. Lido no boot de toda sessão
  docs/              → o segundo cérebro
  .claude/agents/    → personas com escopo fechado e modelo declarado
  .claude/commands/  → fluxos e utilitários
  .claude/skills/    → conhecimento reusável
  .claude/hooks/     → guardrails
Taskfile.yml         → os comandos canônicos, iguais para você e para o Claude
```

A distinção que decide onde uma coisa nova entra:

| Peça | Metáfora | É | Não é |
|---|---|---|---|
| **Skill** | cérebro | conhecimento, sem persona | quem executa |
| **Agente** | braço | persona + escopo + modelo; tem fronteira do que edita | conhecimento solto |
| **Comando** | orquestração | *"Não sabe nada, só coordena"* — sequência de passos e pontos de parada | regra |
| **Hook** | lei | *"Não negocia, não esquece"* — bloqueia antes da ação | sugestão |

Regra prática: se a coisa **precisa acontecer sempre**, é hook; se é **como fazer bem**, é skill; se é
**quem faz**, é agente; se é **em que ordem**, é comando.

## `CLAUDE.md` — o índice

Lido no boot de toda sessão. Estrutura comum na frota:

- **O que é** — uma frase sobre o repositório e o estado atual.
- **Mapa** — tabela caminho → o que é.
- **As regras** — numeradas e agrupadas, o grupo mais caro primeiro. No núcleo são 19 em 5 grupos
  (multi-tenancy e segurança 1–5; qualidade e testes 6–9; boundaries e contratos 10–13 e 19; convenções
  14–16; git e deploy 17–18). O template do kit traz Fronteira 1–3, Segredo e sessão 4–6, Conteúdo e erro
  7–8, Qualidade e fluxo 9–12.
- **Como trabalhamos** — os três princípios e o ritual de fim de sessão.
- Fecho: *"Regra escrita = regra seguida."*

As regras são **numeradas porque são citadas**: a ficha de mudança declara `regras: [8, 12, 14]`, e o
confronto confere se o diff respeitou cada uma.

## `docs/` — o segundo cérebro

Categorias recorrentes (nem todo repositório tem todas):

| Caminho | Conteúdo |
|---|---|
| `docs/adr/` | Decisões de arquitetura numeradas (`NNNN-*.md`, `TEMPLATE`/`0000-modelo.md`) |
| `docs/prd/` (ou `pdr/`) | Requisitos de produto |
| `docs/artifacts/` | Os contratos de máquina em YAML: `api.yml`, `schema.yml`, `queue.yml`, `env.yml`, `web.yml` |
| `docs/contracts/` | O kanban de contratos entre repositórios — capítulo [6](06-multi-repo.md) |
| `docs/inbox/` | O que chegou de outro repositório para este entregar |
| `docs/avisos/` | Impacto informado a outros repositórios, sem pedir entrega |
| `docs/mudancas/` | As fichas do loop — capítulo [5](05-loop-da-mudanca.md) |
| `docs/references/subagent-checklist.md` | O bloco colado em toda delegação a subagente |
| `docs/domains/`, `guides/`, `runbooks/`, `security/` | Domínio, guias, operação, relatórios do auditor |

## `TODO.md`

A fila do repositório, em ordem. Cada item tem **Dono**, **Depende de**, **Pronto quando** e **Regras que
incidem**. O `/session-end` atualiza, incluindo "Dívidas conhecidas". Pelo desenho 0001, com a cascata
em funcionamento, o `TODO.md` vira derivado e a visão unificada (`task fila`) é gerada dos contratos.

## `Taskfile.yml` — a porta única

*"A única porta para comandos."* É o que torna `Bash(task *)` no `allow` *"uma concessão segura em vez de
um cheque em branco"*: o que a task faz está versionado e revisado. Alvos recorrentes:

| Alvo | Para quê |
|---|---|
| `install`, `dev`, `build`, `lint`, `typecheck`, `test`, `test:e2e`, `test:cov` | O ciclo do produto |
| `check` | lint + tipos + unidade + `hooks:test` numa chamada |
| `hooks:test` | A suíte dos guardrails (`.claude/hooks/tests/*.sh`) |
| `confrontar` | O lado mecânico do confronto — capítulo 5 |
| `audit:*` | Varreduras (`audit:tenant`, `audit:escopo`) com o mesmo critério dos hooks |
| `artifacts:*` | Gerar, validar e conferir os YAML de `docs/artifacts/` |

Nenhum alvo toca produção. Deploy fica fora do Taskfile ou atrás do `deny`.

## Permissões — três camadas

Fonte: guia §2.1.

| Camada | Arquivo | O que vai nela | Versionado? |
|---|---|---|---|
| Global | `~/.claude/settings.json` | `defaultMode: auto`, `effortLevel`, leitura de `~/repositories/**` | não (é da máquina) |
| Projeto | `.claude/settings.json` | O loop de implementação: `allow`, `deny`, hooks, `autoMode` | **sim** |
| Máquina | `.claude/settings.local.json` | Literais pontuais desta máquina | não (`.claude/.gitignore`) |

**`allow` — o que o loop precisa para rodar sem parar.** Base do kit: `Bash(task *)`; git de leitura e de
commit (`status`, `diff`, `log`, `show`, `branch`, `add`, `commit`, `mv`, `rev-parse`, `check-ignore`);
`grep`, `ls`, `cat`, `head`, `tail`, `wc`, `echo`, `mkdir`; `python3 -c`/`-`/`.claude/hooks/*`; o runner da
suíte. Cada repositório acrescenta o da sua pilha (`npx vitest|eslint|tsc`, `npx prisma generate|validate`,
`docker compose ps|logs`, `curl` em localhost). **Nunca `git push`.**

**`deny` — o irreversível.** `rm -rf`/`rm -r`, `sudo`, `git push --force`, `git reset --hard`,
`git clean -fd`, `chmod -R 777`, `chown -R`, `dd`, `mkfs`, `shutdown`/`reboot`, `docker system|volume
prune`, `truncate -s 0`; por repositório: `docker compose down -v`, `docker volume rm`,
`prisma migrate reset`, `railway up|deploy`, `wrangler`, `git subtree`. `deny` vence `allow`, e os hooks
`PreToolUse` rodam mesmo para comando permitido (guia §2.2).

**`defaultMode` — nunca versionado.** *"`auto` vindo de arquivo do repo é IGNORADO pelo Claude Code (senão
um repo clonado se autoconcederia)."* Modo permissivo é decisão de quem clonou, no `~/.claude/settings.json`.
Histórico: `bypassPermissions` chegou a ser versionado (gateway 2026-08-12, caderno.familia) e foi
removido na rodada de 2026-08-24.

**`autoMode`** (por projeto, desde 2026-08-24): prosa em `environment`/`allow`, mantendo `$defaults`, que
descreve ao classificador do modo auto o que é seguro aqui — por exemplo, que nenhum alvo do Taskfile toca
produção e que o banco local é descartável — e lembra que *os hooks são a salvaguarda real, o prompt não
é*.

**`settings.local.json` — só o que é desta máquina.** O do gateway tinha 252 entradas acumuladas de
"permitir sempre" e foi podado para 3 em 2026-08-24. Guia §2.3(a): *"A forma dos comandos Bash, não o
allow, é o que gera prompt… Preferir uma chamada por comando."*

**`statusMessage`** em cada hook (instalações de 2026-08-24 em diante) mostra ao humano qual guardrail está
rodando.
