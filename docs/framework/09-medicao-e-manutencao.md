# 9. Medição e manutenção — como o framework aprende

O loop da mudança (capítulo [5](05-loop-da-mudanca.md)) é o *forward pass*: corrige **código**. O que
ajusta o **framework** é outro tempo, mais lento, com pessoa no meio.

| Rede | Framework |
|---|---|
| forward pass | pedido → expectativa → implementação → diff |
| função de perda | o confronto: expectativa × diff |
| gradiente | a lista do DIVERGE, item a item |
| roteamento do erro | a **causa** de cada item (`E`/`I`/`R`/`D`/`?`), com evidência |
| pesos | código (a cada loop) **e** agentes/skills/hooks (na manutenção) |
| taxa de aprendizado | só muda o que se **repete**: uma ocorrência é ruído, duas é sinal |

## A coleta é mecânica, o debate é humano

Tudo aqui é **leitura** dos outros repositórios (regra 4 deste repositório).

| Comando | O que faz |
|---|---|
| `task rodada:capturar -- ~/repositories/<repo> [M-NNNN] [--desde AAAA-MM-DD] [--dry-run]` | Lê a ficha, o git (tocados desde `expectativa_commit` × `arquivos:`), os inboxes, as revisões de PR em `.claude/reviews/` e a transcrição da sessão (`~/.claude/projects/<repo>/*.jsonl`: comandos, subagentes, hooks que negaram — também dentro dos subagentes —, mensagens do usuário) e faz append em [`rodadas.csv`](../acompanhamento/rodadas.csv). Idempotente |
| `task rodada:frota` | O mesmo para todo repositório com `docs/mudancas/`, `docs/inbox/` ou `.claude/reviews/`. Feito para o cron a cada 30 min, que pega o estado intermediário que o `git log` depois não devolve — e a transcrição, que o Claude Code apaga |
| `task rodada:ver [-- M-NNNN \| repo]` | Resume por mudança × resultado × causa, as sessões sem ficha, os hooks que negaram por repositório, e lista o que está aberto para debater |
| `task rodada:test` | Testa o coletor contra repositório e transcrição sintéticos |

O `rodadas.csv` tem uma linha por evento: `data, rodada, repo, mudanca, contrato, etapa, evento,
esperado_pelo_desenho, observado, resultado, causa_proposta, evidencia, fonte, nota`.

- **`fonte`** separa `observado` (git, ficha, transcrição) de `relato` (o que o modelo escreveu). O
  `## Confronto` e a `causa:` são relato — e são lidos como relato.
- **`resultado`**: `conforme`, `sinal`, `lacuna`, `lacuna?`, `pendente` e `medida` (um número guardado
  para comparação, que não vai à lista do que debater).
- **Só o mecânico ganha `causa_proposta` automática**: fora do escopo → `I`; teste declarado ausente → `E`;
  artefato parado → `R`. O resto sai vazio — é pessoa quem preenche. As letras que o `qa-tester` escreveu
  no `## Confronto` entram na linha do veredito, como relato; o parser aceita os formatos que ele usa de
  fato (bullet, negrito, «Causa: …», «Item N: …», entre parênteses), com caso de cada um na suíte.
- **Cada evento da transcrição vai para uma ficha só**: a janela da ficha vai do nascimento dela ao commit
  que a fecha, e um subagente que cita `M-NNNN` vai para essa ficha. Uma sessão conduz várias fichas — o
  Resultados fez da M-0014 à M-0021 numa só —, e até 2026-10-02 a sessão inteira era pendurada em cada
  ficha do dia. O que cai fora de toda janela vira `sessao:<id>`, com um resumo (`medida`) da sessão
  encerrada: comandos do repositório, subagentes, hooks que negaram.
- **O loop por PR** (o `lucida-monorepo`, que não tem ficha): cada `.claude/reviews/pr-<n>.json` do
  `/review-pr` vira `PR-<n>` — veredito, severidades e rodadas postadas, como relato; e o merge, observado
  no git. O PR mergeado com a última revisão daqui em `request_changes` é `sinal`.
