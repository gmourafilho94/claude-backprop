#!/usr/bin/env python3
"""A mecânica do PR antes de pedir revisão (desenho 0009, decisões 4 e 5).

    preflight_pr.py [<n>] [--json] [--sem-local]

Sem número, usa o PR do branch atual. Cada checagem sai como `OK`, `AÇÃO` (corrigível, com o comando)
ou `FALHA`. O que é do repositório (base, rótulos proibidos, portas, limite) vem do bloco `pr` do
`.claude/hooks/config.json`.

Saída: 0 pronto, 1 há AÇÃO ou FALHA, 2 erro.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gh import ErroGh, GitHub, ler_config  # noqa: E402

CAMPOS = ["number", "title", "body", "author", "baseRefName", "headRefName", "headRefOid", "mergeable",
          "labels", "additions", "deletions", "changedFiles", "statusCheckRollup", "isDraft", "files"]

DESCRICAO_MINIMA = 80  # caracteres; abaixo disso não diz o que muda e por quê


def _item(nome, estado, detalhe, comando=None):
    return {"checagem": nome, "estado": estado, "detalhe": detalhe, "comando": comando}


def porta_ocupada(porta: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", porta)) == 0


def checar(pr: dict, cfg: dict, repo: str, padrao_base: str | None, diff_check: str | None,
           sonda_porta=porta_ocupada) -> list[dict]:
    n = pr["number"]
    itens = []

    # base: só o config sabe a base certa. A padrão do repositório pode ser justamente a errada (no
    # lucida, a padrão é a `main`, e os PRs miram a `staging`)
    base = cfg.get("base")
    if not base:
        itens.append(_item("base", "AÇÃO", f"mira `{pr['baseRefName']}`, mas sem `pr.base` no config não "
                           f"sei se é a certa (a padrão do repositório é `{padrao_base}`); configure o bloco `pr`"))
    elif pr["baseRefName"] != base:
        itens.append(_item("base", "AÇÃO", f"mira `{pr['baseRefName']}`, o repositório manda `{base}`",
                           f"gh api -X PATCH repos/{repo}/pulls/{n} -f base={base}"))
    else:
        itens.append(_item("base", "OK", f"`{pr['baseRefName']}`"))

    # CI no head atual
    checks = pr.get("statusCheckRollup") or []
    falhos = [c.get("name") or c.get("context") for c in checks
              if (c.get("conclusion") or c.get("state")) in ("FAILURE", "ERROR", "TIMED_OUT", "CANCELLED")]
    pendentes = [c for c in checks if (c.get("status") or "") in ("QUEUED", "IN_PROGRESS", "PENDING")
                 or c.get("state") == "PENDING"]
    arquivos = [f["path"] for f in pr.get("files") or []]
    ignora = cfg.get("ci_ignora", [])
    # o PR só toca o que o CI ignora (no lucida, markdown): não há CI nem suíte a rodar
    so_ignorados = bool(arquivos and ignora and all(any(fnmatch.fnmatch(a, g) for g in ignora)
                                                    for a in arquivos))
    if not checks:
        if cfg.get("sem_ci"):
            itens.append(_item("ci", "OK", "o repositório não tem CI em PR (`pr.sem_ci`)"))
        elif so_ignorados:
            itens.append(_item("ci", "OK", "o CI não roda para estes caminhos (`pr.ci_ignora`)"))
        else:
            reabrir = (f"gh api -X PATCH repos/{repo}/pulls/{n} -f state=closed && "
                       f"gh api -X PATCH repos/{repo}/pulls/{n} -f state=open")
            itens.append(_item("ci", "AÇÃO", "nenhum check no head; trocar a base não dispara o CI "
                               f"(eventos: {', '.join(cfg.get('ci_eventos', ['opened', 'synchronize', 'reopened']))})",
                               reabrir))
    elif falhos:
        itens.append(_item("ci", "FALHA", "checks vermelhos: " + ", ".join(map(str, falhos))))
    elif pendentes:
        itens.append(_item("ci", "AÇÃO", f"{len(pendentes)} check(s) rodando; repita quando terminarem"))
    else:
        itens.append(_item("ci", "OK", f"{len(checks)} check(s) verdes no head"))

    # conflito com a base
    mg = pr.get("mergeable")
    if mg == "CONFLICTING":
        itens.append(_item("conflito", "AÇÃO", f"conflito com `{pr['baseRefName']}`",
                           f"git fetch origin {pr['baseRefName']} && git merge origin/{pr['baseRefName']}"))
    elif mg == "UNKNOWN":
        itens.append(_item("conflito", "AÇÃO", "o GitHub ainda está calculando; repita em instantes"))
    else:
        itens.append(_item("conflito", "OK", "sem conflito"))

    # rótulos proibidos
    rotulos = {l["name"] for l in pr.get("labels") or []}
    proibidos = sorted(rotulos & set(cfg.get("rotulos_proibidos", [])))
    if proibidos:
        itens.append(_item("rotulos", "FALHA", "rótulo proibido: " + ", ".join(proibidos),
                           " && ".join(f"gh api -X DELETE repos/{repo}/issues/{n}/labels/{r}" for r in proibidos)))
    else:
        itens.append(_item("rotulos", "OK", "nenhum rótulo proibido"))

    # descrição
    corpo = (pr.get("body") or "").strip()
    if len(corpo) < DESCRICAO_MINIMA:
        itens.append(_item("descricao", "AÇÃO", f"descrição com {len(corpo)} caracteres; diga o que muda e "
                           "por quê (o `pr-relator` propõe uma)"))
    else:
        itens.append(_item("descricao", "OK", f"{len(corpo)} caracteres (o conteúdo é com o `pr-forma`)"))

    # tamanho
    linhas = (pr.get("additions") or 0) + (pr.get("deletions") or 0)
    tam = f"{pr.get('changedFiles', 0)} arquivo(s), +{pr.get('additions', 0)}/−{pr.get('deletions', 0)}"
    limite = cfg.get("limite_linhas")
    if limite and linhas > limite:
        itens.append(_item("tamanho", "AÇÃO", f"{tam}: acima de {limite} linhas; considere dividir"))
    else:
        itens.append(_item("tamanho", "OK", tam))

    # git diff --check
    if diff_check is None:
        itens.append(_item("diff_check", "OK", "não verificado (sem checkout do head aqui)"))
    elif diff_check.strip():
        itens.append(_item("diff_check", "AÇÃO", "espaço sobrando ou marcador de conflito:\n" +
                           diff_check.strip()[:800]))
    else:
        itens.append(_item("diff_check", "OK", "limpo"))

    # portas fixas da suíte
    for porta in cfg.get("portas", []):
        if so_ignorados:
            itens.append(_item(f"porta {porta}", "OK", "não se aplica: o PR não roda suíte"))
        elif sonda_porta(int(porta)):
            itens.append(_item(f"porta {porta}", "AÇÃO", "ocupada por outro processo; a suíte com porta fixa "
                               "vai falhar ou falar com o banco errado", f"ss -ltnp 'sport = :{porta}'"))
        else:
            itens.append(_item(f"porta {porta}", "OK", "livre"))

    if pr.get("isDraft"):
        itens.append(_item("rascunho", "AÇÃO", "o PR está como rascunho",
                           f"gh pr ready {n}"))
    return itens


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("n", nargs="?", type=int)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--sem-local", action="store_true", help="não roda git diff --check")
    args = ap.parse_args(argv)
    gh = GitHub()
    try:
        pr = gh.pr_view(args.n, CAMPOS) if args.n else json.loads(
            gh.ex.rodar(["gh", "pr", "view", "--json", ",".join(CAMPOS)]))
        padrao = gh.api(f"repos/{gh.repo}")["default_branch"]
        dc = None
        if not args.sem_local:
            try:
                gh.git("fetch", "-q", "origin", pr["baseRefName"])
                gh.git("cat-file", "-e", pr["headRefOid"])
                # sai com 2 quando acha problema, e o que achou vem no stdout
                dc = gh.git("diff", "--check", f"origin/{pr['baseRefName']}...{pr['headRefOid']}",
                            aceitar=(0, 1, 2))
            except ErroGh:
                dc = None  # sem o head aqui: o item diz "não verificado"
        itens = checar(pr, ler_config(), gh.repo, padrao, dc)
    except ErroGh as e:
        print(f"[preflight] erro: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"pr": pr["number"], "head": pr["headRefOid"], "itens": itens},
                         ensure_ascii=False, indent=1))
    else:
        for i in itens:
            print(f"[{i['estado']}] {i['checagem']}: {i['detalhe']}")
            if i["comando"] and i["estado"] != "OK":
                print(f"        → {i['comando']}")
    pronto = all(i["estado"] == "OK" for i in itens)
    print(f"[preflight] {'pronto para pedir revisão' if pronto else 'há o que corrigir'} "
          f"(PR #{pr['number']}, head {pr['headRefOid'][:7]})")
    return 0 if pronto else 1


if __name__ == "__main__":
    sys.exit(main())
