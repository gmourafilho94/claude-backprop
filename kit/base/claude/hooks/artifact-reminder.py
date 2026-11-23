#!/usr/bin/env python3
"""AVISA (não bloqueia) que a fonte de um artefato mudou (CLAUDE.md, regra 12).

Fica em aviso de propósito: os três artefatos de `docs/artifacts/` são mantidos à mão (dívida
declarada em `docs/artifacts/README.md`), então bloquear aqui só ensinaria a desligar o hook.
Quando existir gerador, promova para exit 2.

O mapa fonte -> artefato vem de `config.json` -> `artefatos`.
"""

import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _hooklib import config, is_write_tool, read_input, rel_path, warn  # noqa: E402


def main() -> None:
    data = read_input()
    if not is_write_tool(data):
        sys.exit(0)

    path = rel_path(data)
    if path.startswith((".claude/", "docs/")) or path.endswith((".spec.ts", ".e2e-spec.ts")):
        sys.exit(0)

    for regra in config().get("artefatos") or []:
        sufixos = tuple(regra.get("sufixos") or ())
        if sufixos and path.endswith(sufixos):
            warn(
                "artefato desatualizado",
                f"{path} mudou ({regra.get('motivo', 'fonte mudou')}) — {regra.get('artefato')} precisa "
                "ser atualizado no MESMO commit, com a data de levantamento no topo. Artefato "
                "desatualizado é pior que nenhum: alguém decide a partir dele.",
            )
    sys.exit(0)


if __name__ == "__main__":
    main()
