#!/usr/bin/env bash
# BLOQUEIA edição que quebra teste relacionado (CLAUDE.md, regra 13: teste não se apaga para
# fazer build passar). AVISA quando o arquivo editado não tem teste nenhum.
#
# Roda em PostToolUse: o arquivo já foi escrito; o que este hook faz é não deixar a sessão
# seguir em frente com um teste vermelho atrás dela.
#
# Só a suíte de UNIDADE (`vitest.config.ts` da api; `vitest run` do web): o e2e precisa do
# Postgres do compose e leva minutos — esse fica para `task test:e2e`, na conversa principal,
# ao fim de cada fase. Sem `node_modules`, sai em silêncio.
#
# Por que AVISA e não BLOQUEIA no caso "sem teste": bloquear obrigaria a escrever teste antes
# de um fix de uma linha, e hook que bloqueia demais é hook que alguém desliga. O ratchet é
# automático: no dia em que o arquivo ganha o primeiro teste, o `exit 2` passa a valer.

set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
PAYLOAD="$(cat)"

FILE="$(printf '%s' "$PAYLOAD" | python3 -c \
  'import json,sys; print((json.load(sys.stdin).get("tool_input") or {}).get("file_path",""))' \
  2>/dev/null)"

[ -n "$FILE" ] || exit 0
case "$FILE" in
  *.ts|*.tsx) ;;
  *) exit 0 ;;
esac

REL="${FILE#"$ROOT/"}"
# AJUSTE: o layout deste repositório — cada pasta de código, o app dela e a task que roda a suíte.
case "$REL" in
  apps/api/src/*) APP="$ROOT/apps/api"; SUITE="task test" ;;
  apps/web/src/*) APP="$ROOT/apps/web"; SUITE="task test:web" ;;
  *) exit 0 ;;
esac
case "$REL" in
  *.spec.ts|*.spec.tsx|*.e2e-spec.ts) exit 0 ;;
esac

[ -d "$APP/node_modules/vitest" ] || exit 0

OUTPUT="$(cd "$APP" && npx vitest related --run --passWithNoTests --reporter=dot "$FILE" 2>&1)"
STATUS=$?

if [ $STATUS -ne 0 ]; then
  # Só as linhas que dizem O QUE falhou (o FAIL, o erro) e o resumo, cada uma cortada: a saída inteira já
  # trouxe um `.js` minificado de 180 kB para a conversa (medido na frota).
  RESUMO="$(printf '%s\n' "$OUTPUT" \
    | grep -E '(^|[[:space:]])(FAIL|×|✗)[[:space:]]|AssertionError|Error:|Test Files|^[[:space:]]+Tests[[:space:]]' \
    | cut -c1-240 | head -n 30)"
  [ -n "$RESUMO" ] || RESUMO="$(printf '%s\n' "$OUTPUT" | tail -n 15 | cut -c1-240)"
  # Com ficha em execução, o vermelho pode ser o do incremento seguinte, escrito antes do código (regra 15).
  FICHA="$(cd "$ROOT" && python3 - "$(dirname "${BASH_SOURCE[0]}")" <<'PY' 2>/dev/null
import os, sys
sys.path.insert(0, sys.argv[1])
import check_escopo_lib as lib
pasta = "docs/mudancas"
for nome in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
    if nome.endswith(".md") and nome not in ("README.md", "TEMPLATE.md"):
        fm = lib.frontmatter(open(os.path.join(pasta, nome), encoding="utf-8").read())
        if lib.campo(fm, "status") == "em-execucao":
            print(lib.campo(fm, "id") or nome)
PY
)"
  {
    echo ""
    echo "[auto-test-runner] BLOQUEADO — teste relacionado quebrou após editar $REL"
    echo ""
    printf '%s\n' "$RESUMO"
    echo ""
    if [ -n "$FICHA" ]; then
      echo "Há ficha em execução ($(printf '%s' "$FICHA" | paste -sd, -)). Se o vermelho é o de um teste da expectativa"
      echo "  que o incremento seguinte da ficha torna verde, ele é esperado: siga o plano. Se é de um teste que"
      echo "  já estava verde, é regressão, e vale o que está abaixo."
      echo ""
    fi
    echo "Como corrigir:"
    echo "  Corrija o código até o teste passar. Teste não se apaga para fazer build passar"
    echo "  (regra 13). Se o teste virou obsoleto de verdade, o commit explica por quê."
    echo "  A saída inteira: task test:filtro -- <caminho> (api) ou task test:web:filtro -- <caminho> (web)."
    echo "  Rode a suíte inteira com: $SUITE   (e o e2e com: task test:e2e)"
    echo ""
  } >&2
  exit 2
fi

if printf '%s' "$OUTPUT" | grep -qi "no test files found"; then
  {
    echo "[auto-test-runner] aviso — nenhum teste cobre $REL."
    echo "  A edição seguiu, mas este arquivo não tem rede de segurança. Endpoint de dado de"
    echo "  negócio nasce com o quarteto ou o trio e2e (regra 13); tela nova nasce com teste (regra 14)."
  } >&2
fi

exit 0
