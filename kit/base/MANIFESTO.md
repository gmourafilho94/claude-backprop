# Manifesto do kit/base — versão 0.2.0 (2026-11-23)

O que o framework genérico é hoje, colhido das instalações da frota. Até aqui ele vivia espalhado:
cada repositório corrigia a sua cópia, e a correção não voltava para os outros. Esta é a primeira
colheita. Ela não instala nada (regra 4): cada repositório recebe a base por uma sessão lá, com
commit lá.

**Como foi escolhida cada variante.** Leitura só do `HEAD` commitado de 11 repositórios
(`fasthub_resultados` no `stage`, `orbit`, `orbit_engine`, `LeadsHug`, `unifast_iam`,
`unifast_databricks`, `jira-bitrix-sync`, `volux_2`, `orbit_engine_extrator`, `gateway_unifast`,
`fast_hub_front/claude-framework`). Para cada arquivo, as variantes por blob e a data do último
commit que o tocou. Ganha a mais evoluída no mecanismo, e não a mais recente por data. São duas
linhagens: a do Resultados, que evoluiu sozinho (49 commits em `.claude/`), e a do molde
orbit → volux_2, a mais nova. Quando as duas se completam, ficou a mais evoluída de cada arquivo, e o
que a outra tem a mais está em «A decidir». Nenhuma fusão foi inventada.

**Domínio fica de fora.** Tenancy, nomes de tabela, BU, camada do medalhão, caminhos do produto.
Os hooks de domínio (`check-escopo-da-igreja`, `-da-conta`, `-do-produtor`, `check-bu-scope`,
`check-tenant-scope`, `check-camada-do-pipeline`, `check-leitura-de-dado`, …), as skills e os
comandos `flow-*-audit` nascem no repositório deles.

## Versões

- **0.2.0 (2026-11-23):** o `/expectativa` passa a varrer o raio antes do gate, com três verificações:
  os caminhos do Como dentro de `arquivos:`, quem importa o que muda e o comportamento antigo por `grep`.
  Cada caso declara também o mutante que mata. É o primeiro ajuste de `E` do 0011, decidido pelo Gabriel na
  avaliação de 2026-11-23. A evidência: `arquivos:` foi ampliado depois da expectativa em 118 de 318 fichas,
  em 8 repositórios. A regra do texto comparado vem da M-0257 do Resultados.
- **0.1.0 (2026-11-23):** a colheita da frota.

## Os arquivos

