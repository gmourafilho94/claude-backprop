#!/usr/bin/env python3
"""BLOQUEIA comando irreversivel ou que publica — com o push julgado pelo DESTINO (desenho 0004).

Nao existe escape hatch por comentario. Se e para rodar mesmo, quem roda e o dono do repositorio,
no terminal dele.

O push:
  - SEM `push.protegidos` no config.json -> modo antigo: nenhum push. Instalar este guard nunca
    afrouxa um repositorio sem querer.
  - COM `"push": {"protegidos": ["main", "release/*"]}` (nome ou padrão) -> push livre para qualquer
    outro branch, dito por extenso
    (`git push origin <branch>` ou `HEAD:<branch>`). Recusa: destino protegido, force (-f, --force*,
    `+ref`), `--all`/`--mirror`/`--tags`/`--prune`, apagar branch (`-d`, `:ref`), destino implicito
    (`git push`, `git push origin`, `HEAD`), destino nao literal (`$VAR`), e push embutido em string
    ou subshell, onde o destino nao pode ser julgado.
A `main` tambem nao chega por outra porta: `gh pr merge` e a API do GitHub escrevendo em branch
estao na lista base.

O que e irreversivel NO SEU projeto entra em `config.json` -> `comandos_bloqueados`.
"""

import fnmatch
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _kit_compat import block, config, read_input, tool_name  # noqa: E402  (a _hooklib do repo, com o que faltar)

# Opcoes GLOBAIS do git, que vem ANTES do subcomando. Sem isto, `git -C /caminho push` escapa de
# `\bgit\s+push\b` — o subcomando deixa de ser adjacente ao `git`. Regressao real, achada em
# 2026-08-04; os casos correspondentes na suite nao se apagam.
GIT_OPT = (
    r"(?:-[Cc]\s+\S+"
    r"|--(?:git-dir|work-tree|namespace|exec-path|config-env)=\S+"
    r"|--no-pager|--bare|--paginate|--literal-pathspecs|-p)\s+"
)
GIT = r"\bgit\s+(?:" + GIT_OPT + r")*"
PUSH_TEXTO = re.compile(GIT + r"push\b")

BASE = [
    (GIT + r"reset\s+--hard\b", "git reset --hard — descarta trabalho sem recuperacao"),
    (GIT + r"clean\s+-[a-zA-Z]*f", "git clean -f — apaga arquivo nao rastreado"),
    (r"\bnpm\s+publish\b|\byarn\s+publish\b|\bpnpm\s+publish\b", "publicacao de pacote"),
    (r"\bpython3?\s+-m\s+twine\s+upload\b|\btwine\s+upload\b", "publicacao de pacote"),
    (
        r"\bvercel\b|\bnetlify\s+deploy\b|\bwrangler\s+(deploy|publish)\b|\bfly\s+deploy\b"
        r"|\bnuxi?\s+deploy\b|\beb\s+deploy\b|\bserverless\s+deploy\b",
        "deploy",
    ),
    (r"\bkubectl\b|\bhelm\s+(install|upgrade)\b|\bterraform\s+(apply|destroy)\b", "deploy em infra"),
    (r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(/|~|\$HOME)(\s|$)", "rm -rf em raiz ou home"),
    (r"\bdd\s+[^|]*\bof=/dev/", "dd escrevendo em dispositivo"),
    (r"\bgh\s+pr\s+merge\b", "merge de PR — a `main` e do humano"),
    (r"\bgh\s+api\b[^;&|]*(/merges\b|/pulls/\d+/merge\b|/git/refs\b)", "API do GitHub escrevendo em branch"),
    (r"backboard\.railway\.(?:com|app)|mcp\.railway\.com", "API do Railway direto — a porta e `task implantacao:<verbo>`"),
]
PUSH_LEGADO = "git push — publicar e decisao do dono do repositorio, nao sua"

SEPARADORES = re.compile(r"&&|\|\||;|\||\n|\$\(|`|\(|\)")
PREFIXOS = {"sudo", "command", "exec", "nohup", "time", "env"}
GIT_GLOBAIS_COM_VALOR = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
PUSH_COM_VALOR = {"-o", "--push-option", "--receive-pack", "--exec"}
AMPLOS = {"--all", "--mirror", "--tags", "--delete", "--prune"}
FORCE = {"--force", "--force-with-lease", "--force-if-includes"}


def regras() -> list:
    compiladas = [(re.compile(p), m) for p, m in BASE]
    for extra in config().get("comandos_bloqueados") or []:
        if not isinstance(extra, dict) or not extra.get("padrao"):
            continue
        try:
            compiladas.append((re.compile(extra["padrao"]), extra.get("motivo") or extra["padrao"]))
        except re.error as exc:
            print(f"[hooks] aviso — padrao invalido em comandos_bloqueados: {exc}", file=sys.stderr)
    return compiladas


def segmentos(comando: str) -> list:
    return [s.strip() for s in SEPARADORES.split(comando) if s.strip()]


def tokens(segmento: str):
    try:
        return shlex.split(segmento, posix=True)
    except ValueError:
        return None


def inicio_do_comando(toks: list) -> int:
    i = 0
    while i < len(toks) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[i]) or toks[i] in PREFIXOS):
        i += 1
    return i


