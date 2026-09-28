# Acompanhamento — o piloto da implantação declarada (desenho 0004)

Onde se mede se o [0004](../desenho/0004-implantacao-declarada-com-autonomia-por-ambiente.md) funciona.
Pilotos: **fasthub_resultados** e **unifast_iam**, em paralelo, cada um em sessão própria (decisão 4,
2026-09-28). O mecanismo é o [`kit/implantacao/`](../../kit/implantacao/README.md).

## Estado (2026-09-28)

| | fasthub_resultados | unifast_iam |
|---|---|---|
| Árvore | limpa, `main`, todas as fichas fechadas | **suja** em `stage` (env.yml, runbook, keycloak — outra sessão trabalhando) |
| Pode instalar | já | **depois** que o trabalho em curso for commitado (duas sessões na mesma working tree é a dor de 05/08) |
| CI | nenhum | nenhum |
| Agente `devops` | não tem | não tem |
| Push hoje | deny só force; guard bloqueia todo push | deny `git push*` inteiro; guard bloqueia todo push |
| Serviços | `api` (`/api/saude`, migração no start), `web` (`/`, nginx faz proxy de `/api`) | serviço de domínio (`/saude`), `keycloak` (`/health/ready`) |
| Verificação | `task check` | `task verificar` (o e2e exige Postgres de pé) |

## O projeto é compartilhado — e o lock-in no lugar do projeto por produto (2026-09-28)

O primeiro `descobrir` que passou (fasthub_resultados, `b58de88`) mostrou que o token de stage é do
ambiente `Stage` do projeto `Unifast Products`, com **22 serviços** da empresa: Resultados
(`fasthub_relatorio_api`, `fasthub_relatorio_web`, `Fasthub_Relatorio_Postgres`), IAM (`unifast-iam`,
`keycloak-iam`, `postgres-iam`, `postgres-keycloak`), FastHub, LeadsHug, caderno e outros. Um projeto
por produto foi descartado pelo Gabriel (a gestão ficaria caótica). No lugar, o **lock-in**
([desenho 0005](../desenho/0005-lock-in-de-servicos-no-projeto-compartilhado.md)): no primeiro
`descobrir`, o dono escolhe os serviços do repositório e o artefato os fixa por id.

- **fasthub_resultados:** lock-in escolhido — `fasthub_relatorio_api` (`api`), `fasthub_relatorio_web`
  (`web`) e `Fasthub_Relatorio_Postgres` (banco, só observa). Os nomes `api`/`web` do artefato não
  existem no Railway e são trocados junto.
- **unifast_iam:** mesmo projeto. Nenhum verbo de `operar` lá até o lock-in dele existir.
- **Um furo achado na leitura, fechado no kit:** `reverter --para <id>` aceitava deploy de outro
  serviço — num projeto compartilhado, reverteria outro produto.

## Os prompts de instalação

Rodar **no diretório do repositório**, em sessão interativa (você aprova o commit no fim):

```bash
cd ~/repositories/fasthub_resultados && claude "Instale o desenho 0004 do claude-orchestrator seguindo ~/repositories/claude-orchestrator/kit/implantacao/README.md, seção 'Instalar num repositório', e as notas deste repositório em ~/repositories/claude-orchestrator/docs/acompanhamento/implantacao-piloto.md (seção fasthub_resultados). Edite só com Write/Edit. Não rode nenhum verbo contra o Railway — isso é depois que o Gabriel gravar a credencial. Pare para eu aprovar o commit."
cd ~/repositories/unifast_iam        && claude "Instale o desenho 0004 do claude-orchestrator seguindo ~/repositories/claude-orchestrator/kit/implantacao/README.md, seção 'Instalar num repositório', e as notas deste repositório em ~/repositories/claude-orchestrator/docs/acompanhamento/implantacao-piloto.md (seção unifast_iam). Antes de tudo confira que a árvore está limpa; se não estiver, pare e me diga. Edite só com Write/Edit. Não rode nenhum verbo contra o Railway. Pare para eu aprovar o commit."
```

### Notas — fasthub_resultados

