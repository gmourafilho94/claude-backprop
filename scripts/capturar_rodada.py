#!/usr/bin/env python3
"""Captura o OBSERVÁVEL de uma rodada do backpropagation e faz append em docs/acompanhamento/rodadas.csv.

    task rodada:capturar -- <repo> [M-NNNN] [--desde AAAA-MM-DD] [--dry-run]

Lê, no repositório alvo (só leitura — regra 4 deste repo):
  - docs/mudancas/M-*.md  → status, escopo declarado, testes no disco, artefatos, ## Confronto (veredito + causas)
  - git                    → arquivos mudados desde `expectativa_commit:` (working tree + commits) vs `arquivos:`
  - docs/inbox/*.md        → proposta citada na origem ainda `aguardando-veredito`
  - .claude/reviews/pr-*.json → o loop por PR do lucida-monorepo: veredito, severidades, rodadas postadas;
                              e o merge, no git
E na transcrição da sessão (~/.claude/projects/<repo>/*.jsonl, e os hooks dos subagentes dela):
  - comandos /expectativa, /confrontar, /session-end · subagentes chamados · hooks que negaram · mensagens do usuário
  - cada evento vai para UMA ficha, pela janela dela (do nascimento ao commit que a fecha); o que cai fora
    de toda janela é `sessao:<id>` — com um resumo da sessão encerrada (comandos do repo, subagentes, hooks)
Na ficha fechada, o tempo do loop (desenho 0008): da primeira escrita da ficha nas transcrições,
subagentes incluídos, ao primeiro commit com `status: fechada`, com a parcial no commit da expectativa.

Só o mecânico ganha `causa_proposta` (desenho 0001): fora do escopo → I; teste declarado ausente → E;
artefato declarado parado → R. Todo o resto sai com causa vazia — é pessoa quem preenche.
Idempotente: a chave (repo, mudanca, evento, evidencia) não entra duas vezes.
"""
import argparse
import collections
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
    return preenchido, (vereditos[-1] if vereditos else ""), causas_do_confronto(s) if preenchido else []


LETRA = r"(?:\*\*`?|`)([EIRD?])(?:`?\*\*|`)"


