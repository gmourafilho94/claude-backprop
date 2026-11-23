#!/usr/bin/env python3
"""Fixture: um repo com ficha em-execucao, um arquivo fora do escopo, um teste ausente, um artefato parado,
um inbox sem veredito e uma transcrição sintética com /expectativa, um subagente e um hook negando."""
import csv
import json
import os
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp()
home = os.path.join(tmp, "home"); repo = os.path.join(tmp, "repos", "alvo_x")
os.makedirs(os.path.join(repo, "docs", "mudancas")); os.makedirs(os.path.join(repo, "docs", "inbox"))
os.makedirs(os.path.join(repo, "src")); os.makedirs(os.path.join(repo, "test"))


def sh(*a):
    subprocess.run(a, cwd=repo, check=True, capture_output=True)


def commit_em(quando, msg):
    subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True, capture_output=True,
                   env=dict(os.environ, GIT_COMMITTER_DATE=quando, GIT_AUTHOR_DATE=quando))


sh("git", "init", "-q"); sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
open(os.path.join(repo, "docs", "inbox", "prop.md"), "w").write("---\nestado: aguardando-veredito\n---\n")
open(os.path.join(repo, "docs", "inbox", "c.md"), "w").write("---\ncontrato: c\nestado: em-andamento\nartefatos:\n  api.yml: sha256:a\nconflito:\n  detectado_em: 2030-01-01\n  api.yml: sha256:b\n---\n")
open(os.path.join(repo, "test", "a.spec.ts"), "w").write("x")
sh("git", "add", "."); commit_em("2030-01-01T07:05:00-03:00", "test: expectativa")
open(os.path.join(repo, "docs", "mudancas", "M-0007-x.md"), "w").write(f"""---
id: M-0007
origem: inbox docs/inbox/prop.md
status: em-execucao
expectativa_commit: {{exp0}}
arquivos:
  - src/a.ts
  - src/[id]/b.ts
  - test/**
testes:
  - "test/a.spec.ts > faz x"
  - "test/nao-existe.spec.ts > faz y"
artefatos:
  - docs/api.yml
---
## Confronto
### Veredito: **DIVERGE** — lista
- **Causa**:
  - `I` desviou — hunk
  - `?` não sei
""")
# A M-0007 nasce às 10:05Z, cinco minutos depois do /expectativa que a abre.
sh("git", "add", "docs/mudancas"); commit_em("2030-01-01T07:05:00-03:00", "chore: ficha")
exp = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
f = os.path.join(repo, "docs", "mudancas", "M-0007-x.md"); t = open(f).read()
open(f, "w").write(t.replace(f"expectativa_commit: {{exp0}}", f"expectativa_commit: {exp}").replace("  - test/**\n", "  - test/**\n  # ampliado depois\n  - src/ampliado.ts\n"))
open(os.path.join(repo, "src", "a.ts"), "w").write("dentro")
os.makedirs(os.path.join(repo, "src", "[id]")); open(os.path.join(repo, "src", "[id]", "b.ts"), "w").write("dentro")
open(os.path.join(repo, "src", "fora.ts"), "w").write("fora")
slug = repo.replace("/", "-").replace("_", "-")
tdir = os.path.join(home, ".claude", "projects", slug); os.makedirs(tdir)
ts0, ts = "2030-01-01T10:00:00.000Z", "2030-01-01T10:10:00.000Z"
with open(os.path.join(tdir, "abcdef12-sessao.jsonl"), "w") as f:
    for d in [
        {"type": "user", "timestamp": ts0, "message": {"content": "<command-message>expectativa</command-message>\n<command-name>/expectativa</command-name>"}},
        {"type": "user", "timestamp": ts, "message": {"content": [{"type": "text", "text": "Fase 1 do contrato"}]}},
        {"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "tool_use", "name": "Agent", "input": {"subagent_type": "qa-tester", "description": "Expectativa"}}]}},
        {"type": "user", "timestamp": ts, "message": {"content": [{"type": "tool_result", "is_error": True, "content": "PreToolUse:Bash hook error: check-escopo blocked: src/fora.ts"}]}},
        {"type": "user", "timestamp": ts, "message": {"content": [{"type": "tool_result", "is_error": True, "content": "Exit code 201\ntask: [confrontar] ... * hooks:test: ..."}]}},
        {"type": "user", "timestamp": ts, "isSidechain": True, "message": {"content": "ignorado"}},
    ]:
        f.write(json.dumps(d) + "\n")

# Desenho 0008: duas fichas fechadas, com as datas dos commits fixadas. A M-0008 nasce na transcrição
# de um subagente (quem escreve a ficha é o qa-tester); a M-0009 não aparece em transcrição nenhuma.
def ficha_fechada(mid, nome):
    rel = f"docs/mudancas/{nome}"
    corpo = ("---\nid: {mid}\norigem: pedido\nstatus: {st}\nexpectativa_commit: {exp}\narquivos:\n  - src/a.ts\ntestes:\n"
             "  - test/a.spec.ts\n---\n## Confronto\n### Veredito\n\n**DIVERGE** — um item\n\n### Re-confronto\n**Veredito final: CONFORME.**\n")
    open(os.path.join(repo, rel), "w").write(corpo.format(mid=mid, st="em-execucao", exp=""))
    sh("git", "add", rel); commit_em("2030-01-01T12:00:00-03:00", f"test: a expectativa de {mid}")
    e = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    open(os.path.join(repo, rel), "w").write(corpo.format(mid=mid, st="fechada", exp=e))
    sh("git", "add", rel); commit_em("2030-01-01T13:10:00-03:00", f"docs: fecha a {mid}")
    return rel


rel8 = ficha_fechada("M-0008", "M-0008-y.md")
ficha_fechada("M-0009", "M-0009-z.md")
sub = os.path.join(tdir, "abcdef12-sessao", "subagents"); os.makedirs(sub)
with open(os.path.join(sub, "agent-x.jsonl"), "w") as f:
    # O subagente começa às 12:50Z e só escreve a ficha às 13:00Z: o loop começa às 12:50Z.
    f.write(json.dumps({"type": "user", "timestamp": "2030-01-01T12:50:00.000Z", "isSidechain": True,
                        "message": {"content": "Escreva a expectativa"}}) + "\n")
    f.write(json.dumps({"type": "assistant", "timestamp": "2030-01-01T13:00:00.000Z", "isSidechain": True,
                        "message": {"content": [{"type": "tool_use", "name": "Write", "input": {"file_path": os.path.join(repo, rel8), "content": "x"}}]}}) + "\n")
    # Um hook nega o qa-tester DENTRO do subagente, às 12:55Z: é da M-0008, a ficha aberta por último.
    f.write(json.dumps({"type": "user", "timestamp": "2030-01-01T12:55:00.000Z", "isSidechain": True,
                        "message": {"content": [{"type": "tool_result", "is_error": True,
                                                 "content": "PreToolUse:Write hook error: check-escopo-da-mudanca recusou"}]}}) + "\n")
# A mesma sessão conduz a M-0009: o subagente que a cita não é da M-0008, embora caia na janela dela.
with open(os.path.join(tdir, "abcdef12-sessao.jsonl"), "a") as f:
    f.write(json.dumps({"type": "assistant", "timestamp": "2030-01-01T12:52:00.000Z", "message": {"content": [
        {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "nest-backend", "description": "Implementar M-0009"}}]}}) + "\n")
