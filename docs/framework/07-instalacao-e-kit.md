# 7. Instalação e o kit

O kit mora em `~/repositories/fast_hub_front/claude-framework/` até ser extraído para cá (item 4 do
[`TODO.md`](../../TODO.md)). Ele instala o **esqueleto**; o loop da mudança e as peças de domínio ainda se
copiam de um repositório irmão. Este capítulo diz as duas coisas.

> **Peça nova, que já nasce aqui (2026-09-28):** [`kit/implantacao/`](../../kit/implantacao/README.md) —
> a implantação declarada do [desenho 0004](../desenho/0004-implantacao-declarada-com-autonomia-por-ambiente.md):
> artefato `implantacao.yml`, a porta `task implantacao:*`, o guard com push julgado pelo destino e o
> agente `devops`. Instala-se por sessão no repositório alvo, pelo README dela.
>
> **E (2026-10-16):** [`kit/pr/`](../../kit/pr/README.md) — o PR próprio do
> [desenho 0009](../desenho/0009-o-pr-proprio-checar-resolver-vigiar.md): `/preflight-pr`, `/resolve-pr` e
> `/watch-pr`, com os scripts testados e os agentes por modelo. A primeira instalação é no lucida.

## O que tem no kit

```
claude-framework/
├── README.md               a tese e as quatro peças
├── Taskfile.yml            init · atualizar · verificar · hooks:test
├── presets/                nenhuma.json · nuxt-bff.json · next-bff.json   (o bloco `fronteira`)
├── scripts/instalar.py
├── scripts/verificar.py
└── template/
    ├── CLAUDE.md · TODO.md · Taskfile.yml          (com marcadores AJUSTE:)
    ├── docs/adr/0000-modelo.md · docs/artifacts/README.md · docs/inbox/README.md
    └── .claude/
        ├── .gitignore                              (settings.local.json, __pycache__)
        ├── settings.json                           (allow, deny, hooks Pre; sem defaultMode)
        ├── agents/  tech-lead · implementador · qa-tester · docs-writer
        └── hooks/   _hooklib.py · config.json · guard-dangerous-commands.py · check-boundary.py ·
                     check-secrets.py · check-docs-pt-br.py · check-inbox-sync.py · tests/run.sh
```

## Instalar

De dentro de `fast_hub_front/claude-framework/`:

```bash
task init DESTINO=../meu-repo NOME="Meu Repo" DONO="Gabriel" FRONTEIRA=nuxt-bff   # ou next-bff | nenhuma
task verificar DESTINO=../meu-repo
```

`instalar.py`:

- Substitui `{{PROJETO}}`, `{{DONO}}`, `{{DATA}}` (e `{{SLUG}}`, hoje sem uso) em todo arquivo de texto.
  `PROJETO` vem de `--nome`, senão do `config.json` existente, senão do nome da pasta; `DONO` de `--dono`,
  do config, ou do `git config user.name`.
- **Não sobrescreve** arquivo existente, salvo `FORCE=1` (`--forcar`).
- **Gera** o `config.json` (não copia): o bloco `fronteira` vem do preset; o resto é padrão.
- Dá `chmod +x` nos hooks e recusa instalar dentro do próprio kit.
- Termina rodando a suíte dos hooks no destino, e falha se ela falhar.

`task atualizar DESTINO=… [FRONTEIRA=…]` (`--so-meta --forcar`) recopia só `.claude/**` — é como uma
correção de hook chega a um repositório já instalado. O `config.json` só é reescrito se `FRONTEIRA` vier.

`verificar.py` confere: os arquivos obrigatórios; hooks executáveis; `settings.json` e `config.json` válidos;
o `settings.json` liga guard, boundary e secrets; `deny` não vazio; `config.nome` presente; fronteira ativa
com `alvos` e `chamadas`; suíte verde. Sai com 1 em qualquer falha.

## O que o kit **não** entrega sozinho

Medido na instalação do zero em `fasthub_resultados` (2026-09-04) e confirmado em `jira-bitrix-sync`,
`unifast_iam` e `unifast_databricks`:

