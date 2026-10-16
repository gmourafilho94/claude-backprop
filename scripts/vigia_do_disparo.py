"""Acompanha a transcrição de um disparo `claude -p` e a dos subagentes dele, e imprime só os marcos:
subagente acionado, commit, suíte, confronto e publicação. Uma linha por evento, sem valor nenhum de dado.

Uso: python3 vigia.py <transcricao.jsonl> [--do-inicio]
Os subagentes ficam em <transcricao sem .jsonl>/subagents/agent-*.jsonl.
"""
import glob
import json
import os
import re
import sys
import time

principal = sys.argv[1]
do_inicio = "--do-inicio" in sys.argv
pasta_sub = principal[: -len(".jsonl")] + "/subagents"

posicoes: dict[str, int] = {}
rotulos: dict[str, str] = {}
ultimo: dict[str, str] = {}


def primeira_linha_do_commit(cmd: str) -> str:
    # heredoc primeiro: `-m "$(cat <<'EOF'` casaria o `-m "` com o texto `$(cat <<`
    m = re.search(r"<<-?\s*['\"]?(\w+)['\"]?\s*\n\s*(.+)", cmd)
    if m:
        return m.group(2).strip()
    # `-m`, `-am`, `-qam`: as flags curtas vêm juntas
    m = re.search(r"\s-[a-zA-Z]*m\s+[\"']([^\"'\n]+)", cmd)
    if m:
        return m.group(1)
    m = re.search(r"\s-[a-zA-Z]*F\s+['\"]?([^\s'\"]+)", cmd)  # a mensagem num arquivo do scratchpad do disparo
    if m:
        try:
            with open(m.group(1), encoding="utf-8") as fh:
                return fh.readline().strip() or "commit"
        except OSError:
            pass
    return "commit"


def rotulo_do_sub(caminho: str) -> str:
    if caminho in rotulos:
        return rotulos[caminho]
    meta = caminho[: -len(".jsonl")] + ".meta.json"
    tipo = "subagente"
    try:
        with open(meta, encoding="utf-8") as fh:
            d = json.load(fh)
        tipo = d.get("agentType") or d.get("subagent_type") or d.get("type") or tipo
    except (OSError, ValueError):
        pass
    rotulos[caminho] = tipo
    return tipo


def eventos(d, origem: str):
    prefixo = "" if origem == "" else f"[{origem}] "
    if d.get("type") != "assistant":
        return
    for c in (d.get("message") or {}).get("content") or []:
        if c.get("type") == "text" and "hit your" in (c.get("text") or "") and "limit" in (c.get("text") or ""):
            yield f"{prefixo}⛔ limite de uso atingido"
        if c.get("type") != "tool_use":
            continue
        nome, entrada = c.get("name"), c.get("input") or {}
        if nome in ("Agent", "Task"):
            yield f"{prefixo}▶ subagente {entrada.get('subagent_type') or '?'}: {entrada.get('description') or ''}"
        elif nome == "Bash":
            cmd = entrada.get("command") or ""
            for m in re.finditer(r"\bgit\b[^|;&\n]*\bcommit\b", cmd):
                yield f"{prefixo}✔ commit: {primeira_linha_do_commit(cmd[m.start():])[:110]}"
            for marco, rotulo in (
                (r"task (-x )?implantacao:publicar", "⇪ publicando em stage"),
                (r"task (-x )?implantacao:reimplantar", "↻ reimplantando a API"),
                (r"task confrontar", "⚖ confronto mecânico"),
                (r"task test:e2e|vitest\.config\.e2e", "⧗ suíte e2e"),
                (r"task test:tela", "⧗ suíte de tela"),
            ):
                if re.search(marco, cmd):
                    yield f"{prefixo}{rotulo}"


def ler_novas(caminho: str, origem: str, inicio: bool):
    if caminho not in posicoes:
        posicoes[caminho] = 0 if inicio else os.path.getsize(caminho)
    with open(caminho, encoding="utf-8") as fh:
        fh.seek(posicoes[caminho])
        while True:
            linha = fh.readline()
            if not linha or not linha.endswith("\n"):
                break
            posicoes[caminho] = fh.tell()
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            for e in eventos(d, origem):
                if ultimo.get(origem) == e:
                    continue
                ultimo[origem] = e
                print(e, flush=True)


primeira_volta = True
while True:
    ler_novas(principal, "", do_inicio and primeira_volta)
    for sub in sorted(glob.glob(pasta_sub + "/agent-*.jsonl")):
        # subagente que nasce depois de o vigia começar é lido desde o início
        novo = sub not in posicoes
        ler_novas(sub, rotulo_do_sub(sub), (do_inicio and primeira_volta) or (novo and not primeira_volta))
    primeira_volta = False
    time.sleep(2)
