# 0001 — O framework aprende por backpropagation: expectativa → diff → causa → ajuste

- **Status:** aceito — 2026-08-25
- **Decisores:** Gabriel (desenho) · loop principal (registro)
- **Aplicado em:** gateway_unifast, fast_hub_front, fast_api_data_processor, LeadsHug (commits de
  2026-08-24/25); acompanhamento em [`../acompanhamento/fasthub-e-leadshug.md`](../acompanhamento/fasthub-e-leadshug.md)

## Contexto

A auditoria da frota (2026-08-19) mostrou um framework forte em **restrição** (hooks, deny, testes —
onde há hook a regra sobrevive) e fraco em **intenção**: nada verificava se o diff fez o que foi
pedido, e só isso. As evidências: código entregue com inbox `pendente`, hotfix sem auditor, fluxo
paralelo por PR, seções "Commits — preencher ao concluir" vazias em todos os contratos. O
`/session-end` tinha a semente ("se não consegue explicar cada arquivo, algo saiu do escopo"), mas
era autoavaliação sem referência escrita.

A inspiração do Gabriel: **backpropagation** — os "pesos" (as ações dos agentes) se ajustam pela
diferença entre a expectativa e o resultado.

## Decisão

O `qa-tester` é o elo **pedido → expectativa → diff**, e o framework aprende em dois tempos.

### O forward pass — um loop

```
pedido ──► /expectativa ──────► implementação ──► /confrontar ──────► /session-end
           qa-tester: ficha em     dono da área;      qa-tester: task        recusa fechar com
           docs/mudancas/ + testes hook de escopo     confrontar (mecânico)  DIVERGE sem
           VERMELHOS, commitados   recusa Write fora  + veredito CONFORME /  explicação escrita
           ANTES do código         de `arquivos:`     DIVERGE + lista
```

| Rede | Framework |
|---|---|
| forward pass | pedido → expectativa → implementação → diff |
| função de perda | o confronto: expectativa × diff |
| gradiente | a lista do DIVERGE, item a item |
| roteamento do erro | a **causa** de cada item, com evidência |
| pesos | código (a cada loop) **e** agentes/skills/hooks (na manutenção) |

### A causa — atribuição de crédito

Cada ✗ do confronto leva uma causa **com evidência**:

| Causa | O erro veio de | Evidência exigida | Ajusta |
|---|---|---|---|
| `E` | a expectativa (ambígua, errada, incompleta) | a linha da ficha | `qa-tester` |
| `I` | a implementação desviou do que a ficha dizia | o hunk do diff | o dono da área |
| `R` | faltava regra/hook/skill — era previsível e nada barrou | a regra que deveria existir | `.claude/**` |
| `D` | dependia de decisão que ninguém tinha tomado | a pergunta sem ADR | `tech-lead` / Gabriel |
| `?` | não sei | — | nada, ainda |

`E` e `D` são o **erro humano mapeado** — a expectativa mal escrita e a decisão não tomada. O
mecânico já vem classificado pelo `task confrontar`: arquivo fora do escopo → `I`; teste declarado
ausente → `E`; artefato parado → `R`.

### O passo de atualização — a sessão de manutenção

Um loop corrige **código**. O que ajusta o **framework** é uma sessão periódica (o *Maintenance* do
GUIA §8, o `task doctor` da frota) que lê todos os `## Confronto` desde a anterior, agrega por causa,
e só mexe onde a mesma causa **se repete**: uma ocorrência é ruído, duas é sinal. É a taxa de
aprendizado — e é o que impede o overfitting que o GUIA já nomeia ("regra por incidente vira o
inventário de 133 skills"). Todo ajuste em hook leva caso novo na suíte.

### As salvaguardas contra classificação inventada

A causa é preenchida por um modelo e, pior, pelo `qa-tester` julgando inclusive a própria
expectativa (`E`). Quatro travas:

1. **Sem evidência, sem causa.** Item sem citação vira `?` — o mesmo critério do auditor ("achado
   sem cenário é ruído").
2. **`?` é resposta válida.** Forçar categoria é o que produz a classificação inventada.
3. **Proposta × confirmação.** O `qa-tester` propõe; **pessoa confirma** na manutenção. O passo de
   atualização é humano por desenho — a rede não ajusta os próprios pesos sem revisão.
4. **Medir o desacordo.** O `doctor` registra quantas causas a pessoa reclassificou. Desacordo alto
   é rubrica ruim, não modelo ruim — e aí a rubrica muda.

### Papéis (respostas às perguntas de 2026-08-25)

- **Core do desenho ≠ orquestrador da execução.** O núcleo possui ADRs, contratos e artefatos; o
  stack propaga, dispara e coleta e **não possui nada** — é o que o torna seguro para acionar. São
  papéis, não repositórios: um monorepo pode ser os dois.
- **Follower é quem recebe inbox; core é quem escreve o contrato que os outros consomem.**
- **Loop ≠ tarefa.** Loop = uma sessão, num repo, para uma fase; tarefa = o contrato inteiro (N fases
  × M lados), que termina quando todos os lados estão `entregue`. Uma cascata dispara loops, não
  tarefas; DIVERGE reentra no mesmo loop.
- **Toda fase tem dono (`agente@repo`).** Responsabilidade é direcional; a cascata lê daqui quem
  acorda. (Coluna `Dono` no template de contrato desde 2026-08-25.)
- **Cascata é por artefato, não por edição.** O núcleo nunca escreve no follower: muda o artefato,
  aprova o contrato, e o follower reage com os próprios agentes e guardrails — em sessão própria
  (`claude -p` no diretório dele), nunca por subagente da sessão do núcleo (que carrega a malha
  errada, medido no guia §3.4).

## Consequências

- Cada mudança média ganha uma ficha e um commit de expectativa a mais. Mudança de um arquivo não
  abre ficha (a expectativa vai inline); contrato abre uma por fase.
- O `## Confronto` das fichas é o **livro de treino**. Enquanto ele estiver vazio, o desenho é
  hipótese — o piloto está no acompanhamento.
- `TODO.md` continua por repositório e vira derivado; a visão unificada (`task fila`) é gerada dos
  contratos, nunca editada.

## Alternativas rejeitadas

- **Um artefato/revisor novo ("ordem de mudança") em vez do `qa-tester`.** Criaria um quarto tipo
  de documento e um agente a mais; o QA já produz expectativa executável (teste vermelho) e já não
  edita código de produção — a separação de interesses vem de graça.
- **Ajustar o framework a cada DIVERGE.** Overfitting; regra por incidente.
- **Cascata por subagente a partir do núcleo.** A malha de hooks errada fica ligada e a certa,
  desligada (guia §3.4).
- **Causa obrigatória sem `?`.** Produz classificação inventada — o oposto do que se quer medir.

## Como verificar

- O piloto no LeadsHug (uma das 5 queries do `task audit:escopo`) fecha um loop inteiro com ficha,
  testes vermelhos → verdes, confronto com veredito e causa.
- Depois de 10 loops entre FastHub e LeadsHug: divergências por mudança, arquivos fora do escopo por
  loop, testes alterados para passar, reentradas por fase, e **taxa de reclassificação da causa** —
  tudo em [`../acompanhamento/fasthub-e-leadshug.md`](../acompanhamento/fasthub-e-leadshug.md).
- Primeira sessão de manutenção com pelo menos um ajuste de agente/hook nascido de causa repetida.
