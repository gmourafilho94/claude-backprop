"""A porta única para o GitHub e o git (desenho 0009).

Todo acesso passa por um `Executor`. Em produção ele chama `gh` e `git`; na suíte, um falso devolve as
respostas gravadas, sem rede. Nenhum script do kit chama `subprocess` direto.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path


class ErroGh(RuntimeError):
    pass


class Executor:
    """Roda `gh` e `git` de verdade."""

    def __init__(self, cwd: str | None = None):
        self.cwd = cwd

    def rodar(self, args: list[str], entrada: str | None = None, aceitar=(0,), cwd: str | None = None) -> str:
        p = subprocess.run(args, cwd=cwd or self.cwd, input=entrada, capture_output=True, text=True)
        if p.returncode not in aceitar:
            raise ErroGh(f"{' '.join(args[:4])}…: {p.stderr.strip()[:400]}")
        return p.stdout


class GitHub:
    def __init__(self, ex: Executor | None = None):
        self.ex = ex or Executor()
        self._repo: str | None = None
        self._login: str | None = None

    # --- identidade -------------------------------------------------------------------------------
    @property
    def repo(self) -> str:
        if self._repo is None:
            self._repo = self.ex.rodar(["gh", "repo", "view", "--json", "nameWithOwner", "-q",
                                        ".nameWithOwner"]).strip()
        return self._repo

    @property
    def login(self) -> str:
        if self._login is None:
            self._login = self.ex.rodar(["gh", "api", "user", "-q", ".login"]).strip()
        return self._login

    # --- chamadas ---------------------------------------------------------------------------------
    def api(self, caminho: str, metodo: str = "GET", campos: dict | None = None):
        args = ["gh", "api", "-X", metodo, caminho]
        for k, v in (campos or {}).items():
            args += ["-f", f"{k}={v}"]
        saida = self.ex.rodar(args)
        return json.loads(saida) if saida.strip() else None

    def graphql(self, consulta: str, variaveis: dict):
        corpo = json.dumps({"query": consulta, "variables": variaveis})
        saida = self.ex.rodar(["gh", "api", "graphql", "--input", "-"], entrada=corpo)
        dados = json.loads(saida)
        if dados.get("errors"):
            raise ErroGh(json.dumps(dados["errors"])[:400])
        return dados["data"]

    def pr_view(self, n: int, campos: list[str]) -> dict:
        saida = self.ex.rodar(["gh", "pr", "view", str(n), "--json", ",".join(campos)])
        return json.loads(saida)

    def pr_list(self, campos: list[str]) -> list[dict]:
        saida = self.ex.rodar(["gh", "pr", "list", "--state", "open", "--limit", "100", "--json",
                               ",".join(campos)])
        return json.loads(saida)

    def git(self, *args: str, aceitar=(0,)) -> str:
        return self.ex.rodar(["git", *args], aceitar=aceitar)


def dono_e_nome(repo: str) -> tuple[str, str]:
    dono, nome = repo.split("/", 1)
    return dono, nome


def ler_config(raiz: str | os.PathLike = ".") -> dict:
    """O bloco `pr` do `.claude/hooks/config.json`; vazio se não houver.

    Na sessão disparada, que roda no worktree do head do PR, o `PR_KIT_CONFIG` aponta para o config do
    checkout principal: o branch do PR pode ser anterior à instalação do kit."""
    p = Path(os.environ.get("PR_KIT_CONFIG") or Path(raiz) / ".claude" / "hooks" / "config.json")
    try:
        return json.loads(p.read_text()).get("pr", {}) or {}
    except (OSError, ValueError):
        return {}


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["config"]:
        print(json.dumps(ler_config(), ensure_ascii=False, indent=1))
    else:
        print("uso: _gh.py config", file=sys.stderr)
        sys.exit(2)