# Uma sessão sem ficha aberta (antes de a M-0007 nascer), já encerrada: vira sessao:<id>, com resumo.
os.makedirs(os.path.join(repo, ".claude", "commands")); open(os.path.join(repo, ".claude", "commands", "review-pr.md"), "w").write("x")
outra_sessao = os.path.join(tdir, "99999999-revisao.jsonl")
with open(outra_sessao, "w") as f:
    f.write(json.dumps({"type": "user", "timestamp": "2030-01-01T09:00:00.000Z", "message": {"content": "<command-name>/review-pr</command-name>"}}) + "\n")
    f.write(json.dumps({"type": "user", "timestamp": "2030-01-01T09:01:00.000Z", "message": {"content": [
        {"type": "tool_result", "is_error": True, "content": "PreToolUse:Bash hook error: guard recusou"}]}}) + "\n")
os.utime(outra_sessao, (0, 0))
# Isca, noutra pasta de projeto: uma ficha de MESMO NOME noutro repositório. Não é a M-0009 daqui.
outra = os.path.join(home, ".claude", "projects", "-outro-repo"); os.makedirs(outra)
with open(os.path.join(outra, "sessao.jsonl"), "w") as f:
    f.write(json.dumps({"type": "assistant", "timestamp": "2030-01-01T11:00:00.000Z",
                        "message": {"content": [{"type": "tool_use", "name": "Write", "input": {"file_path": "/outro/repo/docs/mudancas/M-0009-z.md", "content": "x"}}]}}) + "\n")

