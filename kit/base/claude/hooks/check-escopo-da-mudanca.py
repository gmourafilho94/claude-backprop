#!/usr/bin/env python3
"""BLOQUEIA escrita fora dos arquivos que a mudança ativa declarou.

O elo pedido → expectativa → diff (ver `docs/mudancas/README.md`): antes de uma linha de produção,
o `qa-tester` escreve em `docs/mudancas/<id>.md` a expectativa — inclusive a lista `arquivos:` (globs)
que a implementação pode tocar. Enquanto essa mudança estiver `status: em-execucao`, este hook recusa
`Write`/`Edit` fora da lista. É a resposta mecânica ao "subagente que resolveu mais do que foi pedido".

Inerte quando não há mudança em execução. Sempre permitidos: `docs/mudancas/**` (a própria mudança),
`TODO.md` e `.claude/**` (meta-trabalho do loop principal). Fora da raiz do projeto, só o scratchpad
da sessão (`/tmp/claude-*`, onde o `security-auditor` escreve o relatório — barrado na M-0024) e a
memória do Claude (`~/.claude/projects/<projeto>/memory/`, barrada na M-0042); o
resto de fora continua recusado, e o caminho é resolvido antes (`..` e link não saem por ali). Para
ampliar o escopo, edite a lista na mudança — e diga por quê no `## Confronto`. `escopo_travado: false`
no frontmatter desliga o hook para aquela mudança, de propósito e por escrito.

**O Bash também é olhado** (achado na ADR-0025: a escrita pelo Bash passava). Ele lê, em cada
comando da linha, as formas comuns que gravam em arquivo: a redireção (`>`, `>>`, `&>`, inclusive a
do heredoc, `cat > f <<EOF`), `tee`, `sed -i`, `cp` e `mv` (no `mv`, a origem também conta: ela sai
de onde estava). O corpo do heredoc é texto, não comando, e não é lido.

**Não é cerca completa, e o limite é este.** O hook lê o TEXTO do comando, sem executá-lo, e não vê:
  - o que um interpretador grava (`python3 -c`, `node -e`, `perl -i`, `awk -i inplace`, um script);
  - os outros comandos que escrevem (`git checkout -- f`, `git apply`, `patch`, `dd of=`, `install`,
    `rsync`, `ln`, `touch`, `truncate`, `rm`);
  - o alvo que só existe depois de expandido (`$VAR/f`, `` `cmd` ``, `*.ts`, `{a,b}`) nem o que chega
    pelo stdin (`… | xargs sed -i`);
  - o `cd` no meio da linha: o caminho relativo é lido a partir do `cwd` da chamada;
  - o comando com aspas sem par, que ele não consegue ler.
O que ele barra é o descuido comum — o `sed -i` ou o `>` que gravou fora do escopo sem ninguém ver.
Quem quer gravar fora do escopo consegue; a resposta a isso é o confronto, que lê o diff.
"""

import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_escopo_lib import SEMPRE, campo, frontmatter, glob_para_regex, lista, mudancas_ativas  # noqa: E402

SCRATCHPAD = re.compile(r"^/tmp/claude-[^/]+/")

