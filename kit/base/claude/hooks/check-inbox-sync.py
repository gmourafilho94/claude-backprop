#!/usr/bin/env python3
"""BLOQUEIA commit feito contra uma copia de artefato diferente da que o contrato registrou.

Para quando este repositorio consome contratos de OUTRO (um nucleo, uma API, um repo de schemas).
O padrao: quem detem o contrato propaga para ca um arquivo `docs/inbox/<slug>.md` com o `sha256`
dos artefatos NAQUELE momento — a versao contra a qual o contrato foi escrito. Este hook
recalcula o hash da copia local e compara antes de todo `git commit`.

Divergencia significa uma de duas coisas, e as duas doem:
  - a copia local foi editada a mao (artefato e COPIA; a fonte e o outro repositorio);
  - o artefato mudou la depois que o trabalho comecou.

Formato esperado no frontmatter do inbox:

    ---
    estado: pendente | em-andamento | entregue
    artefatos:
      api.yml: sha256:<64 hex>
    ---

Inerte se `docs/inbox/` nao existe — projeto que nao consome contrato de terceiro nao paga nada
por este hook estar instalado. Nao depende de PyYAML: le so o formato acima.
"""

import hashlib
import os
import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _hooklib import block, config, read_input, tool_name  # noqa: E402

COMMIT = re.compile(r"\bgit\s+(?:-[^\s]+\s+|--[^\s]+(?:=[^\s]+)?\s+)*commit\b")
PAR_SHA = re.compile(r"^\s+([\w.-]+):\s*(sha256:[0-9a-f]{64})\s*$")


def frontmatter(texto: str) -> str:
    linhas = texto.splitlines()
    if not linhas or linhas[0].strip() != "---":
        return ""
    for i in range(1, len(linhas)):
        if linhas[i].strip() == "---":
            return "\n".join(linhas[1:i])
    return ""


def campo(bruto: str, nome: str) -> str:
    for linha in bruto.splitlines():
        if linha.startswith(f"{nome}:"):
            return linha.split(":", 1)[1].strip()
    return ""


def artefatos(bruto: str) -> dict:
    achados, dentro = {}, False
    for linha in bruto.splitlines():
        if linha.startswith("artefatos:"):
            dentro = True
            continue
        if dentro:
            if not linha.startswith(" "):
                break
            m = PAR_SHA.match(linha)
            if m:
                achados[m.group(1)] = m.group(2)
    return achados


def main() -> None:
    data = read_input()
    if tool_name(data) != "Bash":
        sys.exit(0)

    command = (data.get("tool_input") or {}).get("command", "") or ""
    if not COMMIT.search(command):
        sys.exit(0)

    cfg = config().get("inbox") or {}
    dir_inbox = cfg.get("dir") or "docs/inbox"
    dir_artefatos = cfg.get("artefatos") or "docs/artifacts"

    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    inbox = os.path.join(root, *dir_inbox.split("/"))
    if not os.path.isdir(inbox):
        sys.exit(0)

    findings = []
    for nome_arq in sorted(os.listdir(inbox)):
        if not nome_arq.endswith(".md") or nome_arq == "README.md":
            continue
        try:
            with open(os.path.join(inbox, nome_arq), "r", encoding="utf-8") as fh:
                bruto = frontmatter(fh.read())
        except OSError:
            continue
        if not bruto or campo(bruto, "estado") == "entregue":
            continue

        for artefato, esperado in artefatos(bruto).items():
            local = os.path.join(root, *dir_artefatos.split("/"), artefato)
            if not os.path.isfile(local):
                findings.append(
                    f"{dir_inbox}/{nome_arq} espera {dir_artefatos}/{artefato}, que nao existe aqui"
                )
                continue
            with open(local, "rb") as fh:
                atual = "sha256:" + hashlib.sha256(fh.read()).hexdigest()
            if atual != esperado:
                findings.append(
                    f"{dir_artefatos}/{artefato} diverge do que {dir_inbox}/{nome_arq} registrou "
                    f"(esperado {esperado[:19]}..., local {atual[:19]}...)"
                )

    if findings:
        fonte = cfg.get("fonte") or "o repositorio que detem os contratos"
        sync = cfg.get("comando_sync") or "o comando de propagacao do outro repositorio"
        block(
            "commit contra copia de artefato fora do contrato",
            findings,
            f"  O artefato aqui e COPIA; a fonte e {fonte}. Nao edite a copia a mao.\n"
            "  1. Confira se o inbox registrou um conflito — se sim, o contrato mudou depois que\n"
            "     voce comecou: leia o que mudou antes de continuar o codigo.\n"
            f"  2. Para ressincronizar de proposito, rode: {sync}\n"
            "  3. Se o contrato ja foi entregue, mude `estado:` para `entregue` no inbox — este\n"
            "     hook para de olhar para ele.",
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
