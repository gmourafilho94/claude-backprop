# 10. Lacunas conhecidas

Onde o mecanismo ainda não faz o que a documentação promete. Cada item diz a evidência e onde está a
decisão pendente. Isto **não é fila** — a fila é o [`TODO.md`](../../TODO.md); aqui é o que um usuário do
framework precisa saber para não confiar numa trava que não existe.

## Escrita por Bash

**O quê.** Todos os guardrails de conteúdo (escopo da mudança, escopo de dono, fronteira, segredos, docs
pt-BR, camadas…) são `PreToolUse` de `Write|Edit|MultiEdit`. `sed -i`, `tee`, `cat >` e heredoc de
`python3` passam por baixo da camada inteira. Os hooks de `Bash` (guard, inbox-sync) olham o comando, não o
conteúdo do arquivo.

**Evidência.** fasthub_resultados M-0002: `ambiente.ts` tocado fora do escopo por heredoc, nada barrou; o
`qa-tester` editou fichas por Bash a sessão inteira. Na cascata por `claude -p` (2026-08-31), a edição foi
por `sed -i`. O próprio ambiente do Claude Code recomenda Bash para edição mecânica.

**Enquanto não há mecanismo.** Com ficha `em-execucao`, arquivo se edita com Write/Edit; Bash serve para
ler, rodar e commitar. O `git diff` do confronto continua sendo a verificação final. *Guardrail que some
quando se troca de ferramenta para a mesma tarefa é convenção com nome de trava.* (`TODO.md` item 8, `R`.)

## `confrontar.py` isenta os testes do escopo

`declarados = set(testes) | set(artefatos)` sai da lista FORA e também não entra na DENTRO: um teste
declarado e depois **ajustado para o diff passar** não aparece em lista nenhuma do relatório mecânico — o
que o `docs/mudancas/README.md` diz que o confronto existe para impedir. A detecção depende inteiramente do
`qa-tester` ler o diff dos testes. (`TODO.md` item 8, `R`; corrobora o achado do loop 1 do gateway.)

## `testes:` e `artefatos:` com prosa

O parser da ficha lê caminho literal. `testes:` escrito como `arquivo > describe > it`, multilinha, ou
`artefatos:` com prosa viram "ausente" no mecânico. Três ocorrências (gateway M-0001 `R`, painel M-0001
`E`, painel M-0002 `E`). Proposta no item 4: formato único `arquivo > describe > it` e `confrontar.py`
conferindo o `describe`/`it` no arquivo — sem divergir do coletor daqui, que já separa em ` > `.

## A ficha exige o que ela mesma proíbe tocar

O **Como** ou o **Pronto quando** mandam tocar um arquivo que não está em `arquivos:` (`api.yml` em
fasthub_resultados M-0001, `ambiente.ts` na M-0002, `CLAUDE.md` e `tsconfig` no unifast_iam; o
`arquivos:` 10→16 do gateway M-0001). O hook recusaria a correção. É o `E` mais repetido da frota.
Candidato a ajuste: derivar de `artefatos:` e do mapa do `config.json` o que a ficha obriga a tocar, e
recusar a ficha incoerente antes da implementação. Enquanto isso: **confira `arquivos:` contra cada frase do
Como** (o que a M-0003 do fasthub_resultados já faz).

## Assimetria hook × `confrontar.py`

O hook aceita só `arquivos:`; o `confrontar.py` aceita também `testes:` e `artefatos:`. Teste ou artefato
declarado só em `testes:`/`artefatos:` é **bloqueado na escrita** e **aceito no confronto**. Declare-os
também em `arquivos:`. `docs/artifacts/` não está entre os sempre-permitidos.

## O diff do confronto arrasta as fichas seguintes

`expectativa_commit..HEAD` inclui os commits das fichas posteriores quando o confronto é tardio ou em
lote. Gerou uma causa `E` **falsa** no unifast_iam M-0001, corrigida por nota do loop principal com
`git log --diff-filter=A`. Confronte logo depois da implementação.

## Várias fichas `em-execucao` ao mesmo tempo

O hook usa a **união** dos `arquivos:` de todas as fichas ativas — uma ficha abre escopo para a outra.
Duas sessões na mesma working tree agravam isso (caso ADR-0026 × M-0001 no gateway). Proposta: worktree por
loop (`TODO.md` item 7).

## `fora_do_escopo:` é prosa

Nenhum mecanismo lê. Com `arquivos: [src/**]`, o hook não tem como excluir `src/emissor/`. Declare globs
estreitos em `arquivos:` em vez de confiar na exclusão.

## Artefatos só do que a ficha lembrou

`confrontar.py` confere só os `artefatos:` declarados; não deriva nada de `config.json → artefatos`. O
`artifact-reminder` só avisa, e é `PostToolUse`.

## Hooks e subagentes

