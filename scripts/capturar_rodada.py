#!/usr/bin/env python3
"""Captura o OBSERVÁVEL de uma rodada do backpropagation e faz append em docs/acompanhamento/rodadas.csv.

    task rodada:capturar -- <repo> [M-NNNN] [--desde AAAA-MM-DD] [--dry-run]

Lê, no repositório alvo (só leitura — regra 4 deste repo):
  - docs/mudancas/M-*.md  → status, escopo declarado, testes no disco, artefatos, ## Confronto (veredito + causas)
  - git                    → arquivos mudados desde `expectativa_commit:` (working tree + commits) vs `arquivos:`
  - docs/inbox/*.md        → proposta citada na origem ainda `aguardando-veredito`
E na transcrição da sessão (~/.claude/projects/<repo>/*.jsonl), desde a data da ficha:
  - comandos /expectativa, /confrontar, /session-end · subagentes chamados · hooks que negaram · mensagens do usuário
Na ficha fechada, o tempo do loop (desenho 0008): da primeira escrita da ficha nas transcrições,
subagentes incluídos, ao primeiro commit com `status: fechada`, com a parcial no commit da expectativa.

Só o mecânico ganha `causa_proposta` (desenho 0001): fora do escopo → I; teste declarado ausente → E;
artefato declarado parado → R. Todo o resto sai com causa vazia — é pessoa quem preenche.
Idempotente: a chave (repo, mudanca, evento, evidencia) não entra duas vezes.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
from fnmatch import fnmatch

AQUI = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(AQUI, "..", "docs", "acompanhamento", "rodadas.csv")
COLUNAS = ["data", "rodada", "repo", "mudanca", "contrato", "etapa", "evento", "esperado_pelo_desenho",
           "observado", "resultado", "causa_proposta", "evidencia", "fonte", "nota"]
SEMPRE = ("docs/mudancas/", "TODO.md", "CHANGELOG.md")
COMANDOS = ("expectativa", "confrontar", "session-end")


# ---------- ficha ----------
def frontmatter(texto):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", texto, re.S)
    return (m.group(1), m.group(2)) if m else ("", texto)


def campo(fm, nome):
    m = re.search(rf"^{nome}:[ \t]*(.*?)[ \t]*(#.*)?$", fm, re.M)
    return (m.group(1) if m else "").strip().strip('"')


def lista(fm, nome):
    m = re.search(rf"^{nome}:.*\n((?:[ \t]+(?:-|#)[^\n]*\n?)*)", fm, re.M)
    if not m:
        inline = campo(fm, nome)
        return [x.strip() for x in inline.strip("[]").split(",") if x.strip()] if inline.startswith("[") else []
    return [re.sub(r"^\s*-\s*", "", l).strip().strip('"') for l in m.group(1).splitlines() if l.strip() and not l.strip().startswith("#")]


def bate(caminho, glob):
    if caminho == glob or caminho.startswith(glob.rstrip("/") + "/"):
        return True
    if glob.endswith("/"):
        return caminho.startswith(glob)
    if fnmatch(caminho, glob):
        return True
    if "**" in glob:
        return re.match("^" + re.escape(glob).replace(r"\*\*/", "(.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*") + "$", caminho) is not None
    return False


def secao_confronto(corpo):
    m = re.search(r"^## Confronto\n(.*?)(?=^## |\Z)", corpo, re.S | re.M)
    s = m.group(1) if m else ""
    # Aceita palavra entre «Veredito» e os dois-pontos («Veredito final:», «Veredito do re-confronto:»);
    # o `(?!\s*\|)` segue barrando o exemplo do TEMPLATE, «CONFORME | DIVERGE».
    pat = r"Veredito[^\n:*|]{0,30}:?\**:?\s*\**\s*(CONFORME|DIVERGE)\b(?!\s*\|)"
    # O veredito que vale é o ÚLTIMO: um confronto que deu DIVERGE e um re-confronto que deu
    # CONFORME ficam na mesma seção (M-0010 e M-0013 do Resultados).
    vereditos = re.findall(pat, s)
    preenchido = bool(vereditos)
    causas = re.findall(r"^\s*-\s*`([EIRD?])`", s, re.M) if preenchido else []
    return preenchido, (vereditos[-1] if vereditos else ""), causas


# ---------- git ----------
def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def mudados(root, desde):
    arq = set()
    for l in git(root, "status", "--porcelain", "--untracked-files=all").splitlines():
        if len(l) > 3:
            c = l[3:].strip()
            c = c.split(" -> ", 1)[1] if " -> " in c else c
            arq.add(c.strip('"'))
    if desde:
        arq |= {l.strip() for l in git(root, "diff", "--name-only", f"{desde}..HEAD").splitlines() if l.strip()}
    return arq


def data_da_ficha(root, rel):
    d = git(root, "log", "--diff-filter=A", "--format=%cs", "--", rel).strip().splitlines()
    if d:
        return d[-1]
    return dt.date.fromtimestamp(os.path.getmtime(os.path.join(root, rel))).isoformat()


def momento(iso):
    """ISO do git (`-03:00`) ou da transcrição (`Z`) → datetime com fuso."""
    return dt.datetime.fromisoformat(iso.strip().replace("Z", "+00:00"))


def quando_do_commit(root, sha):
    iso = git(root, "show", "-s", "--format=%cI", sha).strip()
    return momento(iso) if iso else None


def commit_de_fechamento(root, rel):
    """O primeiro commit em que a ficha está `fechada`: é onde o loop termina (desenho 0008)."""
    for l in git(root, "log", "--reverse", "--format=%H %cI", "--", rel).splitlines():
        sha, iso = l.split(" ", 1)
        if campo(frontmatter(git(root, "show", f"{sha}:{rel}"))[0], "status") == "fechada":
            return sha[:7], momento(iso)
    return None, None


def minutos(a, b):
    return round((b - a).total_seconds() / 60)


# ---------- transcrição ----------
def pasta_transcricao(root):
    slug = os.path.abspath(root).replace("/", "-").replace("_", "-")
    return os.path.join(os.path.expanduser("~"), ".claude", "projects", slug)


def todas_as_transcricoes():
    """As transcrições de TODAS as pastas de projeto, com as dos subagentes: o loop de um repositório
    pode ser conduzido de outra pasta — o claude-orchestrator orquestra os demais."""
    raiz = os.path.join(os.path.expanduser("~"), ".claude", "projects")
    if not os.path.isdir(raiz):
        return []
    arqs = []
    for projeto in sorted(os.listdir(raiz)):
        pasta = os.path.join(raiz, projeto)
        if not os.path.isdir(pasta):
            continue
        arqs += [os.path.join(pasta, n) for n in sorted(os.listdir(pasta)) if n.endswith(".jsonl")]
        for n in sorted(os.listdir(pasta)):
            sub = os.path.join(pasta, n, "subagents")
            if os.path.isdir(sub):
                arqs += [os.path.join(sub, s) for s in sorted(os.listdir(sub)) if s.endswith(".jsonl")]
    return arqs


def nascimento_da_ficha(root, rel):
    """A primeira escrita do arquivo da ficha em qualquer transcrição, de qualquer pasta de projeto e
    subagentes incluídos — quem escreve a ficha é o qa-tester, e a sessão pode ser a do orchestrator.
    Casa pelo caminho ABSOLUTO: repositórios diferentes têm fichas com o mesmo nome. É onde o loop
    começa (desenho 0008)."""
    alvo = os.path.normpath(os.path.join(root, rel))
    nome, primeiro, onde = os.path.basename(rel), None, None
    for arq in todas_as_transcricoes():
        for line in open(arq, encoding="utf-8", errors="replace"):
            if nome not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            c = d.get("message", {}).get("content")
            if d.get("type") != "assistant" or not isinstance(c, list):
                continue
            for x in c:
                if (x.get("type") == "tool_use" and x.get("name") in ("Write", "Edit", "MultiEdit")
                        and os.path.normpath(str(x.get("input", {}).get("file_path", ""))) == alvo):
                    ts = d.get("timestamp", "")
                    if ts and (primeiro is None or momento(ts) < primeiro):
                        primeiro, onde = momento(ts), arq
    if primeiro and os.sep + "subagents" + os.sep in onde:
        # O qa-tester escreve os testes antes e a ficha perto do fim: a expectativa começou quando ele
        # começou, que é o primeiro registro da transcrição dele.
        for line in open(onde, encoding="utf-8", errors="replace"):
            try:
                ts = json.loads(line).get("timestamp", "")
            except ValueError:
                continue
            if ts:
                return min(momento(ts), primeiro), "começa com o subagente que escreveu a ficha"
    return primeiro, "a ficha nasce na transcrição"


def eventos_transcricao(root, desde):
    pasta = pasta_transcricao(root)
    if not os.path.isdir(pasta):
        return []
    evs = []
    for nome in sorted(os.listdir(pasta)):
        if not nome.endswith(".jsonl"):
            continue
        sid = nome[:8]
        for line in open(os.path.join(pasta, nome), encoding="utf-8", errors="replace"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            ts = d.get("timestamp", "")
            if not ts or ts[:10] < desde or d.get("isSidechain"):
                continue
            t, c = d.get("type"), d.get("message", {}).get("content")
            if t == "user" and isinstance(c, list) and c and all(x.get("type") == "text" for x in c):
                c = "\n".join(x.get("text", "") for x in c)
            if t == "user" and isinstance(c, str):
                m = re.search(r"<command-name>/([\w-]+)</command-name>", c)
                if m and m.group(1) in COMANDOS:
                    evs.append(("comando", f"/{m.group(1)}", sid, ts))
                elif not c.startswith("<") and c.strip():
                    evs.append(("usuario", c.strip()[:80], sid, ts))
            elif t == "user" and isinstance(c, list):
                for x in c:
                    if x.get("type") == "tool_result" and x.get("is_error"):
                        s = json.dumps(x.get("content"), ensure_ascii=False)
                        if re.search(r"PreToolUse|PostToolUse|hook error|BLOQUEADO|blocked by hook", s, re.I):
                            evs.append(("hook", s[:160], sid, ts))
            elif t == "assistant" and isinstance(c, list):
                for x in c:
                    if x.get("type") == "tool_use" and x.get("name") == "Agent":
                        i = x.get("input", {})
                        evs.append(("subagente", f"{i.get('subagent_type', '?')}: {i.get('description', '')}", sid, ts))
    return evs


# ---------- linhas ----------
def linha(base, **kw):
    r = {k: "" for k in COLUNAS}
    r.update(base)
    r.update(kw)
    return r


def observar(root, nome_repo, ficha_rel, desde, hoje):
    texto = open(os.path.join(root, ficha_rel), encoding="utf-8").read()
    fm, corpo = frontmatter(texto)
    mid = campo(fm, "id") or os.path.basename(ficha_rel).split("-")[0] + "-" + os.path.basename(ficha_rel).split("-")[1]
    base = dict(data=hoje, repo=nome_repo, mudanca=mid, contrato=campo(fm, "origem")[:80], fonte="observado")
    status, exp = campo(fm, "status"), campo(fm, "expectativa_commit")
    arquivos, testes, artefatos = lista(fm, "arquivos"), lista(fm, "testes"), lista(fm, "artefatos")
    out = []

    out.append(linha(base, etapa="ficha", evento="ficha: status",
                     esperado_pelo_desenho="expectativa → em-execucao → confrontada → fechada",
                     observado=f"status={status}; expectativa_commit={exp or '(vazio)'}",
                     resultado="conforme" if status else "lacuna", evidencia=f"{ficha_rel} status={status}"))
    out.append(linha(base, etapa="ficha", evento="ficha: escopo declarado",
                     esperado_pelo_desenho="arquivos: só o que a implementação pode tocar",
                     observado=f"{len(arquivos)} arquivos; {len(lista(fm, 'fora_do_escopo'))} fora_do_escopo; {len(testes)} testes; {len(artefatos)} artefatos",
                     resultado="conforme" if arquivos and testes else "lacuna", evidencia=f"{ficha_rel} frontmatter"))

    faltam = [t for t in testes if not os.path.exists(os.path.join(root, t.split(" > ")[0].strip()))]
    out.append(linha(base, etapa="ficha", evento="ficha: testes declarados existem no disco",
                     esperado_pelo_desenho="expectativa sem teste é prosa (0001: teste ausente → E)",
                     observado=f"{len(testes) - len(faltam)}/{len(testes)} existem" + (f"; ausentes: {'; '.join(faltam)[:200]}" if faltam else ""),
                     resultado="lacuna" if faltam else "conforme", causa_proposta="E" if faltam else "",
                     evidencia=f"{ficha_rel} testes: ({len(faltam)} ausentes)"))

    if exp:
        antes = git(root, "show", f"{exp}:{ficha_rel}")
        if antes:
            a0 = set(lista(frontmatter(antes)[0], "arquivos")); a1 = set(arquivos)
            mais, menos = sorted(a1 - a0), sorted(a0 - a1)
            if mais or menos:
                out.append(linha(base, etapa="implementacao", evento="ficha: arquivos: mudou depois da expectativa",
                                 esperado_pelo_desenho="a expectativa fixa o escopo antes do código; ampliar no meio é a ficha incompleta (E) ou o hook contornado",
                                 observado=f"+{len(mais)} −{len(menos)} vs {exp}" + (f"; +: {'; '.join(mais)[:200]}" if mais else "") + (f"; −: {'; '.join(menos)[:120]}" if menos else ""),
                                 resultado="sinal", evidencia=f"git show {exp}:{ficha_rel} arquivos: {len(a0)} → {len(a1)}"))
    if status in ("em-execucao", "confrontada") or (exp and status != "fechada"):
        mud = mudados(root, exp)
        fora = sorted(a for a in mud if not any(bate(a, g) for g in arquivos) and not a.startswith(SEMPRE))
        dentro = sorted(a for a in mud if a not in fora)
        out.append(linha(base, etapa="implementacao", evento="git: arquivos mudados vs arquivos:",
                         esperado_pelo_desenho="mudados ⊆ arquivos: (0001: fora do escopo → I)",
                         observado=f"{len(dentro)} dentro de {len(arquivos)} declarados; {len(fora)} fora" + (f": {'; '.join(fora)[:200]}" if fora else ""),
                         resultado="sinal" if fora else "conforme", causa_proposta="I" if fora else "",
                         evidencia=f"git status + diff {exp or 'HEAD'}..HEAD ({len(mud)} mudados)"))
        parados = [a for a in artefatos if a not in mud]
        if artefatos:
            out.append(linha(base, etapa="implementacao", evento="git: artefatos declarados tocados",
                             esperado_pelo_desenho="artefato no mesmo commit (0001: parado → R)",
                             observado=f"{len(artefatos) - len(parados)}/{len(artefatos)} tocados" + (f"; parados: {'; '.join(parados)}" if parados else ""),
                             resultado="sinal" if parados else "conforme", causa_proposta="R" if parados else "",
                             evidencia=f"{ficha_rel} artefatos: ({len(parados)} parados)"))

    preenchido, veredito, causas = secao_confronto(corpo)
    if preenchido:
        cont = {k: causas.count(k) for k in "EIRD?"}
        out.append(linha(base, etapa="confronto", evento="ficha: veredito do confronto",
                         esperado_pelo_desenho="CONFORME, ou DIVERGE com lista e causa por item",
                         observado=f"{veredito}; causas E={cont['E']} I={cont['I']} R={cont['R']} D={cont['D']} ?={cont['?']}",
                         resultado="conforme" if veredito == "CONFORME" else "sinal",
                         causa_proposta="/".join(sorted(set(causas))), evidencia=f"{ficha_rel} ## Confronto veredito={veredito}"))
    elif status in ("confrontada", "fechada"):
        out.append(linha(base, etapa="confronto", evento="ficha: confronto vazio com status avançado",
                         esperado_pelo_desenho="status confrontada exige ## Confronto preenchido",
                         observado=f"status={status} e ## Confronto sem veredito", resultado="lacuna",
                         evidencia=f"{ficha_rel} status={status} sem veredito"))

    if status == "fechada":
        out.extend(tempo_do_loop(root, ficha_rel, exp, base))

    for m in re.finditer(r"docs/inbox/[\w./-]+\.md", campo(fm, "origem")):
        p = os.path.join(root, m.group(0))
        if os.path.exists(p):
            est = campo(frontmatter(open(p, encoding="utf-8").read())[0], "estado")
            out.append(linha(base, etapa="ficha", evento="inbox: estado da proposta citada na origem",
                             esperado_pelo_desenho="proposta com veredito antes de virar expectativa",
                             observado=f"estado={est}", resultado="lacuna" if est == "aguardando-veredito" else "conforme",
                             evidencia=f"{m.group(0)} estado={est} (ficha status={status})"))

    evs = eventos_transcricao(root, desde)
    for tipo, what, sid, ts in evs:
        if tipo == "usuario":
            continue
        out.append(linha(base, etapa="transcricao", evento=f"transcrição: {tipo} {what.split(':')[0] if tipo == 'subagente' else what[:40]}",
                         esperado_pelo_desenho={"comando": "expectativa → confrontar → session-end", "subagente": "qa-tester escreve expectativa e confronto; dono da área implementa", "hook": "hook nega o que a regra proíbe"}[tipo],
                         observado=what, resultado="conforme" if tipo != "hook" else "sinal",
                         evidencia=f"sessão {sid} {ts[:19]}", fonte="observado (transcrição)"))
    n_user = sum(1 for e in evs if e[0] == "usuario")
    if evs:
        out.append(linha(base, etapa="transcricao", evento="transcrição: intervenções do usuário",
                         esperado_pelo_desenho="pessoa decide nos pontos de parada; não implementa",
                         observado=f"{n_user} mensagens do usuário desde {desde}", resultado="conforme",
                         evidencia=f"transcrição desde {desde}: {n_user} mensagens", fonte="observado (transcrição)"))
    return out


def tempo_do_loop(root, ficha_rel, exp, base):
    """O tempo de relógio do loop completo, da ficha que nasce ao commit que a fecha (desenho 0008).

    Duas parciais: a expectativa (do nascimento ao commit dela, com a espera no gate) e a execução
    (do commit da expectativa ao fechamento: implementação, confronto e o que o confronto pedir).
    Sem a escrita da ficha em transcrição nenhuma — a transcrição foi apagada, ou a ficha foi escrita
    fora do Claude Code —, o início cai no commit da expectativa, e a linha diz isso.
    """
    sha_fim, fim = commit_de_fechamento(root, ficha_rel)
    t_exp = quando_do_commit(root, exp) if exp else None
    if not fim:
        return []
    nasceu, como = nascimento_da_ficha(root, ficha_rel)
    if nasceu and t_exp and nasceu > t_exp:  # a escrita que sobrou na transcrição é posterior: a primeira se perdeu
        nasceu = None
    inicio, de_onde = (nasceu, como) if nasceu else (t_exp, "sem a escrita da ficha nas transcrições: início no commit da expectativa")
    if not inicio:
        return []
    partes = [f"total {minutos(inicio, fim)} min"]
    if t_exp:
        partes += [f"expectativa {minutos(inicio, t_exp)} min", f"execução {minutos(t_exp, fim)} min"]
    return [linha(base, etapa="loop", evento="tempo do loop",
                  esperado_pelo_desenho="medida (desenho 0008): tempo de relógio, com a espera nos gates; o comparativo é definido com amostra",
                  observado="; ".join(partes) + f" ({de_onde})", resultado="medida",
                  evidencia=f"início {inicio.isoformat(timespec='minutes')}; expectativa {exp or '-'}; fechamento {sha_fim} {fim.isoformat(timespec='minutes')}")]


def observar_inboxes(root, nome_repo, hoje):
    pasta = os.path.join(root, "docs", "inbox")
    out = []
    if not os.path.isdir(pasta):
        return out
    for n in sorted(os.listdir(pasta)):
        if not n.endswith(".md") or n == "README.md":
            continue
        fm, _ = frontmatter(open(os.path.join(pasta, n), encoding="utf-8").read())
        slug, est = campo(fm, "contrato") or n[:-3], campo(fm, "estado")
        base = dict(data=hoje, repo=nome_repo, mudanca=f"inbox:{slug}"[:40], contrato=slug, fonte="observado (inbox)")
        m = re.search(r"^conflito:\n((?:[ \t]+[^\n]*\n?)*)", fm, re.M)
        if m and est != "entregue":
            det = campo(m.group(1).replace("  ", ""), "detectado_em")
            out.append(linha(base, etapa="propagacao", evento="inbox: conflito de artefato com trabalho em andamento",
                             esperado_pelo_desenho="ADR-0022 §5: artefato mudou sob inbox em-andamento → conflito grita; o hook bloqueia commit até resolver",
                             observado=f"estado={est}; conflito detectado_em={det}; o hook compara com o sha antigo — commit bloqueado até alguém aceitar o conflito (caminho não documentado)",
                             resultado="lacuna", evidencia=f"docs/inbox/{n} conflito detectado_em={det} estado={est}"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="caminho do repositório alvo")
    ap.add_argument("mudanca", nargs="?", default="", help="M-NNNN (padrão: todas as fichas)")
    ap.add_argument("--desde", default="", help="AAAA-MM-DD para a transcrição (padrão: data da ficha)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--csv", default=CSV)
    ap.add_argument("--hoje", default=dt.date.today().isoformat())
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.repo))
    nome_repo = os.path.basename(root)
    pasta = os.path.join(root, "docs", "mudancas")
    if not os.path.isdir(pasta) and not os.path.isdir(os.path.join(root, "docs", "inbox")):
        print(f"{root}: sem docs/mudancas/ nem docs/inbox/ — nada a capturar"); return 1
    if not os.path.isdir(pasta):
        pasta = None
    fichas = [] if not pasta else [f"docs/mudancas/{n}" for n in sorted(os.listdir(pasta))
              if n.endswith(".md") and n not in ("README.md", "TEMPLATE.md") and (not a.mudanca or n.startswith(a.mudanca))]

    existentes = list(csv.DictReader(open(a.csv, encoding="utf-8"))) if os.path.exists(a.csv) else []
    chaves = {(r["repo"], r["mudanca"], r["evento"], r["evidencia"]) for r in existentes}
    prox = max([int(r["rodada"]) for r in existentes if r["rodada"].isdigit()] or [0]) + 1

    novas = []
    if not a.mudanca:
        for r in observar_inboxes(root, nome_repo, a.hoje):
            r["rodada"] = next((x["rodada"] for x in existentes if x["repo"] == nome_repo and x["contrato"] == r["contrato"]), "") or "-"
            if (r["repo"], r["mudanca"], r["evento"], r["evidencia"]) not in chaves:
                chaves.add((r["repo"], r["mudanca"], r["evento"], r["evidencia"])); novas.append(r)
    for rel in fichas:
        obs = observar(root, nome_repo, rel, a.desde or data_da_ficha(root, rel), a.hoje)
        mid = obs[0]["mudanca"]
        rod = next((r["rodada"] for r in existentes if r["repo"] == nome_repo and r["mudanca"] == mid), "")
        if not rod:
            rod, prox = str(prox), prox + 1
        for r in obs:
            r["rodada"] = rod
            if (r["repo"], r["mudanca"], r["evento"], r["evidencia"]) not in chaves:
                chaves.add((r["repo"], r["mudanca"], r["evento"], r["evidencia"])); novas.append(r)

    for r in novas:
        print(f"[{r['resultado']:8}] {r['mudanca']} {r['etapa']:14} {r['evento'][:48]:48} {r['causa_proposta']:3} {r['observado'][:90]}")
    print(f"\n{len(novas)} observações novas ({len(existentes)} já existiam)" + (" — dry-run, nada gravado" if a.dry_run else ""))
    if novas and not a.dry_run:
        novo = not os.path.exists(a.csv)
        with open(a.csv, "a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUNAS)
            if novo:
                w.writeheader()
            w.writerows(novas)
    return 0


if __name__ == "__main__":
    sys.exit(main())
