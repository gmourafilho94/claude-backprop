# 4. Hooks — os guardrails

Os hooks são a camada que não depende de o modelo lembrar. Moram em `.claude/hooks/`, são ligados em
`.claude/settings.json` e testados por `task hooks:test`.

## O contrato comum — `_hooklib.py`

- O hook lê o JSON do evento pelo stdin.
- **`exit 2` bloqueia** e devolve o stderr ao modelo. `exit 0` permite (com ou sem aviso).
- `block(titulo, detalhe, como_corrigir)` imprime `[<nome>] BLOQUEADO — …` seguido de **`Como corrigir:`**.
  `warn()` avisa sem bloquear.
- `added_text()` extrai só o texto que está entrando (`content`, `new_string`, `new_str`, `edits[]`).
- `config()` lê `.claude/hooks/config.json` (ou o arquivo em `CLAUDE_HOOKS_CONFIG`). **Config ilegível cai
  nos padrões em vez de desligar os hooks.**
- `caminho_sintetico()` isenta fixtures e testes por prefixo (`caminhos_sinteticos`) e, nas instalações
  depois de 2026-08-24, por sufixo (`sufixos_sinteticos`: `.spec.ts`, `.test.ts`, `.example`…).
- `strip_code_fences()` tira blocos de código e trechos em crase antes de analisar prosa.

## `config.json` — o que é do repositório

Os hooks são genéricos; o que é do repositório vive em `.claude/hooks/config.json`. Chaves:

| Chave | Usada por | Conteúdo |
|---|---|---|
| `nome`, `dono` | todos (mensagens) | nome do projeto e de quem decide |
| `comandos_bloqueados[{padrao, motivo}]` | guard | regex extras de comando proibido neste repositório |
| `fronteira{ativa, titulo, alvos, chamadas, camada_servidor, extensoes, janela, como_corrigir}` | check-boundary | a fronteira cliente/servidor; vem de um preset |
| `segredos{storage_do_browser, como_corrigir}` | check-secrets | se token em localStorage é proibido |
| `caminhos_sinteticos`, `sufixos_sinteticos` | todos de conteúdo | o que é fixture |
| `docs.idioma` | check-docs-pt-br | `pt-BR` liga o aviso |
| `inbox{dir, artefatos, comando_sync, fonte}` | check-inbox-sync | onde está o inbox e quais artefatos ele trava |
| `arvores_congeladas` | check-arvores-congeladas | pastas que não se escrevem |
| `escopo{raiz, modelos_com_dono, caminhos_isentos, evidencias, janela_antes, janela_depois}` | check-bu-scope / check-escopo-do-produtor | o escopo de dono (tenant, BU, produtor) nas consultas |
| `artefatos[{sufixos, prefixos, artefato, motivo}]` | artifact-reminder | fonte → artefato que precisa ir junto |
| `camadas{ativa, regras[{arquivos, camada, proibido}], padroes, como_corrigir}` | check-camadas | direção de dependência entre camadas |

## Catálogo

**Bloqueia** = `exit 2`. **Avisa** = `exit 0` com mensagem.

### Genéricos — vêm do kit

| Hook | Evento / matcher | Efeito |
|---|---|---|
| `guard-dangerous-commands.py` | Pre / `Bash` | **Bloqueia** `git push` (inclusive `git -C x push`, `-c`, `--git-dir=`), `reset --hard`, `clean -f`, force push, publicação de pacote (npm/yarn/pnpm publish, twine), deploy (vercel, netlify, wrangler, fly, eb, serverless…), kubectl, `helm install|upgrade`, `terraform apply|destroy`, `rm -rf` em `/`/`~`/`$HOME`, `dd of=/dev/`, mais `comandos_bloqueados`. **Sem escape.** |
| `check-boundary.py` | Pre / `Write\|Edit\|MultiEdit` | **Bloqueia** chamada (`chamadas`) a um alvo sensível (`alvos`) numa janela de N linhas, em arquivo fora de `camada_servidor`. Inerte se `ativa: false`. Escape `fronteira-exempt: <motivo>`. Presets: `nuxt-bff`, `next-bff`, `nenhuma`; o caderno.familia usa a mesma peça para *import* de `server/`/`prisma/` dentro de `app/` |
| `check-secrets.py` | Pre / `Write\|Edit` | **Bloqueia** literal atribuído a nome de segredo (`SECRET`, `PASSWORD`, `API_KEY`, `TOKEN`, `SENHA`…) salvo placeholder (`env`, `<>`, `${`, `changeme`, `test`, `fake`…); URI de banco/fila com credencial; token em `localStorage`/`sessionStorage`. Isentos: `.md`, sintéticos, comentários |
| `check-docs-pt-br.py` | Pre / `Write\|Edit` | **Avisa** palavra sem acento em `.md` (tabela de ~40 palavras sem homógrafos). Nunca bloqueia, de propósito |
| `check-inbox-sync.py` | Pre / `Bash` (só `git commit`) | **Bloqueia** o commit se o sha256 de `docs/artifacts/<x>` diverge do registrado no inbox não `entregue`. Inerte sem inbox |

### Do kit de implantação — nascem aqui (`kit/implantacao/`)

