# TODO — claude-orchestrator

A fila deste repositório, em ordem. Cada item tem dono, dependência, critério de pronto e o que ele
pode quebrar — o mesmo formato dos outros repos.

## 1. O piloto do backpropagation — o primeiro loop fechado
- **Dono:** Gabriel (abre) → LeadsHug (`/expectativa` → implementação → `/confrontar`)
- **Depende de:** nada — está tudo instalado
- **Pronto quando:** uma das 5 queries do `task audit:escopo` do LeadsHug fecha o ciclo com ficha em
  `docs/mudancas/`, testes vermelhos → verdes, `## Confronto` com veredito e `causa:`; a primeira linha
  de `docs/acompanhamento/fasthub-e-leadshug.md` preenchida
- **Regras que incidem:** 3 (só o observável)

## 2. Este repositório sob o próprio framework
- **Dono:** loop principal (`.claude/**` nunca é delegado)
- **Depende de:** nada
- **Pronto quando:** `.claude/settings.json` (allow do loop, deny, sem `defaultMode`), `guard` +
  `check-docs-pt-br` com `config.json`, `task hooks:test` verde, `/session-end`
- **Regras que incidem:** 4, 5

## 3. Como medir sem viés — decidir antes do segundo loop
- **Dono:** Gabriel (reflexão em andamento) → desenho `0002-*`
- **Depende de:** 1 (uma amostra real para olhar)
- **Pronto quando:** `docs/desenho/0002-medicao-imparcial.md` aceito: baseline antes do piloto, o que
  é observado vs. relatado, confirmação cega da causa, log de bloqueios dos hooks, e o que o
  `task doctor` conta
- **Regras que incidem:** 2, 3

## 4. Extrair o kit para cá
- **Dono:** loop principal
- **Depende de:** 2
- **Pronto quando:** `kit/` com template, presets, `instalar.py`/`verificar.py` (de
  `fast_hub_front/claude-framework/`) mais o que a rodada de 2026-08-24 produziu: `check-bu-scope`
  parametrizado, `check-arvores-congeladas`, `sufixos_sinteticos`, `auto-test-runner` por app,
  `artifact-reminder` por config, `docs/mudancas/` + `/expectativa` + `/confrontar` + hook de escopo,
  CI com `guardrails`; manifesto `.claude/framework.json` com versão
- **Regras que incidem:** 1, 4

## 5. `task doctor` da frota
- **Dono:** loop principal
- **Depende de:** 3, 4
- **Pronto quando:** roda `verificar.py` contra todos os repos e imprime a matriz da auditoria de
  2026-08-19 (peças, versão do kit, `defaultMode` versionado, allow curinga, hook sem teste, local.json
  inchado, artefato atrasado, kanban parado, TODO vs. último commit) + os contadores do backprop
- **Regras que incidem:** 3, 4

## 6. `task fila` e `task cascata` no fasthub-stack
- **Dono:** tech-lead (desenho `0003-*`) → fasthub-stack
- **Depende de:** 1 (o loop precisa funcionar antes de ser disparado sem humano)
- **Pronto quando:** `task fila` agrega contrato × lado × fase × `estado:` × confronto dos três repos;
  `task cascata SLUG=` propaga e dispara `claude -p` por follower com inbox pendente, em branch
  `contrato/<slug>`, nunca push, com relatório — primeira rodada contra `o-convite-nasce-com-grant`
- **Regras que incidem:** 1, 4

## 7. Sessão de manutenção — o passo de atualização dos pesos
- **Dono:** Gabriel + loop principal
- **Depende de:** ≥ 2 loops fechados
- **Pronto quando:** primeira manutenção registrada no acompanhamento, com causa confirmada às cegas e
  pelo menos um ajuste de agente/skill/hook nascido de causa repetida (com caso na suíte)
- **Regras que incidem:** 2, 3

---

## Decisões pendentes do Gabriel (fora deste repo, registradas em 2026-08-24)
- integrify_front: adotar (preset do caderno) ou arquivar.
- Mover os contratos parados no kanban (LeadsHug, whatsflow).
- Reconciliar `lucida-mind` standalone com o clone aninhado no monorepo.
- O aviso do núcleo sem frontmatter (`o-nucleo-escuta-em-0000…`) não propaga.