- Serviços: `api` (`apps/api`, `saude: /api/saude`, `env: {arquivo: docs/artifacts/env.yml, secao: variaveis}`)
  e `web` (`apps/web`, `saude: /`). A `api` parece não ter domínio público (a `web` faz o proxy de
  `/api`): confirme no runbook; se for assim, `urls.api` é o domínio da `web`.
- `verificacao: task check`. Credencial: `RAILWAY_TOKEN_UNIFAST_STAGE` (era `RAILWAY_TOKEN_RESULTADOS_STAGE`).
- O `env.yml` tem variáveis sem `segredo:` (`DATABASE_URL`, por exemplo): marque todas, explícito.
- Hooks `Write|Edit|MultiEdit` hoje: escopo da mudança, escopo do produtor, boundary, secrets, docs,
  log de linha, camada do pipeline — `check-implantacao.py` entra depois do escopo da mudança. O guard
  daqui tem `check-inbox-sync` e `check-leitura-de-dado` ao lado: não mexa neles.
- `session-end.md` ainda cita termos do LeadsHug (levantamento de 2026-09-24): **não** corrija nesta
  instalação — é outra mudança.

### Notas — unifast_iam

- Serviços: o de domínio (raiz, `saude: /saude`, `env: {arquivo: docs/artifacts/env.yml, secao: servico_de_dominio}`)
  e `keycloak` (`keycloak/`, `saude: /health/ready`, `env: {… secao: emissor}`). Confira os nomes reais
  dos serviços no Railway no runbook.
- `verificacao`: `task verificar` exige Postgres de pé; para publicar em stage, `task tipos && task test
  && task hooks:test` e o e2e no CI — decida com o Gabriel.
- Credencial: `RAILWAY_TOKEN_UNIFAST_STAGE` — a mesma do Resultados. O `deny` tem `Bash(git push*)` inteiro: troque pelo conjunto do
  README (force e `main`). O `origem.branch` de stage é `stage`.
- O `env.yml` já marca `segredo: sim|nao` em tudo — o adaptador lê a forma de lista e os nomes-modelo.

## Os testes que a documentação do Railway não confirma

Um por repositório, com o token de stage, na ordem do README. `?` até rodar.

| # | Pergunta | fasthub_resultados | unifast_iam |
|---|---|---|---|
| 0 | A API aceita o cliente do adaptador? | **não, depois sim** — `descobrir` (9a82aec) deu HTTP 403 `error code: 1010`: o Cloudflare do Railway recusa o `User-Agent` padrão do urllib antes de olhar o token. Confirmado daqui, sem credencial: sem User-Agent → 403/1010; com `claude-orchestrator-implantacao/0004` → a API responde. Corrigido no kit, com caso na suíte | (mesma correção) |
| 1 | `projectToken { projectId environmentId }` responde ao token de projeto? | **sim** — `descobrir` em `b58de88` | ? |
| 2 | O `conferir` bate com o painel? (o que acusou) | ? — espera o lock-in | ? |
| 3 | Push no branch de stage dispara deploy sozinho? | **em parte** — com a Source na `main`, o push na `main` disparou (`a702bad` SUCCESS) e o só-docs foi SKIPPED (Watch Paths). **Trocar a Source para `stage` disparou deploy da ponta** (`5117bfc`, `api` e `web`, 19:12Z). Falta um push em `stage` com mudança em `apps/` | ? |
| 4 | Implantar um SHA publicado (`serviceInstanceDeployV2`) funciona com token de projeto? | **sim** — `web`, deploy `bfc70d12` de `5117bfc`: BUILDING 19:18:06Z → no ar 19:18:41Z | ? |
| 5 | Token de projeto escreve variável (`variableUpsert`)? | **sim** — sete `IAM_*` em `1c72976`+ (cinco por `definir`, duas por `referenciar`), e o `skipDeploys` **segurou** o deploy (o no ar seguiu `a702bad`) | ? |
| 6 | Token de projeto reverte (`deploymentRollback`)? | **sim** — `web` de `5117bfc` para `a702bad` (sem migração entre os dois), sem build. O Railway cria um deploy **novo** a partir do antigo; o kit passou a citar os dois | ? |
| 7 | Algum campo `# NAO CONFIRMADO` falhou? (a correção volta para o kit) | **nenhum** — `projectToken`, `project.services`, `deployments`, `variables`, `variableUpsert`, `serviceInstanceDeployV2`, `deploymentRollback`, `deploymentRedeploy` e `deploymentLogs` funcionaram; as marcas caíram. Resta `httpLogs` e a listagem de variável selada | ? |
| 8 | Referência a variável do IAM resolve (inclusive selada)? | **sim** — `reimplantar` em 18:42Z, a v1 subiu com as sete (log sem `IAM_*` faltando), e o **login pelo IAM entrou como interno** | ? |
| 10 | O `logs` lê o que está no ar? | **não** (achado na leitura do kit, depois do `bc2d3b8`) — lia o último deploy. Corrigido: o padrão é o no ar, `--ultimo` dá o último, e o cabeçalho diz de qual deploy é o log — **confirmado** ("o no ar: 6feb8380 SUCCESS 5117bfc") | ? |
| 9 | O `reimplantar` refaz o que está no ar? | **não** — `serviceInstanceRedeploy` refez o **último** deploy (o SKIPPED `a4e867a`), não o no ar (`a702bad`). Sem efeito aqui (só docs entre os dois), mas com Wait for CI um SKIPPED pode ser CI vermelho. Corrigido no kit: `reimplantar` e `reiniciar` agem sobre o deploy **no ar**, pela listagem (`deploymentRedeploy`) — **confirmado**: `web` refez `bfc70d12` → `3bb1e976` | ? |

