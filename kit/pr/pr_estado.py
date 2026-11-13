#!/usr/bin/env python3
"""O estado dos PRs abertos e o que mudou desde a última leitura (desenho 0009, decisão 7).

    pr_estado.py [--estado .claude/reviews/watch-estado.json] [--json]

Lê os PRs abertos em que o usuário do `gh` é autor ou revisor, compara com a leitura anterior, grava a
nova e imprime um evento por linha, já com a ação da tabela do `/watch-pr`. Não há modelo aqui.

A primeira leitura de um PR só grava a base de comparação, sem evento.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gh import ErroGh, GitHub  # noqa: E402

CAMPOS = ["number", "title", "author", "headRefOid", "baseRefName", "mergeable", "reviewDecision",
          "statusCheckRollup", "reviews", "reviewRequests", "isDraft"]

# evento → (ação no PR do usuário, ação no PR de outro)
ACOES = {
    "revisao_nova": ("resolve", None),
    "ci_vermelho": ("preflight", None),
    "conflito": ("preflight", None),
    "aprovado": ("avisar_merge", None),
    "commit_novo": (None, "sugerir_check"),
}


def ci(checks: list[dict]) -> str:
    if not checks:
        return "nenhum"
    estados = [(c.get("conclusion") or c.get("state") or "") for c in checks]
    if any(e in ("FAILURE", "ERROR", "TIMED_OUT", "CANCELLED") for e in estados):
        return "vermelho"
    if any((c.get("status") or "") in ("QUEUED", "IN_PROGRESS", "PENDING") or c.get("state") == "PENDING"
           for c in checks):
        return "pendente"
    return "verde"


def resumo(pr: dict, login: str) -> dict:
    revisores = {(r.get("author") or {}).get("login") for r in pr.get("reviews") or []}
    pedidos = {(r.get("login") or r.get("name")) for r in pr.get("reviewRequests") or []}
    return {
        "titulo": pr["title"],
        "do_usuario": (pr.get("author") or {}).get("login") == login,
        "revisor": login in revisores or login in pedidos,
        "head": pr["headRefOid"],
        "revisoes_de_outros": sum(1 for r in pr.get("reviews") or []
                                  if (r.get("author") or {}).get("login") != login),
        "ci": ci(pr.get("statusCheckRollup") or []),
        "mergeable": pr.get("mergeable"),
        "aprovado": pr.get("reviewDecision") == "APPROVED",
        "rascunho": bool(pr.get("isDraft")),
    }


def eventos(antes: dict, agora: dict, n: int) -> list[dict]:
    if not antes:
        return []
    ev = []
    if agora["do_usuario"]:
        if agora["revisoes_de_outros"] > antes.get("revisoes_de_outros", 0):
            ev.append("revisao_nova")
        if agora["ci"] == "vermelho" and antes.get("ci") != "vermelho":
            ev.append("ci_vermelho")
        if agora["mergeable"] == "CONFLICTING" and antes.get("mergeable") != "CONFLICTING":
            ev.append("conflito")
        # rascunho aprovado não mescla (o PUT .../merge devolve 405): o aviso espera o "pronto"
        pronto = agora["aprovado"] and agora["mergeable"] == "MERGEABLE" and not agora["rascunho"]
        estava = (antes.get("aprovado") and antes.get("mergeable") == "MERGEABLE"
                  and not antes.get("rascunho"))
        if pronto and not estava:
            ev.append("aprovado")
    elif agora["revisor"] and agora["head"] != antes.get("head"):
        ev.append("commit_novo")
    saida = []
    for e in ev:
        acao = ACOES[e][0 if agora["do_usuario"] else 1]
        if acao:
            saida.append({"pr": n, "evento": e, "acao": acao, "titulo": agora["titulo"],
                          "head": agora["head"]})
    return saida


def ler(gh: GitHub, anterior: dict) -> tuple[dict, list[dict]]:
    login = gh.login
    novo, todos = {}, []
    for pr in gh.pr_list(CAMPOS):
        r = resumo(pr, login)
        if not (r["do_usuario"] or r["revisor"]):
            continue
        n = pr["number"]
        novo[str(n)] = r
        todos += eventos(anterior.get(str(n), {}), r, n)
    return novo, todos


def comando_merge(repo: str, n: int, head: str) -> str:
    return f"gh api -X PUT repos/{repo}/pulls/{n}/merge -f merge_method=merge -f sha={head}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--estado", default=".claude/reviews/watch-estado.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    caminho = Path(args.estado)
    try:
        anterior = json.loads(caminho.read_text())
    except (OSError, ValueError):
        anterior = {}
    gh = GitHub()
    try:
        novo, evs = ler(gh, anterior)
    except ErroGh as e:
        print(f"[watch-pr] erro: {e}", file=sys.stderr)
        return 2
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(novo, ensure_ascii=False, indent=1))
    for e in evs:
        if e["acao"] == "avisar_merge":
            e["comando"] = comando_merge(gh.repo, e["pr"], e["head"])
        print(json.dumps(e, ensure_ascii=False) if args.json else
              f"[watch-pr] #{e['pr']} {e['evento']} → {e['acao']}" + (f": {e['comando']}" if "comando" in e else ""))
    if not evs and not args.json:
        print(f"[watch-pr] sem evento ({len(novo)} PR(s) acompanhados)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
