#!/usr/bin/env python3
"""AVISA sobre documentacao em pt-BR sem acentuacao.

Doc mal escrita e doc que ninguem le, e doc que ninguem le vira grep na proxima sessao — que e
exatamente o custo que o `docs/` existe para eliminar.

AVISA, nao bloqueia, de proposito: acentuacao e estilo, nao seguranca. Hook que impede escrever
documentacao e hook que alguem desliga — levando os outros junto. O aviso chega ao modelo do
mesmo jeito; so nao aborta a escrita.

Blocos ``` e trechos `inline` ficam de fora: identificador de codigo nao leva acento.
Projeto que documenta em outro idioma desliga isto em `config.json` -> `docs.idioma`.
"""

import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _hooklib import (  # noqa: E402
    added_text,
    config,
    is_write_tool,
    read_input,
    rel_path,
    strip_code_fences,
    warn,
)

# Homografos ficam FORA desta tabela de proposito. "referencia" e "valida" sao verbos legitimos
# sem acento ("um evento referencia N produtos"); "esta" e demonstrativo. Hook que acusa portugues
# correto e hook que voce desliga na primeira semana — e hook desligado nao existe.
WORDS = {
    "nao": "não", "sao": "são", "voce": "você", "codigo": "código",
    "usuario": "usuário", "usuarios": "usuários", "tambem": "também",
    "atencao": "atenção", "informacao": "informação", "informacoes": "informações",
    "configuracao": "configuração", "necessario": "necessário",
    "possivel": "possível", "obrigatorio": "obrigatório", "permissao": "permissão",
    "permissoes": "permissões", "organizacao": "organização", "producao": "produção",
    "migracao": "migração", "descricao": "descrição", "padrao": "padrão",
    "servico": "serviço", "servicos": "serviços", "decisao": "decisão",
    "validacao": "validação", "implementacao": "implementação", "execucao": "execução",
    "excecao": "exceção", "criterio": "critério", "criterios": "critérios",
    "unico": "único", "unica": "única", "proprio": "próprio", "propria": "própria",
    "historico": "histórico", "modulo": "módulo",
    "indice": "índice", "indices": "índices",
}
WORDS = {k: v for k, v in WORDS.items() if v and v != k}

PATTERN = re.compile(r"\b(" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")\b", re.IGNORECASE)


def main() -> None:
    data = read_input()
    if not is_write_tool(data):
        sys.exit(0)

    if (config().get("docs") or {}).get("idioma") != "pt-BR":
        sys.exit(0)

    path = rel_path(data)
    if not path.endswith(".md"):
        sys.exit(0)

    text = strip_code_fences(added_text(data))
    seen, findings = set(), []
    for match in PATTERN.finditer(text):
        word = match.group(1).lower()
        if word in seen:
            continue
        seen.add(word)
        findings.append(f"`{match.group(1)}` -> `{WORDS[word]}`")

    if findings:
        warn(
            "documentacao pt-BR sem acentuacao",
            ", ".join(findings)
            + " — reescreva com acentuacao correta. Se a palavra e identificador de codigo"
            " (nome de campo, enum, variavel), envolva em crase: o hook ignora `inline` e blocos ```.",
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