**Primeira leitura do stage do Resultados** (`task implantacao:status -- stage`, depois do lock-in em `dcffe5a`):
`api` e `web` com o último deploy **SKIPPED** em `a4e867a` (um commit só de `docs/` na **`main`**, 10:29 de
2026-09-28); `banco` SUCCESS de 09/09, sem commit. Três leituras: (a) os serviços muito provavelmente
acompanham a **`main`**, não o `stage` (parado em `c774cc7`) — o `origem.branch: stage` do artefato ainda não
é verdade, e o painel confirma; (b) SKIPPED é o Railway pulando o deploy (Watch Paths), não falha; (c)
`deployments` com `status` e `meta.commitHash` funcionam com token de projeto. Achado de kit: o `status` e
o `conferir` olhavam só o último deploy e acusariam ✗ num serviço saudável — agora mostram o que está
**no ar** (último SUCCESS) e dão ✗ só para nada no ar ou último deploy FAILED/CRASHED.

**Corrigido em 2026-09-28 — a v1 já está no ar.** A leitura anterior (feita com o `status` que só mostrava
o último deploy) dizia que o stage rodava a versão de 22/09. Com o `status` novo (`17aeae3`, copiado em
`3c5095f`): **no ar `a702bad`** (a v1, M-0004 a M-0007), implantado sozinho às 11:52Z por um push na
**`main`**; o `a4e867a` (só docs) foi SKIPPED. Então: (a) **auto-deploy ligado, seguindo a `main`, com
Watch Paths** — meia resposta do teste 3; (b) entre `c774cc7` e `a702bad` há três migrações
(`sessao_propria`, `login_pelo_emissor`, `sinal_recebido`): o banco de stage **provavelmente já migrou**
(confirmar no log); (c) sem as `IAM_*`, **o login do stage deve estar quebrado agora** — a v1 só entra pelo
IAM; (d) trocar a Source para `stage` com o branch em `c774cc7` pode implantar código anterior às migrações
sobre banco migrado. Achado de kit: o `conferir` passa a dar ✗ quando o que está no ar não vem do branch
de origem declarado.

A ordem revisada:

1. `logs -- stage api` (observar): confirmar `N migrations found`;
2. Gabriel: as sete `IAM_*` seladas e o resto do "Antes do deploy" do §0 — conserta o login do stage que
   está no ar (salvar variável redeploya o `a702bad`, que as lê); apagar `FIREBASE_*` do `web`;
3. stage sobe para `operar`; `publicar -- stage` leva o branch `stage` ao HEAD — com a Source ainda na
   `main`, o push não dispara nada;
4. Gabriel troca a Source de `api` e `web` para `stage`; `status` mostra se a troca disparou deploy e de
   qual SHA (apps/ igual ao `a702bad`: nada muda no ar);
5. daí em diante o stage só anda por `publicar`; `definir FONTE_DE_DADOS=silver` + `reimplantar` é o teste
   5; `reverter` (teste 6) só entre dois deploys sem migração.

