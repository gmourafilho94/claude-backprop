# 0010 — A infra é declarada no repositório e aplicada por plano, com o recorte como trava

- **Status:** proposto — 2026-11-16, reescrito em 2026-11-17
- **Decisores:** Gabriel. Em 2026-11-16: «kit primeiro» — os verbos `planejar` e `aplicar` no
  `kit/implantacao` antes de qualquer apply na frota. No mesmo dia, na pauta do Mongo (pergunta 10): o
  desenho não pode supor que a infra é toda do Railway. O loop principal reescreveu a partir do relatório
  de IaC de 2026-11-13 e das sondagens de 2026-11-16 e 2026-11-17.
- **Estende:** o 0004 (dois verbos novos na mesma porta), o 0005 (o lock-in passa a valer também para o
  plano) e o 0006 (o arquivo de infra é versionado, e por isso não leva valor de segredo).
- **Prazo de fora:** o Railway deixa de ler `railway.json`/`railway.toml` em **2026-12-01**.

## Contexto

A infra da Unifast está em mais de um lugar: os serviços no Railway, o MongoDB no Atlas, o Databricks. O
incidente de 2026-11-11 mostrou o que acontece quando ela só existe no painel: a correção ficou em
scripts avulsos, e ninguém recebia os alertas. A direção é declarar a infra em arquivo, no repositório,
e aplicar por plano revisado.

Duas coisas pressionam agora:

1. **O Railway descontinuou o Config as Code.** O substituto é um arquivo `.railway/railway.ts`, lido
   pelo CLI (`railway config plan|apply`). A frota tem 11 `railway.json` em 7 repositórios.
2. **O Atlas vai para Terraform**, num repositório de infra novo (pauta do Mongo, 2026-11-16). É outra
   ferramenta, com outro arquivo e outro plano.

O que não pode mudar de uma ferramenta para a outra é a política: o que o agente pode aplicar sozinho, e o
que fica com o dono. Por isso este desenho separa as duas coisas. A política é uma só. Cada ferramenta
é um módulo que sabe ler o próprio arquivo e o próprio plano.

A sondagem de 2026-11-16 (clone do `fasthub_resultados`, token de projeto do Stage, só leitura) mediu o
que a política precisa cobrir, no caso do Railway:

1. **Sem recorte, o apply apaga o que é dos outros.** O Stage do `Unifast Products` tem 26 serviços e
   14 volumes de 10 produtos. Um `railway.ts` sem `export const partial = "…"` planeja o projeto inteiro,
   e o recurso que falta no arquivo é apagado no apply. O `railway config migrate` sem `--service` gera
   exatamente esse arquivo.
2. **O token de projeto roda o `plan`.** Com o partial `fasthub-resultados` e só os dois serviços do
   Resultados, o plano deu 0 a criar, 4 a mudar e 0 a destruir. Nenhum valor de variável apareceu.
3. **A ferramenta tem armadilhas para agente.** O `migrate --apply` também limpa o *Config File* no
   painel. O SDK confere a versão do CLI por `$_`, e um `timeout` ou um pipe na frente faz o plano falhar.
   O `--show-values`, o `--decrypt-variables` e o `pull --include-variables` mostram ou gravam valores.
4. **O que o painel não declara some na migração.** O `migrate` gerado perde a política de restart do
   `railway.json`. O arquivo escrito à mão a declara.

## Decisão

### 1. Dois verbos, na mesma porta, para qualquer ferramenta

| Verbo | Nível | O que faz |
|---|---|---|
| `planejar` | `observar` | Pede o plano à ferramenta declarada, no ambiente declarado. Mostra o diff (valores escondidos) e as recusas que o `aplicar` faria. Sai 0 sem mudança e 1 com mudança pendente ou recusa de conteúdo |
| `aplicar` | `operar` | Planeja de novo com o plano fixado em arquivo, passa a política e aplica **aquele** plano. O que se aplica é exatamente o que foi conferido |

Os dois vivem no adaptador e não passam pelo provedor da implantação (`provedor:`). Um repositório de
infra, que não implanta nada (`provedor: nenhum`), também os usa.

### 2. O artefato declara a ferramenta, o arquivo e o recorte

```yaml
# docs/artifacts/implantacao.yml
iac:
  ferramenta: railway               # quem lê o arquivo. Hoje: railway. É declarada, nunca suposta
  arquivo: .railway/railway.ts
  recorte: fasthub-resultados       # a parte da infra que é deste repositório (1–64 de [A-Za-z0-9._-])
```

Sem `iac:`, os dois verbos recusam. O `implantacao.yml` continua dono da política (autonomia,
credencial, lock-in). O arquivo de infra é dono dos recursos.

O **recorte** é o nome da parte da infra que pertence ao repositório. Cada ferramenta diz o que ele é
nela:

| Ferramenta | O recorte é | Módulo no kit |
|---|---|---|
| `railway` | o *named partial* (`export const partial = "…"` no arquivo) | `provedores/railway_iac.py` |
| `terraform` (Atlas) | o estado: um repositório, um estado, e só os recursos dele | a escrever, com o repositório de infra |

### 3. A política do plano, igual para toda ferramenta

O `planejar` e o `aplicar` recusam o plano em que qualquer uma destas coisas acontece:

1. **O arquivo não declara o recorte do artefato.** Sem ele, o plano seria da infra inteira.
2. **O plano é de outro alvo.** De onde o plano veio precisa bater com o que o ambiente declara. No
   Railway, `railway.projeto_id` e `railway.ambiente_id`.
