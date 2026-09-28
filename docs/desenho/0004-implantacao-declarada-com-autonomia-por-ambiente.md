# 0004 — A implantação é declarada, e o agente opera por ambiente com a credencial como trava

- **Status:** aceito — 2026-09-28 (proposto e aceito no mesmo dia; as quatro decisões estão no fim)
- **Decisores:** Gabriel (decisão) · loop principal (registro)
- **Numeração:** 0002 e 0003 estão reservados no `TODO.md` (medição imparcial; fila e cascata)
- **Mexe em:** o princípio 2, o agente `devops`, o guard, o kit (`task init`), e cria um artefato e um adaptador

## Contexto

### Como está o CI/CD hoje (levantamento de 2026-09-28, lido do disco da frota)

| Repositório | CI | Como implanta | Alvo | O que barra deploy |
|---|---|---|---|---|
| gateway_unifast | **nenhum** | Gabriel, no painel | Railway, branch `stage` | guard: push, kubectl. **Nada sobre `railway`** |
| fast_hub_front | `ci.yml` (tipos, vitest, guardrails) | Gabriel, no painel | Railway, `stage` | guard: vercel, nuxi, wrangler. **Nada sobre `railway`** |
| fast_api_data_processor | `ci.yml` (ruff, pytest, guardrails) | ainda não implanta | — | **Nada sobre `railway`** |
| fasthub_resultados | **nenhum** | Gabriel, runbook de 586 linhas | Railway (stage desde 2026-09-10) | deny `railway up/deploy/redeploy` |
| LeadsHug | `ci.yml` completo (cobertura bloqueante, Playwright, guardrails) | Gabriel, serviço por serviço | Railway, `main` | deny `railway up/deploy/redeploy` |
| unifast_iam | **nenhum** | Gabriel, runbook | Railway, `stage` | deny `git push`, `railway up/redeploy/run/down/variables` |
| jira-bitrix-sync | **nenhum** | runbook **nunca executado** | Railway | igual ao IAM |
| caderno.familia | `ci.yml` (checks, guardrails) | Gabriel, ainda não publicado | Railway | deny `railway *` |
| lucida-monorepo | `ci.yml` (tipos, unidade, guardrails) | Gabriel; config de produção só no painel | Railway | guard: `railway up\|deploy`; push só para branch não protegida |
| unifast_databricks | **nenhum** | notebooks publicados à mão | Databricks | deny `databricks jobs run-now`, `workspace import` |

