#!/usr/bin/env python3
"""BLOQUEIA segredo literal em codigo e token guardado onde o browser le.

Dois riscos, mesmo hook porque a correcao e a mesma familia:
  1. Credencial hardcoded — vaza no git, e num front vaza tambem no BUNDLE que o browser baixa.
  2. Token de sessao em localStorage/sessionStorage — qualquer XSS vira roubo de sessao. O token
     vive em cookie httpOnly emitido pelo servidor.

Onde valor com forma de segredo e legitimo: `config.json` -> `caminhos_sinteticos` (testes,
fixtures) e arquivos `.md`/`.example`. A checagem 2 se desliga em projeto sem browser:
`config.json` -> `segredos.storage_do_browser: false`.

Placeholders inertes sao aceitos em ingles E em portugues — de proposito. Lista so em ingles
ensina a driblar o hook renomeando o valor de teste.

3. Segredo SEM LITERAL EM LUGAR NENHUM (`config.json` -> `segredos.sem_literal_em_lugar_nenhum`):
   para os nomes dessa lista, a excecao acima nao existe. Vale em todo arquivo — teste, fixture,
   `.example`, compose, Taskfile, `.md` — e em linha de comentario, sem placeholder que passe: uma
   chave "de teste" conhecida e justamente o risco. O valor e o proximo token depois
   de `:` ou `=`. Bloqueia o literal entre aspas nao vazio e o token sem aspas de 32+ caracteres de
   chave; passa o vazio, `${...}`, `$(...)`, `process.env...`, chamada de funcao e identificador
   curto. A crase so abre valor em JavaScript/TypeScript: em Markdown ela fecha o trecho de codigo.
"""

import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _hooklib import (  # noqa: E402
    added_text,
    block,
    caminho_sintetico,
    config,
    is_write_tool,
    read_input,
    rel_path,
)

SECRET_NAMES = r"(?:JWT_SECRET|SECRET|PASSWORD|PASSWD|API_KEY|APIKEY|TOKEN|PRIVATE_KEY|CLIENT_SECRET|SENHA)"

LITERAL = re.compile(
    rf"\b\w*{SECRET_NAMES}\w*\b\s*[:=]\s*['\"`]([^'\"`\n]{{4,}})['\"`]",
    re.IGNORECASE,
)

URI = re.compile(r"(mongodb(?:\+srv)?|redis|postgres(?:ql)?|mysql|amqp)://[^\s'\"`:/]+:[^\s'\"`@]+@")

PLACEHOLDER = re.compile(
    r"^(?:process\.env|import\.meta\.env|useRuntimeConfig|os\.environ|<[^>]+>|\$\{|xxx+|"
    r"change[-_]?me|your[-_]|example|placeholder|todo|fake|dummy|test|password|secret|senha|"
    r"segredo|exemplo|demo|descartavel|qualquer|isto[-_]nao|nao[-_]e[-_])",
    re.IGNORECASE,
)

STORAGE = re.compile(
    r"(localStorage|sessionStorage)\s*[.\[]\s*['\"`]?\w*(token|jwt|auth|bearer|senha|password)",
    re.IGNORECASE,
)
STORAGE_SET = re.compile(r"(localStorage|sessionStorage)\.setItem\s*\(", re.IGNORECASE)
TOKEN_WORD = re.compile(r"token|jwt|bearer|access", re.IGNORECASE)

JS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
VALOR_ENTRE_ASPAS_JS = re.compile(r"""(["'`])([^"'`\n]*)["'`]""")
VALOR_ENTRE_ASPAS = re.compile(r"""(["'])([^"'\n]*)["']""")
VALOR_SEM_ASPAS = re.compile(r"[^\s,;})`]*")
CHAVE_LONGA = re.compile(r"[A-Za-z0-9+/_=-]{32,}")
DINAMICO = ("${", "$(", "process.env", "import.meta.env", "os.environ")


def literais_proibidos(nomes: list, path: str, text: str) -> list:
    """Os nomes que nunca recebem literal, em linha nenhuma. O achado NAO repete o valor."""
    if not nomes:
        return []
    atribuicao = re.compile(r"\b((?:" + "|".join(map(re.escape, nomes)) + r")\w*)[\"']?\s*[:=]\s*")
    entre_aspas = VALOR_ENTRE_ASPAS_JS if path.endswith(JS) else VALOR_ENTRE_ASPAS
    achados = []
    for numero, line in enumerate(text.splitlines(), start=1):
        for m in atribuicao.finditer(line):
            resto = line[m.end():]
            aspas = entre_aspas.match(resto)
            if aspas:
                dentro = aspas.group(2).strip()
                literal = bool(dentro) and not dentro.startswith(DINAMICO)
            else:
                literal = bool(CHAVE_LONGA.fullmatch(VALOR_SEM_ASPAS.match(resto).group(0)))
            if literal:
                achados.append(f"`{m.group(1)}` atribuida a literal (linha {numero}) — o valor nao e repetido aqui")
    return achados


def main() -> None:
    data = read_input()
    if not is_write_tool(data):
        sys.exit(0)

    path = rel_path(data)
    text = added_text(data)
    segredos = config().get("segredos") or {}
    findings = []

    # Doc e fixture citam segredo em prosa e em exemplo; acusar isso e acusar o correto.
    literal_vale = not path.endswith(".md") and not caminho_sintetico(path)
    checa_storage = literal_vale and segredos.get("storage_do_browser", True)

    for line in text.splitlines():
        if line.lstrip().startswith(("//", "*", "#", "<!--")):
            continue
        match = LITERAL.search(line)
        if literal_vale and match and not PLACEHOLDER.match(match.group(1).strip()):
            findings.append(f"segredo literal: {line.strip()[:100]}")
        if URI.search(line) and not path.endswith((".md", ".example")):
            findings.append(f"URI com credencial embutida: {line.strip()[:100]}")
        if checa_storage and (
            STORAGE.search(line) or (STORAGE_SET.search(line) and TOKEN_WORD.search(line))
        ):
            findings.append(f"token em storage do browser: {line.strip()[:100]}")

    sem_excecao = literais_proibidos(segredos.get("sem_literal_em_lugar_nenhum") or [], path, text)
    findings.extend(sem_excecao)

    if findings:
        howto = (
            segredos.get("como_corrigir")
            or "Segredo vem de variavel de ambiente lida no servidor, nunca de literal no codigo.\n"
            "Token de sessao vive em cookie httpOnly emitido pelo servidor — nunca em\n"
            "localStorage/sessionStorage/estado global."
        )
        if sem_excecao:
            howto += (
                "\n\nEste nome NUNCA recebe literal — nem em teste, fixture, .example, compose ou doc, nem\n"
                "em comentario, nem 'de desenvolvimento': chave conhecida e a que um dia aparece em stage.\n"
                "    no teste:    gere em tempo de execucao, ex. randomBytes(48).toString('base64url')\n"
                "    no compose:  referencie o ambiente, ex. ${NOME:-}\n"
                "    no .example: deixe vazio, ex. NOME=\n"
                "    na maquina:  o alvo do Taskfile que grava no .env ignorado pelo git, sem imprimir\n"
                "    no ambiente: quem gera e sela o valor e o Gabriel, nunca o agente"
            )
        block("segredo em codigo ou token no browser", findings, howto)
    sys.exit(0)


if __name__ == "__main__":
    main()
