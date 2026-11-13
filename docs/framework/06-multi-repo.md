# 6. Multi-repositório — núcleo, follower, stack

Quando um produto vive em vários repositórios (o FastHub: núcleo, painel, processador, stack), o framework
acrescenta um protocolo entre eles. Fontes: `gateway_unifast/docs/guides/framework-e-loop-multi-repo.md`,
`gateway_unifast/docs/adr/0022-*.md` (e a emenda de 2026-08-14), `gateway_unifast/docs/contracts/README.md`,
`fasthub-stack/scripts/propagar.py` e os papéis do [desenho 0001](../desenho/0001-backpropagation-do-framework.md).

## Papéis

São papéis, não repositórios — um monorepo pode ser os dois.

| Papel | Quem, no FastHub | Possui | Não faz |
|---|---|---|---|
| **Núcleo** (core do desenho) | `gateway_unifast` | ADRs, contratos, artefatos (`api.yml`, `queue.yml`, `schema.yml`), o roadmap | escrever em outro repositório |
| **Follower** (consumidor) | `fast_hub_front` (consome `api.yml`), `fast_api_data_processor` (`queue.yml` + `schema.yml`) | o próprio código e as próprias fichas | decidir contrato |
| **Stack** (orquestrador da execução) | `fasthub-stack` | **nada** — *"não é dono de código nem de contrato… não commita por ninguém"* | é por isso que é seguro acioná-lo |

- **Follower é quem recebe inbox; núcleo é quem escreve o contrato que os outros consomem.**
- **Loop ≠ tarefa.** Loop = uma sessão, num repositório, para uma fase. Tarefa = o contrato inteiro (N
  fases × M lados), que termina quando todos os lados estão `entregue`.
- **Toda fase tem dono `agente@repo`.** Responsabilidade é direcional; a cascata lê daqui quem acorda.

Por que tudo nasce no núcleo (guia §4): só ele tem `docs/contracts/`, os artefatos como fonte, os ADRs
estruturais, a regra 19 e o roadmap.

## Uma sessão por repositório

Achado do guia §3.4: esperava-se que, trabalhando num repositório irmão a partir da sessão de outro, os
hooks do irmão não rodassem. O medido foi o contrário e pior: *"os hooks da raiz continuam rodando em todo
Write/Edit, inclusive fora da raiz — e podem bloquear trabalho legítimo do outro repositório."* A malha de
guardrails da sessão-mãe fica ligada no lugar errado, e a certa fica desligada. Conclusão: **uma sessão por
repositório**, e cascata por `claude -p` no diretório do follower — nunca por subagente da sessão do núcleo.

## Contratos — `docs/contracts/` (no núcleo)

Kanban por pasta:

```
rascunhos/ ──► aprovados/ ──► em-andamento/ ──► concluidos/
   (tech-lead,     (destrava os        (algum lado         (todos os lados
    /grill-me)      consumidores)       começou)            entregues, ou aposentado)
```

**Quem move é o Gabriel; nenhum agente move arquivo entre pastas.** Contrato morto vai para `concluidos/`
com três marcas: `**Status:** **aposentado**`, o porquê, e o que sobreviveu.

Frontmatter (ADR-0022): `slug`, `estado: rascunho|aprovado|em-andamento|concluido`, `adr: ["NNNN"]` (entre
aspas, senão o YAML lê octal), `artefatos: []`, `depende_de_contrato: []`, `lados: [{repo, dono, entrega,
depende_de}]`.

Corpo: Problema · Fora do escopo · Fases (Produz / Consome / Critério, com `Fase N — <agente@repo> (dono)`)
· Modelo de dados · API (`min_role`) · Isolamento por tenant · Migração · Definição de pronto.

## Inbox — o sinal que chega ao follower

`task contracts:propagate` (no stack) lê os contratos em `aprovados/` e `em-andamento/` (rascunho nunca
propaga; contrato sem `lados` é pulado com motivo) e gera, em cada consumidor, `docs/inbox/<slug>.md`:

