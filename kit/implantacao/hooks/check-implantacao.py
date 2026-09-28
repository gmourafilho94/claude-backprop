#!/usr/bin/env python3
"""BLOQUEIA a escrita que deixaria `docs/artifacts/implantacao.yml` fora da regra (desenho 0004).

O teto de produção é `observar`, com credencial `leitura`; credencial é NOME de variável, nunca o
valor; UUID só em chave `*_id`. A regra é a mesma que o adaptador cobra (`artefato.validar`), e este
hook é a camada que avisa ANTES de alguém escrever a regra errada — a trava principal continua sendo
a credencial, que o arquivo não concede.

Não existe escape por comentário: autonomia é decisão do dono do repositório.
"""

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
for candidato in (os.path.join(AQUI, "..", "implantacao"), os.path.join(AQUI, "..")):
    if os.path.exists(os.path.join(candidato, "artefato.py")):
        sys.path.insert(0, os.path.abspath(candidato))
        break

from _kit_compat import block, config, is_write_tool, read_input, rel_path, target_file  # noqa: E402
import artefato as art  # noqa: E402


def texto_resultante(data):
    """O arquivo como ficaria depois da escrita. None quando o Edit não casa — ele falha sozinho."""
    ti = data.get("tool_input") or {}
    if data.get("tool_name") == "Write":
        return ti.get("content") or ""
    try:
        with open(target_file(data), encoding="utf-8") as fh:
            atual = fh.read()
    except OSError:
        atual = ""
    edicoes = ti.get("edits") if data.get("tool_name") == "MultiEdit" else [ti]
    for e in edicoes or []:
        antigo, novo = e.get("old_string", ""), e.get("new_string", "")
        if antigo and antigo not in atual:
            return None
        atual = atual.replace(antigo, novo) if e.get("replace_all") else atual.replace(antigo, novo, 1)
    return atual


def main() -> None:
    data = read_input()
    if not is_write_tool(data) or rel_path(data) != art.CAMINHO:
        sys.exit(0)
    texto = texto_resultante(data)
    if texto is None:
        sys.exit(0)
    dono = config().get("dono") or "o dono do repositório"
    try:
        dados = art.ler_yaml(texto)
    except art.ArtefatoInvalido as exc:
        block("implantacao.yml ficaria ilegível", exc.problemas, "Corrija o YAML antes de gravar.")
    problemas = art.validar(dados)
    if problemas:
        block(
            "implantacao.yml ficaria fora da regra do desenho 0004",
            problemas,
            f"Produção: autonomia no máximo `observar`, credencial `leitura`. Credencial é o NOME da variável.\n"
            f"  Provedor, ambientes e autonomia são decisões de {dono} — se é para mudar, é ele quem pede.",
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