def argumentos_do_push(toks: list):
    """Os argumentos depois de `push`, ou None se o segmento nao e um git push."""
    i = inicio_do_comando(toks)
    if i >= len(toks) or os.path.basename(toks[i]) != "git":
        return None
    i += 1
    while i < len(toks) and toks[i].startswith("-"):
        i += 2 if toks[i] in GIT_GLOBAIS_COM_VALOR else 1
    if i < len(toks) and toks[i] == "push":
        return toks[i + 1:]
    return None


def problemas_do_push(args: list, protegidos: set) -> list:
    achados, posicionais, i = [], [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            posicionais += args[i + 1:]
            break
        if a.startswith("--"):
            nome = a.split("=", 1)[0]
            if nome in FORCE:
                achados.append("force push — nunca")
            elif nome in AMPLOS:
                achados.append(f"`{nome}` publica mais do que um branch escolhido")
            elif nome == "--repo":
                achados.append("`--repo` — diga o remoto como posicional: `git push origin <branch>`")
            elif nome in PUSH_COM_VALOR and "=" not in a:
                i += 1
        elif a.startswith("-") and len(a) > 1:
            letras = a[1:]
            if "f" in letras:
                achados.append("force push — nunca")
            if "d" in letras:
                achados.append("apagar branch remoto")
            if a == "-o":
                i += 1
        else:
            posicionais.append(a)
        i += 1

    if len(posicionais) < 2:
        achados.append("destino implicito — diga remoto e branch: `git push origin <branch>`")
    for ref in posicionais[1:]:
        if any(c in ref for c in "$`*"):
            achados.append(f"destino nao literal: `{ref}`")
            continue
        if ref.startswith("+"):
            achados.append(f"force push por refspec: `{ref}`")
            ref = ref[1:]
        if ":" in ref:
            origem, destino = ref.split(":", 1)
            if not origem:
                achados.append(f"apagar branch remoto: `{ref}`")
                continue
        else:
            destino = ref
        if destino.startswith("refs/heads/"):
            destino = destino[len("refs/heads/"):]
        if destino in ("HEAD", "@", ""):
            achados.append(f"destino implicito: `{ref}` — diga o branch")
        elif any(fnmatch.fnmatchcase(destino, p) for p in protegidos):
            achados.append(f"`{destino}` e protegido — chega nela o humano, nao o loop")
    return achados


def cli_do_railway(toks: list) -> bool:
    i = inicio_do_comando(toks)
    if i >= len(toks):
        return False
    cmd = os.path.basename(toks[i])
    if cmd == "railway":
        return True
    resto = toks[i + 1:]
    if cmd in ("pnpm", "yarn") and resto[:1] == ["dlx"]:
        resto = resto[1:]
    elif cmd not in ("npx", "pnpx", "bunx"):
        return False
    alvo = next((t for t in resto if not t.startswith("-")), "")
    return alvo == "railway" or alvo == "@railway/cli" or alvo.startswith("@railway/cli@")


MENSAGEM_DE_COMMIT = re.compile(
    r"""(\bgit\b[^\n;&|]*\bcommit\b[^\n;&|]*?(?:-[a-zA-Z]*m|--message)(?:\s+|=))("(?:[^"\\]|\\.)*"|'[^']*')""")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1")


def sem_mensagens_de_commit(comando: str) -> str:
    """Tira do comando o TEXTO de mensagem de commit — é dado, não comando.

    `git commit -m "… git push …"` e o corpo de heredoc lido por `git commit -F -` não são push.
    Heredoc lido por outro programa (`bash <<EOF`, `python3 - <<EOF`) fica: aquele texto executa.
    (A ideia vem do guard do lucida-monorepo, que tira strings antes de julgar.)
    """
    def trocar(m):
        texto = m.group(2)
        if texto.startswith('"') and ("$(" in texto or "`" in texto):
            return m.group(0)  # entre aspas duplas, $( ) e crase EXECUTAM — continua sendo julgado
        return m.group(1) + '""'
    comando = MENSAGEM_DE_COMMIT.sub(trocar, comando)
    linhas, saida, i = comando.split("\n"), [], 0
    while i < len(linhas):
        linha = linhas[i]
        saida.append(linha)
        h = HEREDOC.search(linha)
        if h and re.search(r"\bgit\b.*\bcommit\b.*-F\s*-", linha):
            fim = h.group(2)
            i += 1
            while i < len(linhas) and linhas[i].strip() != fim:
                i += 1  # o corpo da mensagem sai
            if i < len(linhas):
                saida.append(linhas[i])
        i += 1
    return "\n".join(saida)


def analisar(comando: str) -> list:
    comando = sem_mensagens_de_commit(comando)
    achados = [m for padrao, m in regras() if padrao.search(comando)]
    partes = [(seg, tokens(seg)) for seg in segmentos(comando)]

    if any(t is not None and cli_do_railway(t) for _, t in partes):
        achados.append("CLI do Railway direto — a porta e `task implantacao:<verbo>`")

    protegidos = (config().get("push") or {}).get("protegidos")
    if not isinstance(protegidos, list):
        if PUSH_TEXTO.search(comando):
            achados.append(PUSH_LEGADO)
        return achados

    julgados = 0
    for seg, toks in partes:
        if toks is None:
            continue
        args = argumentos_do_push(toks)
        if args is not None:
            julgados += 1
            achados += problemas_do_push(args, set(protegidos))
    if len(PUSH_TEXTO.findall(comando)) > julgados:
        achados.append("`git push` que o guard nao consegue julgar (em string, subshell, `-c` ou citacao "
                       "quebrada) — rode o `git push origin <branch>` sozinho")
    return achados


def main() -> None:
    data = read_input()
    if tool_name(data) != "Bash":
        sys.exit(0)

    command = (data.get("tool_input") or {}).get("command", "") or ""
    findings = analisar(command)

    if findings:
        dono = config().get("dono") or "o dono do repositorio"
        block(
            "comando bloqueado",
            findings + [f"comando: {command.strip()[:160]}"],
            f"Publicar na `main`, deploy fora da autonomia declarada e o irreversivel sao de {dono}.\n"
            "  • Comandos do dia a dia passam pelo Taskfile: `task dev`, `task test`, `task build`.\n"
            "  • Implantacao passa por `task implantacao:<verbo> -- <ambiente>` (desenho 0004).\n"
            "  • Push fora da `main`, quando liberado: `git push origin <branch>`, por extenso e sem force.\n"
            f"  • Se for para publicar na `main` de verdade, peca a {dono}. Ele executa.",
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