| Hook | Evento / matcher | Efeito |
|---|---|---|
| `guard-dangerous-commands.py` (versão do kit) | Pre / `Bash` | A base do genérico **mais**: push julgado pelo destino (`push.protegidos`, com padrão; sem ele, nenhum push), Railway só pela porta `task implantacao:*`, `gh pr merge` e alias de push recusados, e a base do 0007 — não ler segredo, não apagar volume. Lê o comando como o shell (desembrulha `bash -c`, `eval`, `xargs`); mensagem de commit é texto. Regra própria do repositório vai para `comandos_bloqueados`, nunca para o código |
| `check-implantacao.py` | Pre / `Write\|Edit\|MultiEdit` | **Bloqueia** escrever o `implantacao.yml` fora da regra: produção acima de `observar`, `operar` sem lock-in, token colado. Falha fechado |
| `_kit_compat.py` | — (biblioteca) | A ponte para a `_hooklib` do repositório: usa o que ela tem e completa o que falta — o guard não cai por biblioteca antiga |

### Do loop da mudança — ainda fora do kit

| Hook | Evento / matcher | Efeito |
|---|---|---|
| `check-escopo-da-mudanca.py` (+ `check_escopo_lib.py`) | Pre / `Write\|Edit\|MultiEdit` | **Bloqueia** escrita fora de `arquivos:` das fichas `em-execucao`. Detalhe no capítulo [5](05-loop-da-mudanca.md#o-hook-de-escopo) |
| `confrontar.py` | não é hook — é `task confrontar` | O lado mecânico do confronto; divide o parser com o hook |
| `auto-test-runner.sh` | Post / `Write\|Edit` (timeout 180) | Roda `vitest related --run` no app do arquivo editado; **bloqueia** se quebrou, avisa se não há teste; silencioso sem vitest instalado. Por app no LeadsHug (`apps/api`, `apps/web`), app único no caderno |
| `artifact-reminder.py` | Post / `Write\|Edit` | **Avisa** quando uma fonte mudou (`*.controller.ts`, `schema.prisma`, `.env.example`…) e o artefato correspondente não. Dirigido por `config.json → artefatos` nas instalações novas |

### Do domínio — copiar e editar

| Hook | Onde | Efeito |
|---|---|---|
| `check-tenant-scope.py` | gateway_unifast | **Bloqueia** consulta Mongoose sem token de escopo (`tenant_id`, `resolveScope`…) na janela i-1..i+6. Escape `// tenant-scope-exempt: <motivo>` |
| `check-bu-scope.py` → `check-escopo-do-produtor.py` | LeadsHug → fasthub_resultados | **Bloqueia** `prisma.<modelo>.<findMany…deleteMany>(` sem evidência de escopo na janela −12/+8. Escape `bu-scope-exempt:`. Também roda como auditoria (`--auditar <dir>`, usado por `task audit:escopo`) |
| `check-schema-naming.py` | gateway_unifast | **Bloqueia** camelCase em `@Schema()` / snake_case em DTO |
| `check-legacy-terms.py` | gateway_unifast | **Bloqueia** termos aposentados (`Company`, `companyId`…), com allowlist |
| `check-arvores-congeladas.py` | LeadsHug | **Bloqueia** qualquer escrita sob `arvores_congeladas`. Sem escape |
| `check-camadas.py` | jira-bitrix-sync, unifast_iam, unifast_databricks | **Bloqueia** import/uso de camada proibida (`regras[{arquivos, camada, proibido}]`, `padroes{camada: regex}`). **Vale a primeira regra que casa** — as regras não se somam. Escape `camadas-exempt:` na linha ou na anterior. 13 casos em `tests/camadas.sh` |
| `check-camada-do-pipeline.py` | unifast_databricks | Direção bronze → silver → gold no pipeline medalhão |

Esses hooks são a parte do framework que mais depende do domínio: a instalação copia o do repositório mais
parecido e edita. O kit precisa de presets por tipo de dono (tenant, BU, produtor) — item 4 do `TODO.md`.

## A ordem importa

No `settings.json`, os hooks de um mesmo matcher rodam na ordem listada. Nas instalações completas, o
**escopo da mudança vem primeiro**: se a escrita está fora da ficha, nenhum outro hook precisa opinar.

## A suíte — `task hooks:test`

*"Hook sem teste é hook que ninguém confia."*

- `.claude/hooks/tests/run.sh` — casos `expect block|allow <hook> <descrição> <payload>`. No kit, ~44
  casos com configs de fixture próprias (não lê o config do projeto); nas instalações, uma seção a mais
  **com o config real**. Os literais com forma de segredo são montados em tempo de execução, para o próprio
  hook de segredo não bloquear a suíte.
- `.claude/hooks/tests/escopo.sh` — monta um repositório falso num diretório temporário e cobre o hook de
  escopo e o `confrontar.py`.
- `.claude/hooks/tests/camadas.sh` — onde há `check-camadas`.
- O CI roda a suíte num job `guardrails` (LeadsHug, caderno.familia), para um hook quebrado não passar
  despercebido.

**Todo ajuste de hook leva caso novo na suíte**, e todo achado crítico de auditoria vira hook ou caso.

## O limite — o que os hooks de escrita não veem

Os hooks de conteúdo são `PreToolUse` com matcher `Write|Edit|MultiEdit`. Escrita por `Bash` — `sed -i`,
`tee`, `cat >`, heredoc — passa por baixo de todos eles. Até isso ter mecanismo, a regra da frota é:
**com ficha `em-execucao`, arquivo se edita com Write/Edit; Bash serve para ler, rodar e commitar.** Ver
[Lacunas](10-lacunas-conhecidas.md#escrita-por-bash).
