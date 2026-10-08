# 8. A frota

Levantamento de 2026-09-24, lido do disco de `~/repositories`. Contagens por arquivo em `.claude/`, sem
contar bibliotecas, `config.json`, testes e skills. "contracts" é sempre `docs/contracts/`.

## Com o loop completo

Comandos `/expectativa` e `/confrontar`, `confrontar.py`, hook de escopo e `docs/mudancas/`.

| Repositório | O que é | Agentes | Hooks | Comandos | Fichas | ADRs | contracts | inbox |
|---|---|---|---|---|---|---|---|---|
| `gateway_unifast` | Núcleo do FastHub (NestJS + Mongo); **a instalação de referência** | 11 | 11 | 10 | 2 | 19 | sim | sim (reverso) |
| `fast_hub_front` | Painel do FastHub (Nuxt 3 + BFF); guarda o kit | 6 | 9 | 7 | 2 | 3 | — | sim |
| `fast_api_data_processor` | Processador de dados do FastHub (Python/FastAPI) | 6 | 9 | 7 | 0 | 2 | — | sim |
| `LeadsHug` | Central de relacionamento da Unifast (Nest + React); **a instalação mais completa** | 7 | 11 | 10 | 0 | 27 | sim | — |
| `fasthub_resultados` | Dashboards de dados do FastHub (Nest + Prisma + React); framework do dia zero (2026-09-04) | 7 | 15 | 10 | 3 | 17 | sim | sim |
| `unifast_iam` | Serviço de identidade (NestJS + Keycloak) | 6 | 9 | 8 | 4 | 10 | sim | sim |
| `jira-bitrix-sync` | Espelho Jira Cloud → Bitrix24 (Node/TS, hexagonal) | 6 | 9 | 9 | 0 | 5 | — | sim |
| `unifast_databricks` | Pipeline medalhão no Databricks | 6 | 9 | 10 | 0 | 2 | sim | sim |
| `crm-pdca-azcon` | Acompanhamento de obras da Azcon (Nest + Prisma + React); framework do dia zero (2026-10-05), poder em escada guardado por hook; conduzido inteiro daqui, por delegação | 7 | 10 | 9 | 20 | 7 | — | — |

## Com o framework, sem o loop

| Repositório | O que é | O que tem |
|---|---|---|
| `caderno.familia` | App Nuxt + Prisma | 6 agentes, 7 hooks (fronteira por import), 5 comandos, PostToolUse; **matéria-prima do kit** |
| `lucida-monorepo` | Monorepo da Lucida (time: Gabriel, Álvaro, João) | 9 agentes, 10 hooks, 15 comandos; sem implementador — o loop principal implementa. O loop é a revisão de PR (`/review-pr`), e entra na rodada desde 2026-10-02 pelo `.claude/reviews/`. Onde se mediu que hooks Pre e Post disparam em subagente |
| `fasthub-stack` | Ambiente local do FastHub e propagador de contratos/avisos | Mínimo de propósito: guard + docs-pt-br, `/session-end`, `config.json` com os comandos destrutivos do stack |
| `claude-orchestrator` | Este repositório | `CLAUDE.md` e Taskfile; **ainda sem `.claude/`** (item 2 do `TODO.md`) |

## Fora do framework

| Repositório | Situação |
|---|---|
| `integrify_front` | O framework foi removido por commit; `CLAUDE.md` vazio. Decisão pendente: adotar ou arquivar |
| `lucida-mind` | Base de conhecimento; só skills |
| `second-brain` | Wiki pessoal; skills e um hook `Stop` próprios |
| `delphi-ai` | PACED — framework externo que quer ser dono de `CLAUDE.md` e dos hooks. Usado no `unifast_iam` só como documentação |
| `GoxRust_energy`, `deep-learning-20262`, `claude-obsidian` | Sem framework (pesquisa, anotações, clone vazio) |

## Loops fechados até 2026-09-24

| Repositório | Fichas | Observação |
|---|---|---|
| `gateway_unifast` | M-0001 CONFORME · M-0002 fechada | O piloto; M-0001 devolveu o `R` do `testes:` como caminho |
| `fast_hub_front` | M-0001 · M-0002 CONFORME | `artefatos:`/`testes:` com prosa × parser literal — mesma raiz do núcleo |
| `fasthub_resultados` | M-0001 · M-0002 CONFORME; M-0003 em expectativa | O primeiro a rodar o rito inteiro do dia zero |
| `unifast_iam` | M-0001..M-0004 | Três fecharam em DIVERGE explicado; DIVERGE mecânico recorrente por arquivos de infraestrutura |
| `crm-pdca-azcon` | M-0001..M-0020 (2026-10-05 a 08) | Todas CONFORME, com mutação no confronto. Telas confrontadas só no happy-dom deixaram passar 4 defeitos de layout; a M-0020 trouxe o Playwright (regra 14) |

A tabela por loop, com causas, está em [`acompanhamento/fasthub-e-leadshug.md`](../acompanhamento/fasthub-e-leadshug.md).

## Divergências conhecidas entre instalações

- O `qa-tester.md` de `fasthub_resultados`, `unifast_iam` e `jira-bitrix-sync` **não cita** expectativa nem
  confronto — o papel vive só no texto dos comandos (e o do `fasthub_resultados` ainda tem `AJUSTE:`).
- `docs/references/subagent-checklist.md`, citado pelos comandos, **falta** em `fasthub_resultados`,
  `unifast_iam`, `jira-bitrix-sync` e `unifast_databricks`.
- `check-inbox-sync.py` não está ligado no LeadsHug nem no caderno.familia, embora o LeadsHug tenha
  `config.inbox`.
- `check-camadas.py` tem três variantes (a do `jira-bitrix-sync` é a genérica).
- `check-secrets.py` do caderno.familia isenta dotenv e corrige a checagem de URI — melhor que o do kit.
