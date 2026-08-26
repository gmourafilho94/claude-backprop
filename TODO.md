# TODO — claude-orchestrator

A fila deste repositório, em ordem. Cada item tem dono, dependência, critério de pronto e o que ele
pode quebrar — o mesmo formato dos outros repos.

## 1. O piloto do backpropagation — o primeiro loop fechado
- **Dono:** Gabriel (abre) → gateway_unifast (`/expectativa` → implementação → `/confrontar`)
- **Depende de:** nada — está tudo instalado
- **Estado (2026-08-26):** aberto no gateway como M-0001 (fase 1 do convite), expectativa escrita e
  parada na aprovação (passo 0 — o veredito no inbox — não foi dado; lacuna R registrada); 13 observações em `docs/acompanhamento/rodadas.csv`. Duas contradições no
  contrato aprovado achadas pela expectativa (causa `E` antes do diff). O LeadsHug vira segundo piloto
- **Pronto quando:** M-0001 fecha com `## Confronto`, veredito e `causa:`; a primeira linha da tabela
  de `docs/acompanhamento/fasthub-e-leadshug.md` preenchida; depois `contracts:propagate` no stack e a
  fase 4 reentra no `fast_hub_front`
- **Regras que incidem:** 3 (só o observável)

## 1b. O coletor da rodada — feito em 2026-08-26, falta cobrir o fechamento
- **Dono:** loop principal
- **Estado:** `task rodada:capturar` lê ficha, git, inbox e transcrição; 13 relatos + 7 observações
  automáticas na rodada 1. O que ainda não captura: paradas para aprovação (quantas vezes o modelo
  parou e esperou), tempo por etapa, `task confrontar` colado no confronto, e a coluna
  `reclassificadas por pessoa` (nasce na manutenção — item 8)
- **Pronto quando:** M-0001 fecha e `task rodada:ver` mostra a rodada inteira sem linha escrita à mão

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

## 7. O canal reverso — o follower propõe, o núcleo decide, a ficha espera (desenho `0002` ou `0003`)
- **Dono:** Gabriel (decisão) → loop principal (desenho)
- **Depende de:** 1, e de uma **segunda** ocorrência (uma é ruído — 0001)
- **Contexto (debate de 2026-08-26):** a vontade de produto nasce onde o usuário está — o painel. Por
  isso a proposta consumidor → núcleo (`gateway_unifast/docs/inbox/`, criada 2026-08-25) não é atalho
  para aproveitar leitura cara: é **o canal por onde produto entra**. O núcleo nunca origina produto;
  origina decisão técnica (ADR) e devolve veredito. O contrato é o ponto de encontro
- **Pronto quando:** desenho aceito com três decisões: (a) o inbox reverso como canal de primeira
  classe — quem pode escrever nele, README do gateway reescrito, o veredito volta por
  `avisos:propagate`; (b) a ficha ganha `bloqueada_por:` apontando para a proposta, e o `/session-end`
  fecha sessão com ficha bloqueada sem chamar de DIVERGE; (c) `task fila` mostra, por fase, dono ×
  estado da ficha × o que a bloqueia — "quanto falta" lido dos arquivos, nunca editado. Verificação:
  fase 4 do convite reentra no painel depois da fase 1 e a fila mostra o contrato passando a entregue
- **Regras que incidem:** 1, 2, 4

## 8. Sessão de manutenção — o passo de atualização dos pesos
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
