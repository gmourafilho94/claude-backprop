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
subagente**. O `lucida-monorepo` mediu em 2026-08-17/18 que os `PreToolUse` de Bash e de Write **disparam**
em subagente; `PostToolUse` não foi medido. E o guia §3.4 mediu que, numa sessão que trabalha num
repositório irmão, os hooks da **raiz** rodam no lugar errado. Posição atual: re-medir no kit antes de
reescrever a doutrina, e **continuar colando as regras no prompt de toda delegação**.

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

## `check-secrets` não vê credencial devolvida por `return`

Só pega atribuição `NOME = "valor"`. O `configs.py` do `unifast_databricks` tinha e-mail e senha num
`except` e nenhum hook viu. A busca por AST existe como teste lá e precisa virar hook (`TODO.md` item 4).

## `check-camadas` usa a primeira regra que casa

As regras não se somam. No `unifast_iam`, uma quarta regra ficou morta para três pastas, e o `process_env`
teve de ser repetido em cada regra para contornar. Ordene as regras do mais específico ao mais geral.

## Implantação: seguro por acaso, cego por desenho

Nenhum repositório implanta por CI, e o agente não vê o provedor: escreve o runbook e o Gabriel executa.
Nos três repositórios de código do FastHub (gateway, painel, processador) não há padrão `railway` nem no
guard nem no `deny` — hoje é seguro só porque o CLI não está instalado. O gateway, o Resultados, o IAM,
o jira e o databricks não têm CI. Proposta em [0004](../desenho/0004-implantacao-declarada-com-autonomia-por-ambiente.md).

## Lacunas do próprio kit

- Não há manifesto nem versão (`.claude/framework.json`): não dá para saber que versão um repositório tem.
- `verificar.py` não exige `check-inbox-sync.py`, embora o kit o instale e ligue.
- Não traz comandos, skills, `PostToolUse`, `autoMode`, CI nem o loop (capítulo [7](07-instalacao-e-kit.md)).
- O placeholder `{{SLUG}}` é gerado e não usado.
