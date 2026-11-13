#!/usr/bin/env python3
"""As threads de revisão de um PR (desenho 0009, decisão 4).

    pr_threads.py listar <n> [--desde ISO | --desde-sha SHA]
    pr_threads.py responder <n> <respostas.json> [--sem-fechar] [--dry-run]
    pr_threads.py remapear <de> <para> <arquivo-citado> <texto> [--saida arquivo]

`listar` pagina até o fim: a listagem de uma página só deu "0 abertas" com 12 novas na rodada 5 do
lucida #196, que tinha 114 threads.

`responder` lê uma lista `[{"thread": "PRRT_…", "corpo": "…"}]`, posta cada resposta e fecha só as
threads que o usuário do `gh` abriu. As de outro revisor ficam abertas para ele. Cada passo sai numa
linha assim que acontece; numa falha, ele para com saída 1, e rodar de novo não reposta a resposta que
já é a última da thread.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gh import ErroGh, GitHub, dono_e_nome  # noqa: E402

CONSULTA_THREADS = """
query($owner: String!, $name: String!, $number: Int!, $cursor: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    reviewThreads(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes { id isResolved isOutdated path line originalLine
        abertura: comments(first: 1) { nodes { databaseId author { login } createdAt body } }
        ultima: comments(last: 1) { nodes { databaseId author { login } createdAt body } }
      } } } } }"""

FECHAR = """mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { id isResolved } } }"""


def _no(c: dict) -> dict:
    n = (c.get("nodes") or [{}])[0]
    return {"id": n.get("databaseId"), "autor": (n.get("author") or {}).get("login"),
            "em": n.get("createdAt"), "corpo": n.get("body", "")}


def listar(gh: GitHub, n: int) -> list[dict]:
    dono, nome = dono_e_nome(gh.repo)
    threads, cursor = [], None
    while True:
        dados = gh.graphql(CONSULTA_THREADS, {"owner": dono, "name": nome, "number": n,
                                              "cursor": cursor})
        rt = dados["repository"]["pullRequest"]["reviewThreads"]
        for t in rt["nodes"]:
            ab, ul = _no(t["abertura"]), _no(t["ultima"])
            threads.append({
                "thread": t["id"], "resolvida": t["isResolved"], "desatualizada": t["isOutdated"],
                "caminho": t["path"], "linha": t["line"] or t["originalLine"],
                "abriu": ab["autor"], "aberta_em": ab["em"], "comentario_id": ab["id"],
                "abertura": ab["corpo"], "ultimo": ul["autor"], "ultima_em": ul["em"],
                "ultima": ul["corpo"], "do_usuario": ab["autor"] == gh.login,
            })
        if not rt["pageInfo"]["hasNextPage"]:
            return threads
        cursor = rt["pageInfo"]["endCursor"]


def separar(threads: list[dict], login: str, desde: str | None) -> dict:
    """As listas que a triagem usa. `desde` é um instante ISO; as comparações são de texto, o que vale
    para o formato UTC com `Z` que a API devolve."""
    def nova(t):
        return desde is None or (t["ultima_em"] or "") > desde
    return {
        "abertas": [t for t in threads if not t["resolvida"]],
        "novas": [t for t in threads if not t["resolvida"] and nova(t) and t["ultimo"] != login],
        # o revisor fechou sem que o usuário respondesse: recebe resposta, sem reabrir
        "fechadas_sem_resposta": [t for t in threads if t["resolvida"] and not t["do_usuario"]
                                  and t["ultimo"] != login and nova(t)],
    }


def ja_respondida(t: dict, corpo: str, login: str) -> bool:
    """A última palavra da thread já é esta resposta: uma rodada anterior postou e parou antes do fim."""
    return t["ultimo"] == login and (t["ultima"] or "").strip() == corpo.strip()


def responder(gh: GitHub, n: int, respostas: list[dict], fechar: bool = True,
              dry_run: bool = False, ao_registrar=None) -> list[dict]:
    """Posta e fecha thread a thread. Cada passo vai para `ao_registrar` assim que acontece, para que
    uma falha no meio não apague o que já foi feito. Rodar de novo é seguro: a resposta que já é a
    última da thread não é postada outra vez, e só falta fechar."""
    por_id = {t["thread"]: t for t in listar(gh, n)}
    feito = []

    def registrar(item: dict) -> None:
        feito.append(item)
        if ao_registrar:
            ao_registrar(item)

    for r in respostas:
        t = por_id.get(r["thread"])
        if t is None:
            registrar({"thread": r["thread"], "resultado": "thread inexistente"})
            continue
        fecha = fechar and t["do_usuario"] and not t["resolvida"]
        repetida = ja_respondida(t, r["corpo"], gh.login)
        item = {"thread": t["thread"], "abriu": t["abriu"],
                "resultado": "já respondida" if repetida else "respondida", "fechada": False}
        if dry_run:
            registrar(dict(item, fechada=fecha))
            continue
        postada = repetida
        try:
            if not repetida:
                gh.api(f"repos/{gh.repo}/pulls/{n}/comments/{t['comentario_id']}/replies", "POST",
                       {"body": r["corpo"]})
                postada = True
            if fecha:
                gh.graphql(FECHAR, {"id": t["thread"]})
                item["fechada"] = True
        except ErroGh as e:
            # a resposta pode ter entrado e o fechamento não: o registro diz em que passo parou
            registrar(dict(item, resultado="falhou", postada=postada,
                           passo="fechar" if postada else "responder", erro=str(e)))
            raise ErroResponder(feito) from e
        registrar(item)
    return feito


def validar_respostas(respostas) -> str | None:
    """O problema do arquivo de respostas, ou None. Roda antes de qualquer escrita no PR."""
    if not isinstance(respostas, list):
        return "o arquivo tem que ser uma lista JSON"
    for i, r in enumerate(respostas):
        if not (isinstance(r, dict) and isinstance(r.get("thread"), str)
                and isinstance(r.get("corpo"), str) and r["corpo"].strip()):
            return f"a entrada {i} não tem `thread` e `corpo` de texto: {json.dumps(r, ensure_ascii=False)[:200]}"
    return None


class ErroResponder(Exception):
    """Falha no meio do `responder`; `feito` traz cada thread até a que falhou, inclusive."""

    def __init__(self, feito: list[dict]):
        super().__init__(feito[-1].get("erro", "falha") if feito else "falha")
        self.feito = feito


# --- remapear ----------------------------------------------------------------------------------------
def mapa_de_linhas(antes: list[str], depois: list[str]) -> dict[int, int]:
    """Linha (1-based) da versão antiga → linha da nova. A que não mudou vai para a mesma linha; a
    k-ésima linha de um trecho reescrito vai para a k-ésima do trecho que o substituiu (se o novo é
    menor, para a última dele); a apagada, para a linha seguinte."""
    m: dict[int, int] = {}
    sm = difflib.SequenceMatcher(a=antes, b=depois, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        for k, i in enumerate(range(i1, i2)):
            if tag == "equal":
                m[i + 1] = j1 + k + 1
            elif tag == "replace":
                m[i + 1] = j1 + min(k, j2 - j1 - 1) + 1
            else:  # delete
                m[i + 1] = min(j1 + 1, max(len(depois), 1))
    return m


def remapear_texto(texto: str, mapa: dict[int, int], nome: str) -> str:
    def troca(mo):
        a = int(mo.group(2))
        b = mo.group(4)
        novo = f"{mo.group(1)}{mapa.get(a, a)}"
        if b:
            novo += f"{mo.group(3)}{mapa.get(int(b), int(b))}"
        return novo
    base = re.escape(Path(nome).name)
    padrao = rf"(\bl\.|{base}:)(\d+)(?:(-)(\d+))?"
    return re.sub(padrao, troca, texto)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("listar"); a.add_argument("n", type=int)
    a.add_argument("--desde"); a.add_argument("--desde-sha")
    r = sub.add_parser("responder"); r.add_argument("n", type=int); r.add_argument("arquivo")
    r.add_argument("--sem-fechar", action="store_true"); r.add_argument("--dry-run", action="store_true")
    m = sub.add_parser("remapear"); m.add_argument("de"); m.add_argument("para")
    m.add_argument("citado"); m.add_argument("texto"); m.add_argument("--saida")
    args = ap.parse_args(argv)
    gh = GitHub()

    if args.cmd == "listar":
        desde = args.desde
        if args.desde_sha:
            desde = gh.api(f"repos/{gh.repo}/commits/{args.desde_sha}")["commit"]["committer"]["date"]
        print(json.dumps(separar(listar(gh, args.n), gh.login, desde), ensure_ascii=False, indent=1))
    elif args.cmd == "responder":
        try:
            respostas = json.loads(Path(args.arquivo).read_text())
        except ValueError as e:
            respostas, problema = None, f"JSON inválido: {e}"
        else:
            problema = validar_respostas(respostas)
        if problema:
            print(f"[responder] {args.arquivo}: {problema}. Formato: "
                  '[{"thread": "PRRT_…", "corpo": "…"}]. Nada foi postado.', file=sys.stderr)
            return 2

        def imprimir(item: dict) -> None:
            print(json.dumps(item, ensure_ascii=False), flush=True)
        try:
            responder(gh, args.n, respostas, not args.sem_fechar, args.dry_run, imprimir)
        except ErroResponder as e:
            print(f"[responder] parou na thread {e.feito[-1]['thread']}: {e}. As linhas acima são o que "
                  "já foi feito; rodar de novo não reposta o que já entrou.", file=sys.stderr)
            return 1
    else:
        antes = gh.git("show", f"{args.de}:{args.citado}").splitlines()
        depois = gh.git("show", f"{args.para}:{args.citado}").splitlines()
        saida = remapear_texto(Path(args.texto).read_text(), mapa_de_linhas(antes, depois), args.citado)
        Path(args.saida or args.texto).write_text(saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
