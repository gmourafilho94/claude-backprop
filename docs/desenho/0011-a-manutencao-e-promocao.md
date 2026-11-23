# 0011 — A manutenção é promoção: o ajuste nasce no produto e sobe ao kit por diff

- **Status:** proposto — 2026-11-23
- **Decisores:** Gabriel, 2026-11-23: «Sim, escrever o 0011», sobre a avaliação de 2026-11-16 («o que eu
  faria», item 1). O loop principal fez o desenho.
- **Substitui:** a seção «O passo de atualização — a sessão de manutenção» do
  [0001](0001-backpropagation-do-framework.md). O resto do 0001 continua valendo: a ficha, o confronto, a causa
  e as quatro salvaguardas.

## Contexto

A avaliação de 2026-11-16 mediu o 0001 contra o próprio objetivo, um framework que se ajusta pelo uso. Ela
rodou `task rodada:frota` sobre 313 fichas em 7 repositórios.

- **O forward pass pegou.** 308 de 313 fichas têm `## Confronto`, e a causa é atribuída: o `E` é metade.
- **O passo de atualização nunca rodou.** Foram 82 dias sem uma sessão de manutenção. A pauta de 2026-10-02,
  com 19 perguntas e 12 itens cegos, ficou seis semanas parada. Nesse tempo, o Resultados fechou perto de 200
  fichas.
- **Os pesos mudaram assim mesmo, por fora do desenho.** O Resultados tem 49 commits em `.claude/` desde 25/08;
  os outros repositórios têm de 1 a 12. Vários desses commits respondem itens da pauta parada: o escopo que vê
  Bash, o confronto que fecha a janela no último commit, a licença do `qa-tester`.
- **O ajuste fica local.** A `campo()` que lê o comentário como valor foi corrigida no Resultados e no Azcon.
  No IAM (09/11) e no databricks (12/11), o mesmo defeito voltou e foi contornado tirando o comentário da
  ficha.
- **Não há canal de volta.** O kit-base não tem versão nem manifesto, e mora em `fast_hub_front/claude-framework/`.
  O que um repositório aprende não chega aos outros.

O 0001 pôs o passo de atualização numa sessão que agrega as causas e decide os ajustes em abstrato. Na
prática, quem ajusta é a sessão do produto, na hora em que a causa dói, e o ajuste dela já vem testado no uso.
O que faltou foi um caminho para esse ajuste chegar ao kit e à frota.

## Decisão

### 1. O ajuste nasce no produto, e o commit diz de onde veio

Uma sessão de produto pode mudar o próprio `.claude/` quando a causa aparece. A regra de sempre continua:
`.claude/**` só por sessão interativa ali. Para o diff ser legível, o commit segue este formato:

```
fix(framework): <o que muda>  ·  feat(framework): <o que nasce>

causa: M-NNNN <letra> — <uma linha>
```

Isso troca a pergunta «qual ajuste fazer?», que ninguém respondia, por «este ajuste que já existe sobe?».

### 2. A manutenção compara o kit com cada instalação

A sessão de manutenção deixa de ser uma pauta de perguntas. Ela vira um **diff de promoção**, montado por
`task kit:divergencia`. Para cada instalação, o diff tem três pontas:

- o kit na versão instalada (`.claude/framework.json -> versao` no repositório alvo);
- a instalação como está hoje;
- o kit atual.

Com as três pontas, o diff separa o que **o repositório mudou** (candidato a promoção) do que **o kit mudou
depois** (atualização pendente lá). Um arquivo que nasceu no repositório e não existe no kit é candidato à
parte.

Cada diferença do repositório vira um item, com a evidência: o commit, a `causa:` citada, as fichas e as
observações do coletor ligadas a ela, como hooks que negaram, `arquivos:` ampliado e intervenções suas. Você
decide cada item:

| Decisão | O que acontece |
|---|---|
| **promover** | sobe para `kit/base/` com um caso novo na suíte; a versão do kit sobe |
| **manter local** | é domínio do produto: vai para o `config.json` dele ou fica só lá, registrado no manifesto |
| **descartar** | é regressão ou contorno; vira item no TODO do repositório |