def causas_do_confronto(s):
    """As letras de causa do `## Confronto`. O qa-tester as escreve de vários jeitos (inventário de
    2026-10-02): «- `E` — …», «causa **`R`**», «Causa: **I** … combinada com **E**», «**Causa I**»,
    «- Causa: `E`», «**Causa `E`**:», «- Item 1: `I` —», «(causa `E`, minha)». Vale a letra isolada entre
    crases ou em negrito numa linha que fala de causa, ou que abre com ela. Não contam a legenda (quatro
    letras distintas ou mais na mesma linha) nem a «Observação» que não diz causa."""
    out = []
    for l in s.splitlines():
        baixa = l.lower()
        letras = re.findall(LETRA, l) + re.findall(r"\*\*[Cc]ausa\s+([EIRD?])\*\*", l)
        abre = re.match(r"^\s*(?:[-*]|\d+\.)\s*(?:[^:`*]{0,20}:\s*)?(?:\*\*`?|`)[EIRD?](?:`?\*\*|`)", l)
        if not letras or ("causa" not in baixa and not abre) or ("observação" in baixa and "causa" not in baixa):
            continue
        if len(set(letras)) < 4:
            out += letras
    return out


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
def nome_do_repo(root):
    """O nome do repositório PRINCIPAL. Um worktree vinculado (`git worktree add ../x-feature`) tem as
    mesmas fichas do principal; contado com o nome da pasta, ele duplica cada ficha como outro repositório
    (caso fasthub_resultados-metriczz, 2026-11-16: 224 fichas repetidas)."""
    r = subprocess.run(["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True)
    comum = r.stdout.strip()
    if r.returncode == 0 and comum and os.path.basename(comum) == ".git":
        return os.path.basename(os.path.dirname(comum))
    return os.path.basename(root)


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


def primeiro_registro(arq):
    for line in open(arq, encoding="utf-8", errors="replace"):
        try:
            ts = json.loads(line).get("timestamp", "")
        except ValueError:
            continue
        if ts:
            return momento(ts)
    return None


def nascimentos(root, rels):
    """A primeira escrita de cada ficha em qualquer transcrição, de qualquer pasta de projeto e
    subagentes incluídos — quem escreve a ficha é o qa-tester, e a sessão pode ser a do orchestrator.
    Casa pelo caminho ABSOLUTO: repositórios diferentes têm fichas com o mesmo nome. É onde o loop
    começa (desenho 0008). Uma passada só pelas transcrições, para todas as fichas."""
    alvos = {os.path.normpath(os.path.join(root, r)): r for r in rels}
    primeiro = {}
    for arq in todas_as_transcricoes():
        for line in open(arq, encoding="utf-8", errors="replace"):
            if "mudancas/M-" not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            c = d.get("message", {}).get("content")
            if d.get("type") != "assistant" or not isinstance(c, list):
                continue
            for x in c:
                if x.get("type") != "tool_use" or x.get("name") not in ("Write", "Edit", "MultiEdit"):
                    continue
                rel = alvos.get(os.path.normpath(str(x.get("input", {}).get("file_path", ""))))
                ts = d.get("timestamp", "")
                if rel and ts and (rel not in primeiro or momento(ts) < primeiro[rel][0]):
                    primeiro[rel] = (momento(ts), arq)
    out = {}
    for rel, (quando, onde) in primeiro.items():
        como = "a ficha nasce na transcrição"
        if os.sep + "subagents" + os.sep in onde:
            # O qa-tester escreve os testes antes e a ficha perto do fim: a expectativa começou quando
            # ele começou, que é o primeiro registro da transcrição dele.
            ini = primeiro_registro(onde)
            if ini:
                quando, como = min(ini, quando), "começa com o subagente que escreveu a ficha"
        out[rel] = (quando, como)
    return out


def eventos_transcricao(root, desde, comandos=COMANDOS):
    """Os eventos das sessões do repositório. As transcrições dos subagentes entram só pelos hooks que
    negaram — é onde o qa-tester esbarra no hook de escopo —, marcados `[subagente]`."""
    pasta = pasta_transcricao(root)
    if not os.path.isdir(pasta):
        return []
    evs = []
    for nome in sorted(os.listdir(pasta)):
        if not nome.endswith(".jsonl"):
            continue
        sid = nome[:8]
        sub = os.path.join(pasta, nome[:-6], "subagents")
        arqs = [(os.path.join(pasta, nome), False)]
        if os.path.isdir(sub):
            arqs += [(os.path.join(sub, s), True) for s in sorted(os.listdir(sub)) if s.endswith(".jsonl")]
        for arq, de_sub in arqs:
            for line in open(arq, encoding="utf-8", errors="replace"):
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                ts = d.get("timestamp", "")
                if not ts or ts[:10] < desde or (d.get("isSidechain") and not de_sub):
                    continue
                t, c = d.get("type"), d.get("message", {}).get("content")
                if t == "user" and isinstance(c, list):
                    for x in c:
                        if x.get("type") == "tool_result" and x.get("is_error"):
                            s = json.dumps(x.get("content"), ensure_ascii=False)
                            if re.search(r"PreToolUse|PostToolUse|hook error|BLOQUEADO|blocked by hook", s, re.I):
                                evs.append(("hook", ("[subagente] " if de_sub else "") + s[:160], sid, ts))
                if de_sub:
                    continue
                if t == "user" and isinstance(c, list) and c and all(x.get("type") == "text" for x in c):
                    c = "\n".join(x.get("text", "") for x in c)
                if t == "user" and isinstance(c, str):
                    m = re.search(r"<command-name>/([\w-]+)</command-name>", c)
                    if m and m.group(1) in comandos:
                        evs.append(("comando", f"/{m.group(1)}", sid, ts))
                    elif not c.startswith("<") and c.strip():
                        evs.append(("usuario", c.strip()[:80], sid, ts))
                elif t == "assistant" and isinstance(c, list):
                    for x in c:
                        if x.get("type") == "tool_use" and x.get("name") in ("Agent", "Task"):
                            i = x.get("input", {})
                            evs.append(("subagente", f"{i.get('subagent_type', '?')}: {i.get('description', '')}", sid, ts))
    return evs


def atribuir(evs, janelas):
    """Cada evento vai para UMA ficha. Uma sessão conduz várias fichas (o Resultados fez da M-0014 à
    M-0021 numa só), e pendurar a sessão inteira em cada ficha do dia multiplica tudo. A janela de uma
    ficha vai do nascimento dela ao commit que a fecha (aberta, se ainda não fechou). As regras, na ordem:
      1. o subagente que cita M-NNNN na descrição vai para essas fichas;
      2. o `/expectativa` vai para a próxima ficha a nascer depois dele;
      3. dentro de uma ou mais janelas, vai para a de início mais recente — a ficha aberta por último;
      4. fora de toda janela, não é de ficha nenhuma: vai para a sessão (`sessao:<id>`).
    """
    por, fora = {m: [] for m in janelas}, {}
    ordem = sorted(janelas, key=lambda m: janelas[m][0])
    for ev in evs:
        tipo, what, sid, ts = ev
        t = momento(ts)
        citadas = [m for m in dict.fromkeys(re.findall(r"M-\d{4}", what)) if m in janelas] if tipo == "subagente" else []
        if citadas:
            for m in citadas:
                por[m].append(ev)
            continue
        if tipo == "comando" and what == "/expectativa":
            proxima = next((m for m in ordem if janelas[m][0] >= t), None)
            if proxima:
                por[proxima].append(ev)
                continue
        dentro = [m for m in ordem if janelas[m][0] <= t and (janelas[m][1] is None or t <= janelas[m][1])]
        if dentro:
            por[dentro[-1]].append(ev)
        else:
            fora.setdefault(sid, []).append(ev)
    return por, fora


# ---------- linhas ----------
def linha(base, **kw):
    r = {k: "" for k in COLUNAS}
    r.update(base)
    r.update(kw)
    return r


def id_da_ficha(fm, ficha_rel):
    n = os.path.basename(ficha_rel).split("-")
    return campo(fm, "id") or n[0] + "-" + n[1]


def janela(root, ficha_rel, nasc):
    """Onde a ficha vive no relógio: do nascimento (a primeira escrita dela numa transcrição, ou o commit
    da expectativa, ou o primeiro commit do arquivo) ao commit que a fecha — `None`, se ainda aberta."""
    fm = frontmatter(open(os.path.join(root, ficha_rel), encoding="utf-8").read())[0]
    exp = campo(fm, "expectativa_commit")
    t_exp = quando_do_commit(root, exp) if exp else None
    inicio = nasc[0] if nasc and (not t_exp or nasc[0] <= t_exp) else t_exp
    if inicio is None:
        primeiro = git(root, "log", "--diff-filter=A", "--format=%cI", "--", ficha_rel).strip().splitlines()
        inicio = momento(primeiro[-1]) if primeiro else dt.datetime.fromtimestamp(
            os.path.getmtime(os.path.join(root, ficha_rel)), dt.timezone.utc)
    sha_fim, fim = commit_de_fechamento(root, ficha_rel)
    return inicio, fim, sha_fim


def observar(root, nome_repo, ficha_rel, desde, hoje, evs=(), nasc=None, fecho=(None, None)):
    texto = open(os.path.join(root, ficha_rel), encoding="utf-8").read()
    fm, corpo = frontmatter(texto)
    mid = id_da_ficha(fm, ficha_rel)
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
        out.extend(tempo_do_loop(root, exp, base, nasc, fecho))

    for m in re.finditer(r"docs/inbox/[\w./-]+\.md", campo(fm, "origem")):
        p = os.path.join(root, m.group(0))
        if os.path.exists(p):
            est = campo(frontmatter(open(p, encoding="utf-8").read())[0], "estado")
            out.append(linha(base, etapa="ficha", evento="inbox: estado da proposta citada na origem",
                             esperado_pelo_desenho="proposta com veredito antes de virar expectativa",
                             observado=f"estado={est}", resultado="lacuna" if est == "aguardando-veredito" else "conforme",
                             evidencia=f"{m.group(0)} estado={est} (ficha status={status})"))

    for tipo, what, sid, ts in evs:
        if tipo == "usuario" or (tipo == "comando" and what.lstrip("/") not in COMANDOS):
            continue
        out.append(linha(base, etapa="transcricao", evento=f"transcrição: {tipo} {what.split(':')[0] if tipo == 'subagente' else what[:40]}",
                         esperado_pelo_desenho={"comando": "expectativa → confrontar → session-end", "subagente": "qa-tester escreve expectativa e confronto; dono da área implementa", "hook": "hook nega o que a regra proíbe"}[tipo],
                         observado=what, resultado="conforme" if tipo != "hook" else "sinal",
                         evidencia=f"sessão {sid} {ts[:19]}", fonte="observado (transcrição)"))
    n_user = sum(1 for e in evs if e[0] == "usuario")
    if evs:
        out.append(linha(base, etapa="transcricao", evento="transcrição: intervenções do usuário",
                         esperado_pelo_desenho="pessoa decide nos pontos de parada; não implementa",
                         observado=f"{n_user} mensagens do usuário na janela da ficha", resultado="conforme",
                         evidencia=f"transcrição na janela da ficha: {n_user} mensagens", fonte="observado (transcrição)"))
    return out


def observar_sessoes(root, nome_repo, fora, hoje, agora=None):
    """O que aconteceu em sessão sem ficha aberta: uma linha por hook que negou e, da sessão encerrada,
    uma linha de resumo (`medida`). Num repositório sem docs/mudancas/ — o lucida-monorepo — é tudo o que
    a transcrição mostra. O resumo espera a sessão parar de crescer (2 h sem escrita): a que ainda cresce
    mudaria a linha a cada captura, e a chave de idempotência inclui o que se observou."""
    pasta, agora, out = pasta_transcricao(root), agora or dt.datetime.now().timestamp(), []
    for sid, evs in sorted(fora.items()):
        base = dict(data=hoje, repo=nome_repo, mudanca=f"sessao:{sid}", fonte="observado (transcrição)")
        for tipo, what, _, ts in evs:
            if tipo == "hook":
                out.append(linha(base, etapa="transcricao", evento=f"transcrição: hook {what[:40]}",
                                 esperado_pelo_desenho="hook nega o que a regra proíbe", observado=what,
                                 resultado="sinal", evidencia=f"sessão {sid} {ts[:19]}"))
        arq = next((os.path.join(pasta, n) for n in sorted(os.listdir(pasta)) if n.startswith(sid) and n.endswith(".jsonl")), "")
        if not arq or agora - os.path.getmtime(arq) < 2 * 3600:
            continue
        quando = sorted(e[3] for e in evs)
        conta = lambda tipo, f=lambda w: w: sorted(collections.Counter(f(w) for t, w, *_ in evs if t == tipo).items())
        cmds = ", ".join(f"{c}×{n}" for c, n in conta("comando")) or "nenhum"
        subs = ", ".join(f"{c}×{n}" for c, n in conta("subagente", lambda w: w.split(":")[0])) or "nenhum"
        n_user, n_hook = sum(1 for e in evs if e[0] == "usuario"), sum(1 for e in evs if e[0] == "hook")
        out.append(linha(base, etapa="sessao", evento="sessão sem ficha aberta",
                         esperado_pelo_desenho="mudança de código passa por ficha (0001); sessão sem ficha é plano, revisão, operação ou docs",
                         observado=f"{n_user} mensagens do usuário; comandos: {cmds}; subagentes: {subs}; {n_hook} hooks negaram",
                         resultado="medida", evidencia=f"sessão {sid} {quando[0][:16]}..{quando[-1][:16]}"))
    return out


def observar_revisoes(root, nome_repo, hoje):
    """O loop por PR do lucida-monorepo: o `/review-pr` guarda cada revisão em `.claude/reviews/pr-<n>.json`
    (fora do git). O veredito, as severidades e as rodadas são RELATO — o modelo que revisou os escreveu;
    o merge é observado no git. É o confronto de quem não abriu o PR, sem ficha e sem causa."""
    pasta = os.path.join(root, ".claude", "reviews")
    out = []
    if not os.path.isdir(pasta):
        return out
    ref = "origin/main" if git(root, "rev-parse", "--verify", "-q", "origin/main").strip() else "HEAD"
    # Merge direto na main é o da cadeia de primeiro pai; o resto entrou na base de outro PR (pilha) e
    # chegou à main por ele — os #127 a #134 do lucida entraram pelo #126.
    na_main = set(git(root, "log", ref, "--merges", "--first-parent", "--format=%h").split())
    merges = {}
    for l in git(root, "log", ref, "--merges", "--format=%h %cs %s").splitlines():
        m = re.search(r"Merge pull request #(\d+)", l)
        if m:
            h, data = l.split(" ", 2)[:2]
            merges.setdefault(m.group(1), (h, data, h in na_main))
    for n in sorted((n for n in os.listdir(pasta) if re.fullmatch(r"pr-\d+\.json", n)), key=lambda n: int(n[3:-5])):
        try:
            d = json.load(open(os.path.join(pasta, n), encoding="utf-8"))
        except ValueError:
            continue
        pr, head = str(d.get("pr") or n[3:-5]), str(d.get("head_sha", ""))[:7]
        md = os.path.join(pasta, n[:-5] + ".md")
        veredito = veredito_do_relatorio(open(md, encoding="utf-8").read()) if os.path.exists(md) else ""
        veredito = veredito or d.get("verdict", "")
        base = dict(data=hoje, repo=nome_repo, mudanca=f"PR-{pr}", contrato="", fonte="relato")
        sev = collections.Counter(c.get("severity", "") for c in d.get("comments") or [] if isinstance(c, dict))
        # Dois formatos no disco: `rounds` (desde a #179) ou `previous_rounds` + `posted` com o evento da última.
        rodadas = next((d[k] for k in ("rounds", "previous_rounds") if isinstance(d.get(k), list)), [])
        rodadas = [r for r in rodadas if isinstance(r, dict)]
        if isinstance(d.get("posted"), dict) and d["posted"].get("event"):
            rodadas.append(dict(d["posted"], head=d.get("head_sha", "")))
        out.append(linha(base, etapa="revisao", evento="revisão: veredito",
                         esperado_pelo_desenho="quem não abriu o PR confronta o diff com o que o PR e o contrato afirmam",
                         observado=f"{veredito}; {sev['bloqueante']} bloqueantes, {sev['importante']} importantes, "
                                   f"{sev['sugestão']} sugestões ancoradas; {len(rodadas) or 1} rodadas"
                                   + (f" (o JSON ainda diz {d.get('verdict')})" if d.get("verdict") and d.get("verdict") != veredito else ""),
                         resultado="sinal" if veredito == "request_changes" else "conforme",
                         evidencia=f".claude/reviews/{n} head={head} veredito={veredito}"))
        for r in rodadas:
            ev, h = r.get("event", ""), str(r.get("head") or r.get("head_sha", ""))[:7]
            out.append(linha(base, etapa="revisao", evento="revisão: rodada postada",
                             esperado_pelo_desenho="cada rodada vira revisão no GitHub; a seguinte confere o head novo",
                             observado=f"{ev} no head {h} em {r.get('at', '?')}",
                             resultado="sinal" if ev == "REQUEST_CHANGES" else "conforme",
                             evidencia=f".claude/reviews/{n} rodada {h} {ev}"))
        mg = merges.get(pr)
        onde = "" if not mg else ("na main" if mg[2] else "na pilha (na base de outro PR)")
        out.append(linha(base, etapa="revisao", evento="git: PR mergeado",
                         esperado_pelo_desenho="merge depois de a revisão aprovar o head que entra",
                         observado=(f"mergeado {onde} em {mg[0]} ({mg[1]}); a última revisão daqui diz {veredito}" if mg
                                    else f"não mergeado em {ref}"),
                         resultado="sinal" if mg and veredito == "request_changes" else "conforme",
                         evidencia=f"git log {ref} --merges #{pr}: {mg[0] if mg else 'nenhum'}", fonte="observado"))
    return out


def veredito_do_relatorio(md):
    """O último veredito do `pr-<n>.md`. O JSON guarda o da primeira rodada em alguns PRs (#23, #24, #32 do
    lucida), e a conferência seguinte («Veredito do check: pode aprovar») só fica no relatório."""
    vs = re.findall(r"Veredito[^:\n]{0,20}:\s*\**\s*`?(não pode aprovar|pode aprovar|request_changes|approve|comment)\b", md, re.I)
    if not vs:
        return ""
    v = vs[-1].lower()
    return {"pode aprovar": "approve", "não pode aprovar": "request_changes"}.get(v, v)


def comandos_do_repo(root):
    """Os comandos de barra que o repositório define, mais os do loop: é o que a sessão sem ficha conta."""
    pasta = os.path.join(root, ".claude", "commands")
    return set(COMANDOS) | ({n[:-3] for n in os.listdir(pasta) if n.endswith(".md")} if os.path.isdir(pasta) else set())


def tempo_do_loop(root, exp, base, nasc, fecho):
    """O tempo de relógio do loop completo, da ficha que nasce ao commit que a fecha (desenho 0008).

    Duas parciais: a expectativa (do nascimento ao commit dela, com a espera no gate) e a execução
    (do commit da expectativa ao fechamento: implementação, confronto e o que o confronto pedir).
    Sem a escrita da ficha em transcrição nenhuma — a transcrição foi apagada, ou a ficha foi escrita
    fora do Claude Code —, o início cai no commit da expectativa, e a linha diz isso.
    """
    sha_fim, fim = fecho
    t_exp = quando_do_commit(root, exp) if exp else None
    if not fim:
        return []
    nasceu, como = nasc or (None, "")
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
    nome_repo = nome_do_repo(root)
    pasta = os.path.join(root, "docs", "mudancas")
    fontes = [os.path.join(root, *p) for p in (("docs", "mudancas"), ("docs", "inbox"), (".claude", "reviews"))]
    if not any(os.path.isdir(f) for f in fontes):
        print(f"{root}: sem docs/mudancas/, docs/inbox/ nem .claude/reviews/ — nada a capturar"); return 1
    todas = [] if not os.path.isdir(pasta) else [f"docs/mudancas/{n}" for n in sorted(os.listdir(pasta))
                                                 if n.endswith(".md") and n not in ("README.md", "TEMPLATE.md")]
    fichas = [rel for rel in todas if not a.mudanca or os.path.basename(rel).startswith(a.mudanca)]

    # A atribuição olha TODAS as fichas, mesmo com filtro: é a janela da vizinha que diz o que não é desta.
    nasc = nascimentos(root, todas) if todas else {}
    janelas, fecho = {}, {}
    for rel in todas:
        ini, fim, sha = janela(root, rel, nasc.get(rel))
        mid = id_da_ficha(frontmatter(open(os.path.join(root, rel), encoding="utf-8").read())[0], rel)
        janelas[mid], fecho[rel] = (ini, fim), (sha, fim)
    desde = a.desde or (min(data_da_ficha(root, rel) for rel in todas) if todas
                        else (dt.date.fromisoformat(a.hoje) - dt.timedelta(days=30)).isoformat())
    por_ficha, fora = atribuir(eventos_transcricao(root, desde, comandos_do_repo(root)), janelas)

    existentes = list(csv.DictReader(open(a.csv, encoding="utf-8"))) if os.path.exists(a.csv) else []
    chaves = {(r["repo"], r["mudanca"], r["evento"], r["evidencia"]) for r in existentes}
    prox = max([int(r["rodada"]) for r in existentes if r["rodada"].isdigit()] or [0]) + 1

    novas = []

    def junta(rs, rod):
        for r in rs:
            r["rodada"] = rod
            if (r["repo"], r["mudanca"], r["evento"], r["evidencia"]) not in chaves:
                chaves.add((r["repo"], r["mudanca"], r["evento"], r["evidencia"])); novas.append(r)

    if not a.mudanca:
        for r in observar_inboxes(root, nome_repo, a.hoje):
            junta([r], next((x["rodada"] for x in existentes if x["repo"] == nome_repo and x["contrato"] == r["contrato"]), "") or "-")
    for rel in fichas:
        mid = id_da_ficha(frontmatter(open(os.path.join(root, rel), encoding="utf-8").read())[0], rel)
        obs = observar(root, nome_repo, rel, desde, a.hoje, por_ficha.get(mid, []), nasc.get(rel), fecho[rel])
        rod = next((r["rodada"] for r in existentes if r["repo"] == nome_repo and r["mudanca"] == mid), "")
        if not rod:
            rod, prox = str(prox), prox + 1
        junta(obs, rod)
    if not a.mudanca:
        for r in observar_revisoes(root, nome_repo, a.hoje):
            rod = next((x["rodada"] for x in existentes + novas if x["repo"] == nome_repo and x["mudanca"] == r["mudanca"]), "")
            if not rod:
                rod, prox = str(prox), prox + 1
            junta([r], rod)
        junta(observar_sessoes(root, nome_repo, fora, a.hoje), "-")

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