| Falta no kit | De onde se copia hoje |
|---|---|
| Comandos: `/expectativa`, `/confrontar`, `/session-end`, `/flow-*`, `/route`, `/grill-me`, `/vote`, `/contract-new` | LeadsHug ou fasthub_resultados |
| `docs/mudancas/` (README + TEMPLATE), `check-escopo-da-mudanca.py`, `check_escopo_lib.py`, `confrontar.py`, `tests/escopo.sh`, alvo `task confrontar` | idem (idênticos na frota) |
| Hooks `PostToolUse`: `auto-test-runner.sh` (por app), `artifact-reminder.py` (por config) | LeadsHug / caderno.familia |
| `sufixos_sinteticos` na `_hooklib` | LeadsHug |
| `autoMode` e `statusMessage` no `settings.json` | LeadsHug / caderno.familia |
| `docs/references/subagent-checklist.md` | LeadsHug / gateway_unifast |
| Agentes especializados (`router`, `security-auditor`, implementadores por pilha) e o papel do `qa-tester` no loop | gateway_unifast / LeadsHug |
| Hook de escopo de dono (`check-bu-scope` → `check-escopo-do-produtor`) | **copiar e editar** — depende do domínio |
| `check-camadas.py` + `tests/camadas.sh` | jira-bitrix-sync (versão genérica, com `padroes`) |
| `check-arvores-congeladas.py` | LeadsHug |
| CI com job `guardrails` | LeadsHug / caderno.familia |
| Manifesto `.claude/framework.json` com versão | não existe em lugar nenhum |
| `verificar.py` exige `.claude/agents/implementador.md`, e o passo 5 abaixo manda renomeá-lo — medido no `crm-pdca-azcon` (2026-10-05) | contradição do kit: o verificador falha na instalação que seguiu o guia |
| URI de banco local sem credencial: o `check-secrets` recusa `usuario:senha@` em todo arquivo de código, sem válvula (o `vitest.config.e2e.ts` do Resultados tem uma, escrita por fora do hook) | `crm-pdca-azcon`: Postgres local com `POSTGRES_HOST_AUTH_METHOD: trust` e porta só em `127.0.0.1` — a URI não leva senha porque não existe senha |

**A cópia vem com o domínio do repositório de origem dentro.** O `session-end.md` do fasthub_resultados é
cópia literal do LeadsHug e ainda cita `api-oficial/`, `hub-whatsapp/` e o ADR-0022 de lá. Depois de
copiar, faça grep pelo nome do repositório de origem e pelos termos de domínio dele.

## A primeira hora depois de instalar

1. **`CLAUDE.md`**: preencher todo `AJUSTE:` — o que é, o mapa, e as regras de domínio (fronteira, dono dos
   dados, o que é irreversível aqui). Numere as regras; elas serão citadas.
2. **`Taskfile.yml`**: trocar os stubs (`install`, `dev`, `build`, `lint`, `test`, `typecheck`) pelos
   comandos reais. Criar `check`.
3. **`config.json`**: `comandos_bloqueados` do que é destrutivo nesta pilha (`down -v`, `migrate reset`,
   deploy); `caminhos_sinteticos`/`sufixos_sinteticos`; `artefatos`; `camadas` se houver arquitetura em
   camadas.
4. **`settings.json`**: `allow` da pilha (test runner, ORM de leitura, `docker compose ps|logs`); `deny` do
   irreversível; `autoMode` descrevendo o ambiente. **Nunca `defaultMode`.**
5. **Agentes**: renomear `implementador` para o papel real; dar ao `qa-tester` as seções "Expectativa" e
   "Confronto" (copiar do gateway ou do LeadsHug).
6. **O loop**: copiar `docs/mudancas/`, os três comandos, o hook de escopo, `confrontar.py`,
   `tests/escopo.sh` e `docs/references/subagent-checklist.md`; ligar o hook de escopo **primeiro** no
   matcher `Write|Edit|MultiEdit`.
7. **`task hooks:test` verde** — com uma seção de casos contra o `config.json` real.
8. **CI**: um job `guardrails` que roda a suíte.
9. Commit `chore(framework): instala o framework` e, no primeiro trabalho real, uma ficha.

## Uma instalação saudável

- `CLAUDE.md` sem `AJUSTE:` e com as regras numeradas.
- `.claude/settings.json` versionado, sem `defaultMode`, `allow` sem curinga amplo, `deny` não vazio.
- `settings.local.json` fora do git e pequeno.
- Todo hook ligado tem caso na suíte; `task hooks:test` verde local e no CI.
- `docs/mudancas/` com o TEMPLATE e, depois do primeiro trabalho, fichas com `## Confronto`.
- `grep` pelo nome de outro repositório não acha nada em `.claude/`.
