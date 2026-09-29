# 1. Princípios

As regras numeradas de cada `CLAUDE.md` mudam de repositório para repositório. Estes princípios não —
são eles que decidem quando uma regra não cobre o caso.

## Os três princípios

Fonte: `gateway_unifast/CLAUDE.md`, seção "Como trabalhamos". Todo repositório da frota os herda
("Os três princípios do núcleo valem aqui").

1. **O framework é a salvaguarda de que o código condiz com o desenho.** Hooks bloqueantes, testes, piso
   de cobertura e artefatos YAML existem para garantir que o que se constrói é o que os ADRs, PRDs e
   `docs/artifacts/` desenham — não para vigiar cada passo.
2. **Permissão é concedida para o loop rodar — inclusive nos ambientes que o artefato declara como do
   loop.** O `allow` cobre o ciclo inteiro (inspecionar, testar, commitar, publicar fora da `main` e
   implantar em stage); os pontos vitais — a `main`, produção, segredo, escopo de tenant, destruição de
   máquina — ficam no `deny`, nos hooks **e no escopo da credencial**, que rodam antes de qualquer comando
   permitido. *Pedir permissão passo a passo não é salvaguarda; o que o agente não consegue fazer é.*
   (Texto de 2026-09-28, [desenho 0004](../desenho/0004-implantacao-declarada-com-autonomia-por-ambiente.md);
   o original, do gateway, parava no "hook é".)
3. **Pergunta ao usuário = decisão de arquitetura ou de produto.** O resto roda no loop e é reportado ao
   final, TODO a TODO — comunicar a conclusão, não pedir licença no meio.

## Regra escrita = regra seguida

> Se o Claude quebrou uma regra, não é falha dele — é lacuna aqui ou ausência de hook bloqueante.

É a última linha de todo `CLAUDE.md` da frota. O guia glosa: *comportamento errado é bug de configuração,
não de modelo*. Daí a pergunta de todo incidente: **qual regra faltou, ou qual regra existia só em prosa?**

A auditoria de 2026-08-19 mediu o corolário: **onde há hook, a regra sobrevive; onde há só prosa, ela
apodrece.** O GUIA §1 diz de outro jeito: *"LLM aprende do contexto, não da regra… Disciplina humana não
resolve isso — guardrail resolve."*

## O guardrail informa, não só prende

- **Toda mensagem de bloqueio termina em "Como corrigir:".** *"Hook que só diz 'não' faz o modelo tentar de
  novo do mesmo jeito"* (`_hooklib.py`). O `exit 2` devolve o stderr ao modelo, que corrige e segue.
- **Guardrail sem válvula de escape vira guardrail desligado.** Hooks de conteúdo aceitam um comentário de
  isenção com motivo (`// tenant-scope-exempt: <motivo>`, `fronteira-exempt:`, `camadas-exempt:`). Os
  que protegem o irreversível (push, reset, destruição) **não têm escape**.
- **O hook julga o que está entrando, não a dívida antiga** (`added_text()`): só o texto novo da escrita é
  analisado.
- *"Hook que impede escrever doc é hook que alguém desliga — levando os outros sete junto."* Por isso o
  hook de docs pt-BR **só avisa**. O guia chama isso de "a filosofia inteira em uma frase".
- *"Nenhum hook precisou ser desligado — se precisou, a regra estava errada, e você corrigiu a regra"*
  (GUIA §10).

## Começar pequeno, crescer por evidência

- O Matria chegou a 133 skills em 38 dias; o framework começa com 4. *"Começar com 4 muito boas > 40
  medianas."* *"O framework do Matria é resultado de 38 dias de uso, não o ponto de partida dele… cada
  artefato que existe é um artefato que você mantém"* (GUIA §2).
- *"Se um artefato não foi lido por ninguém em 30 dias, delete. Inventário grande sem uso é dívida, não
  patrimônio"* (GUIA §10).
- **Regra por incidente é overfitting.** O framework só muda onde a mesma causa **se repete**: uma
  ocorrência é ruído, duas é sinal (desenho [0001](../desenho/0001-backpropagation-do-framework.md);
  capítulo [9](09-medicao-e-manutencao.md)).

## Memória no repositório, não fora dele

- **Leia `docs/` antes de investigar; escreva em `docs/` depois de aprender. Se você gastou mais de 2 tool
  calls descobrindo algo, isso vira doc** (regra 13 do núcleo).
- A memória do projeto é `docs/` + `TODO.md` versionados — *"o que envelhece aparece no diff"* (GUIA §6.6).
- `CLAUDE.md` é **índice**, não conteúdo.

## Modelo certo para a tarefa

*"Opus onde a decisão é ambígua e o erro é caro de reverter; Sonnet onde o padrão está estabelecido…;
Haiku onde a tarefa é lookup… é obrigação, não sugestão"* (GUIA §3). O modelo é declarado no frontmatter
de cada agente.

## Pedido primeiro, contexto depois

Escopo explícito no pedido; `;` separa tarefas (GUIA §6.5). O `router` usa exatamente isso para dividir.

## O meta-trabalho não se delega

`.claude/**` é trabalho do **loop principal**, nunca de subagente: quem edita um guardrail precisa estar
sob os guardrails. (Sobre se os hooks rodam em subagente, ver [Lacunas](10-lacunas-conhecidas.md) — a
doutrina escrita e a medição divergem; por isso as regras continuam coladas no prompt de toda delegação.)

## Separar tempo de pensar de tempo de digitar

O ritmo semanal do GUIA §8: **Plan** (Opus — contratos, ADRs, `/grill-me`, `/vote`, nenhum código),
**Exec** (Sonnet — fase a fase), **Maintenance** (Opus — cobertura, auditoria, docs, artefatos, fechar o
`TODO.md`).

## O que se protege é o valor do segredo

O agente pode gerar, gravar e referenciar segredo; o que ele nunca faz é **ver o valor** — nem no comando,
nem na saída, nem no registro, nem lendo `.env` ([0006](../desenho/0006-o-valor-do-segredo-nunca-passa-pelo-agente.md),
[0007](../desenho/0007-a-base-do-guard-vale-em-todo-repositorio.md)). Segredo que só o usuário ou um
terceiro tem continua com o dono.

## Aprender pela diferença

O princípio mais novo, do desenho 0001: o framework ajusta os próprios "pesos" (agentes, skills, hooks)
pela diferença entre **o que se esperava** e **o que o diff fez**, com a causa de cada divergência
atribuída com evidência e confirmada por pessoa. O loop de cada mudança corrige **código**; a sessão de
manutenção corrige o **framework**. Capítulos [5](05-loop-da-mudanca.md) e [9](09-medicao-e-manutencao.md).