A pauta é um artifact em lote, com as opções e uma recomendação, como as outras.

### 3. O gatilho é mecânico, e «duas é sinal» continua valendo

A manutenção abre quando o `task kit:divergencia` mostra uma das duas coisas:

- a **mesma diferença em dois repositórios ou mais**, por hash do trecho ou pelo mesmo defeito corrigido;
- um **ajuste local que responde a uma causa repetida** em dois repositórios ou mais, segundo o csv.

Ela abre também se o `task rodada:ver` mostrar 30 dias sem manutenção. Uma diferença que existe num
repositório só fica listada, mas não pede decisão ainda: é a taxa de aprendizado do 0001, aplicada ao diff.

### 4. A propagação é por versão, e a instalação acontece lá

`kit/base/framework.json` declara a versão e os arquivos do kit. A instalação continua sendo uma sessão no
repositório alvo (regra 4). Ela grava `.claude/framework.json` lá, com a versão instalada, e é essa versão
que dá a base do próximo diff. Enquanto não existir `task atualizar`, a instalação é cópia revisada e commit
lá, como hoje.

### 5. A classificação da causa vira amostra

A confirmação humana de todas as causas não aconteceu em 82 dias. Ela deixa de ser pré-requisito do ajuste.
A cada manutenção, 12 divergências sorteadas do período vão para a classificação cega, e a taxa de
reclassificação entra na tabela de manutenção. É a salvaguarda 4 do 0001 a um custo que cabe numa sessão. Se
a taxa passar de 1/3, a rubrica muda antes de qualquer promoção que dependa da letra.

## Consequências

- O ajuste chega à frota com evidência de uso, e não como regra por incidente. Um ajuste que um repositório
  só fez vira candidato, e não regra.
- Fica um custo novo para as sessões de produto: o formato do commit em `.claude/`. Commit sem `causa:` entra
  no diff como «sem origem», com o peso da evidência que sobrar.
- O Resultados vai dominar os primeiros diffs, porque tem 49 commits contra 1 a 12. O critério de dois
  repositórios do item 3 é o que impede o kit de virar o Resultados.
- O kit precisa existir com versão antes da primeira promoção. Isso é o item 4 do TODO, a extração para
  `kit/base/`.
- A tabela de manutenção do acompanhamento passa a ter estas colunas: itens no diff, promovidos, mantidos,
  descartados, versão do kit, taxa de reclassificação.

## Alternativas rejeitadas

- **Manter a pauta de perguntas do 0001.** Ela já foi tentada e ficou seis semanas parada. As perguntas
  abstratas pedem um julgamento que o diff já traz pronto.
- **Promover sozinho o que aparece em dois repositórios.** Seria a rede ajustando os próprios pesos sem
  revisão, que a salvaguarda 3 do 0001 proíbe.
- **Congelar o `.claude/` nos produtos e ajustar só no kit.** O produto deixaria de aprender na hora em que a
  causa dói. Os 49 commits do Resultados mostram que é ali que o ajuste nasce.
- **Copiar o `.claude/` do Resultados para a frota.** É overfitting a um produto, e leva junto o domínio dele.

## Como verificar

- `task kit:divergencia -- <repo>` lista, para o Resultados e para mais um repositório, as diferenças nas três
  pontas, com o commit e a `causa:` de cada uma. Há um caso na suíte para cada ponta.
- A primeira promoção fecha com pelo menos um item que veio de dois repositórios ou mais. A versão do kit sobe,
  e uma sessão em outro repositório instala essa versão e grava o `.claude/framework.json`.
- A tabela de manutenção ganha uma linha com as colunas acima, inclusive a taxa de reclassificação.
- O `task rodada:ver` mostra o intervalo entre as manutenções. A partir da segunda, ele fica abaixo de 30 dias.
- Daqui a duas manutenções, o mesmo defeito corrigido em um repositório e contornado em outro, como foi a
  `campo()`, não aparece mais no csv.
