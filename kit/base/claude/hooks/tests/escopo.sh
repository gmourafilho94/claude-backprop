#!/usr/bin/env bash
# Suíte do hook de escopo e do confrontar — roda num repositório de mentira, em /tmp.
set -uo pipefail
HOOKS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
mkdir -p "$TMP/docs/mudancas" "$TMP/src/a" "$TMP/tests"
cat > "$TMP/docs/mudancas/M-0001-teste.md" <<'M'
---
id: M-0001
status: em-execucao
arquivos:
  - src/a/**
  - docs/x.md
testes:
  - tests/a.spec.ts
artefatos:
  - docs/artifacts/api.yml
---
M
write() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Write","cwd":sys.argv[1],"tool_input":{"file_path":sys.argv[1]+"/"+sys.argv[2],"content":"x"}}))' "$TMP" "$1"; }
expect() { local want="$1" desc="$2" payload="$3" out st got="allow"; out="$(printf '%s' "$payload" | CLAUDE_PROJECT_DIR="$TMP" python3 "$HOOKS/check-escopo-da-mudanca.py" 2>&1)"; st=$?; [ $st -eq 2 ] && got="block"
  if [ "$got" = "$want" ]; then PASS=$((PASS+1)); printf '  ok    %-28s %s\n' "check-escopo-da-mudanca.py" "$desc"; else FAIL=$((FAIL+1)); printf '  FALHA %-28s %s (esperado %s, obtido %s)\n' "check-escopo-da-mudanca.py" "$desc" "$want" "$got"; printf '%s\n' "$out" | sed 's/^/          /'; fi; }
echo ""; echo "Escopo da mudança"; echo ""
expect allow "dentro do glob src/a/**" "$(write src/a/b/c.ts)"
expect allow "arquivo declarado literalmente" "$(write docs/x.md)"
expect block "fora do escopo" "$(write src/c.ts)"
expect block "teste não declarado é fora do escopo" "$(write tests/outro.spec.ts)"
expect allow "TODO.md sempre permitido" "$(write TODO.md)"
expect allow "a própria mudança sempre permitida" "$(write docs/mudancas/M-0001-teste.md)"
expect allow ".claude/** sempre permitido" "$(write .claude/agents/x.md)"
# Fora da raiz do projeto, só o scratchpad da sessão passa (o security-auditor barrado na M-0024).
absoluto() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Write","cwd":sys.argv[1],"tool_input":{"file_path":sys.argv[2],"content":"x"}}))' "$TMP" "$1"; }
expect allow "o scratchpad da sessão, fora da raiz" "$(absoluto /tmp/claude-1000/-home-x-projeto/sessao/scratchpad/relatorio.md)"
expect block "outro lugar de /tmp" "$(absoluto /tmp/outro/relatorio.md)"
expect block "outro repositório" "$(absoluto /home/x/outro-repo/src/c.ts)"
expect block "o scratchpad não é porta de saída com .." "$(absoluto /tmp/claude-1000/../../home/x/outro-repo/src/c.ts)"
expect block "um prefixo parecido não é o scratchpad" "$(absoluto /tmp/claude-falso.ts)"
# A escrita pelo Bash (achado na ADR-0025): as formas comuns que gravam em arquivo.
bash_() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","cwd":sys.argv[1],"tool_input":{"command":sys.argv[2]}}))' "$TMP" "$1"; }
expect block "bash: > fora do escopo" "$(bash_ 'echo x > src/c.ts')"
expect block "bash: >> fora do escopo" "$(bash_ 'printf "%s\n" x >> src/c.ts')"
expect block "bash: tee fora do escopo" "$(bash_ 'echo x | tee -a src/a/b.ts src/c.ts')"
expect block "bash: sed -i fora do escopo" "$(bash_ "sed -i 's/a/b/' src/a/b.ts src/c.ts")"
expect block "bash: sed -i com -e" "$(bash_ "sed -i.bak -e 's/a/b/' -e 's/c/d/' src/c.ts")"
expect block "bash: cp para fora do escopo" "$(bash_ 'cp src/a/b.ts src/c.ts')"
expect block "bash: cp para uma pasta fora do escopo" "$(bash_ 'cp -r src/a/b.ts tests/')"
expect block "bash: mv tira o arquivo de fora do escopo" "$(bash_ 'mv src/c.ts src/a/c.ts')"
expect block "bash: heredoc para arquivo" "$(bash_ "cat > src/c.ts <<'EOF'
const a = 1
EOF")"
expect block "bash: o segundo comando da linha" "$(bash_ 'ls src && echo x > src/c.ts')"
expect block "bash: o comando da linha de baixo" "$(bash_ 'ls src
echo x > src/c.ts')"
expect allow "bash: > dentro do escopo" "$(bash_ 'echo x > src/a/c.ts')"
expect allow "bash: sed -i dentro do escopo" "$(bash_ "sed -i 's/a/b/' src/a/b.ts docs/x.md")"
expect allow "bash: mv dentro do escopo" "$(bash_ 'mv src/a/b.ts src/a/c.ts')"
expect allow "bash: TODO.md sempre permitido" "$(bash_ 'echo x >> TODO.md')"
expect allow "bash: o corpo do heredoc não é alvo" "$(bash_ "cat <<'EOF' > /tmp/claude-1000/p/s/scratchpad/n.md
if (a > b) x >> src/c.ts
EOF")"
expect allow "bash: copiar para o scratchpad" "$(bash_ 'cp src/c.ts /tmp/claude-1000/p/s/scratchpad/')"
expect allow "bash: /dev/null e 2>&1 não são arquivo" "$(bash_ 'ls src > /dev/null 2>&1; git status 2>&1 | head')"
expect allow "bash: > dentro de aspas não é redireção" "$(bash_ 'grep -n "a > b" src/c.ts')"
expect allow "bash: sed sem -i só lê" "$(bash_ "sed -n '1,5p' src/c.ts")"
# A memória do Claude, fora da raiz e fora do diff, é o mesmo caso do scratchpad (M-0042, 2026-10-06).
expect allow "a memória do Claude, fora da raiz" "$(absoluto "$HOME/.claude/projects/-home-x-projeto/memory/fato.md")"
expect allow "o índice da memória" "$(absoluto "$HOME/.claude/projects/-home-x-projeto/memory/MEMORY.md")"
expect block "outra pasta do projeto do Claude não é memória" "$(absoluto "$HOME/.claude/projects/-home-x-projeto/sessao.jsonl")"
expect block "a configuração do Claude não é memória" "$(absoluto "$HOME/.claude/settings.json")"
expect block "a memória não é porta de saída com .." "$(absoluto "$HOME/.claude/projects/p/memory/../../../../outro-repo/src/c.ts")"
# O caminho relativo do Bash se resolve pelo `cwd` do payload (M-0046, 2026-10-07: o `sed -i` de dentro de
# `apps/web`). Se o harness manda o `cwd` da subpasta, o hook acerta; se manda a raiz, o recado é o caminho absoluto.
bash_em() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","cwd":sys.argv[1],"tool_input":{"command":sys.argv[2]}}))' "$TMP/$1" "$2"; }
expect allow "bash: sed -i relativo com cwd em subpasta, dentro" "$(bash_em src/a "sed -i 's/a/b/' b/c.ts")"
expect block "bash: sed -i relativo com cwd em subpasta, fora" "$(bash_em src/a "sed -i 's/a/b/' ../c.ts")"
sed -i 's/^status: em-execucao/status: confrontada/' "$TMP/docs/mudancas/M-0001-teste.md"
expect allow "mudança confrontada não trava" "$(write src/c.ts)"
sed -i 's/^status: confrontada/status: em-execucao/' "$TMP/docs/mudancas/M-0001-teste.md"
printf 'escopo_travado: false\n' >> "$TMP/docs/mudancas/M-0001-teste.md"
# o frontmatter precisa continuar fechado: reescreve com o campo dentro
python3 - "$TMP/docs/mudancas/M-0001-teste.md" <<'PY'
import sys; p=sys.argv[1]; s=open(p).read().replace("escopo_travado: false\n","").replace("status: em-execucao\n","status: em-execucao\nescopo_travado: false\n",1); open(p,"w").write(s)
PY
expect allow "escopo_travado: false desliga" "$(write src/c.ts)"
rm "$TMP/docs/mudancas/M-0001-teste.md"
expect allow "sem mudança ativa, inerte" "$(write src/c.ts)"

# --- confrontar.py num git de mentira ---
cd "$TMP" && git init -q && git config user.email t@t && git config user.name t
cat > docs/mudancas/M-0002.md <<'M'
---
id: M-0002
status: em-execucao
arquivos:
  - src/a/**
testes:
  - tests/a.spec.ts
artefatos:
  - docs/artifacts/api.yml
---
M
mkdir -p docs/artifacts && echo x > docs/artifacts/api.yml && echo t > tests/a.spec.ts && git add -A && git commit -qm base
echo y > src/a/ok.ts; echo y > docs/artifacts/api.yml
out="$(CLAUDE_PROJECT_DIR="$TMP" python3 "$HOOKS/confrontar.py" 2>&1)"; rc=$?
if [ $rc -eq 0 ] && printf '%s' "$out" | grep -q "CONFORME"; then PASS=$((PASS+1)); echo "  ok    confrontar.py                dentro do escopo, teste existe, artefato mudou → CONFORME"; else FAIL=$((FAIL+1)); echo "  FALHA confrontar.py conforme (rc=$rc)"; echo "$out" | sed 's/^/          /'; fi
echo z > src/fora.ts
out="$(CLAUDE_PROJECT_DIR="$TMP" python3 "$HOOKS/confrontar.py" 2>&1)"; rc=$?
if [ $rc -eq 1 ] && printf '%s' "$out" | grep -q "src/fora.ts"; then PASS=$((PASS+1)); echo "  ok    confrontar.py                arquivo fora do escopo → DIVERGE"; else FAIL=$((FAIL+1)); echo "  FALHA confrontar.py diverge (rc=$rc)"; echo "$out" | sed 's/^/          /'; fi
# Achado na ADR-0025 (o `E` da M-0019): o `# comentário` na linha de `testes:` virava nome de arquivo.
# E a linha `# …` na coluna 0 no meio da lista não a encerra.
rm src/fora.ts
cat > docs/mudancas/M-0003.md <<'M'
---
id: M-0003
status: em-execucao
arquivos:
  - src/a/**  # o serviço e o helper
testes:
  - tests/a.spec.ts  # o helper do caso, não é spec novo
# o e2e entra junto
  - tests/b.spec.ts
artefatos:
  - docs/artifacts/api.yml
---
M
echo t > tests/b.spec.ts
out="$(CLAUDE_PROJECT_DIR="$TMP" python3 "$HOOKS/confrontar.py" M-0003 2>&1)"; rc=$?
if [ $rc -eq 0 ] && printf '%s' "$out" | grep -q "CONFORME"; then PASS=$((PASS+1)); echo "  ok    confrontar.py                # comentário na lista não é arquivo → CONFORME"; else FAIL=$((FAIL+1)); echo "  FALHA confrontar.py comentário na lista (rc=$rc)"; echo "$out" | sed 's/^/          /'; fi
# Achado do confronto da M-0045: o confrontar media até o HEAD, e a primeira de duas fichas em sequência acusava
# os arquivos da segunda. `--ate <sha>` e `ultimo_commit:` fecham a janela no último commit da ficha.
git add -A && git commit -qm "o resto das fichas anteriores"
BASE="$(git rev-parse HEAD)"
cat > docs/mudancas/M-0004.md <<M
---
id: M-0004
status: confrontada
expectativa_commit: $BASE
arquivos:
  - src/a/**
---
M
echo w > src/a/da-0004.ts && git add -A && git commit -qm "a ficha M-0004"
FIM_DA_0004="$(git rev-parse HEAD)"
echo w > src/da-0005.ts && git add -A && git commit -qm "a ficha seguinte"
out="$(CLAUDE_PROJECT_DIR="$TMP" python3 "$HOOKS/confrontar.py" M-0004 2>&1)"; rc=$?
if [ $rc -eq 1 ] && printf '%s' "$out" | grep -q "src/da-0005.ts"; then PASS=$((PASS+1)); echo "  ok    confrontar.py                até o HEAD, a ficha seguinte aparece → DIVERGE"; else FAIL=$((FAIL+1)); echo "  FALHA confrontar.py até o HEAD (rc=$rc)"; echo "$out" | sed 's/^/          /'; fi
echo n > src/nao-commitado.ts
out="$(CLAUDE_PROJECT_DIR="$TMP" python3 "$HOOKS/confrontar.py" M-0004 --ate "$FIM_DA_0004" 2>&1)"; rc=$?
if [ $rc -eq 0 ] && printf '%s' "$out" | grep -q "CONFORME" && ! printf '%s' "$out" | grep -q "nao-commitado"; then PASS=$((PASS+1)); echo "  ok    confrontar.py                --ate <sha>: só os commits da ficha, sem o não commitado → CONFORME"; else FAIL=$((FAIL+1)); echo "  FALHA confrontar.py --ate (rc=$rc)"; echo "$out" | sed 's/^/          /'; fi
sed -i "s/^status: confrontada/status: confrontada\nultimo_commit: $FIM_DA_0004/" docs/mudancas/M-0004.md
out="$(CLAUDE_PROJECT_DIR="$TMP" python3 "$HOOKS/confrontar.py" M-0004 2>&1)"; rc=$?
if [ $rc -eq 0 ] && printf '%s' "$out" | grep -q "CONFORME"; then PASS=$((PASS+1)); echo "  ok    confrontar.py                ultimo_commit: no frontmatter vale como o --ate → CONFORME"; else FAIL=$((FAIL+1)); echo "  FALHA confrontar.py ultimo_commit (rc=$rc)"; echo "$out" | sed 's/^/          /'; fi
rm src/nao-commitado.ts

echo ""; echo "  $PASS ok, $FAIL falha(s)"; echo ""; [ $FAIL -eq 0 ]
