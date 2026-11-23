#!/usr/bin/env python3
"""BLOQUEIA import que anda contra a seta das camadas.

E o hook de dominio do repositorio que o instala. A regra que ele guarda nao quebra teste nem
build: o dominio que importa o SDK de uma borda continua compilando e passando nos testes — so
deixa de ser testavel sem rede, e a proxima troca daquela borda vira reescrita do dominio inteiro.

Dirigido inteiramente por `config.json` -> `camadas`:

    "ativa"          liga/desliga. Desligado, o hook e inerte.
    "regras"         lista de {arquivos: [prefixos], camada: <nome>, proibido: [camadas]}
    "padroes"        {<camada>: <regex>} — como aquela camada aparece no codigo. Sem entrada, o
                     padrao e `\b<camada>\b`, que serve para nome de tabela e de modulo
    "como_corrigir"  o texto que o modelo le ao ser bloqueado

O `padroes` e o que torna este hook generico: num pipeline medalhao a camada aparece como
`unifast.gold.x`; num servico em TypeScript ela aparece como `from '../emissor/cliente.js'`. O
mecanismo e o mesmo — casar arquivo com regra e recusar a citacao proibida —, so o padrao muda de
projeto para projeto.

Escape hatch consciente: `camadas-exempt: <motivo>` na linha ou na anterior.
"""

import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _hooklib import (  # noqa: E402
    added_text,
    block,
    config,
    is_write_tool,
    read_input,
    rel_path,
)

EXEMPT = re.compile(r"camadas-exempt:\s*\S+")


def padrao_da_camada(camada: str, padroes: dict) -> re.Pattern:
    """O regex declarado em `config.json -> camadas.padroes`, ou o nome da camada."""
    bruto = padroes.get(camada) or rf"\b{re.escape(camada)}\b"
    return re.compile(bruto, re.IGNORECASE)


def regra_do_arquivo(path: str, regras: list) -> dict:
    for regra in regras:
        for alvo in regra.get("arquivos") or []:
            if path == alvo or path.startswith(alvo.rstrip("/") + "/"):
                return regra
    return {}


def main() -> None:
    data = read_input()
    if not is_write_tool(data):
        sys.exit(0)

    camadas = config().get("camadas") or {}
    if not camadas.get("ativa"):
        sys.exit(0)

    path = rel_path(data)
    regra = regra_do_arquivo(path, camadas.get("regras") or [])
    if not regra:
        sys.exit(0)

    padroes = camadas.get("padroes") or {}
    proibidas = [(c, padrao_da_camada(c, padroes)) for c in regra.get("proibido") or []]
    if not proibidas:
        sys.exit(0)

    linhas = added_text(data).splitlines()
    findings = []
    for i, linha in enumerate(linhas):
        janela = "\n".join(linhas[max(0, i - 1) : i + 1])
        if EXEMPT.search(janela):
            continue
        for nome, padrao in proibidas:
            if padrao.search(linha):
                findings.append(
                    f"{path} ({regra.get('camada', '?')}) cita a camada {nome}: {linha.strip()[:110]}"
                )
                break

    if findings:
        block(
            "import contra a seta das camadas",
            findings,
            camadas.get("como_corrigir")
            or "A seta das camadas anda numa direcao so.",
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