A doutrina escrita no GUIA §6.1, no README do kit e em vários `CLAUDE.md` diz que **hooks não rodam em
subagente**. Está errada. O `lucida-monorepo` mediu em 2026-08-17/18 que os `PreToolUse` de Bash e de Write
**disparam** em subagente, e em 2026-09-25 que o `PostToolUse` também (`docs/references/subagent-checklist.md`
na origin dele, `a6a41cf`). Desde 2026-10-02 o coletor lê as transcrições dos subagentes: a rodada daquele
dia achou 15 negações dentro de subagente, 4 delas do hook de escopo contra o `qa-tester` no Resultados — que
contorna o hook mudando a ficha para `confrontada` antes de escrever os testes de confronto (M-0010, M-0012).
E o guia §3.4 mediu que, numa sessão que trabalha num repositório irmão, os hooks da **raiz** rodam no lugar
errado. A correção do texto e do hook de escopo está na pauta da manutenção 1 (C2). A prática não muda:
**continuar colando as regras no prompt de toda delegação** — o hook pega padrão, não escopo nem idioma.

## O `/session-end` trava por prosa

Não existe hook `Stop` ou `SessionEnd` no framework. "DIVERGE sem explicação escrita não fecha sessão" é
texto do comando — funciona porque o modelo segue, e o coletor observa se seguiu.

## O canal reverso e o conflito

Não há forma definida de **aceitar um `conflito:`** no inbox: no loop 2 o modelo inventou a saída
(estado → pendente → propagate → em-andamento). A ficha que espera veredito do núcleo não tem
`bloqueada_por:`. Decisão pendente, `TODO.md` item 7.

## `claude -p` sem *trust*

Numa sessão `claude -p` em diretório sem *trust*, o `allowlist` do projeto é ignorado e o classificador do
modo auto decide cada comando; os hooks rodam. Pré-requisito da cascata automática (`TODO.md` item 6).

Com *trust*, dois limites medidos em 2026-09-29, e a forma de contorná-los está no
[capítulo 6](06-multi-repo.md), «A cascata»:
- **A allowlist não libera Write/Edit.** Sem `--permission-mode acceptEdits`, nenhuma edição passa.
- **O `-p` encerra tarefas de fundo aos 600 s.** Um subagente em fundo morre no meio.
- **O `-p` recusa variável de ambiente posta no comando** (`env VAR=x …`, `export`, `VAR=x task …`),
  medido em 2026-11-09 (M-0240 do Resultados). Um teste que precisa reproduzir uma variável do ambiente
  tem que simulá-la dentro do próprio teste.

## Duas sessões do orchestrator no mesmo banco

**O quê.** O `fasthub_resultados` e o worktree `fasthub_resultados-metriczz` dividem o compose e o banco.
Em 2026-11-09, duas sessões daqui disparavam fichas nos dois ao mesmo tempo, e um e2e inteiro de um com
o e2e de arquivo do outro mistura dados.

**O que funcionou.** Os números de ficha foram reservados por faixa (o worktree a partir da M-0232, o
`stage` com M-0240 a M-0242), avisando pelo `SendMessage`. O prompt do disparo manda esperar um arquivo
de trava (`until [ -f <scratchpad>/e2e-livre ]; do sleep 60; done`) antes de qualquer e2e, e a sessão
dona do e2e inteiro cria o arquivo quando termina. O SHA para o merge vai pelo `SendMessage`. O push de
um branch em que outra sessão está commitando sai por SHA (`git push origin <sha>:stage`), e não pelo
HEAD.

**Enquanto não há mecanismo.** É combinado entre sessões, sem trava no repositório alvo. Candidato:
uma `task e2e` que tome um lock do banco.

## Worktree parado guarda trabalho que ninguém vê

**O quê.** O lucida chegou a 21 worktrees em 2026-11-12. Dezesseis eram de PRs já mesclados. O que
estava parado só existia nesta máquina e nenhuma outra sessão via:
- o rascunho de um ADR do KC, nove dias sem commit;
- uma auditoria de 13/10 que não estava no git;
- um stash de 01/10.

O ADR tinha sido escrito como 0027, e nesse meio-tempo outro PR mesclou um ADR-0027: um rascunho em
worktree, sem push, não reserva número.

**O que funcionou.** O levantamento passou por cada worktree, com quatro verificações:
- o estado do PR do branch;
- `git status --porcelain`;
- `git rev-list @{u}..HEAD`;
- para as sobras, a comparação com o branch do PR que as levou (`git diff <branch> -- <arquivo>`,
  `git cherry`).