Nenhum repositório tem job que implante, e todos dizem que é de propósito ("o redeploy na Railway é
aprovado à mão, serviço por serviço" — LeadsHug ADR-0012, Emenda 1). Nenhum tem branch protection nem check
obrigatório. Não há `RAILWAY_TOKEN`, uso da API do Railway nem `.mcp.json` em lugar nenhum; o CLI do
Railway não está instalado nesta máquina. O agente `devops` existe só no gateway ("Nunca publique, nunca
faça deploy… Seu entregável nesses casos é o **runbook**") e na lucida (só leitura).

### O que isso está custando

1. **O primeiro deploy do FastHub caiu por um runbook errado** (2026-09-01): o Railway injetou `PORT=8080`,
   o runbook mandava não definir `PORT` e ao mesmo tempo usar `${{nucleo.PORT}}` no painel; 503 no cadastro.
   O diagnóstico dependeu de o Gabriel ler o log e relatar — nenhum agente via o log. A correção do
   runbook no `fasthub-stack` continua sem commit, num repositório sem remoto.
2. **Sete defeitos na subida do Resultados** (build context, Root Directory × Watch Paths, nginx só IPv4,
   migração fora da imagem, saúde aprovando banco vazio…). O runbook admite: *"Não vale gastar mais
   deploys descobrindo qual camada manda."*
3. **Segredo vazou pelo canal manual**: uma chave de serviço passou por mensagem durante a subida do
   Resultados e foi revogada no mesmo dia; o IAM ainda tem "trocar os segredos que passaram por conversa".
4. **Os runbooks se contradizem**: `PORT` "definir 3000" (stack), "3001/8080" (Resultados), "não defina"
   (jira), "a que a Railway injeta" (LeadsHug). Sobre auto-deploy, o gateway diz "publicar branch não
   dispara nada", o LeadsHug diz as duas coisas em linhas diferentes, o Resultados diz "salvar variável
   redeploya". Ninguém verificou qual vale — e verificar custa um deploy do Gabriel.
5. **A proteção de hoje é disciplina, não mecanismo**: nos três repositórios de código do FastHub não há
   padrão `railway` em ponto nenhum; é seguro só porque o CLI não está instalado.
6. **A fila espera o Gabriel**: fase 2 do Cloudflare, runbook de e-mail, jira "nunca executado", caderno
   "a bola está com gmourafilho94", IAM "validar", Resultados "sete `IAM_*` antes do deploy".

O padrão é o do 0001 visto do outro lado: o framework é forte em **restrição** ("nunca deploy") e cego
em **observação** — o agente escreve o runbook, não vê o resultado, e o erro só aparece quando o Gabriel
executa. O loop do deploy não fecha dentro do framework.

### O que o Railway permite (pesquisa de 2026-09-28, docs.railway.com)

- **Token de projeto é escopado a um ambiente** de um projeto (*"can only be used to authenticate requests
  to that environment"*), e sabe dizer o próprio escopo: `query { projectToken { projectId environmentId } }`.
  Faz ações de implantação (`up`, `redeploy`, `logs`). **Não confirmado** na documentação: se ele escreve
  variável e se chama `deploymentRollback` — precisa de teste.
- API GraphQL em `https://backboard.railway.com/graphql/v2`, cabeçalho `Project-Access-Token`.
  Operações: `serviceInstanceDeployV2(serviceId, environmentId, commitSha)` (o SHA precisa estar no
  repositório conectado), `serviceInstanceRedeploy`, `deploymentRestart`, `deploymentRollback(id)` (com
  `canRollback`), `deployments`/`deployment` (status), `buildLogs`/`deploymentLogs`/`httpLogs`,
  `variables` (**devolve os valores em texto**), `variableUpsert`/`variableCollectionUpsert` (com
  `skipDeploys`; **por padrão redeploya**), `environmentCreate(ephemeral)`/`environmentDelete`.
- **Variável selada** (*sealed*) nunca é devolvida pela API nem pela interface.
- **Criar e apagar ambiente efêmero exige token de conta**, não de projeto.
- **Wait for CI**: com um workflow do GitHub Actions `on: push` no branch, o deploy fica em `WAITING` e é
  `SKIPPED` se o CI falhar.
- **O MCP oficial do Railway não aceita token de projeto** — roda sempre com a identidade do usuário, sem
  lista de ferramentas permitidas.
- OAuth tem escopo `project:viewer` — leitura sem poder de implantar.
- Limites: Hobby 1.000 requisições/hora, Pro 10.000.

## Decisão

### 1. Onde o produto implanta é uma declaração obrigatória — e o framework pergunta

Todo repositório declara em **`docs/artifacts/implantacao.yml`** onde e como implanta. É um artefato como
`api.yml` e `env.yml`: contrato de máquina, versionado, revisado. O kit pergunta na instalação:

```bash
task init DESTINO=../x NOME="X" DONO="Gabriel" FRONTEIRA=nuxt-bff IMPLANTACAO=railway   # railway | github-actions | manual | nenhum | a-definir
```

`a-definir` é válido e é o padrão quando ninguém diz. Nesse estado, o `verificar.py` avisa, e o agente
`devops` **pergunta antes de escrever qualquer configuração de implantação** — onde implantar é decisão de
arquitetura, e pelo princípio 3 é exatamente o que vira pergunta. `nenhum` é para biblioteca e ferramenta
local.

```yaml
# docs/artifacts/implantacao.yml — ilustrativo
provedor: railway                 # railway | github-actions | manual | nenhum | a-definir
projeto: fasthub-resultados       # nome no provedor; não é segredo
servicos:
  api: { raiz: apps/api, saude: /health }
  web: { raiz: apps/web, saude: / }
ambientes:
  stage:
    tipo: stage                   # local | efemero | stage | producao
    origem: { branch: stage }     # o que o provedor constrói
    autonomia: operar             # nenhuma | observar | operar | provisionar
    credencial: RAILWAY_TOKEN_STAGE   # o NOME da variável, nunca o valor
    fumaca: task test:fumaca -- --base "$URL_STAGE"
  producao:
    tipo: producao
    origem: { branch: main }
    autonomia: nenhuma            # o hook recusa operar/provisionar em tipo producao
    credencial: null
```

O `env.yml` continua dono das variáveis (com `segredo: sim|nao` em todas); o `implantacao.yml` é dono
de provedor, serviços, ambientes e autonomia.

### 2. Autonomia por ambiente, em quatro níveis

| Nível | O agente pode | Padrão para |
|---|---|---|
| `nenhuma` | nada no provedor | `producao` enquanto não houver credencial de leitura |
| `observar` | status, saúde, logs, **nomes** das variáveis, `conferir` | `producao`, com credencial **só de leitura** |
| `operar` | + publicar no branch do ambiente, implantar um SHA, reimplantar, reiniciar, reverter, definir variável **não secreta**, rodar a fumaça | `stage` |
| `provisionar` | + criar e destruir ambiente efêmero, criar serviço e domínio | `efemero` (fase 2) |

Local continua como hoje: o ambiente do loop, sem provedor.

### 3. A trava real é a credencial, não o arquivo

É a aplicação do princípio 2 à implantação: pedir permissão passo a passo não é salvaguarda; **o que o
agente não consegue fazer** é. Três camadas, da mais forte para a mais fraca:

1. **Escopo da credencial.** Um token de projeto do Railway por ambiente. O token de stage fisicamente
   não alcança produção. **Produção não tem token nesta máquina.** O token de stage é tratado como
   exposto ao agente — quem tem shell pode lê-lo —, e é por isso que ele só vale para stage. Produção,
   quando observada, é com uma credencial que **só lê** (OAuth `project:viewer`), nunca com token de
   projeto, que também implanta.
2. **O adaptador confere antes de agir.** A cada chamada, `projectToken { projectId environmentId }` tem
   de bater com o ambiente pedido; e o verbo tem de caber na `autonomia` declarada. Não bateu, recusa com
   **Como corrigir:**.
3. **Hook e guard.** Um hook novo, `check-implantacao.py`, recusa escrever `autonomia: operar|provisionar`
   em ambiente `tipo: producao` e recusa valor com forma de token no artefato. O guard passa a recusar,
   em **todos** os repositórios, o CLI e a API do provedor usados diretamente (`railway …`,
   `curl …backboard.railway…`, `gh workflow run` de deploy) — a única porta é a task. (O hook tem o limite
   conhecido da escrita por Bash; por isso ele é a terceira camada, não a primeira.)

Segredos: **todo segredo de stage é selado** no Railway (a API não devolve o valor); o verbo `variaveis`
mostra nome e "definida/ausente", nunca valor; `definir` recusa nome marcado `segredo: sim` no `env.yml`.
Valor de segredo continua sendo trabalho do Gabriel, uma vez, no painel — e nunca passa por conversa.

### 4. Verbos agnósticos, uma porta: `task implantacao:*`

O adaptador (`.claude/implantacao/adaptador.py` + um módulo por provedor, no kit) expõe os mesmos verbos
para qualquer provedor. O que o provedor não suporta, o adaptador **imprime como passo manual** — é assim
que `manual` vira um provedor de verdade, e não uma ausência.

| Verbo (`task implantacao:<verbo> AMBIENTE=stage`) | Nível | Railway | GitHub Actions | Manual |
|---|---|---|---|---|
| `status` | observar | `deployments`, `deployment(id)` | `gh run list` | onde olhar |
| `logs [--build\|--http]` | observar | `buildLogs`, `deploymentLogs`, `httpLogs` | `gh run view --log` | onde olhar |
| `saude` | observar | GET no caminho de saúde de cada serviço | igual | igual |
| `variaveis` | observar | `variables` → só nomes | `gh variable list` | o `env.yml` |
| `conferir` | observar | nomes reais × `env.yml`; branch de origem; auto-deploy; saúde | parcial | checklist |
| `publicar` | operar | `git push origin HEAD:<origem.branch>` depois de árvore limpa, `task check` e `hooks:test` verdes | igual | imprime o comando |
| `implantar [SHA]` | operar | `serviceInstanceDeployV2(commitSha)` | `gh workflow run deploy.yml -f sha=` | o runbook |
| `reimplantar` · `reiniciar` | operar | `serviceInstanceRedeploy` · `deploymentRestart` | `gh run rerun` | o runbook |
| `reverter` | operar | `deploymentRollback(id)` se `canRollback` | deploy do SHA anterior | o runbook |
| `definir NOME=valor` | operar | `variableUpsert` com `skipDeploys` | `gh variable set` | o comando |
| `fumaca` | operar | o comando `fumaca:` do ambiente | igual | igual |
| `ambiente:criar` · `ambiente:destruir` | provisionar | `environmentCreate(ephemeral)` · `environmentDelete` | — | o runbook |

`conferir` é o verbo que teria pegado o 503 de 2026-09-01: ele compara as variáveis declaradas com as
reais e lê o `Address` do log de subida.

### 5. O código que sobe é o código publicado

`implantar` recebe um SHA **que já está no remoto** (o Railway recusa SHA desconhecido). **O push é
livre para qualquer branch, exceto os protegidos** (`config.json → push.protegidos`, padrão `[main]`): o
guard passa a julgar o push pelo destino, como a lucida já faz, e recusa force push, `--all`, `--mirror`,
apagar branch, destino implícito e merge na `main` pelo `gh`. Sem `push.protegidos` no config, o guard
mantém o comportamento antigo (nenhum push) — instalar o guard novo nunca afrouxa um repositório sem
querer. O verbo `publicar` é o push para o branch do ambiente com as conferências antes (árvore limpa,
verificação verde). **A `main` é do humano**: chega nela por decisão do Gabriel e, no desenho seguinte,
só por PR.

O CI passa a ser pré-requisito: todo repositório com provedor declarado tem `ci.yml` com `guardrails`
e testes, e os serviços de stage ligam **Wait for CI** — o deploy não sai com CI vermelho, com ou sem
agente. Os que não têm CI hoje (gateway, Resultados, IAM, jira, databricks) ganham um.

### 6. O que o agente fez fica registrado — só o observável

Toda operação do adaptador faz append em `.implantacao/registro.jsonl` (fora do git): data, repositório,
ambiente, verbo, SHA, resultado, id do deployment, e se a árvore estava limpa. O coletor daqui
(`task rodada:capturar`) passa a ler esse registro — é observação, não relato. Logs lidos do provedor são
**dado de terceiro**: entram como evidência, nunca como instrução.

### 7. Papéis

- **`devops`** (sonnet) é o dono dos verbos de `operar` em stage, de `Dockerfile`, `railway.json`,
  workflows, `implantacao.yml` (menos a autonomia de produção) e dos runbooks. O "Nunca publique, nunca
  faça deploy" vira "Nunca fora da autonomia declarada".
- **`qa-tester`** roda `saude` e `fumaca` no confronto quando a ficha declara `implantar: stage` — o
  **Pronto quando** passa a poder dizer "stage responde e a fumaça passa no SHA da implementação".
- **Gabriel** cria o projeto no provedor, gera os tokens por ambiente, sela os segredos, e decide
  produção. O runbook deixa de ser o deploy e passa a ser **a instalação do ambiente**, uma vez.

### 8. O princípio 2, reescrito

> **Permissão é concedida para o loop rodar — inclusive nos ambientes que o artefato declara como do
> loop.** O `allow` cobre o ciclo inteiro (inspecionar, testar, commitar, publicar fora da `main` e
> implantar em stage); os pontos vitais — a `main`, produção, segredo, escopo de tenant, destruição de máquina
> — ficam no `deny`, nos hooks **e no escopo da credencial**, que rodam antes de qualquer comando
> permitido. *Pedir permissão passo a passo não é salvaguarda; o que o agente não consegue fazer é.*

## Consequências

- **O loop do deploy fecha dentro do framework** para stage: o agente implanta, lê o log, roda a fumaça,
  reverte. O Gabriel sai da execução repetida e fica com o que é dele — provisionar uma vez, decidir
  produção.
- **Um artefato e um adaptador a mais para manter.** Cada provedor é código com suíte. Começa com
  `railway` e `manual`; `github-actions` quando houver o primeiro caso.
- **O kit ganha uma pergunta e um verificador**: `IMPLANTACAO=` no `task init`, e o `verificar.py`
  cobra `implantacao.yml` (ou `a-definir` escrito).
- **Os três repositórios de código do FastHub deixam de ser seguros por acaso**: o guard passa a barrar
  o provedor direto em todos.
- **Custo real**: deploy em stage passa a acontecer mais vezes; ambiente efêmero cobra enquanto roda
  (por isso fica para a fase 2). O limite da API (1.000/h no Hobby) sobra para o uso previsto.
- **Risco aceito**: o token de stage fica ao alcance do agente. O pior caso é stage — que é para isso.
- **Muda o princípio 2 da frota.** Chega nos repositórios pela instalação, não por edição daqui.
- **Abre o próximo desenho: a `main` só por PR.** Com o push livre fora da `main`, o caminho para ela
  passa a ser um PR revisado por **outra sessão, com outro modelo**, e teste manual com pessoa quando
  preciso; o merge é humano. A trava de servidor (ruleset do GitHub na `main`) entra com esse desenho.

## Alternativas rejeitadas

- **O MCP oficial do Railway.** Exige identidade de usuário (não aceita token de projeto), não tem lista
  de ferramentas permitidas, e passa por fora da porta do Taskfile. Continua útil para o Gabriel, na
  sessão dele.
- **Token de conta ou de workspace para o agente.** Alcança todos os projetos e ambientes; a trava
  volta a ser o prompt.
- **Só o CI implanta; o agente nunca toca.** Resolve a execução, não a observação: o agente continua sem
  ver o log. Fica como o caminho natural de **produção**, se um dia ela sair do manual.
- **Continuar só com runbook.** É o estado atual, e o custo está no contexto.
- **Um adaptador só do Railway, sem verbos agnósticos.** A frota já tem Databricks, Cloudflare e VPS no
  legado do LeadsHug; o pedido é que o framework pergunte onde, não que presuma.
- **Autonomia em produção com confirmação a cada passo.** É o "pedir permissão passo a passo" que o
  princípio 2 diz que não é salvaguarda. Produção fica `nenhuma` até existir uma credencial que só leia
  (OAuth `project:viewer`) — e aí vira `observar`, não `operar`.

## Como verificar

**Antes do piloto — o que a documentação do Railway não confirma (um teste de cada, com token real de
stage, registrado no acompanhamento):**

- [ ] token de projeto escreve variável (`variableUpsert`)?
- [ ] token de projeto chama `deploymentRollback`?
- [ ] `projectToken { projectId environmentId }` responde com o token de projeto?
- [ ] o serviço de stage do piloto tem auto-deploy ligado? Salvar variável redeploya? (encerra a
      contradição dos runbooks)

**Mecânico — a suíte do adaptador e dos hooks:**

- [ ] com um provedor falso: cada verbo recusado acima da autonomia do ambiente; token do ambiente A
      recusado para o ambiente B; `definir` recusa nome com `segredo: sim`; `variaveis` nunca imprime valor;
      `publicar` recusa árvore suja, suíte vermelha e branch que não é a `origem` de um ambiente `operar`.
- [ ] `check-implantacao.py`: recusa `autonomia: operar` em `tipo: producao`; recusa valor com forma de token.
- [ ] guard, em todos os repositórios com provedor: `railway up`, `curl …backboard.railway.com…` e
      `git push origin main` recusados; `task implantacao:status` permitido.

**O piloto — um repositório, stage, até 10 implantações:**

- **fasthub_resultados** (stage no ar, runbook de 586 linhas, sete defeitos na primeira subida) e
  **unifast_iam** (stage publicado em 2026-09-22), em paralelo — cada um em sessão própria.
- Medidas, do `registro.jsonl` e do coletor: implantações feitas pelo agente × pelo Gabriel; tempo de
  commit verde a stage saudável; falhas de stage diagnosticadas pelo agente pelo log **antes** do
  Gabriel relatar; **zero** operação fora de stage no registro; **zero** valor de segredo nas transcrições
  (o coletor procura).
- Aceito quando: 10 implantações em stage pelo agente, nenhuma operação fora da autonomia, e o runbook do
  piloto reduzido ao provisionamento.

## Decisões do Gabriel (2026-09-28)

1. **Push:** livre para qualquer branch, **exceto a `main`**. A `main` continua do humano.
2. **Ambientes efêmeros:** fase 2.
3. **Produção:** só leitura, nada de publicação — `observar` com credencial de leitura; até ela existir,
   `nenhuma`. Publicar na `main` continua decisão humana; depois, por PR revisado por outra sessão e
   outro modelo, com teste manual com pessoa quando preciso.
4. **Piloto:** fasthub_resultados e unifast_iam, em paralelo, já nesta leva de implementação.
