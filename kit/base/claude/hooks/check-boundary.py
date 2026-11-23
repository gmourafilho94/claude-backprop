#!/usr/bin/env python3
"""BLOQUEIA chamada que atravessa a fronteira de camada do projeto.

Costuma ser o hook mais importante de um repositorio, e tambem o mais facil de nao ter: uma
chamada saindo da camada errada nao quebra teste nem build — so espalha a fronteira. Dai a
proximos passos: credencial acessivel a quem nao devia, permissao decidida no lugar errado,
CORS aberto do outro lado.

Ele e inteiramente dirigido por `config.json` -> `fronteira`:

    "ativa"            liga/desliga. Desligado, o hook e inerte (exit 0 imediato).
    "alvos"            regex das rotas/simbolos do OUTRO lado da fronteira
    "chamadas"         regex das funcoes de rede
    "camada_servidor"  prefixos de caminho onde a chamada E legitima
    "extensoes"        arquivos que ele olha
    "como_corrigir"    o texto que o modelo le ao ser bloqueado — escreva-o com exemplo

Escape hatch consciente: `fronteira-exempt: <motivo>` na linha da chamada ou na anterior.
Guardrail sem valvula de escape vira guardrail desligado.
"""

import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _hooklib import (  # noqa: E402
    added_text,
    block,
    caminho_sintetico,
    config,
    is_write_tool,
    read_input,
    rel_path,
)

EXEMPT = re.compile(r"fronteira-exempt:\s*\S+")


def main() -> None:
    data = read_input()
    if not is_write_tool(data):
        sys.exit(0)

    fronteira = config().get("fronteira") or {}
    if not fronteira.get("ativa"):
        sys.exit(0)

    alvos_bruto = fronteira.get("alvos") or ""
    chamadas_bruto = fronteira.get("chamadas") or ""
    if not alvos_bruto or not chamadas_bruto:
        print(
            "[hooks] aviso — fronteira ativa sem `alvos`/`chamadas` em config.json; nada a checar",
            file=sys.stderr,
        )
        sys.exit(0)

    path = rel_path(data)
    extensoes = tuple(fronteira.get("extensoes") or (".ts", ".js"))
    if not path.endswith(extensoes):
        sys.exit(0)
    if path.startswith(tuple(fronteira.get("camada_servidor") or ())):
        sys.exit(0)
    if caminho_sintetico(path) or path.startswith(".claude/"):
        sys.exit(0)

    try:
        alvos = re.compile(alvos_bruto)
        chamadas = re.compile(chamadas_bruto)
    except re.error as exc:
        print(f"[hooks] aviso — regex invalido em fronteira: {exc}", file=sys.stderr)
        sys.exit(0)

    janela = int(fronteira.get("janela") or 3)
    lines = added_text(data).splitlines()
    findings = []
    for i, line in enumerate(lines):
        if not (chamadas.search(line) and alvos.search("\n".join(lines[i : i + janela]))):
            continue
        if EXEMPT.search("\n".join(lines[max(0, i - 1) : i + janela])):
            continue
        findings.append(f"{path}: {line.strip()[:110]}")

    if findings:
        block(
            fronteira.get("titulo") or "chamada atravessando a fronteira de camada",
            findings,
            (fronteira.get("como_corrigir") or "Descreva o caminho certo em config.json.")
            + "\n\nCaso raro e legitimo: declare `fronteira-exempt: <motivo>` na linha anterior.",
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