**As sete `IAM_*` sem ninguém digitar segredo** ([desenho 0006](../desenho/0006-o-valor-do-segredo-nunca-passa-pelo-agente.md),
2026-09-28): cinco não são segredo e vão por `definir` com os valores do §8c do runbook (`IAM_EMISSOR_URL`,
`IAM_CLIENTE_ID`, `IAM_API_URL`, `IAM_RETORNO_URL`, `IAM_MAQUINA_ID`); as duas de segredo são emitidas pelo
realm do IAM e vão por `referenciar` — `IAM_CLIENTE_SEGREDO` → `keycloak-iam.IAM_CLIENTE_RESULTADOS_SEGREDO`,
`IAM_MAQUINA_SEGREDO` → `keycloak-iam.IAM_MAQUINA_RESULTADOS_SEGREDO` (nomes do `env.yml` do IAM, seção
`emissor`; o verbo confere que existem). Tudo com `skipDeploys`, e um `reimplantar` no fim — nunca com
algumas e não todas. A testar aqui: a referência a variável selada resolve?

**`publicar` funcionou** (2026-09-28): `task check` verde, `origin/stage` de `c774cc7` a `5117bfc` sem force, nenhum deploy disparado (Source ainda na `main`). Entre o no ar e `5117bfc`, nada em `apps/`.

**A Source virou `stage`** (2026-09-28, 19:12Z): `api` e `web` no ar em `5117bfc` = `origin/stage`, saúde 200, e o `conferir` parou de acusar código fora do branch. Sobraram três `FIREBASE_*` no `web` (antes da M-0005; nada as lê). Achado de kit: os ~27 avisos de variável opcional ausente afogavam o sinal — o `conferir` passa a dar ✗ só para `obrigatoria: sim` ausente e junta as opcionais numa linha.

**Os verbos, um por um, contra o Railway real** (kit `cd3609d` em `0ef4424`, 2026-09-28): implantar, reverter, reimplantar e logs funcionaram com o token de projeto (tabela acima). Remover variável no painel: no `web` não disparou deploy; no `api`, disparou. Achados de kit: (a) reverter e reimplantar citavam o deploy antigo — o Railway cria um novo; (b) o `conferir` saía limpo com a `api` sem nenhuma `FIREBASE_*`, porque o `env.yml` só marca uma `obrigatoria: sim` e as condicionais ("só sem emulador", "com as outras IAM_*") contam como opcionais — o convite (ADR-0011) responde 500. O artefato ganha `ambientes.<amb>.exige: {servico: [NOMES]}`. Achado de produto: as `FIREBASE_*` saíram também da `api`, e o convite ainda usa o Firebase. **Decisão do Gabriel (2026-09-28): o Firebase sai de vez — tudo pelo IAM.** Tirá-lo do convite é da sessão de produto do Resultados; até lá, o convite de stage responde 500, conhecido. O `exige` do stage, no artefato de lá, fica com as sete `IAM_*` — nenhuma `FIREBASE_*`.

**Um token por projeto e ambiente, não por repositório** (Gabriel, 2026-09-28): o token de stage do Resultados já enxergava os 22 serviços do `Unifast Products`; um segundo "do IAM" teria o mesmo alcance. Nome único: `RAILWAY_TOKEN_UNIFAST_STAGE`, para todos os repositórios do projeto. O que se perde (revogar por repositório, atribuição pelo nome do token) é pouco — o `registro.jsonl` de cada repositório já diz quem fez o quê.

**Instalação:** fasthub_resultados em `9a82aec` (2026-09-28), 16 arquivos, CI incluído. Ids do Railway ainda comentados no artefato — esperam o `descobrir` passar.

## As implantações do piloto

Uma linha por implantação em stage, lida do `.implantacao/registro.jsonl` de cada repositório.
O aceite do 0004 é: 10 implantações feitas pelo agente, zero operação fora da autonomia, e o runbook
reduzido ao provisionamento.

| Data | Repo | SHA | Quem (agente/Gabriel) | Commit verde → stage saudável | Falha diagnosticada pelo log antes do Gabriel relatar? | Operação fora da autonomia |
|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — |
