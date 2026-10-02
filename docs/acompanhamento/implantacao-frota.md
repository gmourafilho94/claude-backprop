# Acompanhamento — o kit de implantação na frota (desenhos 0004–0006)

O piloto no fasthub_resultados provou o mecanismo ([`implantacao-piloto.md`](implantacao-piloto.md)). Aqui
fica a levada para o resto da frota, decidida pelo Gabriel em 2026-09-28 — **todos, menos o
unifast_databricks e o lucida-monorepo**.
O mecanismo é o [`kit/implantacao/`](../../kit/implantacao/README.md); cada instalação é uma sessão **do
repositório**, com commit **lá** (regra 4). Levantamento lido do disco em 2026-09-28, só leitura.

## O estado de cada repositório

| Repositório | Árvore | Implanta? | Serviços no `Unifast Products` (candidatos ao lock-in) | Guard: o que migrar para o config | `env.yml` | CI | Verificação |
|---|---|---|---|---|---|---|---|
| fast_hub_front | limpa | sim, do `stage` (= `main`) | `fast_hub_front` | bloqueio incondicional das ferramentas do Mongo | **não tem** | `main` + PR | **não tem** |
| LeadsHug | limpa (4 commits locais) | sim, stage desde 08-18, da **`main`** | `LeadsHug - API`, `LeadsHug - Web`, um Postgres | nada | **0 de 61 com `segredo:`** | `main` + PR | `check` |
| caderno.familia | limpa (1 commit local) | serviço existe; da **`main`** | `caderno.familia`, um Postgres | nada | **não tem** | `main` + PR | `check` |
| unifast_iam | limpa desde 2026-09-28 (os 8 arquivos em `9e7a8e1`..`e2b1d08`; os ADR-0009/0010 propostos esperam o commit) | sim, do `stage` | `unifast-iam`, `keycloak-iam`, `postgres-iam`, `postgres-keycloak` | nada | 38/38 marcados | **não tem** | `verificar` (e2e pede Postgres) |
| gateway_unifast | limpa (1 local) | sim, do `stage` — **divergente** | `fasthub_core`, `Fasthub_Redis` | `prisma migrate`, compose prod, `dropDatabase`, `deleteMany({})`, Mongo remoto | 23/23 marcados | **não tem** | **não tem** |
| jira-bitrix-sync | limpa (2 locais) | **ainda não** — nenhum serviço | — | nada | **não tem** | **não tem** | `verificar` |

**Fora desta leva (decisão do Gabriel, 2026-09-28):** `unifast_databricks` e `lucida-monorepo`.
**Entram sem implantar ainda:** `fast_api_data_processor` ("sobe quando tiver consumidor"; árvore suja) e
`fasthub-stack` (não implanta; sem remoto; árvore suja; o runbook dele envelheceu — chama os serviços de
`nucleo`/`painel` e o ambiente de `homologation`).

**Ninguém fica no lock-in por acaso:** `Fast-Hub V3 - Prod` parece a produção legada do gateway e não entra
em lock-in nenhum; `backoffice-unifast`, `Embed wpp Bitrix`, `MonitorNotes`, `Certificate_Unifast`,
`unifast_certification` e `unifast_events_backup` não têm repositório aqui.

## As ondas

1. **Onda 1 — prontos:** fast_hub_front, LeadsHug e caderno.familia. Árvore limpa, implantam, e o guard
   troca sem perda (ou com uma regra a migrar). Podem rodar em paralelo — cada um na sua sessão.
2. **Onda 1b — o unifast_iam.** Os 8 arquivos foram resolvidos em 2026-09-28 (decisão 1); falta o commit dos ADRs propostos.
3. **Onda 2 — instala em `observar`, e `operar` espera decisão:** gateway_unifast (decisão 2) e
   jira-bitrix-sync (não há serviço para o lock-in até o Gabriel criá-lo).
4. **Onda 3 — os que não implantam:** fast_api_data_processor e fasthub-stack, depois que as árvores
   limparem.

Em todas, o primeiro uso é o do piloto: `descobrir` → o Gabriel escolhe o lock-in → `operar` → se os
serviços seguem a `main`, `publicar` e trocar a Source para `stage` (nessa ordem).

## Os prompts

Todos com o mesmo começo; as notas de cada um estão logo abaixo. O kit é o do último commit do
claude-orchestrator.

```bash
cd ~/repositories/<repo> && claude "Instale o kit/implantacao do claude-orchestrator seguindo o README dele, seção 'Instalar num repositório', e as notas deste repositório em ~/repositories/claude-orchestrator/docs/acompanhamento/implantacao-frota.md. Confira antes que a árvore está limpa; se não estiver, pare e me diga. Credencial RAILWAY_TOKEN_UNIFAST_STAGE (já existe). Stage começa em observar. Edite só com Write/Edit. Pare para eu aprovar o commit; depois rode task implantacao:descobrir -- stage e pare para eu escolher o lock-in."
```

### fast_hub_front
- **Guard:** migrar para `comandos_bloqueados` o bloqueio incondicional de `mongosh|mongo|mongodump|
  mongorestore|mongoexport|mongoimport` ("este projeto não fala com banco", regra 3/13). O caso de
  `run.sh` "mongosh — front não fala com banco" tem de continuar verde. Não há `config.json`: criar.
- **`env.yml`:** criar — `NUXT_NUCLEO_URL`, `PORT`, `NUXT_COOKIE_INSEGURO` (runbook do stack).
- **Verificação:** criar `check` (lint, typecheck, test, `hooks:test`). **CI:** acrescentar `stage` ao
  `on: push` (hoje `main` + PR; e o job `checks` diz "lint" e não roda lint).
- **Serviço:** `fast_hub_front`, saúde `/`. Segue o branch `stage` (= `main`, `034d0a8`).
- **Agente `devops`:** não há; criar a partir do modelo.

### LeadsHug
- **Guard:** idêntico à base — troca sem perda; os `comandos_bloqueados` ficam.
- **`env.yml`:** a seção dos serviços é `leadshug_v1` (lista de `{nome, …}`, 21 entradas). **Nenhuma tem
  `segredo:`** — marcar todas (proposta no commit, o Gabriel aprova). As outras seções são do legado.
- **Serviços:** `LeadsHug - API` (`apps/api`, saúde `/health`), `LeadsHug - Web` (`apps/web`, sem
  healthcheck — `/`), e o Postgres (qual dos dois do projeto, o `descobrir` e o painel dizem).
- **Branch:** os serviços seguem a **`main`** e não há branch `stage` — mesmo roteiro do Resultados:
  `publicar` cria o `stage`, e só depois a Source muda.
- **Verificação:** `check`. **CI:** acrescentar `stage`. **Agente `devops`:** criar.

### caderno.familia
- **Guard:** idêntico à base; o `deny` tem `railway *` inteiro (fica).
- **`env.yml`:** criar a partir do `.env.example` (9 variáveis: `DATABASE_URL`, `RESEND_API_KEY`,
  `EMAIL_REMETENTE`, `APP_URL`…; as `POSTGRES_*` e a `DATABASE_URL_TEST` são locais).
- **Serviço:** `caderno.familia` (Nixpacks, sem `railway.json`; saúde `/api/saude` configurada no painel) e
  o Postgres. Segue a **`main`** — mesmo roteiro do LeadsHug.
- **Verificação:** `check`. **CI:** acrescentar `stage`. **Agente `devops`:** criar.

### unifast_iam (onda 1b)
- **Antes:** a árvore limpa (decisão 1 — resolvida em 2026-09-28).
- **Guard:** idêntico à base. **`deny`:** trocar o `Bash(git push*)` inteiro pelo conjunto do README.
- **Serviços:** `unifast-iam` (raiz, saúde `/saude`, `env` seção `servico_de_dominio`), `keycloak-iam`
  (`keycloak/`, `/health/ready`, seção `emissor`), `postgres-iam` e `postgres-keycloak` (`tipo: banco`).
  Segue o `stage`.
