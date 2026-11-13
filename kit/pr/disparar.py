#!/usr/bin/env python3
"""O disparo das sessões próprias do `/preflight-pr` e do `/resolve-pr` (desenho 0009, decisão 2).

    disparar.py preflight <n>                     [--executar]
    disparar.py resolve <n>                       [--executar]
    disparar.py retomar <n> <arquivo-com-a-resposta> [--com-push] [--executar]
    disparar.py fechar <n> [--descartar]

Roda no checkout principal do repositório. Faz a parte mecânica e chama `claude -p` num worktree do head:

- **papel:** o `resolve` só atende PR cujo autor é o usuário do `gh`; PR de outro é `/review-pr`;
- **lock:** `.claude/reviews/pr-<n>.lock`, o mesmo do `/review-pr`, porque as duas sessões colidem;
- **worktree:** `../<repo>-resolve-pr-<n>` (ou `-preflight-pr-<n>`), destacado no head do PR;
- **agentes:** os de `agentes/` do kit, passados por `--agents`, e não lidos do branch do PR;
- **prompt:** o de `prompts/`, que só recebe o número do PR, o caminho do kit e, no resolve, o relato da
  rodada anterior. Nada da conversa de quem chama entra aqui;
- **saída:** o relato vai para `.claude/reviews/pr-<n>-<tipo>.md` e o `session_id` para
  `.claude/reviews/pr-<n>-<tipo>.json`, de onde o `retomar` o lê.

Sem `--executar`, imprime o comando. Saídas: 0 ok, 1 falha do disparo, 3 recusado (papel, lock, árvore suja).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
from _gh import ErroGh, Executor, GitHub, ler_config  # noqa: E402

PROMPTS = KIT / "prompts"
AGENTES = KIT / "agentes"

# o que cada prompt pode receber; o teste confere que o arquivo não pede mais nada
PERMITIDOS = {"preflight": {"PR", "KIT"}, "resolve": {"PR", "KIT", "RELATO"}}

# a sessão disparada coordena; os papéis com modelo próprio são os agentes
MODELO = {"preflight": "sonnet", "resolve": "sonnet"}
AGENTES_DO = {"preflight": ["pr-forma", "pr-relator"],
              "resolve": ["pr-triador", "pr-planejador", "pr-escritor"]}

LEITURA = ["Read", "Grep", "Glob", "Task", "Bash(gh pr view *)", "Bash(gh pr diff *)",
           "Bash(gh pr checks *)", "Bash(git log *)", "Bash(git show *)", "Bash(git diff *)",
           "Bash(git status *)", "Bash(git rev-parse *)", "Bash(ls *)"]


class Recusa(Exception):
    pass


# --- prompts e agentes -------------------------------------------------------------------------------
def marcadores(texto: str) -> set[str]:
    return set(re.findall(r"\{\{([A-Z_]+)\}\}", texto))


def montar_prompt(tipo: str, valores: dict[str, str]) -> str:
    texto = (PROMPTS / f"{tipo}.md").read_text()
    pedidos = marcadores(texto)
    extras = pedidos - PERMITIDOS[tipo]
    if extras:
        raise ValueError(f"o prompt {tipo} pede {sorted(extras)}, fora do que o desenho deixa passar")
    for k in pedidos:
        texto = texto.replace("{{" + k + "}}", valores[k])
    return texto


def ler_agente(nome: str) -> dict:
    """O arquivo do agente (frontmatter + corpo) no formato do `--agents`."""
    texto = (AGENTES / f"{nome}.md").read_text()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", texto, re.S)
    if not m:
        raise ValueError(f"agente {nome} sem frontmatter")
    meta = {}
    for linha in m.group(1).splitlines():
        if ":" in linha:
            k, v = linha.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    ag = {"description": meta["description"], "prompt": m.group(2).strip(), "model": meta["model"]}
    if meta.get("tools"):
        ag["tools"] = [t.strip() for t in meta["tools"].split(",")]
    return ag


def agentes_json(tipo: str) -> dict:
    return {nome: ler_agente(nome) for nome in AGENTES_DO[tipo]}


def ferramentas(tipo: str, cfg: dict, branch: str | None, com_push: bool) -> list[str]:
    kit = f"python3 {KIT}"
    fs = LEITURA + [f"Bash({kit}/preflight_pr.py *)", f"Bash({kit}/pr_threads.py listar *)",
                    f"Bash({kit}/_gh.py config)"]
    if tipo == "resolve":
        fs += ["Edit", "Write", "Bash(git add *)", "Bash(git commit *)", "Bash(git fetch *)",
               "Bash(git merge *)", f"Bash({kit}/pr_threads.py remapear *)"]
        if cfg.get("verificacao"):
            fs.append(f"Bash({cfg['verificacao']}*)")
        if cfg.get("instalacao"):
            # o merge da base pode mudar o lockfile; a sessão reinstala com o mesmo comando
            fs.append(f"Bash({cfg['instalacao']})")
        if com_push:
            # só na retomada com o aval: o push do head para o branch do PR e as respostas
            fs += [f"Bash(git push origin HEAD:{branch})", f"Bash({kit}/pr_threads.py responder *)"]
    return fs


# --- o mecânico antes do disparo --------------------------------------------------------------------
def caminho_worktree(raiz: Path, tipo: str, n: int) -> Path:
    return raiz.parent / f"{raiz.name}-{tipo}-pr-{n}"


def dir_trabalho(raiz: Path, n: int) -> Path:
    """Onde a sessão disparada lê o relato anterior e grava as respostas. Fica fora de `.claude/**`,
    que o `claude -p` não escreve, e fora do worktree, para não sujar a árvore do PR."""
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    d = base / "claude-pr" / raiz.name / f"pr-{n}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def conferir_papel(gh: GitHub, n: int) -> dict:
    pr = gh.pr_view(n, ["number", "author", "headRefName", "headRefOid", "baseRefName", "state"])
    if pr["state"] != "OPEN":
        raise Recusa(f"o PR #{n} está {pr['state']}")
    autor = (pr.get("author") or {}).get("login")
    if autor != gh.login:
        raise Recusa(f"o PR #{n} é de {autor}, e não de {gh.login}: PR de outro é revisão, use o /review-pr")
    return pr


def conferir_lock(raiz: Path, n: int, worktree: Path) -> None:
    lock = raiz / ".claude" / "reviews" / f"pr-{n}.lock"
    if not lock.exists():
        return
    dados = dict(l.split(": ", 1) for l in lock.read_text().splitlines() if ": " in l)
    if dados.get("session", "").startswith("resolve-pr"):
        return  # é a rodada anterior deste fluxo
    wt = Path(dados.get("worktree", ""))
    if wt.exists():
        raise Recusa(f"o PR #{n} está em revisão pela sessão {dados.get('session')} (worktree {wt}); "
                     "revisar e resolver ao mesmo tempo duplica escrita no PR")


def gravar_lock(raiz: Path, n: int, worktree: Path, head: str) -> None:
    d = raiz / ".claude" / "reviews"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"pr-{n}.lock").write_text(
        f"session: resolve-pr\nworktree: {worktree}\nhead_sha: {head}\n"
        f"started_at: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}\n")


def instalar(gh: GitHub, wt: Path, cfg: dict) -> None:
    """As dependências do worktree, antes do disparo. O worktree novo não tem as pastas ignoradas pelo git
    (`node_modules`…), e a sessão disparada não as instala sozinha: o `-p` nega o que não está no
    `--allowedTools`, e o `settings.json` de um worktree que nunca foi aberto à mão é ignorado."""
    cmd = cfg.get("instalacao")
    if not cmd:
        return
    try:
        gh.ex.rodar(shlex.split(cmd), cwd=str(wt))
    except ErroGh as e:
        raise Recusa(f"a instalação no worktree {wt} falhou ({cmd}): {e}") from e


def preparar_worktree(gh: GitHub, tipo: str, n: int, pr: dict, raiz: Path, cfg: dict | None = None) -> Path:
    wt = caminho_worktree(raiz, tipo, n)
    gh.git("fetch", "-q", "origin", f"pull/{n}/head")
    if not wt.exists():
        gh.git("worktree", "add", "--detach", str(wt), pr["headRefOid"])
        if tipo == "resolve":
            instalar(gh, wt, cfg or {})
        return wt
    sujo = gh.ex.rodar(["git", "-C", str(wt), "status", "--porcelain"]).strip()
    if sujo:
        raise Recusa(f"o worktree {wt} tem mudança sem commit; termine ou descarte antes de outra rodada")
    local = gh.ex.rodar(["git", "-C", str(wt), "rev-parse", "HEAD"]).strip()
    if local != pr["headRefOid"]:
        if tipo == "resolve":
            # commit local que não subiu é a rodada parada antes do push: retome, não refaça
            if not _ancestral(gh, wt, local, pr):
                raise Recusa(f"o worktree {wt} tem commit que não está no PR; use `retomar` ou descarte")
        gh.ex.rodar(["git", "-C", str(wt), "checkout", "-q", "--detach", pr["headRefOid"]])
    if tipo == "resolve":
        instalar(gh, wt, cfg or {})
    return wt


def commits_fora_do_remoto(gh: GitHub, wt: Path) -> list[str]:
    """Os commits do worktree que nenhum ref remoto alcança. O worktree é destacado, então o
    `git worktree remove` os deixaria só como objeto solto, sem aviso."""
    saida = gh.ex.rodar(["git", "-C", str(wt), "rev-list", "HEAD", "--not", "--remotes"])
    return saida.split()


def _ancestral(gh: GitHub, wt: Path, local: str, pr: dict) -> bool:
    try:
        gh.ex.rodar(["git", "-C", str(wt), "merge-base", "--is-ancestor", local, pr["headRefOid"]])
        return True
    except ErroGh:
        return False


# --- a chamada ---------------------------------------------------------------------------------------
def comando(tipo: str, prompt: str, agentes_arq: str, fs: list[str], dirs: list[str],
            resume: str | None = None) -> list[str]:
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--agents", agentes_arq,
           "--allowedTools", ",".join(fs)]
    for d in dirs:
        cmd += ["--add-dir", d]
    if resume:
        return cmd + ["--resume", resume]
    return cmd + ["--model", MODELO[tipo],
                  "--permission-mode", "acceptEdits" if tipo == "resolve" else "default"]


def executar(cmd: list[str], cwd: Path, raiz: Path, n: int, tipo: str) -> int:
    env = dict(os.environ, CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="0",
               PR_KIT_CONFIG=str(raiz / ".claude" / "hooks" / "config.json"))
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    try:
        out = json.loads(p.stdout)
    except ValueError:
        print(p.stdout[-2000:], p.stderr[-2000:], sep="\n", file=sys.stderr)
        return 1
    d = raiz / ".claude" / "reviews"
    d.mkdir(parents=True, exist_ok=True)
    quando = dt.datetime.now().astimezone().isoformat(timespec="minutes")
    with open(d / f"pr-{n}-{tipo}.md", "a") as f:
        f.write(f"\n\n## {quando} — sessão {out.get('session_id')}\n\n{out.get('result', '')}\n")
    (d / f"pr-{n}-{tipo}.json").write_text(json.dumps(
        {"session_id": out.get("session_id"), "worktree": str(cwd), "custo_usd": out.get("total_cost_usd"),
         "em": quando}, indent=1))
    print(out.get("result", ""))
    print(f"\n[disparo] sessão {out.get('session_id')} · US$ {out.get('total_cost_usd')} · "
          f"relato em .claude/reviews/pr-{n}-{tipo}.md")
    return 0 if not out.get("is_error") else 1


def main(argv=None, gh: GitHub | None = None, raiz: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="tipo", required=True)
    p = sub.add_parser("preflight"); p.add_argument("n", type=int)
    r = sub.add_parser("resolve"); r.add_argument("n", type=int)
    t = sub.add_parser("retomar"); t.add_argument("n", type=int); t.add_argument("arquivo")
    t.add_argument("--com-push", action="store_true")
    f = sub.add_parser("fechar"); f.add_argument("n", type=int)
    f.add_argument("--descartar", action="store_true",
                   help="remove mesmo com commit que não subiu (perde a rodada parada antes do push)")
    for s in (p, r, t):
        s.add_argument("--executar", action="store_true")
    args = ap.parse_args(argv)
    raiz = raiz or Path.cwd()
    gh = gh or GitHub(Executor(str(raiz)))
    cfg = ler_config(raiz)
    reviews = raiz / ".claude" / "reviews"

    try:
        if args.tipo == "fechar":
            wts = [w for w in (caminho_worktree(raiz, t, args.n) for t in ("resolve", "preflight"))
                   if w.exists()]
            if not args.descartar:
                gh.git("fetch", "-q", "origin")
                for wt in wts:
                    soltos = commits_fora_do_remoto(gh, wt)
                    if soltos:
                        raise Recusa(f"o worktree {wt} tem {len(soltos)} commit(s) que não subiram "
                                     f"({', '.join(c[:9] for c in soltos)}): é a rodada parada antes do "
                                     "push. Retome com `retomar --com-push`, ou rode `fechar --descartar` "
                                     "para perder esses commits")
            for wt in wts:
                gh.git("worktree", "remove", str(wt))
            lock = reviews / f"pr-{args.n}.lock"
            if lock.exists() and "session: resolve-pr" in lock.read_text():
                lock.unlink()
            print(f"[disparo] worktrees e lock do #{args.n} removidos; os relatos ficam")
            return 0

        if args.tipo == "retomar":
            arq_estado = reviews / f"pr-{args.n}-resolve.json"
            if not arq_estado.exists():
                raise Recusa(f"o PR #{args.n} não tem rodada de resolve para retomar; comece com `resolve`")
            estado = json.loads(arq_estado.read_text())
            if not Path(estado.get("worktree", "")).is_dir():
                raise Recusa(f"o worktree da rodada ({estado.get('worktree')}) não existe mais (o `fechar` "
                             "o removeu?); comece outra rodada com `resolve`")
            pr = conferir_papel(gh, args.n)
            arq = _agentes_tmp("resolve")
            cmd = comando("resolve", Path(args.arquivo).read_text(), arq,
                          ferramentas("resolve", cfg, pr["headRefName"], args.com_push),
                          [str(dir_trabalho(raiz, args.n))], resume=estado["session_id"])
            cwd = Path(estado["worktree"])
        else:
            pr = conferir_papel(gh, args.n) if args.tipo == "resolve" else gh.pr_view(
                args.n, ["number", "author", "headRefName", "headRefOid", "baseRefName", "state"])
            wt = caminho_worktree(raiz, args.tipo, args.n)
            if args.tipo == "resolve":
                conferir_lock(raiz, args.n, wt)
            if args.executar:
                wt = preparar_worktree(gh, args.tipo, args.n, pr, raiz, cfg)
                if args.tipo == "resolve":
                    gravar_lock(raiz, args.n, wt, pr["headRefOid"])
            valores = {"PR": str(args.n), "KIT": str(KIT)}
            if args.tipo == "resolve":
                # sempre um caminho: na primeira rodada o arquivo não existe, e o prompt diz o que fazer
                trabalho = dir_trabalho(raiz, args.n)
                relato = trabalho / "relato-anterior.md"
                anterior = reviews / f"pr-{args.n}-resolve.md"
                if anterior.exists():
                    relato.write_text(anterior.read_text())
                elif relato.exists():
                    relato.unlink()
                valores["RELATO"] = str(relato)
            dirs = [str(dir_trabalho(raiz, args.n))] if args.tipo == "resolve" else []
            cmd = comando(args.tipo, montar_prompt(args.tipo, valores), _agentes_tmp(args.tipo),
                          ferramentas(args.tipo, cfg, pr["headRefName"], False), dirs)
            cwd = wt
    except Recusa as e:
        print(f"[disparo] recusado: {e}", file=sys.stderr)
        return 3

    if not args.executar:
        print(f"(cd {shlex.quote(str(cwd))} && {shlex.join(cmd)})")
        return 0
    return executar(cmd, cwd, raiz, args.n, "resolve" if args.tipo == "retomar" else args.tipo)


def _agentes_tmp(tipo: str) -> str:
    fd, caminho = tempfile.mkstemp(prefix=f"pr-agentes-{tipo}-", suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(agentes_json(tipo), f, ensure_ascii=False)
    return caminho


if __name__ == "__main__":
    sys.exit(main())