# O loop por PR (lucida-monorepo): a revisão local em .claude/reviews/ e o merge no git.
os.makedirs(os.path.join(repo, ".claude", "reviews"))
json.dump({"pr": 7, "head_sha": "abcdef1234", "verdict": "request_changes",
           "comments": [{"severity": "bloqueante"}, {"severity": "importante"}, {"severity": "importante"}],
           "rounds": [{"head": "1111111", "at": "2030-01-01", "event": "REQUEST_CHANGES"}]},
          open(os.path.join(repo, ".claude", "reviews", "pr-7.json"), "w"))
open(os.path.join(repo, ".claude", "reviews", "pr-7.md"), "w").write("## Veredito: `request_changes` — 1 bloqueante\n\n| Thread | Veredito | Evidência |\n")
# O JSON velho (#24 do lucida): a conferência «pode aprovar» só ficou no relatório.
json.dump({"pr": 5, "head_sha": "5555555aaa", "verdict": "request_changes", "comments": []},
          open(os.path.join(repo, ".claude", "reviews", "pr-5.json"), "w"))
open(os.path.join(repo, ".claude", "reviews", "pr-5.md"), "w").write(
    "## Veredito: `request_changes`\n\n## Conferência\n\n**Veredito do check: pode aprovar.** Nada em aberto.\n")
# O formato antigo (#126): rodadas em `previous_rounds` e a última em `posted`.
json.dump({"pr": 6, "head_sha": "9999999aaa", "verdict": "approve", "comments": 0,
           "previous_rounds": [{"head_sha": "2222222", "event": "REQUEST_CHANGES", "at": "2030-01-01"}],
           "posted": {"event": "APPROVE", "at": "2030-01-02"}},
          open(os.path.join(repo, ".claude", "reviews", "pr-6.json"), "w"))
sh("git", "checkout", "-qb", "feat/x"); sh("git", "commit", "--allow-empty", "-qm", "feat: x"); sh("git", "checkout", "-q", "-")
sh("git", "-c", "user.name=t", "merge", "--no-ff", "-qm", "Merge pull request #7 from org/feat-x", "feat/x")
# Uma pilha: o #8 entra na base do #9, e o #9 entra na main.
json.dump({"pr": 8, "head_sha": "8888888aaa", "verdict": "request_changes", "comments": []},
          open(os.path.join(repo, ".claude", "reviews", "pr-8.json"), "w"))
sh("git", "checkout", "-qb", "feat/base"); sh("git", "commit", "--allow-empty", "-qm", "base")
sh("git", "checkout", "-qb", "feat/topo"); sh("git", "commit", "--allow-empty", "-qm", "topo")
sh("git", "checkout", "-q", "feat/base"); sh("git", "merge", "--no-ff", "-qm", "Merge pull request #8 from org/topo", "feat/topo")
sh("git", "checkout", "-q", "-"); sh("git", "checkout", "-q", "-")
principal = subprocess.run(["git", "branch", "--format=%(refname:short)"], cwd=repo, capture_output=True, text=True).stdout.split()
sh("git", "checkout", "-q", next(b for b in principal if b in ("main", "master")))
sh("git", "merge", "--no-ff", "-qm", "Merge pull request #9 from org/base", "feat/base")

out_csv = os.path.join(tmp, "rodadas.csv")
env = dict(os.environ, HOME=home)
r = subprocess.run([sys.executable, os.path.join(AQUI, "capturar_rodada.py"), repo, "--desde", "2030-01-01",
                    "--csv", out_csv, "--hoje", "2030-01-02"], env=env, capture_output=True, text=True)
assert r.returncode == 0, r.stderr
rows = list(csv.DictReader(open(out_csv)))
ev = {x["evento"]: x for x in rows if x["mudanca"] == "M-0007" or x["mudanca"].startswith("inbox:")}
falhas = []
def espera(cond, msg):
    if not cond: falhas.append(msg)