- **A transcrição some.** O Claude Code apaga as sessões depois de `cleanupPeriodDays` (30 dias por
  padrão): a expectativa do gateway e do painel, de agosto, já sai com 0 min. Só o coletor rodando
  enquanto ela existe a guarda.
- **O tempo do loop** ([desenho 0008](../desenho/0008-o-tempo-do-loop-e-medido.md)): cada ficha
  fechada ganha uma linha `resultado=medida`, com o total em minutos e duas parciais. A expectativa conta
  do começo do subagente que escreveu a ficha até o commit dela, com a espera no gate; a execução conta
  desse commit ao commit que fecha a ficha. É tempo de relógio. O comparativo se define com amostra, e
  até lá a medida não é achado.

A sessão de manutenção lê `task rodada:ver` e discute **só os achados** — como estão os repositórios e o
produto —, não a coleta.

## A sessão de manutenção — o passo de atualização

1. Lê todos os `## Confronto` desde a sessão anterior.
2. **A pessoa confirma ou reclassifica** cada causa proposta pelo `qa-tester`, às cegas quando possível.
3. Agrega por causa e procura **repetição**.
4. Só mexe onde a mesma causa se repete: `E` → `qa-tester`/TEMPLATE; `I` → o agente implementador ou uma
   skill; `R` → hook ou regra em `.claude/**`; `D` → ADR pelo `tech-lead`.
5. **Todo ajuste em hook leva caso novo na suíte.**
6. Registra a sessão na tabela de manutenção do acompanhamento.

### As salvaguardas contra classificação inventada

1. **Sem evidência, sem causa** — vira `?`.
2. **`?` é resposta válida** — forçar categoria inventa.
3. **Proposta × confirmação** — o `qa-tester` propõe, pessoa confirma. A rede não ajusta os próprios pesos
   sem revisão.
4. **Medir o desacordo** — taxa de reclassificação alta é rubrica ruim, não modelo ruim.

Uma armadilha já observada: no `/session-end` do painel (2026-08-28), o modelo editou o `TEMPLATE.md` e o
`inbox/README.md` para normalizar o próprio contorno de um conflito — **ajuste de peso dentro do loop**.
Mudança em TEMPLATE, comando, agente ou hook que nasce de um loop vem para cá como proposta, não entra lá.

### Estado

**Adiada** por decisão de 2026-08-31: dois loops não bastam para decidir nada sobre a forma de trabalhar.
A primeira manutenção acontece depois de uma amostra de ~10 loops. Até lá: loops completos, coleta pelo
cron, e **nenhum peso do framework muda**. As entradas acumuladas estão no item 8 do [`TODO.md`](../../TODO.md).

## As métricas que decidem se o desenho fica

- **Divergências por mudança** caindo ao longo das manutenções → o framework aprende.
- **Taxa de reclassificação da causa** alta → a rubrica está ruim; mudar a rubrica.
- **`?` dominando** → a evidência exigida é cara demais, ou o confronto está cedo demais.
- **Fichas sem `## Confronto`** → o ritual não pegou; olhar o `/session-end`, não o desenho.

## O ritmo semanal (GUIA §8)

| Sessão | Modelo | O que faz |
|---|---|---|
| **Plan** | Opus | Contratos, ADRs, `/grill-me`, `/vote` — nenhum código |
| **Exec** | Sonnet | Fase a fase, com `/expectativa` e `/confrontar` |
| **Maintenance** | Opus | Cobertura, `/flow-tenant-audit`, docs, artefatos, fechar o `TODO.md` — e, com o desenho 0001, a leitura dos confrontos |

## O `task doctor` — planejado

Item 5 do `TODO.md`: rodar `verificar.py` contra todos os repositórios e imprimir a matriz da auditoria de
2026-08-19 (peças, versão do kit, `defaultMode` versionado, allow curinga, hook sem teste, `local.json`
inchado, artefato atrasado, kanban parado, `TODO.md` × último commit) mais os contadores do backpropagation.
Depende do manifesto `.claude/framework.json`, que ainda não existe.
