# Acompanhamento — o backpropagation nos casos FastHub e LeadsHug

Onde medimos se o desenho [0001](../desenho/0001-backpropagation-do-framework.md) funciona. Um
registro por loop fechado; as linhas vêm dos `## Confronto` em `docs/mudancas/` de cada repositório.

## Instalação (2026-08-24/25)

| Repo | Elo qa-tester | Causa + Dono por fase |
|---|---|---|
| gateway_unifast | `d011446` | `a560c8a` |
| fast_hub_front | `4b4c179` | `01850fc` |
| fast_api_data_processor | `c24d713` | `0b0cee5` |
| LeadsHug | `e4cd280` | `49d9878` |


## Loops fechados

| Data | Repo | Mudança | Loops até CONFORME | ✗ fora do escopo | testes alterados | causas (E/I/R/D/?) | reclassificadas por pessoa |
|---|---|---|---|---|---|---|---|
| 2026-08-26 | gateway_unifast | M-0001 — fase 1 de `o-convite-nasce-com-grant` (`005f39e`→`cc827fe`) | 1 | 0 pelo `task confrontar` — mas `arquivos:` foi ampliado 10→16 **depois** da implementação, com motivo escrito na ficha | 1 invertido (`usuarios.e2e-spec.ts`, justificado), 1 helper de assinatura, 6 e2e adaptados à chamada nova; nenhuma asserção relaxada (relato do confronto) | R=1 (5 ✗ mecânicos com a mesma causa: `confrontar.py:69` trata `testes:` como caminho; `TEMPLATE.md:11-12` se contradiz) · E=2 antes do diff (contradições no contrato) · ampliação de escopo **sem causa atribuída** | pendente (Gabriel) |
| 2026-08-27 | fast_hub_front | M-0001 — fase 4 de `o-convite-nasce-com-grant` (`13a88b7`→`b222bb3`; fase 3 SEM ACHADO CRÍTICO; **fechada** em 2026-08-28, commit do `/session-end` à espera do Gabriel) | 1 | 0 — `arquivos:` idêntico ao da expectativa | 0 (`git diff -- test/` vazio, observado) | E=2 (`artefatos:` com prosa × parser literal — **mesma raiz do R do núcleo**) · R=2 autodeclarados pelo loop principal (aceite de `conflito:` inexistente; `artefatos:` literal) · D=1 (aprovação reinterpretada como aceite do conflito) | pendente (Gabriel) |
| 2026-08-31 | gateway_unifast | inline — `main.ts` escuta em `'::'` (`65b1680`; 1 arquivo, sem ficha; disparado por `claude -p` daqui) | — | 0 | 0 | — | — |
| 2026-08-31 | fast_hub_front | M-0002 — um só nome de parâmetro sob `unidades` (`6728956`→`034d0a8`; origem: e2e vermelho da regressão da fase 4; **fechada** 2026-08-31, `/session-end` sem tocar `.claude/`/TEMPLATE) | 1 | 0 | 0 | E=1 (`testes:` multilinha × parser — **3ª ocorrência da mesma raiz**) · ?=1 (flake pré-existente) | pendente (Gabriel) |
| 2026-08-31 | gateway_unifast | M-0002 — fase 1 de `limite-de-taxa-por-ip-atras-de-um-bff` (`38defb7`→`9913c5a`; **confrontada**, `/session-end` pendente; não sobe em stage antes da fase 2) | 1 | 0 — `arquivos:` idêntico | 5 `it` obsoletos adaptados/removidos, declarados na expectativa (regra 9) | I=1 (justificativa do commit afirma cobertura inexistente) · R=1 (`artifacts:api` é echo TODO) | pendente (Gabriel) |

**Piloto de fato (2026-08-26):** `gateway_unifast`, fase 1 de `o-convite-nasce-com-grant` (M-0001) —
a fase que bloqueava a V1 do FastHub. O registro evento a evento, para planilha, está em
[`rodadas.csv`](rodadas.csv) (13 linhas na rodada 1, lidas do git, da ficha e da transcrição da sessão; `fonte:` diz se é observado ou relato;
`resultado:` conforme / sinal / lacuna? / pendente). A linha da tabela acima só entra quando o loop
fechar com `## Confronto`.

**Como se coleta:** `task rodada:capturar -- ~/repositories/<repo> M-NNNN` (idempotente; rode a cada
etapa — expectativa, implementação, confronto, fechamento — e ele acrescenta só o que mudou). Só o
mecânico ganha `causa_proposta` automática (fora do escopo → I, teste ausente → E, artefato parado → R);
o resto é pessoa. `task rodada:ver` mostra o que está aberto para debater.

**Sem mão humana:** `task rodada:frota` varre `~/repositories/*/docs/mudancas/`. No crontab do Gabriel
(`crontab -e`), a cada 30 min, com log fora do git:

```
*/30 * * * * cd ~/repositories/claude-orchestrator && /snap/bin/task rodada:frota >> .rodada-frota.log 2>&1
```

O CSV fica sujo no working tree entre sessões — é esperado; o commit é no `/session-end` daqui.

**Piloto proposto originalmente:** LeadsHug, uma das 5 queries do `task audit:escopo` (`inbox/historico.service.ts`
ou `inbox/conversations.service.ts`) — pequena, com risco real (regra 0), e com teste cross-tenant
já modelado em `test/cross-tenant.e2e-spec.ts`.

## Sessões de manutenção

| Data | Confrontos lidos | Causas repetidas | Ajuste feito (agente/skill/hook + caso na suíte) |
|---|---|---|---|
| — | — | — | — |

## Métricas que decidem se o desenho fica

- **Divergências por mudança** caindo ao longo das manutenções → a rede aprende.
- **Taxa de reclassificação da causa** alta → a rubrica está ruim, não o modelo; mudar a rubrica.
- **`?` dominando** → a evidência exigida é cara demais ou o confronto está cedo demais.
- **Fichas sem `## Confronto`** → o ritual não pegou; olhar o `/session-end`, não o desenho.