espera(ev["ficha: testes declarados existem no disco"]["causa_proposta"] == "E", "teste ausente → E")
espera(ev["git: arquivos mudados vs arquivos:"]["causa_proposta"] == "I" and "src/fora.ts" in ev["git: arquivos mudados vs arquivos:"]["observado"], "fora do escopo → I")
espera(ev["git: artefatos declarados tocados"]["causa_proposta"] == "R", "artefato parado → R")
espera(ev["ficha: veredito do confronto"]["observado"].startswith("DIVERGE") and "I=1" in ev["ficha: veredito do confronto"]["observado"] and "?=1" in ev["ficha: veredito do confronto"]["observado"], "veredito + causas lidas")
espera(ev["inbox: estado da proposta citada na origem"]["resultado"] == "lacuna", "inbox sem veredito → lacuna")
espera("transcrição: comando /expectativa" in ev, "comando na transcrição")
espera("transcrição: subagente qa-tester" in ev, "subagente na transcrição")
espera(any(k.startswith("transcrição: hook") and ev[k]["resultado"] == "sinal" for k in ev), "hook negando → sinal")
espera("1 mensagens do usuário" in ev["transcrição: intervenções do usuário"]["observado"], "conta mensagens do usuário (lista de texto), ignora sidechain")
esc = ev["ficha: arquivos: mudou depois da expectativa"]
espera(esc["resultado"] == "sinal" and "+1" in esc["observado"] and "src/ampliado.ts" in esc["observado"], "ampliação de arquivos: detectada (comentário ignorado)")
espera("src/fora.ts" in ev["git: arquivos mudados vs arquivos:"]["observado"] and "[id]" not in ev["git: arquivos mudados vs arquivos:"]["observado"], "caminho com [colchetes] bate literal")
espera(sum(1 for k in ev if k.startswith("transcrição: hook")) == 1, "só hook de verdade conta como hook")
espera("4 arquivos" in ev["ficha: escopo declarado"]["observado"], "lista ignora comentário e conta o ampliado")
cf = ev["inbox: conflito de artefato com trabalho em andamento"]
espera(cf["resultado"] == "lacuna" and cf["contrato"] == "c" and cf["repo"] == "alvo_x", "inbox com conflito → lacuna, sem ficha")
espera(all(x["rodada"] == "1" or x["mudanca"].startswith("inbox:") and x["repo"] == "alvo_x" for x in rows if x["mudanca"] == "M-0007" or x["mudanca"].startswith("inbox:")), "rodada 1, repo pelo basename")
# o tempo do loop (desenho 0008)
lp = {x["mudanca"]: x for x in rows if x["evento"] == "tempo do loop"}
espera("M-0007" not in lp, "ficha em execução não tem tempo de loop")
espera(lp.get("M-0008", {}).get("observado", "").startswith("total 200 min; expectativa 130 min; execução 70 min (começa com o subagente"),
       "loop: começa com o subagente que escreveu a ficha, termina no commit que a fecha")
espera(lp.get("M-0009", {}).get("observado", "").startswith("total 70 min; expectativa 0 min; execução 70 min (sem a escrita"),
       "loop: sem transcrição, começa no commit da expectativa e diz isso")
espera(lp.get("M-0008", {}).get("resultado") == "medida", "o tempo do loop é medida, não achado")
vr = {x["mudanca"]: x for x in rows if x["evento"] == "ficha: veredito do confronto"}
espera(vr.get("M-0008", {}).get("observado", "").startswith("CONFORME"), "confronto e re-confronto na mesma seção: vale o último veredito")
sys.path.insert(0, AQUI)
import capturar_rodada as cr
# a atribuição: cada evento vai para UMA ficha, ou para a sessão
por_m = lambda m: [x for x in rows if x["mudanca"] == m]
espera(not any("nest-backend" in x["evento"] for x in por_m("M-0008")) and any("nest-backend" in x["evento"] for x in por_m("M-0009")),
       "subagente que cita M-0009 vai só para a M-0009")
espera(any(x["evento"].startswith("transcrição: hook") and "[subagente]" in x["observado"] for x in por_m("M-0008")),
       "hook negado dentro do subagente é capturado, na ficha aberta por último")