3. **Um recurso declarado está fora do lock-in.** Todo recurso do arquivo precisa estar fixado no
   artefato. No Railway, `service.<nome>` e `database.<nome>` de `servicos:`. O que ainda não tem
   lock-in (volume, bucket) fica recusado.
4. **Há mudança destrutiva.** Remoção, substituição ou qualquer mudança que a ferramenta não marque como
   segura fica com o dono, no terminal dele.
5. **Há mudança em banco.** O banco é declarado e lido, mas só o dono muda (0005, item 4).
6. **O arquivo passa a ser dono das variáveis.** Variável continua pelos verbos do 0006 até decisão nova.
7. **A ferramenta devolve diagnóstico de erro**, ou não diz qual recurso uma mudança toca.

O `aplicar` também exige a árvore limpa: o que se aplica é o que está no commit, e o registro guarda o SHA.

A ferramenta roda em subprocesso, com a credencial no ambiente do processo e nunca no comando nem na
saída. O módulo dela recusa, antes do subprocesso, as opções que mostram valor ou liberam o destrutivo.

### 4. O arquivo de infra não leva valor de segredo

O hook `check-implantacao` olha a escrita do `iac.arquivo`. Ele recusa o arquivo sem o recorte do
artefato. Também recusa uma variável que o `env.yml` não marca `segredo: não` e que recebe um literal.
É a regra do 0006 aplicada ao arquivo versionado. Como o valor entra sem ser literal é da ferramenta: no
Railway, `preserve()` ou a referência `${{servico.VAR}}`.

### 5. Uma ferramenta nova é um módulo, com a mesma política

O módulo entrega ao `iac.py` o plano numa forma única (alvo, recursos com classe, mudanças com endereço,
destrutiva ou não, diagnósticos) e sabe ler o recorte e os literais do próprio arquivo. A política não é
copiada nem reescrita. O contrato está no cabeçalho do `kit/implantacao/iac.py`.

### 6. A migração do Railway é uma ficha por repositório, depois do kit instalado

Em cada repositório e por sessão lá: o kit atualizado, `iac:` no artefato, o `railway.ts` escrito à mão
com o partial e o SDK, `planejar`, `aplicar`, e o `railway.json` removido no mesmo commit. O Resultados
vem primeiro. Production é do Gabriel: o agente não tem credencial lá, e o teto em produção continua
`observar`.

## Consequências

- O prazo de 01/12 passa a depender do kit. Os verbos precisam estar instalados em três repositórios
  com serviço no Stage (Resultados, LeadsHug e crm-pdca-azcon). Os que só leem `railway.json` em
  Production são do Gabriel.
- O primeiro `aplicar` de cada repositório reivindica a posse dos recursos que declara. A partir daí,
  outro arquivo que os declare falha no plano. É a trava do 0005 feita pela própria ferramenta.
- O `implantacao.yml` continua repetindo o nome dos serviços (o lock-in), agora conferido contra o plano.
- O Atlas entra como segundo módulo, e o lock-in dele não cabe em `servicos:` (usuário, lista de
  acesso e alerta não são serviço). Isso pede uma decisão nova, junto com o módulo.
- Os verbos que escrevem variável (`definir`, `referenciar`, `gerar-segredo`) seguem valendo.

## Alternativas rejeitadas

- **Um desenho por ferramenta** (o 0010 como estava em 2026-11-16, amarrado ao `railway.ts`). A política
  seria escrita duas vezes, e a segunda cópia divergiria da primeira.
- **Terraform para tudo, Railway incluído.** O provedor do Railway para Terraform é comunitário, e o
  prazo de 01/12 é do `railway.ts`.
- **Rodar `railway config migrate --apply` em cada repositório.** Ele gera o projeto inteiro, sem
  partial, e mexe no painel sem dizer.
- **Liberar o CLI da ferramenta no guard só para o plano.** Seria uma segunda porta, sem registro e sem
  lock-in.
- **Variáveis no arquivo já na migração.** Troca a dona das variáveis no meio do prazo.

## O que fica em aberto

- Se o token de projeto do Railway roda o `apply` (o `plan` está provado). É o primeiro teste do
  `aplicar`, no Resultados.
- O lock-in dos recursos que não são serviço, para o módulo do Atlas.
- Onde fica o estado do Terraform (bucket do Railway com trava, ou backend em Postgres) e quem aplica em
  produção.
- Se o `railway.ts` declara alta disponibilidade, PITR e PgBouncer (serviço de eventos, fase 3 do
  relatório).

## Como verificar

1. `task kit:test` verde, com caso para cada recusa da decisão 3, para o hook da decisão 4, para a
   ferramenta desconhecida e para `provedor: nenhum` com `iac:`.
2. Nenhum nome de ferramenta em `kit/implantacao/iac.py`:
   `grep -ci "railway\|terraform\|partial" kit/implantacao/iac.py` dá 0.
3. No Resultados, com o kit instalado: `task -x implantacao:planejar -- stage` sai 1 e mostra as quatro
   mudanças da sondagem. Depois do `aplicar`, o `planejar` sai 0 e o `railway config partials list`
   mostra `fasthub-resultados` dono só de `service.fasthub_relatorio_api` e `service.fasthub_relatorio_web`.
4. Um arquivo sem recorte, ou com um serviço de outro produto, é recusado pelo hook na escrita e pelo
   `planejar` no plano.
5. Até 2026-12-01: `railway config migrate status` no Stage e no Production sem nenhum serviço lendo
   Config as Code.
6. Quando o módulo do Atlas nascer: ele passa pelos mesmos casos da decisão 3 sem mudança no `iac.py`.