| Arquivo | Origem | Por que esta | Editado na extração |
|---|---|---|---|
| `claude/hooks/check_escopo_lib.py` | volux_2@`5edab21 2026-11-22` | a mais recente; `valor()` corta o `# comentário` em todo campo e item (o defeito da campo() do TODO item 4) | — |
| `claude/hooks/check-escopo-da-mudanca.py` | fasthub_resultados@`18620bb 2026-10-26` | a única que olha o Bash (redireção, tee, sed -i, cp, mv) e libera scratchpad e memória; superconjunto da de orbit/volux | — |
| `claude/hooks/confrontar.py` | fasthub_resultados@`2e462bd 2026-10-26` | a única com `--ate <sha>`/`ultimo_commit:` (fecha a janela da ficha); as outras 9 são a de 2026-08-25 | — |
| `claude/hooks/tests/escopo.sh` | fasthub_resultados@`2e462bd 2026-10-26` | acompanha o hook de escopo escolhido (casos do Bash) | — |
| `claude/hooks/_hooklib.py` | volux_2@`5edab21 2026-11-22` | a mesma em 9 de 11 repositórios | — |
| `claude/hooks/_kit_compat.py` | volux_2@`5edab21 2026-11-22` | a mesma da kit/implantacao, com o docstring que vale sem o kit de implantação | — |
| `claude/hooks/guard-dangerous-commands.py` | volux_2@`5edab21 2026-11-22` | a base da frota (push julgado pelo destino, 0007) na forma sem kit de implantação; a kit/implantacao a substitui ao instalar | — |
| `claude/hooks/check-secrets.py` | volux_2@`5edab21 2026-11-22` | a mais recente da linhagem orbit/volux, com `sem_literal_em_lugar_nenhum` | — |
| `claude/hooks/check-boundary.py` | volux_2@`5edab21 2026-11-22` | variante única na frota | — |
| `claude/hooks/check-docs-pt-br.py` | volux_2@`5edab21 2026-11-22` | a mesma em 10 de 11 | — |
| `claude/hooks/check-inbox-sync.py` | volux_2@`5edab21 2026-11-22` | variante única na frota | — |
| `claude/hooks/artifact-reminder.py` | volux_2@`5edab21 2026-11-22` | a da linhagem orbit/volux, dirigida por `config.json -> artefatos` | — |
| `claude/hooks/check-camadas.py` | unifast_iam@`6afbcfc 2026-09-14` | a genérica, com `camadas.padroes`; a do databricks é a mesma presa ao medalhão | — |
| `claude/hooks/tests/camadas.sh` | unifast_iam@`6afbcfc 2026-09-14` | acompanha o check-camadas genérico | — |
| `claude/hooks/auto-test-runner.sh` | volux_2@`5edab21 2026-11-22` | a mais evoluída: corta a saída e sabe da ficha em execução (o vermelho do incremento seguinte é esperado); o `case` de caminhos é do layout do repositório — copiar e editar | o rótulo `[Volux]` virou `[auto-test-runner]`; linha `AJUSTE` sobre o `case` de caminhos |
| `claude/hooks/tests/run.sh` | volux_2@`5edab21 2026-11-22` | a suíte com fixtures próprias que testa guard, segredos, fronteira e docs desta base | saíram os casos que leem o `config.json` DO projeto (push para o stage, psql do volux, prisma, `expect_cfg` do settings e do Taskfile); a suíte testa só o mecanismo |
| `claude/commands/confrontar.md` | fasthub_resultados@`1fab2c7 2026-10-26` | a única com `--ate`, qa-tester em primeiro plano e os mutantes pela licença do agente | — |
| `claude/commands/expectativa.md` | fasthub_resultados@`1fab2c7 2026-10-26` | a única com o qa-tester em primeiro plano; sem a frase do `check-gancho-de-teste.py`, que é do Resultados | saiu a frase do `check-gancho-de-teste.py` (hook do Resultados) |
| `claude/commands/session-end.md` | orbit@`50f8c26 2026-11-10` | a mais recente sem caminho de produto | — |
| `claude/commands/route.md` | volux_2@`5edab21 2026-11-22` | a mesma em 10 de 10 | — |
| `claude/agents/qa-tester.md` | fasthub_resultados@`a7e5cee 2026-10-26` | a única com a licença do confronto (mutantes, `## Confronto`), que o /confrontar cita; o nome do produto vira AJUSTE | o nome do produto virou `AJUSTE`; a data da decisão ganhou o repositório |
| `claude/agents/tech-lead.md` | fast_hub_front@`e429620 2026-08-07` | o modelo genérico com AJUSTE | — |
| `claude/agents/docs-writer.md` | fast_hub_front@`e429620 2026-08-07` | o modelo genérico; o mesmo blob do Resultados | — |
| `claude/agents/implementador.md` | fast_hub_front@`e429620 2026-08-07` | o modelo genérico do agente de stack | — |
| `docs/mudancas/TEMPLATE.md` | orbit@`50f8c26 2026-11-10` | a que documenta o `# comentário` no frontmatter, casada com o `valor()` da lib | — |
| `claude/.gitignore` | volux_2@`5edab21 2026-11-22` | o mesmo em 10 de 10 | — |
| `claude/settings.json` | volux_2@`5edab21` | o wiring da instalação mais nova; o escopo também no `Bash`, como no Resultados | gerado: sem hook de domínio, sem allow de stack, `autoMode` com `AJUSTE` |
| `claude/hooks/config.json` | volux_2@`5edab21` | a forma das chaves que os hooks desta base leem | gerado: valores de domínio viram `AJUSTE` ou lista vazia |
| `modelo/Taskfile.framework.yml` | orbit_engine_extrator@`17fa147` | `hooks:test` e `confrontar` com `{{.CLI_ARGS}}` | só as tasks do framework |