ss = por_m("sessao:99999999")
espera(any(x["evento"].startswith("transcrição: hook") and x["resultado"] == "sinal" for x in ss), "hook fora de ficha vai para a sessão")
resumo = next((x for x in ss if x["evento"] == "sessão sem ficha aberta"), {})
espera(resumo.get("resultado") == "medida" and "/review-pr×1" in resumo.get("observado", ""), "sessão encerrada sem ficha ganha resumo com os comandos do repo")
espera(not any(x["mudanca"].startswith("sessao:") and x["mudanca"] != "sessao:99999999" for x in rows), "sessão que conduz fichas não vira sessão sem ficha")
pr7 = {x["evento"]: x for x in por_m("PR-7")}
espera(pr7.get("revisão: veredito", {}).get("observado", "").startswith("request_changes; 1 bloqueantes, 2 importantes")
       and pr7["revisão: veredito"]["fonte"] == "relato", "revisão: veredito e severidades, como relato")
espera(pr7.get("revisão: rodada postada", {}).get("resultado") == "sinal", "rodada postada com REQUEST_CHANGES → sinal")
espera(pr7.get("git: PR mergeado", {}).get("resultado") == "sinal" and "request_changes" in pr7["git: PR mergeado"]["observado"]
       and "na main" in pr7["git: PR mergeado"]["observado"], "PR mergeado na main com a última revisão daqui pedindo mudança → sinal")
pr8 = {x["evento"]: x for x in por_m("PR-8")}
espera("na pilha" in pr8.get("git: PR mergeado", {}).get("observado", ""), "PR mergeado na base de outro PR → na pilha, não na main")
pr5 = {x["evento"]: x for x in por_m("PR-5")}
espera(pr5.get("revisão: veredito", {}).get("observado", "").startswith("approve;") and "o JSON ainda diz request_changes" in pr5["revisão: veredito"]["observado"],
       "o último veredito do relatório vale sobre o JSON velho")
espera(cr.veredito_do_relatorio("## Veredito do check: **não pode aprovar**. Há 1 bloqueante") == "request_changes", "«não pode aprovar» → request_changes")
espera(pr7.get("revisão: veredito", {}).get("rodada", "").isdigit(), "o PR ganha número de rodada, como a ficha")
pr6 = [x for x in por_m("PR-6") if x["evento"] == "revisão: rodada postada"]
espera(len(pr6) == 2 and "2 rodadas" in next(x for x in por_m("PR-6") if x["evento"] == "revisão: veredito")["observado"],
       "formato antigo: previous_rounds + posted viram duas rodadas")
# as causas, nos formatos que o qa-tester usa de fato (inventário de 2026-10-02)
formatos = [("- `E` — `artefatos:` linha 26", "E"), ("— causa **`R`**.", "R"),
            ("| 2 | Causa: **I** (hunk) combinada com **E** |", "IE"), ("- **Causa I** (implementação) —", "I"),
            ("- Causa: `E` (expectativa).", "E"), ("1. **Causa `E`**: o balão", "E"),
            ("- Item 1: `I` — implementação; evidência:", "I"), ("Corrigido na ficha (causa `E`, minha).", "E"),
            ("Legenda: `E` expectativa · `I` implementação · `R` regra · `D` decisão", ""),
            ("Observação `D` (decisão já tomada)", ""), ("O `I` do índice é outra coisa", "")]
for texto, esperado in formatos:
    espera("".join(cr.causas_do_confronto(texto)) == esperado, f"causa no formato «{texto}» → «{esperado}»")
# worktree vinculado: conta como o repositório principal, não como outro
wt = os.path.join(tmp, "repos", "alvo_x-feature")
subprocess.run(["git", "worktree", "add", "-q", "-b", "feature", wt], cwd=repo, check=True, capture_output=True)
espera(cr.nome_do_repo(wt) == "alvo_x", "worktree vinculado → nome do repositório principal")
espera(cr.nome_do_repo(repo) == "alvo_x", "repositório principal → o próprio nome")
espera(cr.nome_do_repo(tmp) == os.path.basename(tmp), "fora de git → o nome da pasta")
# idempotência
r2 = subprocess.run([sys.executable, os.path.join(AQUI, "capturar_rodada.py"), repo, "M-0007", "--desde", "2030-01-01",
                     "--csv", out_csv, "--hoje", "2030-01-03"], env=env, capture_output=True, text=True)
espera("0 observações novas" in r2.stdout, "segunda rodada não duplica")
for f in falhas: print("FALHOU:", f)
print(f"{len(rows)} linhas geradas; {len(falhas)} falhas")
sys.exit(1 if falhas else 0)