- **Verificação para o `publicar`:** `task verificar` exige Postgres de pé — usar `task tipos && task test &&
  task hooks:test` e deixar o e2e no CI. **CI:** criar.
- **`gerado: sim`:** candidatos são os segredos que o próprio IAM emite (`IAM_SINAIS_SEGREDO__<APLICACAO>`,
  os segredos de cliente do realm antes da primeira importação) — decisão do Gabriel, não da instalação.

### gateway_unifast (onda 2)
- **Guard:** o que mais tem a migrar — `prisma migrate (deploy|reset)`, `docker compose … prod`,
  `dropDatabase`, `.deleteMany({})` e as ferramentas do Mongo contra host que não é local (com as mensagens da
  regra 18). Os casos de `run.sh` "mongo remoto" e "deleteMany vazio" têm de continuar verdes. Não há
  `config.json`, e a `_hooklib` não tem `config()` — o `_kit_compat` cobre.
- **Serviços:** `fasthub_core` (saúde `/health`) e `Fasthub_Redis` (`tipo: banco`). `Fast-Hub V3 - Prod`
  **não**.
- **Stage fica em `observar`** até a decisão 2. **Verificação:** criar `check` (lint, test, `hooks:test`).
  **CI:** criar. **Agente `devops`:** existe e está velho — trazer as regras e os verbos do modelo.
- O `env.yml` tem uma vírgula sem aspas em `ambientes.production.nota` que o YAML lê como chave solta —
  inofensivo para o adaptador, mas vale corrigir.

### jira-bitrix-sync (onda 2)
- **Guard:** idêntico. **`deny`:** trocar o `Bash(git push*)`.
- **`env.yml`:** criar a partir do `.env.example` (11 variáveis: `JIRA_TOKEN_API`, `JIRA_SEGREDO_WEBHOOK` e
  `BITRIX_WEBHOOK_URL` são segredo — a URL do webhook do Bitrix *é* a credencial).
- **Serviço:** ainda não existe no Railway. Instala com o serviço declarado sem lock-in e o stage em
  `observar`; o lock-in vem quando o Gabriel criar o serviço (criar é `provisionar`, fase 2).
- **Verificação:** `verificar`. **CI:** criar.

### fast_api_data_processor (onda 3)
- **Antes:** a árvore limpa (6 arquivos modificados e um ADR novo, de outra sessão) e um `git fetch` — não há
  referência remota local.
- **Guard:** migrar para `comandos_bloqueados` `poetry|uv publish`, `python3.x -m twine`, compose prod,
  `dropDatabase`/`FLUSHALL`/`FLUSHDB` e as ferramentas de banco/fila (`mongosh`, `psql`, `pg_dump`,
  `redis-cli`…) contra host que não é local. Os casos "redis-cli remoto", "FLUSHALL mesmo local" e "publicar
  pacote" do `run.sh` têm de continuar verdes. Não há `config.json`: criar.
- **Artefato:** `provedor: railway`, serviço declarado sem lock-in, stage em `observar` — não há serviço
  ainda. O `Dockerfile` escuta só IPv4 (`--host 0.0.0.0`): na rede privada do Railway é o mesmo 502 da trava 3
  do painel; vale registrar no artefato como pendência da primeira subida.
- **Verificação:** criar `check` (`lint` + `test` + `hooks:test`). **CI:** acrescentar `stage`.

### fasthub-stack (onda 3)
- **Não implanta:** `provedor: nenhum`. O que ele ganha é o guard novo (idêntico à base, nada a migrar) e o
  `config.json` com `push` — sem remoto, o push não tem destino, e está certo assim.
- **Antes:** a árvore limpa — o `deploy-railway.md` com a correção do `PORT` está sem commit desde 2026-09-01.
- **O runbook dele:** com o gateway e o painel no kit, o que ele descreve passa a morar nos artefatos de lá;
  o que sobra é o provisionamento. Reescrever é outra mudança, não desta instalação.

### Atualizar uma instalação — o fasthub_resultados (K1, decidido em 2026-09-28)

```bash
cd ~/repositories/fasthub_resultados && claude "Atualize o kit/implantacao deste repositório para o do claude-orchestrator (commit 4347745 ou mais novo), seguindo o README do kit, seção 'Instalar num repositório', passos 1, 4 e 6, e as notas em ~/repositories/claude-orchestrator/docs/acompanhamento/implantacao-frota.md, seção 'Atualizar uma instalação'. Trabalhe no branch stage (confira que origin/stage é ancestral do HEAD). Confira antes que a árvore está limpa e que nenhuma ficha está em-execucao; se não estiver, pare e me diga. Edite só com Write/Edit. Os oito arquivos que vêm do kit são cópia byte a byte. Rode task hooks:test e task implantacao:test, e pare para eu aprovar o commit. Não publique nem implante nada."
```

- **O que há lá (diff de 2026-09-29):**
  - os hooks são o kit de antes do `e2aa89f`, e o adaptador, o artefato, os provedores e o Taskfile
    são o de antes do `4347745`;
  - **nenhuma alteração local**, então a cópia é por inteiro;
  - o `_kit_compat.py` **não existe** lá, e entra: sem ele o guard novo não importa, e o `publicar`
    recusa;
  - o `settings.json` só tem `Read(//tmp/**)` no `allow`: entra o `deny` de `Read` do passo 6
    (desenho 0007).
- **A suíte de hooks de lá ganha casos:** ela não tinha nenhum caso de push nem de bloqueio de texto
  (conferido em 2026-10-01), e o config de teste dela não tem `push`, então o guard roda lá no modo
  antigo. Entram como casos novos, com um config de teste que tenha `push.protegidos`:
  - push fora da `main` permitido, inclusive `bash -c "git push origin stage"`, julgado pelo destino;
  - a `main` recusada;
  - um do 0007: `cat .env` recusado, `cat .env.example` permitido.
- **O `config.json` de lá** já recusa `docker volume rm`. Agora a base também recusa, e manter no
  config não faz mal.
- **Os verbos rodam com `task -x implantacao:<verbo>`**, porque sem `-x` o 2 e o 3 viram 201. Traga do
  `modelo/devops.md` os três trechos novos para o agente `devops` de lá: o parágrafo do `task -x`, o
  «embrulhado ou não» e a regra 3 citando o 0007.
- **O passo 6 já estava quase feito lá:** o `deny` do push, o `allow` de `git push origin *`, a frase do
  `autoMode` e o `check-implantacao.py` ligado. Falta só o `deny` de `Read` do 0007.
- **O loop trabalha no branch `stage`, nunca na `main`** (decisão do Gabriel em 2026-10-01: «As
  alterações devem ser feitas no stage e não no main»). Isso revoga a nota anterior, «não crie um
  branch `stage` local», que veio de um `stage` local **parado** ter rebobinado o stage em
  2026-09-29. O que evita a repetição é conferir, antes de criar o branch e antes de cada push,
  que `origin/stage` é ancestral do HEAD.
- **Disparado daqui por `claude -p`, o K1 não escreve em `.claude/**`** (medido em 2026-10-01, Claude
  Code 2.1.284). O Claude Code trata a pasta como sensível:
  - **nenhum allow vence a trava:** nem `Write(.claude/**)`, nem o caminho absoluto, nem `Write` e
    `Edit` inteiros. Os dois disparos no Resultados foram negados, e quatro sondas num diretório
    descartável confirmaram;
  - **só o `bypassPermissions` escreve.** Nesse modo, o `deny` (`Edit`, `Read`, `Bash`) e os hooks
    continuaram valendo na sonda, e a allowlist deixa de filtrar. A regra de arquivo no `deny` tem de
    ser `Edit(...)`, porque `Write(...)` não segurou;
  - **o classificador do orchestrator recusa disparar uma sessão em `bypassPermissions`** («Create
    Unsafe Agents»).

  Então o meta-trabalho em `.claude/**` de um repositório alvo é sessão interativa lá, com a pessoa
  aprovando cada escrita. Vale para o K1 e para os hooks que uma ficha pede.