SEPARADORES = {";", ";;", "&", "&&", "|", "||", "|&", "(", ")"}
SAIDA = {">", ">>", "&>", "&>>", ">|"}
ENTRADA = {"<", "<<", "<<-", "<<<", "<&", "<>"}
HEREDOC = re.compile(r"(?<!<)<<-?(?!<)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
INDEFINIDO = re.compile(r"[$`*?\[{]")


def no_scratchpad(path: str, root: str) -> bool:
    """O caminho, resolvido, cai no scratchpad da sessão — e fora da raiz do projeto."""
    real = os.path.realpath(path)
    return bool(SCRATCHPAD.match(real)) and not real.startswith(os.path.realpath(root) + os.sep)


def na_memoria(path: str, root: str) -> bool:
    """O caminho, resolvido, cai na memória do Claude (`~/.claude/projects/<projeto>/memory/`) — fora do diff,
    como o scratchpad (M-0042: gravar uma memória com ficha em execução era recusado)."""
    real = os.path.realpath(path)
    base = re.escape(os.path.realpath(os.path.expanduser("~/.claude/projects")))
    return bool(re.match(base + r"/[^/]+/memory/", real)) and not real.startswith(os.path.realpath(root) + os.sep)


# --------------------------------------------------------------------- Bash --

def sem_corpo_de_heredoc(comando: str) -> str:
    """Tira o corpo de cada heredoc: ele é texto que vai para o stdin, não comando."""
    saida, fins = [], []
    for linha in comando.split("\n"):
        if fins:
            if linha.strip() == fins[0]:
                fins.pop(0)
            continue
        saida.append(linha)
        fins.extend(m.group(2) for m in HEREDOC.finditer(linha))
    return "\n".join(saida)


def comandos(texto: str) -> list:
    """Os comandos da linha, cada um como a lista dos seus pedaços. `None` se não dá para ler."""
    texto = sem_corpo_de_heredoc(re.sub(r"\\\n", " ", texto)).replace("\n", " ; ")
    lex = shlex.shlex(texto, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    try:
        pedacos = list(lex)
    except ValueError:
        return None
    saida, atual = [], []
    for p in pedacos:
        if p in SEPARADORES:
            if atual:
                saida.append(atual)
            atual = []
        else:
            atual.append(p)
    if atual:
        saida.append(atual)
    return saida


def arquivos_do_sed(args: list) -> list:
    """Os arquivos de um `sed -i`; sem `-i`, o `sed` só lê."""
    if not any(a == "--in-place" or a.startswith("--in-place=") or re.match(r"^-[a-zA-Z]*i", a) for a in args):
        return []
    script_dado, arquivos, i = False, [], 0
    while i < len(args):
        a = args[i]
        if a in ("-e", "--expression", "-f", "--file") or (re.match(r"^-[a-zA-Z]*[ef]$", a) and not a.startswith("-i")):
            script_dado, i = True, i + 2
            continue
        if a.startswith(("--expression=", "--file=")):
            script_dado = True
        elif not (a.startswith("-") and len(a) > 1):
            arquivos.append(a)
        i += 1
    return arquivos if script_dado else arquivos[1:]


def destinos(nome: str, args: list, cwd: str) -> list:
    """Onde um `cp`/`mv` grava — e, no `mv`, as origens, que saem de onde estavam."""
    pasta, posicionais, i = None, [], 0
    while i < len(args):
        a = args[i]
        if a in ("-t", "--target-directory"):
            pasta = args[i + 1] if i + 1 < len(args) else None
            i += 2
            continue
        if a.startswith("--target-directory="):
            pasta = a.split("=", 1)[1]
        elif a == "--":
            posicionais.extend(args[i + 1 :])
            break
        elif not (a.startswith("-") and len(a) > 1):
            posicionais.append(a)
        i += 1
    if pasta is None:
        if len(posicionais) < 2:
            return []
        posicionais, pasta = posicionais[:-1], posicionais[-1]
    eh_pasta = pasta.endswith("/") or os.path.isdir(os.path.join(cwd, os.path.expanduser(pasta)))
    alvos = [os.path.join(pasta, os.path.basename(f.rstrip("/"))) for f in posicionais] if eh_pasta else [pasta]
    return alvos + (posicionais if nome == "mv" else [])


def alvos_do_comando(pedacos: list, cwd: str) -> list:
    alvos, args, i = [], [], 0
    while i < len(pedacos):
        p = pedacos[i]
        proximo = pedacos[i + 1] if i + 1 < len(pedacos) else None
        if p.isdigit() and proximo in SAIDA | ENTRADA | {">&"}:
            i += 1  # o descritor de `2> f`
            continue
        if p in SAIDA:
            if proximo is not None:
                alvos.append(proximo)
            i += 2
            continue
        if p == ">&":
            if proximo is not None and not proximo.isdigit() and proximo != "-":
                alvos.append(proximo)
            i += 2
            continue
        if p in ENTRADA:
            i += 2
            continue
        args.append(p)
        i += 1
    while args and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", args[0]):
        args.pop(0)
    while args and args[0] in ("sudo", "command", "env", "nohup", "time"):
        args.pop(0)
    if args:
        nome, resto = os.path.basename(args[0]), args[1:]
        if nome == "tee":
            alvos += [a for a in resto if not a.startswith("-")]
        elif nome == "sed":
            alvos += arquivos_do_sed(resto)
        elif nome in ("cp", "mv"):
            alvos += destinos(nome, resto, cwd)
    return alvos


def alvos_do_bash(comando: str, cwd: str) -> list:
    """Os arquivos que o comando grava, em caminho absoluto — só os que o texto deixa saber."""
    lidos = comandos(comando)
    if lidos is None:
        return []
    caminhos = []
    for pedacos in lidos:
        for alvo in alvos_do_comando(pedacos, cwd):
            if not alvo or alvo.startswith("/dev/") or INDEFINIDO.search(alvo):
                continue
            caminhos.append(os.path.normpath(os.path.join(cwd, os.path.expanduser(alvo))))
    return caminhos


# --------------------------------------------------------------------- main --

def permitido(path: str, rel: str, root: str, ativas: list) -> bool:
    if rel.startswith(SEMPRE) or rel == "TODO.md":
        return True
    if no_scratchpad(path, root) or na_memoria(path, root):
        return True
    return any(glob_para_regex(g).match(rel) for _, globs in ativas for g in globs)


def relativo(path: str, root: str) -> str:
    try:
        return os.path.relpath(path, root).replace(os.sep, "/")
    except ValueError:
        return path.replace(os.sep, "/")


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    ferramenta = data.get("tool_name")
    if ferramenta not in ("Write", "Edit", "MultiEdit", "Bash"):
        sys.exit(0)
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()

    ativas = mudancas_ativas(root)
    if not ativas:
        sys.exit(0)

    entrada = data.get("tool_input") or {}
    if ferramenta == "Bash":
        try:
            caminhos = alvos_do_bash(entrada.get("command", "") or "", data.get("cwd") or root)
        except Exception:
            sys.exit(0)  # o hook é heurística: um comando que ele não entende não é recusado por isso
    else:
        caminhos = [entrada.get("file_path", "") or ""]

    fora = [relativo(p, root) for p in caminhos if not permitido(p, relativo(p, root), root, ativas)]
    if not fora:
        sys.exit(0)

    nomes = ", ".join(n for n, _ in ativas)
    declarados = "\n".join(f"      - {g}" for _, gs in ativas for g in gs) or "      (nenhum)"
    pelo = " pelo Bash" if ferramenta == "Bash" else ""
    print(f"\nBLOQUEADO — escrita{pelo} fora do escopo da mudança em execução ({nomes})\n", file=sys.stderr)
    for rel in fora:
        print(f"  • {rel} não está em `arquivos:` da mudança", file=sys.stderr)
    print("\nComo corrigir:", file=sys.stderr)
    print("  A expectativa declarou o que pode mudar:\n" + declarados, file=sys.stderr)
    print("  Se este arquivo REALMENTE precisa mudar, acrescente-o à lista `arquivos:` em docs/mudancas/<id>.md\n"
          "  e registre o motivo no `## Confronto` — ampliar escopo é decisão escrita, não efeito colateral.\n"
          "  Se você não é o dono desta mudança, pare e relate: escopo frouxo é como um diff vira irreversível.\n", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
