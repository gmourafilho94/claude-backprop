"""Parser do frontmatter de docs/mudancas — compartilhado por check-escopo-da-mudanca.py e confrontar.py."""

import os
import re

SEMPRE = ("docs/mudancas/", "TODO.md", ".claude/")


def glob_para_regex(padrao: str) -> re.Pattern:
    partes = []
    i = 0
    while i < len(padrao):
        c = padrao[i]
        if padrao.startswith("**/", i):
            partes.append("(?:.*/)?"); i += 3; continue
        if padrao.startswith("**", i):
            partes.append(".*"); i += 2; continue
        if c == "*":
            partes.append("[^/]*")
        elif c == "?":
            partes.append("[^/]")
        else:
            partes.append(re.escape(c))
        i += 1
    regex = "".join(partes)
    if padrao.endswith("/"):
        regex += ".*"
    return re.compile("^" + regex + "$")


def frontmatter(texto: str) -> str:
    linhas = texto.splitlines()
    if not linhas or linhas[0].strip() != "---":
        return ""
    for i in range(1, len(linhas)):
        if linhas[i].strip() == "---":
            return "\n".join(linhas[1:i])
    return ""


def valor(texto: str) -> str:
    """O valor YAML sem o comentário do fim da linha (` # …`) e sem as aspas.

    Entre aspas, o `#` é do valor. Fora delas, só o `#` precedido de espaço abre comentário (como no
    YAML): `src/c#/x.ts` fica inteiro. Sem isto, `expectativa_commit: abc  # …` virava um hash que não
    existe e `- docs/security/**  # …` um glob que não casa com nada.
    """
    texto = texto.strip()
    if texto[:1] in ("'", '"'):
        fim = texto.find(texto[0], 1)
        if fim > 0:
            return texto[1:fim]
    return re.split(r"\s#", texto, maxsplit=1)[0].strip()


def campo(fm: str, nome: str) -> str:
    for l in fm.splitlines():
        if l.startswith(nome + ":"):
            return valor(l.split(":", 1)[1])
    return ""


def lista(fm: str, nome: str) -> list:
    out, dentro = [], False
    for l in fm.splitlines():
        if l.startswith(nome + ":"):
            dentro = True
            resto = l.split(":", 1)[1].strip()
            fecha = resto.find("]") if resto.startswith("[") else -1
            if fecha > 0:  # a lista em linha; o que vem depois do `]` (o comentário) não conta
                return [valor(x) for x in resto[1:fecha].split(",") if x.strip()]
            continue
        if dentro:
            if l.startswith("  - ") or l.startswith("- "):
                out.append(valor(l.split("-", 1)[1]))
            elif l.strip() == "" or l.lstrip().startswith("#"):
                continue
            elif not l.startswith(" "):
                break
    return out


def mudancas_ativas(root: str) -> list:
    pasta = os.path.join(root, "docs", "mudancas")
    ativas = []
    if not os.path.isdir(pasta):
        return ativas
    for nome in sorted(os.listdir(pasta)):
        if not nome.endswith(".md") or nome in ("README.md", "TEMPLATE.md"):
            continue
        try:
            fm = frontmatter(open(os.path.join(pasta, nome), encoding="utf-8").read())
        except OSError:
            continue
        if campo(fm, "status") == "em-execucao" and campo(fm, "escopo_travado").lower() != "false":
            ativas.append((nome, lista(fm, "arquivos")))
    return ativas