Assim sobrou só o que era de fato inédito, e isso foi para um PR único (lucida #387). Depois foram
removidos os worktrees, o branch e o stash. Duas sobras eram cópia de um PR (uma versão anterior ao
rebase), e uma nota do stash já tinha virado runbook por outro caminho.

**Enquanto não há mecanismo.** No fim da sessão, trabalho local que vale vira commit e push num branch
ou num PR de rascunho. Worktree de PR mesclado sai na limpeza seguinte. Candidato: o
`task rodada:capturar` listar os worktrees do repositório alvo, com o estado do PR e o que não subiu.

## Comando com `allowed-tools` no `-p`

No lucida, de 2026-10-19 a 2026-10-21, o `/contract-new`, o `/grill-me`, o `/flow-bugfix` e o
`/flow-feature` voltaram `is_error: true` com o texto «Execute skill: <nome>» em todo disparo. A sessão
seguiu o `.md` do comando à mão. A sonda de 2026-10-21 (Claude Code 2.1.305, dois comandos mínimos num
repositório vazio) mediu a causa:

| Comando | `--permission-mode acceptEdits` | `+ --allowedTools Skill` |
|---|---|---|
| sem `allowed-tools` no frontmatter | roda | roda |
| com `allowed-tools` | negado (`permission_denials`), «Execute skill: <nome>» | roda |

O `allowed-tools` do comando faz o Skill pedir permissão. No `-p`, não há quem aprove, e o texto do erro é
o título do pedido de permissão. Também passa com `--allowedTools 'Skill(<nome>)'`. A correção está no
disparo do [capítulo 6](06-multi-repo.md), «A cascata». Na sessão interativa, o mesmo comando pede
aprovação uma vez.

## `check-secrets` não vê credencial devolvida por `return`

Só pega atribuição `NOME = "valor"`. O `configs.py` do `unifast_databricks` tinha e-mail e senha num
`except` e nenhum hook viu. A busca por AST existe como teste lá e precisa virar hook (`TODO.md` item 4).

## `check-camadas` usa a primeira regra que casa

As regras não se somam. No `unifast_iam`, uma quarta regra ficou morta para três pastas, e o `process_env`
teve de ser repetido em cada regra para contornar. Ordene as regras do mais específico ao mais geral.

## Implantação: o que ainda falta

A lacuna de 2026-09-24 ("seguro por acaso, cego por desenho") tem mecanismo desde 2026-09-28: o
[capítulo 11](11-implantacao.md). O que ainda falta:
- **A frota:** só o fasthub_resultados opera stage pelo agente; os outros entram em ondas
  ([`implantacao-frota.md`](../acompanhamento/implantacao-frota.md)). Até lá, neles, o bloqueio do Railway
  depende do config de cada um.
- **O CD não está nos comandos do loop** — o `/session-end` não sabe implantar; pede-se à sessão.
- **Entre produtos, o limite é o lock-in** (código), não a credencial: o projeto do Railway é compartilhado.
- **O rollback não atravessa migração**, e o coletor não lê o `registro.jsonl`.

## Uma sessão escreve em outro repositório

**O quê.** "Uma sessão por repositório" é regra escrita, sem trava. Os hooks de um repositório julgam
escrita pelo caminho relativo à raiz dele; escrita em `../outro-repo` não é julgada pelos hooks do outro.

**Evidência.** Em 2026-09-28, oito arquivos do `unifast_iam` (`env.yml`, runbook, realm do Keycloak…)
ficaram modificados por uma sessão do fasthub_resultados — o `TODO.md` do IAM registra que "o dono delas é
aquela sessão". E a captura do Resultados (`08dc235`) registra o loop rodando **do orchestrator** sem os
guardrails do repositório alvo.

**Enquanto não há mecanismo.** Pedir a cada sessão que trabalhe só no próprio repositório; conferir a
árvore dos outros antes de instalar ou fechar. Candidato a hook: recusar escrita fora de
`CLAUDE_PROJECT_DIR` que não seja caminho sintético.

## Lacunas do próprio kit

- Não há manifesto nem versão (`.claude/framework.json`): não dá para saber que versão um repositório tem.
- `verificar.py` não exige `check-inbox-sync.py`, embora o kit o instale e ligue.
- Não traz comandos, skills, `PostToolUse`, `autoMode`, CI nem o loop (capítulo [7](07-instalacao-e-kit.md)).
- O placeholder `{{SLUG}}` é gerado e não usado.
- **O `expectativa_commit:` com comentário dá DIVERGE falso.** O `TEMPLATE.md` das fichas traz um
  comentário na própria linha (`expectativa_commit:   # o hash do commit…`). A `campo()` de
  `check_escopo_lib.py`, idêntica nos 9 repositórios do loop, devolve o resto da linha inteiro. Se
  quem preenche o hash mantém o comentário, o `git diff <hash # …>..HEAD` falha calado, e o
  `task confrontar` relata «0 arquivo(s)» e artefatos «parados». Medido na M-0001 do
  `crm-pdca-azcon` (2026-10-05), que tirou o comentário da ficha e do próprio `TEMPLATE.md`; a cópia
  de lá deixou de ser idêntica à da frota. O Resultados nunca caiu nisso, porque as sessões dele
  reescreviam a linha inteira. Correção do kit: a `campo()` corta o `#` (e o `TEMPLATE` leva o
  comentário na linha de cima).
  **Segunda ocorrência, agora no `arquivos:` (2026-11-09, M-0020 do `unifast_iam`):** a ficha nasceu com
  `arquivos: []   # preenchido depois do gate`. O `task confrontar` não leu a lista preenchida depois, e um
  arquivo da ficha (o contrato) ficou fora da conferência sem aviso. A sessão de lá tirou o comentário
  da ficha. É a mesma `campo()`, e a mesma correção vale para todo campo da ficha.