- **Commit sugerido:** `chore(implantacao): o kit de 2026-09-28 — guard que lê o shell, a base do
  desenho 0007 e o publicar com a regra do protegido — traz o 4347745 do kit`.
- **Depois do commit:** `task -x implantacao:conferir -- stage`, para provar que o `operar` segue igual.
- **Feito em 2026-10-02: `26a302a` no branch `stage` do Resultados.** O Gabriel rodou a sessão
  interativa lá e aprovou as escritas em `.claude/`. Conferido daqui:
  - os 10 arquivos que vêm do kit são idênticos ao `4347745` (`cmp`), inclusive o `_kit_compat.py`;
  - nos 3 editados à mão, o `settings.json` ganhou o `deny` de `Read` do 0007, o `devops.md` os três
    trechos do modelo, e o `run.sh` 8 casos (push pelo destino, a `main` por três caminhos, o 0007);
  - `task hooks:test` passou com 44, 12, 8, 19, 15 e 10 casos, sem falha, e `task implantacao:test`
    com 117, os mesmos do kit;
  - o `conferir -- stage` deu OK pelo adaptador novo.

  **O `deny` de `Read` foi provado numa sessão real** (Claude Code 2.1.284, a lista do Resultados num
  diretório descartável, com `.env` falso):
  - `.env`, `apps/api/.env` e `.env.local` foram recusados;
  - `.env.example` e `apps/api/.env.example` foram lidos.

  A negação `!` funciona: sem ela, o `Read(./.env.*)` recusaria o modelo. Fecha o «testar o `deny`
  de `Read`» do item 9 do TODO.

## Decisões do Gabriel antes (ou durante) a levada

1. **unifast_iam — os 8 arquivos modificados** (`docker-compose.yml`, `env.yml`, runbook, contrato de
   convergência, `keycloak/`…). O `TODO.md` de lá diz que **são da sessão do Resultados**: uma sessão escreveu
   na working tree de outro repositório. Commitar lá (revisado) ou descartar — e isso é também um achado para o
   framework (a regra "uma sessão por repositório" não tem trava). **Resolvida em 2026-09-28:** 6 eram da
   sessão do Resultados, 1 do hotfix do `qa-tester` e 1 (o `TODO.md`) da própria sessão do IAM; nenhum
   descartado, quatro commits no `stage` depois da aprovação do Gabriel (`9e7a8e1`, `d3d4734`, `34c2451`,
   `e2b1d08`).
2. **gateway_unifast — o stage.** O `origin/stage` tem um commit que a `main` não tem (`85a2ab9`, o
   `railway.json`), e a `main` tem a fase 1 do limite de taxa, que **não sobe antes da fase 2 (Cloudflare)**.
   Até decidir como o `stage` se reconcilia, o gateway fica em `observar`.
3. **Qual Postgres é de quem** (`Postgres` × `Postgres-v8Y-`, LeadsHug × caderno) — no lock-in, pelo painel.
4. **lucida-monorepo — fora desta leva** (decidido em 2026-09-28). Outro projeto do Railway, só produção, e um
   guard próprio (push por destino com regras que o kit não tem, bloqueio de escrita por shell).
5. **As marcas de segredo** propostas nas instalações (LeadsHug, front, caderno, jira) — aprovadas no commit.

## Registro

| Repositório | Instalado (commit) | Lock-in | `operar` | Source em `stage` | Observação |
|---|---|---|---|---|---|
| fasthub_resultados | `9a82aec` … `e8f24d8` | 3 serviços | sim | sim | o piloto |
| — | — | — | — | — | — |