## O que ainda não está na base (das correções conhecidas do TODO, item 4)

Só entrou a correção que alguma variante da frota já tinha:

- **entrou:** a `campo()` corta o `# comentário` em todo campo e item (`check_escopo_lib.valor`, do
  volux_2/orbit). O `task confrontar` repassa `{{.CLI_ARGS}}` no modelo de Taskfile;
- **não entrou, porque nenhuma variante tem:** `testes:` no formato `arquivo::nome` (pytest) ou
  `arquivo > describe > it`. O `confrontar.py` ainda confere com `os.path.exists`, então a linha
  com `::` dá DIVERGE falso. Também não entrou o `auto-test-runner.sh` ignorando `.pyc`: esta base
  só dispara em `.ts`/`.tsx`, e as variantes Python (databricks, extrator) não filtram `__pycache__`.

## A decidir

1. **`check-secrets.py`.** A do Resultados (`4a29177`) tem duas chaves a mais, dirigidas por config:
   `segredos.tokens_do_produto` (o token que o produto emite, bloqueado inteiro até em `.md`) e
   `segredos.prefixos_publicos`. Ela cita ADRs e a porta `task implantacao:*` do Resultados. Para
   subir, precisa ficar neutra e ganhar casos no `run.sh`.
2. **`guard-dangerous-commands.py`.** A base é a forma sem kit de implantação. A do Resultados é a
   mesma da `kit/implantacao/hooks/`, que a substitui ao instalar. A diferença está só nas mensagens.
3. **`artifact-reminder.py`.** A do Resultados (`c5a199f`, 44 linhas) diverge da linhagem orbit/volux
   (39), e a do databricks/IAM/LeadsHug é uma terceira. Ficou a da linhagem mais nova; a diferença não
   foi lida caso a caso.
4. **Agentes.** O `qa-tester` é o do Resultados, por ser o único com a licença do confronto que o
   `/confrontar` cita. `tech-lead`, `docs-writer` e `implementador` são o modelo genérico de
   `fast_hub_front` (2026-08-07), com `AJUSTE`. As instalações reescreveram esses agentes para o
   produto (de 29 a 101 linhas). O que delas é mecanismo, como a doutrina de subagente medida em
   2026-10-02, não foi separado.
5. **Comandos por produto.** `flow-feature`, `flow-bugfix`, `grill-me` e `vote` existem em 10
   repositórios com 9 ou 10 variantes cada, todas presas à stack e aos agentes do produto. Nenhuma
   serve de base sem reescrever, então ficaram de fora. O `router` e o `security-auditor` também.
6. **`session-end.md`.** Ficou o do orbit. O do Resultados (`4668156`) e o do volux_2 têm passos de
   domínio (auditoria de escopo, artefatos do schema) que podem virar `AJUSTE`.
7. **`TEMPLATE.md`.** O do `orbit_engine_extrator` difere só no exemplo do «Pronto quando». O do
   Resultados/gateway/LeadsHug não documenta o `# comentário` no frontmatter.
8. **Os gates de implementação** (mock × real, incrementos red/yellow/green, um commit `feat` por
   incremento), que o Gabriel pediu para o `/expectativa` e o TEMPLATE em 2026-10-03 (pauta, D1),
   não estão em nenhuma variante do comando ou do TEMPLATE. Vivem só nos prompts das sessões.

## Como verificar

`task kit:test` roda `run.sh`, `escopo.sh` e `camadas.sh` contra esta base, além das suítes da
implantação e do PR. Uma instalação está atualizada quando o blob de cada arquivo de
`framework.json` bate com o dela ou a diferença está escrita como ajuste local.