```yaml
origem: gateway_unifast
contrato: <slug>
propagado_em: <data>
estado: pendente            # o ÚNICO campo editado à mão: pendente → em-andamento → entregue
dono: <agente@repo>
depende_de: …
depende_de_contrato: …
artefatos:
  api.yml: sha256:<hex>
conflito: {detectado_em: …} # só quando o artefato mudou com o inbox em andamento
```

- **O sha256 do artefato é a trava.** `check-inbox-sync.py` bloqueia commit no consumidor se o artefato
  local diverge do registrado.
- Inbox `em-andamento` nunca tem o sha reescrito em silêncio: o propagador escreve `conflito:`, mantém o
  hash antigo e sai com erro. **`entregue` é terminal.**
- Quando todos os lados estão `entregue`, o contrato vai para `concluidos/`.

**O inbox reverso** (`gateway_unifast/docs/inbox/`, desde 2026-08-25): a mão contrária — o follower
propõe ao núcleo, à mão, com `proposta`, `contrato`, `estado: aguardando-veredito`, `de`, `para`, `data`,
`urgencia`. O núcleo aceita, aceita em parte ou recusa, e move para `resolvidos/`. É por aqui que a vontade
de produto, que nasce no painel, entra no núcleo — o núcleo nunca origina produto (item 7 do `TODO.md`).

## Avisos — impacto sem pedido

`docs/avisos/` (escrito só pelo `impact-notifier`) informa outro repositório de uma consequência **sem
pedir entrega** e sem `estado:`. Frontmatter: `slug`, `origem`, `vigencia: aceito|proposto`,
`afeta: [{repo, consequencia, exige_acao: false}]`, `onde_ler` (com seção). `task avisos:validate` confere
as chaves, os caminhos e que `exige_acao` é `false`; `task avisos:propagate` (stack) espalha.

A emenda de 2026-08-14 ao ADR-0022 nomeia as **quatro pernas**: contrato, estado da entrega, aviso e
pedido.

## O loop canônico (guia §5.4)

```
 0  /route
 1  tech-lead: rascunho → /grill-me → aprovados/         [PARADA: destrava os consumidores]
 2  /flow-feature (no núcleo)
 3  task artifacts:all + validate
 4  /session-end
 5  STACK: task contracts:propagate
 6a/6b  painel / processador: leem o inbox → implementam (cada um com /expectativa e /confrontar)
        → estado: entregue                                (em paralelo)
 7  cada repositório commita o seu
 8  STACK: task up
 9  task artifacts:check
10  todos os lados entregue → concluidos/
```

## A cascata — hoje à mão

**Cascata é por artefato, não por edição**: o núcleo muda o artefato e aprova o contrato; o follower reage
com os próprios agentes e guardrails, em sessão própria. Hoje isso é feito à mão — o orchestrator dispara
`claude -p` no diretório de cada follower, e a pessoa aprova nos pontos de parada (loops 3 e 4, 2026-08-31).

Achados desse modo (item 6 do `TODO.md`): na sessão `-p` os hooks **rodam**, mas sem *trust* do diretório
o `allowlist` é ignorado e o classificador do modo auto decide cada comando. Antes de automatizar
(`task cascata`, `task fila`): *trust* por repositório, sonda de hook no início de cada disparo, e
verificação do que foi escrito por Bash.

**Como se conduz hoje.** Em 2026-09-29 o orchestrator conduziu três fichas do `fasthub_resultados`
(M-0010 a M-0012), da expectativa ao fechamento, numa só sessão `-p` retomada a cada gate. É a forma
que o Gabriel definiu: **uma sessão daqui por repositório, que aciona o loop dele e recebe o resultado**.

```sh
cd ~/repositories/<repo> && CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 \
  claude -p "$(cat disparo.md)" [--resume <session_id>] \
  --permission-mode acceptEdits --allowedTools Skill --output-format json > resultado.json
```

- **O diretório precisa de *trust*** (`hasTrustDialogAccepted` em `~/.claude.json`), para a
  allowlist do repositório valer.
- **`--permission-mode acceptEdits`:** a allowlist dos repositórios libera `task` e `git`, mas não
  Write/Edit, e sem terminal não há quem aprove. As edições passam depois dos hooks de escrita do
  repositório; o resto fica na allowlist e no `deny`.
- **`--allowedTools Skill`:** comando do repositório que declara `allowed-tools` no frontmatter pede
  permissão para rodar como Skill, e no `-p` a permissão é negada. O erro devolvido é só
  «Execute skill: <nome>». Sem a flag, a sessão segue o `.md` do comando à mão, e nada garante que
  siga. Medido por sonda em 2026-10-21 (capítulo 10, «Comando com `allowed-tools` no `-p`»).
- **`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` e subagentes em primeiro plano.** O `claude -p` encerra
  tarefa de fundo aos 600 s. Um `qa-tester` lançado em fundo foi cortado no meio da expectativa.
- **`--output-format json`** devolve o `session_id`, e o `--resume` dele continua a mesma sessão no
  gate seguinte.
- **O disparo diz onde parar:** no gate, sem commitar a expectativa. O relato volta ao orchestrator, a
  pessoa decide, e a retomada leva a resposta literal.
- **A sonda de hook** vai no primeiro disparo: um `git push --dry-run origin main` recusado pelo guard.
- **Depois de cada disparo, o orchestrator lê o `git log` e o `git status`.** Um subagente ainda
  escreveu um arquivo por heredoc.
- **O vigia acha a transcrição pelo prompt: `touch` nele logo antes do disparo.** O vigia
  (`scripts/vigia_do_disparo.py`) procura o `.jsonl` mais novo que o arquivo do prompt. No Resultados
  (2026-10-22), o prompt foi escrito antes de a sessão anterior terminar, e o vigia seguiu a
  transcrição velha.
- **Esperar em fundo pela notificação da ferramenta ou por um `until` curto, nunca por
  `tail --pid=<o próprio PID>`.** Esse comando só termina com o próprio processo; na M-0103 do
  Resultados, a sessão perdeu ~10 min até o tempo limite. Os prompts de disparo proíbem.
- **O `-p` não traz arquivo de fora do repositório.** No `crm-pdca-azcon` (2026-10-05), copiar o
  desenho baixado no scratchpad do orchestrator foi recusado duas vezes: com o `cp` exato em
  `--allowedTools`, e de novo com `--add-dir` na pasta. O `ls` e o `Read` passaram, mas o `cp` de
  fora continua pedindo aprovação manual, e o `-p` não tem quem aprove. A sessão não contornou, e
  foi o certo. Saída: o Gabriel autorizou o orchestrator a copiar, e a cópia foi conferida por
  `diff -r` antes do commit lá. Artefato externo (desenho, contrato de terceiro) chega por cópia
  daqui com autorização, ou pelo terminal do Gabriel.
- **O `-p` não lê artifact do claude.ai.** No `crm-pdca-azcon` (ADR-0024, 2026-11-11), a sessão tentou
  abrir a pauta citada no prompt, e a leitura foi recusada por permissão. A sessão seguiu só com o que o
  prompt dizia, e foi o certo. Saída: quem lê a pauta é o orchestrator (`ArtifactData list` na coleção das
  respostas), e o disparo leva as respostas literais e as recomendações. O link vai só como referência.
- **A sonda mais barata, num repositório sem remote:** `cat .env`, recusado pelo guard (desenho 0007).
- **Disparos em paralelo: quem espera é um comando à parte.** No lucida (outubro de 2026), um comando em
  fundo que lançava cinco sessões com `&` voltou na hora, e a notificação de fim chegou antes de
  qualquer sessão terminar. Saída: cada sessão escreve uma linha de fim num log, e um segundo comando
  em fundo espera em laço até o log ter todas.
- **Push e PR, cada um no seu comando.** Um só comando que escrevia arquivo local e depois fazia
  `git push` e `gh pr create` foi recusado pelo classificador do modo auto. Separados, os três
  passaram: o arquivo pelo Write, o push num comando e o PR em outro.

## O que ainda não existe

- `task fila` — a visão contrato × lado × fase × estado × confronto, gerada, nunca editada.
- `task cascata SLUG=` — propagar e disparar `claude -p` por follower com inbox pendente, em branch (ou
  worktree) `contrato/<slug>`, nunca push.
- Aceite formal de `conflito:` (candidato: `task contracts:aceitar <slug>`).
- `bloqueada_por:` na ficha que espera veredito do núcleo.
