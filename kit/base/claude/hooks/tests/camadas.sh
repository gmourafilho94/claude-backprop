#!/usr/bin/env bash
# Suíte do hook de camadas — o guardrail de domínio deste repositório.
#
# Como a suíte dos outros hooks, ela monta a PRÓPRIA configuração num diretório temporário e
# aponta `CLAUDE_HOOKS_CONFIG` para lá: o que se testa é o mecanismo (casar arquivo com regra,
# achar a camada pelo padrão declarado, respeitar o exempt, ficar inerte desligado), e não o
# conteúdo do `config.json` do projeto — que muda quando o desenho muda.
set -uo pipefail

HOOKS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0

python3 - "$TMP" <<'PY'
import json, os, sys
tmp = sys.argv[1]

regras = [
    {"arquivos": ["src/core/"], "camada": "core", "proibido": ["jira", "bitrix"]},
    {"arquivos": ["src/jira/"], "camada": "jira", "proibido": ["bitrix"]},
    {"arquivos": ["src/bitrix/"], "camada": "bitrix", "proibido": ["jira"]},
]
padroes = {
    "jira": "from\\s+['\"][^'\"]*jira|require\\s*\\(\\s*['\"][^'\"]*jira",
    "bitrix": "from\\s+['\"][^'\"]*bitrix|require\\s*\\(\\s*['\"][^'\"]*bitrix|@bitrix24",
}

ativa = {"nome": "SuiteDeCamadas", "camadas": {"ativa": True, "regras": regras,
                                               "padroes": padroes,
                                               "como_corrigir": "A seta anda das bordas para o meio."}}
inerte = {"nome": "SuiteDeCamadas", "camadas": {"ativa": False, "regras": regras, "padroes": padroes}}
# Sem `padroes`: o hook cai no nome da camada como palavra. E o modo em que o kit chega num
# projeto novo, e ele precisa continuar funcionando.
sem_padrao = {"nome": "SuiteDeCamadas", "camadas": {"ativa": True, "regras": regras}}

for nome, dados in (("ativa.json", ativa), ("inerte.json", inerte), ("sem-padrao.json", sem_padrao)):
    with open(os.path.join(tmp, nome), "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False)
PY

export CLAUDE_PROJECT_DIR="$TMP"
export CLAUDE_HOOKS_CONFIG="$TMP/ativa.json"

write() {
  python3 -c 'import json,sys; print(json.dumps({"tool_name":"Write","cwd":sys.argv[1],"tool_input":{"file_path":sys.argv[1]+"/"+sys.argv[2],"content":sys.argv[3]}}))' \
    "$TMP" "$1" "$2"
}

expect() {
  local want="$1" desc="$2" payload="$3" out st got="allow"
  out="$(printf '%s' "$payload" | python3 "$HOOKS/check-camadas.py" 2>&1)"; st=$?
  [ $st -eq 2 ] && got="block"
  if [ "$got" = "$want" ]; then
    PASS=$((PASS+1)); printf '  ok    %-28s %s\n' "check-camadas.py" "$desc"
  else
    FAIL=$((FAIL+1)); printf '  FALHA %-28s %s (esperado %s, obtido %s)\n' "check-camadas.py" "$desc" "$want" "$got"
    printf '%s\n' "$out" | sed 's/^/          /'
  fi
}

com_config() {
  local cfg="$1"; shift
  local anterior="${CLAUDE_HOOKS_CONFIG:-}"
  export CLAUDE_HOOKS_CONFIG="$cfg"
  "$@"; local rc=$?
  export CLAUDE_HOOKS_CONFIG="$anterior"
  return $rc
}

echo ""; echo "Seta das camadas — src/jira → src/core ← src/bitrix"; echo ""

expect block "núcleo importando o adaptador do Bitrix" \
  "$(write src/core/sincronizar.ts "import { AtividadesDoBitrix } from '../bitrix/atividades.js'")"
expect block "núcleo importando o SDK do Bitrix direto" \
  "$(write src/core/mapear.ts "import { B24Hook } from '@bitrix24/b24jssdk'")"
expect block "núcleo importando o adaptador do Jira" \
  "$(write src/core/mapear.ts "import { adfParaTexto } from '../jira/adf.js'")"
expect block "adaptador do Jira importando o do Bitrix" \
  "$(write src/jira/evento.ts "import { PessoasDoBitrix } from '../bitrix/pessoas.js'")"
expect block "adaptador do Bitrix importando o do Jira" \
  "$(write src/bitrix/atividades.ts "import { pessoaDoJira } from '../jira/evento.js'")"
expect block "require em vez de import não escapa" \
  "$(write src/core/sincronizar.ts "const { B24Hook } = require('@bitrix24/b24jssdk')")"

expect allow "núcleo importando o próprio núcleo" \
  "$(write src/core/sincronizar.ts "import { mapearCard } from './mapear.js'")"
expect allow "adaptador importando o núcleo — esta é a direção certa" \
  "$(write src/bitrix/atividades.ts "import { chaveDoTitulo } from '../core/marcador.js'")"
expect allow "prosa citando o outro lado não é import" \
  "$(write src/core/mapear.ts "// A atividade no Bitrix recebe o e-mail do responsável do Jira.")"
expect allow "exempt declarado" \
  "$(write src/core/tipos.ts "// camadas-exempt: reexporta o tipo do SDK para a porta
import type { TypeUser } from '@bitrix24/b24jssdk'")"
expect allow "arquivo fora de qualquer regra" \
  "$(write src/index.ts "import { AtividadesDoBitrix } from './bitrix/atividades.js'")"

com_config "$TMP/inerte.json" \
  expect allow "camadas desligadas não acusam nada" \
  "$(write src/core/sincronizar.ts "import { B24Hook } from '@bitrix24/b24jssdk'")"

com_config "$TMP/sem-padrao.json" \
  expect block "sem \`padroes\`, o nome da camada ainda casa" \
  "$(write src/core/sincronizar.ts "import { algo } from '../bitrix/atividades.js'")"

echo ""; echo "  $PASS ok, $FAIL falha(s)"; echo ""
[ $FAIL -eq 0 ]
