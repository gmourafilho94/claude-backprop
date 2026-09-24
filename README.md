# claude-orchestrator

> No GitHub: `gmourafilho94/claude-backprop`. A pasta local continua `claude-orchestrator`.

O repositório que **possui o framework** de trabalho com o Claude Code usado nos demais
repositórios de `~/repositories` — a fonte de verdade do *como trabalhamos*, separada da fonte de
verdade de cada domínio (que continua em cada repositório).

Hoje ele guarda o **desenho** e o **acompanhamento**; o kit instalável ainda mora em
`fast_hub_front/claude-framework/` e as peças mais evoluídas estão em `LeadsHug/.claude/` e
`caderno.familia/.claude/`. Extraí-los para cá é o próximo movimento.

| Pasta | O que é |
|---|---|
| `docs/framework/` | **A referência completa do framework** — o que é cada peça, o loop da mudança, instalação, frota e lacunas |
| `docs/desenho/` | As decisões de desenho do framework — a mais recente é o **backpropagation**: expectativa → diff → causa → ajuste |
| `docs/acompanhamento/` | Onde medimos se o desenho funciona nos casos reais (FastHub e LeadsHug) |

Origem do framework: `gateway_unifast/GUIA-IMPLEMENTACAO.md` e
`gateway_unifast/docs/guides/framework-e-loop-multi-repo.md`. Auditoria da frota (2026-08-19):
<https://claude.ai/code/artifact/aab3e3ca-ee03-43ed-a43e-e071d01e25a1>.
