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
    (`git push`, `git push origin`, `HEAD`), destino nao literal (`$VAR`), e push dentro de outro
    programa (`ssh`, `python -c`…), onde o destino nao pode ser julgado.
A `main` tambem nao chega por outra porta: `gh pr merge` e a API do GitHub escrevendo em branch
estao na lista base. A implantacao tambem nao: o CLI e a API do Railway, `gh workflow run` e o
`dispatches` da API do GitHub so pela porta `task implantacao:<verbo>`.

Como o comando e lido — como o shell leria, nao como texto solto:
  - vira uma lista de comandos simples (`&&`, `||`, `;`, `|`, `&`, subshell, `{ }`, `$( )`, crase,
    heredoc), e cada um e julgado por si;
  - embrulhos sao desembrulhados: `bash|sh|zsh|dash|ksh -c "<cmd>"`, `eval` e `env -S` (a string e
    lida como comando, ate MAX_PROFUNDIDADE niveis; mais fundo que isso, recusa), `timeout`, `xargs`,
    `nice`, `nohup`, `stdbuf`, `time`, `command`, `exec`, `sudo`, `env`; shell lendo heredoc, here-string
    ou o `echo`/`printf` de um pipe tambem tem o texto lido como comando;
  - texto e texto: toda mensagem de commit (`-m`, `--message`, `-am`…), titulo e corpo do `gh pr|issue|
    release`, heredoc lido por `git`/`gh`, `$(cat <<'EOF' … EOF)`, e o que `echo`/`printf` imprimem, o
    padrao do `grep`/`rg` e o heredoc do `cat` — estes tres so quando a saida vai para a tela ou para
    outro comando que so le texto (a saida para arquivo ou para outro programa continua julgada);
  - o que nao da para ler (aspas sem fechar) volta para o julgamento antigo, por texto.
Limites conhecidos (o guard e a terceira camada, nao a primeira): script em arquivo (`bash x.sh`),
alias do git, variavel montando o comando (`$CMD`), `find -exec`, `ssh`/`docker exec` com o CLI do
Railway dentro.

O que e irreversivel NO SEU projeto entra em `config.json` -> `comandos_bloqueados`: cada padrao e
procurado no texto de cada comando simples, ja desembrulhado.
"""

import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _kit_compat import block, config, destino_protegido, read_input, tool_name  # noqa: E402  (a _hooklib do repo, com o que faltar)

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
    (r"(?:\bgh\s+api\b|api\.github\.com)[^;&|]*/dispatches\b",
     "disparo de workflow pela API do GitHub — implantacao passa por `task implantacao:<verbo>`"),
    (r"backboard\.railway\.(?:com|app)|mcp\.railway\.com", "API do Railway direto — a porta e `task implantacao:<verbo>`"),
]
VOLUME = ("apagar volume do Docker — os volumes guardam o banco local de todos os produtos; se o repositorio tem "
          "`task limpar` (no escopo do projeto compose dele), e ele o caminho")
BASE += [
    (r"\bdocker(?:-compose)?\b[^|;&]*?\bvolume\s+(?:rm|remove|prune)\b", VOLUME),
    (r"\bdocker\b[^|;&]*?\bsystem\s+prune\b", VOLUME),
    (r"\bdocker(?:\s+compose|-compose)\b[^|;&]*\bdown\b[^|;&]*\s(?:-v|--volumes)(?=\s|=|$)", VOLUME),
]
DESENHO_0007 = "desenho 0007: o valor do segredo não passa pelo agente — use task implantacao:* ou peça ao Gabriel"
PUSH_LEGADO = "git push — publicar e decisao do dono do repositorio, nao sua"
PUSH_NAO_JULGAVEL = ("`git push` que o guard nao consegue julgar (dentro de outro programa, em string ou em "
                     "citacao quebrada) — rode o `git push origin <branch>` sozinho")
CLI_RAILWAY = "CLI do Railway direto — a porta e `task implantacao:<verbo>`"
GH_WORKFLOW = "`gh workflow run` dispara workflow (deploy) por fora — a porta e `task implantacao:<verbo>`"
MAX_PROFUNDIDADE = 6      # `bash -c "sh -c '…'"`, `eval`: quantos niveis de string-como-comando o guard le
MAX_ANINHAMENTO = 16      # `$( $( … ) )` e crase dentro de crase
FUNDO = (f"comando embrulhado em mais de {MAX_PROFUNDIDADE} niveis (`bash -c`, `eval`, `$( )`) — o guard nao "
         "julga o que nao consegue ler; rode o comando de dentro sozinho")

PREFIXOS = {"sudo", "command", "exec", "nohup", "time", "env"}
GIT_GLOBAIS_COM_VALOR = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
PUSH_COM_VALOR = {"-o", "--push-option", "--receive-pack", "--exec"}
AMPLOS = {"--all", "--mirror", "--tags", "--delete", "--prune"}
FORCE = {"--force", "--force-with-lease", "--force-if-includes"}

SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
ECO = {"echo", "printf"}                                           # o que imprimem e texto
BUSCA = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "ack-grep"}  # o padrao e texto
LEITURA = {"cat", "head", "tail", "less", "more", "wc", "sort", "uniq", "cut", "tr", "column", "nl", "fold", "fmt"}
CONSUMIDORES_DE_TEXTO = BUSCA | LEITURA | {"jq", "yq"}              # recebem texto pelo pipe e nao o executam
GIT_LEITURA = {"log", "show", "grep", "diff", "status", "blame", "shortlog", "reflog", "describe", "ls-files",
               "ls-tree", "rev-parse", "rev-list", "cat-file", "whatchanged"}
VALOR_BUSCA = {"-A", "-B", "-C", "-m", "-f", "-g", "-t", "-T", "-j", "-M", "-d", "-D", "--glob", "--iglob", "--type",
               "--type-not", "--max-count", "--after-context", "--before-context", "--context", "--file",
               "--max-depth", "--include", "--exclude", "--exclude-dir"}
ESCREVE_ARQUIVO = (">", ">>", ">|", "&>", "&>>")
DESTINOS_INOFENSIVOS = {"/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty"}
ATRIBUICAO = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
NOME_DE_VARIAVEL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
NOME_EM_CHAVES = re.compile(r"\$\{[#!]?([A-Za-z_][A-Za-z0-9_]*)")

# ---- K2 (desenho 0007): o que guarda segredo
VARIAVEL_SECRETA = re.compile(r"^RAILWAY_TOKEN|_TOKEN_")        # RAILWAY_TOKEN*, *_TOKEN_*
COFRE = re.compile(r"\.config/claude-implantacao(?:/|$)")        # ~/.config/claude-implantacao/<NOME>
AMBIENTE_DE_PROCESSO = re.compile(r"^/proc/[^/]+/environ$")
ENV_NAO_SEGREDO = {"example", "sample", "template"}              # .env.example, .env.sample, .env.template
# so mostram metadado (nome, existencia, tamanho, permissao), nunca o conteudo
SO_METADADO = {"ls", "stat", "test", "[", "[[", "file", "realpath", "readlink", "basename", "dirname", "touch",
               "chmod", "chown", "mkdir", "rm", "du", "cd", "pushd", "popd", "which", "type", "task"}
GIT_SEM_CONTEUDO = {"check-ignore", "status", "ls-files", "rm"}
DESPEJAM_O_AMBIENTE = {"printenv", "set", "export", "declare", "typeset"}

# ---- K4: alias do git que esconde um push
GIT_EMBUTIDOS = set("""add am annotate apply archive bisect blame branch bundle cat-file check-attr check-ignore
check-mailmap check-ref-format checkout checkout-index cherry cherry-pick citool clean clone column commit
commit-graph commit-tree config count-objects credential daemon describe diff diff-files diff-index diff-tree
difftool fast-export fast-import fetch fetch-pack filter-branch fmt-merge-msg for-each-ref for-each-repo
format-patch fsck gc get-tar-commit-id grep gui hash-object help http-backend index-pack init instaweb
interpret-trailers log ls-files ls-remote ls-tree mailinfo mailsplit maintenance merge merge-base merge-file
merge-index merge-tree mktag mktree multi-pack-index mv name-rev notes pack-objects pack-refs prune prune-packed
pull push range-diff read-tree rebase receive-pack reflog remote repack replace request-pull rerere reset restore
rev-list rev-parse revert rm send-email send-pack shortlog show show-branch show-index show-ref sparse-checkout
stash status stripspace submodule switch symbolic-ref tag unpack-file unpack-objects update-index update-ref
update-server-info upload-archive upload-pack var verify-commit verify-pack verify-tag version whatchanged
worktree write-tree""".split())
CWD = os.getcwd()   # o diretorio do comando (o `cwd` do Claude Code) — onde o alias do git e lido


# ================================================================ a leitura do comando

class ErroDeLeitura(Exception):
    """O comando nao pode ser lido como o shell leria (aspas ou substituicao sem fechar)."""


class Fundo(Exception):
    """Embrulho ou substituicao aninhados alem do limite."""


class Palavra:
    """Uma palavra do comando: o texto (sem aspas), por parte se veio citada, e as variaveis que ela
    EXPANDE (`$X`, `${X}` fora de aspas simples — `'$X'` e texto, nao expansao)."""

    __slots__ = ("partes", "vars")

    def __init__(self):
        self.partes, self.vars = [], []

    def add(self, texto, citada):
        if texto:
            self.partes.append((texto, citada))

    def juntar(self, outra):
        """O conteudo de aspas duplas entra como parte citada, com as expansoes que ele fez."""
        self.add(outra.texto, True)
        self.vars += outra.vars

    @property
    def texto(self):
        return "".join(t for t, _ in self.partes)

    @property
    def citada(self):
        return any(c for _, c in self.partes)


class Simples:
    """Um comando simples: palavras, redirecionamentos, o que entra pela stdin (heredoc, here-string)."""

    __slots__ = ("palavras", "redir", "entradas", "vars_extra", "anterior", "proximo", "capturado", "prof", "nivel")

    def __init__(self, prof, nivel):
        self.palavras, self.redir, self.entradas = [], [], []
        self.vars_extra = []                  # variaveis expandidas no heredoc, na here-string e nos alvos
        self.anterior = self.proximo = None   # o pipe: quem manda a saida para este, e para quem este manda
        self.capturado = False                # a saida virou o valor de uma `$( )` — julgada la fora
        self.prof, self.nivel = prof, nivel

    @property
    def argv(self):
        return [w.texto for w in self.palavras]


RESERVADAS = {"!", "{", "}", "if", "then", "else", "elif", "fi", "do", "done", "while", "until", "for", "select",
              "case", "esac", "in", "function", "coproc"}
OPERADORES = ("&&", "||", ";;&", ";;", ";&", "|&", "|", ";", "&")
REDIRECAO = re.compile(r"(?:\d+|\{[A-Za-z_]\w*\})?(<<<|<<-|<<|<>|<&|>>|>&|>\||&>>|&>|<|>)")
COMUM = re.compile(r"[^\s;&|()<>\\'\"$`]+")
COMUM_NAS_ASPAS = re.compile(r"[^\\$`\"]+")


class Leitor:
    def __init__(self, texto, prof, comandos=None, nivel=0):
        self.s, self.i, self.prof, self.nivel = texto, 0, prof, nivel
        self.comandos = [] if comandos is None else comandos
        self.pendentes = []   # heredocs esperando a proxima linha nova: (comando, delimitador, tira_tabs, expande)

    def ler(self) -> list:
        self._lista(fecha=False)
        self._corpos()
        return self.comandos

    # ---------- a lista de comandos ----------
    def _novo(self):
        return Simples(self.prof, self.nivel)

    def _fechar(self, c, pipe):
        while c.palavras and not c.palavras[0].citada and c.palavras[0].texto in RESERVADAS:
            c.palavras.pop(0)
        if not c.palavras:
            return None
        self.comandos.append(c)
        if pipe is not None:
            pipe.proximo, c.anterior = c, pipe
        return c

    def _brancos(self):
        s = self.s
        while self.i < len(s):
            ch = s[self.i]
            if ch in " \t":
                self.i += 1
            elif s.startswith("\\\n", self.i):
                self.i += 2
            elif ch == "#":
                fim = s.find("\n", self.i)
                self.i = len(s) if fim < 0 else fim
            else:
                break

    def _lista(self, fecha):
        s = self.s
        atual, pipe, parens = self._novo(), None, 0
        while True:
            self._brancos()
            if self.i >= len(s):
                if fecha:
                    raise ErroDeLeitura("`$(` sem `)`")
                self._fechar(atual, pipe)
                return
            ch = s[self.i]
            if ch == "\n":
                self.i += 1
                self._fechar(atual, pipe)
                atual, pipe = self._novo(), None
                self._corpos()
                continue
            if ch in "()":
                self.i += 1
                self._fechar(atual, pipe)
                atual, pipe = self._novo(), None
                if ch == "(":
                    parens += 1
                elif parens:
                    parens -= 1
                elif fecha:
                    return
                continue
            if s.startswith(("<(", ">("), self.i):
                atual.palavras.append(self._palavra())
                continue
            m = REDIRECAO.match(s, self.i)
            if m:
                self.i = m.end()
                self._redirecao(atual, m.group(1))
                continue
            op = next((o for o in OPERADORES if s.startswith(o, self.i)), None)
            if op:
                self.i += len(op)
                fechado = self._fechar(atual, pipe)
                atual = self._novo()
                pipe = fechado if op in ("|", "|&") else None
                continue
            atual.palavras.append(self._palavra())

    def _redirecao(self, c, op):
        while self.i < len(self.s) and self.s[self.i] in " \t":
            self.i += 1
        if self.i >= len(self.s) or (self.s[self.i] in "\n;&|()<>" and not self.s.startswith(("<(", ">("), self.i)):
            raise ErroDeLeitura(f"redirecionamento `{op}` sem alvo")
        alvo = self._palavra()
        if op in ("<<", "<<-"):
            self.pendentes.append((c, alvo.texto, op == "<<-", not alvo.citada))
            return
        c.vars_extra += alvo.vars
        if op == "<<<":
            c.entradas.append(alvo.texto)
        else:
            c.redir.append((op, alvo))

    def _corpos(self):
        """Le o corpo dos heredocs pendentes — as linhas depois da linha que os abriu."""
        s = self.s
        pendentes, self.pendentes = self.pendentes, []
        for c, delim, tira, expande in pendentes:
            linhas = []
            while self.i < len(s):
                fim = s.find("\n", self.i)
                linha = s[self.i:] if fim < 0 else s[self.i:fim]
                self.i = len(s) if fim < 0 else fim + 1
                if tira:
                    linha = linha.lstrip("\t")
                if linha == delim:
                    break
                linhas.append(linha)
            corpo = "\n".join(linhas)
            if expande:   # `<<EOF` sem aspas: `$( )` e crase no corpo EXECUTAM, e `$X` expande
                expandido = Leitor(corpo, self.prof, self.comandos, self.nivel)._aspas(fim=None)
                corpo = expandido.texto
                c.vars_extra += expandido.vars
            c.entradas.append(corpo)

    # ---------- a palavra ----------
    def _palavra(self) -> Palavra:
        s, p = self.s, Palavra()
        while self.i < len(s):
            if s.startswith(("<(", ">("), self.i):
                self.i += 2
                self._substituicao()
                p.add("<(…)", False)
                continue
            m = COMUM.match(s, self.i)
            if m:
                p.add(m.group(0), False)
                self.i = m.end()
                continue
            ch = s[self.i]
            if ch in " \t\n;&|()<>":
                break
            if ch == "\\":
                if not s.startswith("\\\n", self.i):
                    p.add(s[self.i + 1:self.i + 2], True)
                self.i += 2
            elif ch == "'":
                fim = s.find("'", self.i + 1)
                if fim < 0:
                    raise ErroDeLeitura("aspas simples sem fechar")
                p.add(s[self.i + 1:fim], True)
                self.i = fim + 1
            elif ch == '"':
                self.i += 1
                p.juntar(self._aspas(fim='"'))
            elif ch == "$":
                self._cifrao(p, citada=False)
            else:  # crase
                texto, resolvida = self._crase()
                p.add(texto, resolvida)
        return p

    def _aspas(self, fim) -> Palavra:
        """O conteudo de aspas duplas (fim='"') ou de um heredoc que expande (fim=None)."""
        s, p = self.s, Palavra()
        while self.i < len(s):
            ch = s[self.i]
            if fim and ch == fim:
                self.i += 1
                return p
            m = COMUM_NAS_ASPAS.match(s, self.i)
            if m:
                p.add(m.group(0), True)
                self.i = m.end()
                continue
            if ch == "\\":
                prox = s[self.i + 1:self.i + 2]
                if prox == "\n":
                    self.i += 2
                elif prox in ("$", "`", "\\") or (fim and prox == fim):
                    p.add(prox, True)
                    self.i += 2
                else:
                    p.add("\\", True)
                    self.i += 1
            elif ch == "$":
                self._cifrao(p, citada=True)
            elif ch == "`":
                p.add(self._crase()[0], True)
            else:  # `"` dentro de heredoc
                p.add(ch, True)
                self.i += 1
        if fim:
            raise ErroDeLeitura("aspas duplas sem fechar")
        return p

    def _cifrao(self, p, citada):
        s = self.s
        if s.startswith("$((", self.i):
            fim = self._fecha_parenteses(self.i + 3, 2)
            p.add(s[self.i:fim], citada)
            self.i = fim
        elif s.startswith("$(", self.i):
            self.i += 2
            texto, resolvida = self._substituicao()
            p.add(texto, citada or resolvida)
        elif s.startswith("${", self.i):
            inicio, j, prof = self.i, self.i + 2, 1
            while j < len(s) and prof:
                if s.startswith("$(", j) and not s.startswith("$((", j):
                    self.i = j + 2
                    self._substituicao()
                    j = self.i
                    continue
                prof += {"{": 1, "}": -1}.get(s[j], 0)
                j += 1
            if prof:
                raise ErroDeLeitura("`${` sem `}`")
            nome = NOME_EM_CHAVES.match(s, inicio)
            if nome:
                p.vars.append(nome.group(1))
            p.add(s[inicio:j], citada)
            self.i = j
        elif not citada and s.startswith("$'", self.i):
            j, partes = self.i + 2, []
            while j < len(s) and s[j] != "'":
                if s[j] == "\\" and j + 1 < len(s):
                    partes.append({"n": "\n", "t": "\t"}.get(s[j + 1], s[j + 1]))
                    j += 2
                else:
                    partes.append(s[j])
                    j += 1
            if j >= len(s):
                raise ErroDeLeitura("`$'` sem fechar")
            p.add("".join(partes), True)
            self.i = j + 1
        elif not citada and s.startswith('$"', self.i):
            self.i += 2
            p.juntar(self._aspas(fim='"'))
        else:
            nome = NOME_DE_VARIAVEL.match(s, self.i + 1)
            if nome:
                p.vars.append(nome.group(0))
                p.add("$" + nome.group(0), citada)
                self.i = nome.end()
            else:
                p.add("$", citada)
                self.i += 1

    def _fecha_parenteses(self, j, prof):
        s = self.s
        while j < len(s) and prof:
            prof += {"(": 1, ")": -1}.get(s[j], 0)
            j += 1
        if prof:
            raise ErroDeLeitura("`$((` sem `))`")
        return j

    # ---------- substituicao de comando ----------
    def _substituicao(self):
        """`$( … )` e `<( … )`: os comandos de dentro entram na lista; o valor volta se for texto puro."""
        self.nivel += 1
        if self.nivel > MAX_ANINHAMENTO:
            raise Fundo()
        inicio, pendentes = len(self.comandos), self.pendentes
        self.pendentes = []
        self._lista(fecha=True)
        self._corpos()
        self.pendentes = pendentes
        self.nivel -= 1
        return self._resolver(self.comandos[inicio:], self.nivel + 1)

    def _crase(self):
        s, j = self.s, self.i + 1
        while j < len(s) and s[j] != "`":
            j += 2 if s[j] == "\\" else 1
        if j >= len(s):
            raise ErroDeLeitura("crase sem fechar")
        dentro = re.sub(r"\\([`$\\])", r"\1", s[self.i + 1:j])
        self.i = j + 1
        if self.nivel + 1 > MAX_ANINHAMENTO:
            raise Fundo()
        inicio = len(self.comandos)
        Leitor(dentro, self.prof, self.comandos, self.nivel + 1).ler()
        return self._resolver(self.comandos[inicio:], self.nivel + 1)

    @staticmethod
    def _resolver(novos, nivel):
        """`$(cat <<'EOF' … EOF)`, `$(echo …)`: o valor e texto conhecido. O resto vira `$(…)`."""
        diretos = [c for c in novos if c.nivel == nivel]
        if len(diretos) == 1 and diretos[0].anterior is None and diretos[0].proximo is None:
            valor = valor_literal(diretos[0])
            if valor is not None:
                diretos[0].capturado = True
                return valor, True
        return "$(…)", False


# ================================================================ o que cada comando e

def _pular_opcoes(argv, j, curtas="", longas=()):
    """Pula as opcoes de um embrulho a partir de `j`; devolve o indice do primeiro operando."""
    while j < len(argv):
        a = argv[j]
        if a == "--":
            return j + 1
        if a.startswith("--"):
            j += 2 if a.split("=", 1)[0] in longas and "=" not in a else 1
            continue
        if a.startswith("-") and len(a) > 1:
            letras, j = a[1:], j + 1
            for k, ch in enumerate(letras):
                if ch in curtas:
                    if k == len(letras) - 1:
                        j += 1   # o valor e o proximo argumento
                    break        # senao o valor e o resto do grupo
            continue
        return j
    return j


def _shell(argv, i):
    j, modo_c, stdin = i + 1, False, False
    while j < len(argv):
        a = argv[j]
        if a in ("--", "-"):
            j += 1
            break
        if a in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file"):
            j += 2
            continue
        if a.startswith("--"):
            j += 1
            continue
        if a[:1] in ("-", "+") and len(a) > 1:
            letras = a[1:]
            modo_c = modo_c or (a[0] == "-" and "c" in letras)
            stdin = stdin or "s" in letras
            j += 2 if ("o" in letras or "O" in letras) else 1
            continue
        break
    if modo_c:
        return ("script", argv[j]) if j < len(argv) else ("vazio", None)
    if stdin or j >= len(argv):
        return "shell-stdin", i
    return "cmd", i   # `bash script.sh`: o arquivo o guard nao ve


def efetivo(argv):
    """O que roda de fato, depois dos embrulhos.

    ("cmd", i): argv[i:] e o comando · ("script", texto): string que o shell executa ·
    ("shell-stdin", i): shell que le o script da stdin · ("despejo", i): `env` sem comando, que imprime
    todas as variaveis · ("vazio", None): nada roda.
    """
    i = 0
    while i < len(argv):
        a = argv[i]
        if ATRIBUICAO.match(a):
            i += 1
            continue
        prog = os.path.basename(a)
        if prog == "sudo":
            i = _pular_opcoes(argv, i + 1, "ugCDhprtTUR", {"--user", "--group", "--close-from", "--chdir", "--host",
                                                          "--prompt", "--role", "--type", "--command-timeout",
                                                          "--other-user"})
        elif prog == "env":
            j = i + 1
            while j < len(argv):
                b = argv[j]
                if b == "--":
                    j += 1
                    break
                if b in ("-S", "--split-string"):
                    return "script", " ".join(argv[j + 1:])
                if b.startswith("--split-string="):
                    return "script", " ".join([b.split("=", 1)[1]] + argv[j + 1:])
                if b.startswith("-S"):
                    return "script", " ".join([b[2:]] + argv[j + 1:])
                if b in ("-u", "--unset", "-C", "--chdir"):
                    j += 2
                elif b.startswith("-") or ATRIBUICAO.match(b):
                    j += 1
                else:
                    break
            if j >= len(argv):
                return "despejo", i   # `env` sem comando imprime todas as variaveis (desenho 0007)
            i = j
        elif prog == "nohup":
            i += 1
        elif prog == "nice":
            i = _pular_opcoes(argv, i + 1, "n", {"--adjustment"})
        elif prog == "timeout":
            i = _pular_opcoes(argv, i + 1, "sk", {"--signal", "--kill-after"}) + 1   # + a duracao
        elif prog == "stdbuf":
            i = _pular_opcoes(argv, i + 1, "ioe", {"--input", "--output", "--error"})
        elif prog == "time":
            i = _pular_opcoes(argv, i + 1, "fo", {"--format", "--output"})
        elif prog == "command":
            j = _pular_opcoes(argv, i + 1)
            if any(a.startswith("-") and ("v" in a or "V" in a) for a in argv[i + 1:j]):
                return "vazio", None   # `command -v x` so diz onde x esta
            i = j
        elif prog == "exec":
            i = _pular_opcoes(argv, i + 1, "a")
        elif prog == "xargs":
            i = _pular_opcoes(argv, i + 1, "adEILnPs", {"--arg-file", "--delimiter", "--eof", "--replace",
                                                       "--max-lines", "--max-args", "--max-procs", "--max-chars",
                                                       "--process-slot-var"})
        elif prog == "eval":
            return "script", " ".join(argv[i + 1:])
        elif prog in SHELLS:
            return _shell(argv, i)
        else:
            return "cmd", i
    return "vazio", None


def valor_literal(c):
    """O texto que o comando imprime, quando e conhecido sem rodar: `echo`, `printf`, `cat` de heredoc."""
    if any(op in ESCREVE_ARQUIVO for op, _ in c.redir):
        return None
    argv = c.argv
    tipo, i = efetivo(argv)
    if tipo != "cmd":
        return None
    prog, args = os.path.basename(argv[i]), argv[i + 1:]
    if prog == "echo":
        while args and re.fullmatch(r"-[neE]+", args[0]):
            args = args[1:]
        return " ".join(args)
    if prog == "printf":
        if args[:1] == ["-v"]:
            return None
        return " ".join(args[1:] if args and "%" in args[0] else args)
    if prog == "cat" and c.entradas and all(a.startswith("-") for a in args):
        return "\n".join(c.entradas)
    return None


def _sub_git(argv):
    """O subcomando do git (depois das opcoes globais) e o indice dele."""
    i = 1
    while i < len(argv) and argv[i].startswith("-"):
        i += 2 if argv[i] in GIT_GLOBAIS_COM_VALOR else 1
    return (argv[i] if i < len(argv) else None), i


def argumentos_do_push(argv):
    """Os argumentos depois de `push`, ou None se argv (ja desembrulhado) nao e um git push."""
    if not argv or os.path.basename(argv[0]) != "git":
        return None
    sub, i = _sub_git(argv)
    return argv[i + 1:] if sub == "push" else None


def problemas_do_push(args: list, protegidos) -> list:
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
        elif destino_protegido(destino, protegidos):
            achados.append(f"`{destino}` e protegido — chega nela o humano, nao o loop")
    return achados


def cli_do_railway(argv: list) -> bool:
    """argv ja desembrulhado: `railway …`, ou o pacote pelo npx/pnpm dlx/bunx/npm exec/bun x."""
    if not argv:
        return False
    cmd, resto = os.path.basename(argv[0]), argv[1:]
    if cmd == "railway":
        return True
    if cmd in ("pnpm", "yarn", "npm") and resto[:1] in (["dlx"], ["exec"]):
        resto = resto[1:]
    elif cmd == "bun" and resto[:1] == ["x"]:
        resto = resto[1:]
    elif cmd not in ("npx", "pnpx", "bunx"):
        return False
    alvo = next((t for t in resto if not t.startswith("-")), "")
    return alvo == "railway" or alvo == "@railway/cli" or alvo.startswith("@railway/cli@")


def gh_workflow_run(argv: list) -> bool:
    if not argv or os.path.basename(argv[0]) != "gh":
        return False
    posicionais, i = [], 1
    while i < len(argv) and len(posicionais) < 2:
        a = argv[i]
        if a in ("-R", "--repo"):
            i += 2
            continue
        if not a.startswith("-"):
            posicionais.append(a)
        i += 1
    return posicionais == ["workflow", "run"]


# ---------- K2 (desenho 0007): o agente nao le segredo ----------

def caminho_secreto(texto: str):
    """O pedaco de `texto` que aponta um segredo, ou None: `.env`/`.env.*` (menos .example, .sample,
    .template), o cofre `~/.config/claude-implantacao/` e o ambiente de outro processo (/proc/<pid>/environ).
    Olha tambem o valor de opcao (`--env-file=.env`) e de `curl -d @.env`."""
    for parte in re.split(r"[=:,]", texto):
        parte = parte.lstrip("@<>")
        if not parte:
            continue
        if COFRE.search(parte) or AMBIENTE_DE_PROCESSO.match(parte):
            return parte
        base = parte.rstrip("/").rsplit("/", 1)[-1]
        if base == ".env" or (base.startswith(".env.") and base[5:] not in ENV_NAO_SEGREDO):
            return parte
        if base.startswith(".env") and any(ch in base for ch in "*?["):
            return parte   # glob que pega o .env
    return None


def segredos_lidos(c, i, texto_idx) -> list:
    """Os segredos que o comando `c` (argv[i:] ja desembrulhado) LE — arquivo ou redirecionamento de entrada."""
    argv = c.argv
    prog = os.path.basename(argv[i])
    achados = [f"`<` le o segredo `{alvo.texto}`" for op, alvo in c.redir
               if op in ("<", "<>") and caminho_secreto(alvo.texto)]
    if prog in SO_METADADO or prog in ECO or prog in ("source", "."):
        return achados   # `source` e julgado pelo que vem depois (se imprime)
    if prog == "git" and _sub_git(argv[i:])[0] in GIT_SEM_CONTEUDO:
        return achados
    if prog == "sed" and any(re.fullmatch(r"-[a-zA-Z]*i.*|--in-place(?:=.*)?", a) for a in argv[i + 1:]):
        return achados   # edicao no lugar: o conteudo nao vai para a saida
    ignorar = set(texto_idx) | (_padrao_de_busca(argv, i + 1) if prog in BUSCA else set())
    posicionais = [k for k in range(i + 1, len(argv)) if not argv[k].startswith("-")]
    if prog in ("cp", "mv", "ln", "install") and posicionais:
        ignorar.add(posicionais[-1])   # o destino e escrita, nao leitura (`cp .env.example .env`)
    elif prog == "tee":
        ignorar.update(posicionais)
    for k in range(i + 1, len(argv)):
        if k in ignorar or (prog == "dd" and not argv[k].startswith("if=")):
            continue
        caminho = caminho_secreto(argv[k])
        if caminho:
            achados.append(f"`{prog}` le o segredo `{caminho}`")
    return achados


def despejos(argv, carregou: bool) -> list:
    """`env`/`printenv`/`set`/`export`/`declare` que imprimem variavel secreta — ou todas."""
    prog, args = os.path.basename(argv[0]), argv[1:]
    if prog not in DESPEJAM_O_AMBIENTE:
        return []
    nomes = [a.split("=", 1)[0] for a in args if not a.startswith(("-", "+"))]
    tudo = f"`{' '.join(argv)[:40]}` imprime todas as variaveis de ambiente"
    if prog == "printenv":
        if not nomes:
            return [tudo]
        return [f"`printenv {n}` imprime {'um segredo' if VARIAVEL_SECRETA.search(n) else 'o que veio do .env'}"
                for n in nomes if VARIAVEL_SECRETA.search(n) or carregou]
    if prog == "set":
        return [] if args else [tudo]
    if prog == "export":
        return [tudo] if all(a == "-p" for a in args) else []
    if not nomes:  # declare / typeset sem nome
        return [tudo]
    if any(a.startswith("-") and "p" in a for a in args):
        return [f"`{prog} -p {n}` imprime um segredo" for n in nomes if VARIAVEL_SECRETA.search(n) or carregou]
    return []


# ---------- K4: alias do git que esconde um push ----------

_ALIASES = {}


def alias_esconde_push(valor: str) -> bool:
    v = (valor or "").strip().strip("'\"")
    if v.startswith("!"):
        return bool(re.search(r"\bpush\b", v))   # alias de shell: `!git push …`
    return v.split()[:1] == ["push"]


def aliases_do_git(diretorio: str) -> dict:
    """alias → definicao, como o git daquele diretorio os ve (local, global, sistema). So leitura."""
    if diretorio not in _ALIASES:
        mapa = {}
        try:
            r = subprocess.run(["git", "config", "--get-regexp", r"^alias\."], cwd=diretorio, capture_output=True,
                               text=True, timeout=5)
            for linha in r.stdout.splitlines():
                chave, _, valor = linha.partition(" ")
                mapa[chave[len("alias."):].lower()] = valor
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
        _ALIASES[diretorio] = mapa
    return _ALIASES[diretorio]


def problemas_de_alias(argv) -> list:
    """argv desembrulhado, comecando no git: alias de push definido na linha (`-c alias.x=push`), gravado
    (`git config alias.x push`) ou usado (`git x`, quando o config do repositorio diz que x e push)."""
    if not argv or os.path.basename(argv[0]) != "git":
        return []
    achados, i, diretorio = [], 1, CWD
    esconde = "esconde um push — o guard julga o push pelo destino; use `git push origin <branch>` por extenso"
    while i < len(argv) and argv[i].startswith("-"):
        a = argv[i]
        if a == "-c" and i + 1 < len(argv):
            m = re.match(r"(?is)alias\.([^=]+)=(.*)$", argv[i + 1])
            if m and alias_esconde_push(m.group(2)):
                achados.append(f"`-c alias.{m.group(1)}={m.group(2)}` {esconde}")
        elif re.match(r"(?i)--config-env=alias\.", a):
            achados.append(f"`{a}`: alias do git vindo de variavel — o guard nao ve o que ele faz")
        elif a == "-C" and i + 1 < len(argv):
            diretorio = os.path.join(diretorio, os.path.expanduser(argv[i + 1]))
        i += 2 if a in GIT_GLOBAIS_COM_VALOR else 1
    if i >= len(argv):
        return achados
    sub = argv[i]
    if sub == "config":
        pos, j = [], i + 1
        while j < len(argv):
            b = argv[j]
            if b in ("-f", "--file", "--blob", "--type", "--default", "--comment", "--value"):
                j += 2
                continue
            if not b.startswith("-"):
                pos.append(b)
            j += 1
        if pos[:1] == ["set"]:
            pos = pos[1:]
        if len(pos) >= 2 and pos[0].lower().startswith("alias.") and alias_esconde_push(" ".join(pos[1:])):
            achados.append(f"`git config {pos[0]} {' '.join(pos[1:])}` grava um alias que {esconde}")
    elif sub not in GIT_EMBUTIDOS:
        aliases, valor, vistos = aliases_do_git(diretorio), None, set()
        nome = sub.lower()
        while nome in aliases and nome not in vistos and len(vistos) < 8:   # alias de alias
            vistos.add(nome)
            valor = aliases[nome]
            nome = (valor.split() or [""])[0].lower() if not valor.startswith("!") else ""
        if valor is not None and alias_esconde_push(valor):
            achados.append(f"`git {sub}` e o alias `{valor}` — {esconde}")
    return achados


def _mensagens(argv, j, curtas, longas, curtas_com_valor=""):
    """Os indices das palavras que sao mensagem (`-m x`, `-mx`, `-am x`, `--message=x`, `--body x`)."""
    idx = set()
    while j < len(argv):
        a = argv[j]
        if a == "--":
            break
        nome = a.split("=", 1)[0]
        if a.startswith("--"):
            if nome in longas:
                if "=" in a:
                    idx.add(j)
                else:
                    idx.add(j + 1)
                    j += 1
            j += 1
            continue
        if a.startswith("-") and len(a) > 1:
            letras = a[1:]
            for k, ch in enumerate(letras):
                if ch in curtas:
                    idx.add(j + 1 if k == len(letras) - 1 else j)
                    if k == len(letras) - 1:
                        j += 1
                    break
                if ch in curtas_com_valor:
                    break
        j += 1
    return idx


def _padrao_de_busca(argv, j):
    """O indice do padrao do grep/rg (o primeiro operando, ou os valores de -e)."""
    idx, com_e = set(), False
    while j < len(argv):
        a = argv[j]
        if a == "--":
            if not com_e and j + 1 < len(argv):
                idx.add(j + 1)
            break
        if a in ("-e", "--regexp"):
            idx.add(j + 1)
            com_e, j = True, j + 2
            continue
        if a.startswith("--regexp=") or (a.startswith("-e") and len(a) > 2):
            idx.add(j)
            com_e, j = True, j + 1
            continue
        if a in VALOR_BUSCA:
            j += 2
            continue
        if a.startswith("-"):
            j += 1
            continue
        if not com_e:
            idx.add(j)
        break
    return idx


def _escreve_arquivo(c) -> bool:
    return any(op in ESCREVE_ARQUIVO and alvo.texto not in DESTINOS_INOFENSIVOS for op, alvo in c.redir)


def saida_inofensiva(c) -> bool:
    """A saida de `c` vai para a tela, para o lixo, ou para comandos que so leem texto — nao executa."""
    if _escreve_arquivo(c):
        return False
    p = c.proximo
    if p is None:
        return True
    tipo, i = efetivo(p.argv)
    return tipo == "cmd" and os.path.basename(p.argv[i]) in CONSUMIDORES_DE_TEXTO and saida_inofensiva(p)


def indices_de_texto(c, i) -> set:
    """As palavras de `c` que sao texto (dado), e nao comando — ficam fora do julgamento."""
    argv, prog = c.argv, os.path.basename(c.argv[i])
    idx = set()
    if prog == "git":
        sub, j = _sub_git(argv[i:])
        if sub in ("commit", "tag", "merge", "stash", "notes"):
            idx |= _mensagens(argv, i + j + 1, "m", {"--message"}, "CcFtSu")
    elif prog == "gh":
        grupo = next((a for a in argv[i + 1:] if not a.startswith("-")), None)
        if grupo in ("pr", "issue", "release"):
            idx |= _mensagens(argv, i + 1, "btn", {"--body", "--title", "--notes"})
    if saida_inofensiva(c):
        if prog in ECO:
            idx |= set(range(i + 1, len(argv)))
        elif prog in BUSCA:
            idx |= _padrao_de_busca(argv, i + 1)
    return idx


def entrada_e_texto(c, i) -> bool:
    """O heredoc/here-string de `c` e dado (mensagem, texto impresso), e nao codigo."""
    prog = os.path.basename(c.argv[i])
    return prog in ("git", "gh") or (prog in ECO | LEITURA | BUSCA and saida_inofensiva(c))


# ================================================================ o julgamento

class Juiz:
    def __init__(self, protegidos, regras_compiladas):
        self.protegidos, self.regras, self.achados = protegidos, regras_compiladas, []
        self.carregou = False   # `source .env` ja rodou nesta linha: imprimir variavel vira imprimir segredo
        self.no_cofre = False   # `cd ~/.config/claude-implantacao` ja rodou nesta linha

    def script(self, texto, prof):
        if prof > MAX_PROFUNDIDADE:
            raise Fundo()
        for c in Leitor(texto, prof).ler():
            self.simples(c)

    def _push(self, achados):
        self.achados += [PUSH_LEGADO] if self.protegidos is None else achados

    def _segredo(self, achados):
        self.achados += [f"{a} — {DESENHO_0007}" for a in achados]

    def _segredos_do_comando(self, c, tipo, i):
        """K2 que vale para todo comando, inclusive o que virou valor de `$( )`: expansao de variavel
        secreta, e impressao depois de `source .env`."""
        expandidas = [v for w in c.palavras for v in w.vars] + c.vars_extra
        self._segredo([f"`${n}` expande um segredo" for n in dict.fromkeys(expandidas) if VARIAVEL_SECRETA.search(n)])
        if not self.carregou or tipo != "cmd":
            return
        prog = os.path.basename(c.argv[i])
        if (prog in ECO and expandidas) or (prog in ECO | LEITURA and c.vars_extra):
            self._segredo([f"`{prog}` imprime variavel depois de `source` de um .env"])

    def simples(self, c):
        argv = c.argv
        tipo, i = efetivo(argv)
        self._segredos_do_comando(c, tipo, i)
        if c.capturado:
            return
        if tipo == "despejo":
            self._segredo([f"`{' '.join(argv)[:40]}` imprime todas as variaveis de ambiente"])
            return
        if tipo == "script":
            self.script(i, c.prof + 1)
            return
        if tipo == "shell-stdin":
            corpos = list(c.entradas)
            if not corpos and c.anterior is not None and valor_literal(c.anterior) is not None:
                corpos.append(valor_literal(c.anterior))
            for corpo in corpos:
                self.script(corpo, c.prof + 1)
            return
        if tipo == "vazio":
            return
        if (c.proximo is not None and not c.proximo.entradas and efetivo(c.proximo.argv)[0] == "shell-stdin"
                and valor_literal(c) is not None):
            return   # `echo "…" | bash`: o texto e julgado como comando, no shell que o le

        ef = argv[i:]
        prog = os.path.basename(ef[0])
        if cli_do_railway(ef):
            self.achados.append(CLI_RAILWAY)
        if gh_workflow_run(ef):
            self.achados.append(GH_WORKFLOW)
        push = argumentos_do_push(ef)
        if push is not None:
            self._push(problemas_do_push(push, self.protegidos))
        self.achados += problemas_de_alias(ef)

        texto_idx = indices_de_texto(c, i)
        # K2 (desenho 0007): leitura de segredo, despejo do ambiente, e o cofre como diretorio atual
        self._segredo(segredos_lidos(c, i, texto_idx) + despejos(ef, self.carregou))
        if self.no_cofre and prog not in SO_METADADO | ECO and any(not a.startswith("-") for a in ef[1:]):
            self._segredo([f"`{prog}` com o diretorio atual no cofre (~/.config/claude-implantacao)"])
        if prog in ("cd", "pushd") and any(COFRE.search(a) for a in ef[1:]):
            self.no_cofre = True
        if prog in ("source", ".") and any(caminho_secreto(a) for a in ef[1:]):
            self.carregou = True
        partes = [w.texto for k, w in enumerate(c.palavras) if k not in texto_idx]
        partes += [f"{op} {alvo.texto}" for op, alvo in c.redir]
        if not entrada_e_texto(c, i):
            partes += c.entradas
        texto = " ".join(partes)
        self.achados += [motivo for padrao, motivo in self.regras if padrao.search(texto)]
        leitura_git = os.path.basename(ef[0]) == "git" and _sub_git(ef)[0] in GIT_LEITURA
        if push is None and not leitura_git and PUSH_TEXTO.search(texto):
            self._push([PUSH_NAO_JULGAVEL])


_REGRAS = None


def regras() -> list:
    global _REGRAS
    if _REGRAS is None:
        _REGRAS = [(re.compile(p), m) for p, m in BASE]
        for extra in config().get("comandos_bloqueados") or []:
            if not isinstance(extra, dict) or not extra.get("padrao"):
                continue
            try:
                _REGRAS.append((re.compile(extra["padrao"]), str(extra.get("motivo") or extra["padrao"])))
            except (re.error, TypeError) as exc:
                print(f"[hooks] aviso — padrao invalido em comandos_bloqueados: {exc}", file=sys.stderr)
    return _REGRAS


def protegidos():
    push = config().get("push")
    prot = push.get("protegidos") if isinstance(push, dict) else None
    return prot if isinstance(prot, list) else None


def analisar(comando: str) -> list:
    juiz = Juiz(protegidos(), regras())
    try:
        juiz.script(comando, 0)
    except Fundo:
        juiz.achados.append(FUNDO)
    except Exception:  # ErroDeLeitura (aspas sem fechar) ou defeito do leitor: o julgamento antigo, por texto
        return _analisar_por_texto(comando)
    return list(dict.fromkeys(juiz.achados))


# ================================================================ o julgamento antigo, por texto
# So para o comando que o leitor nao consegue ler (aspas sem fechar): conservador, como era.

SEPARADORES = re.compile(r"&&|\|\||;|\||\n|\$\(|`|\(|\)")
MENSAGEM_DE_COMMIT = re.compile(
    r"""(\bgit\b[^\n;&|]*\bcommit\b[^\n;&|]*?(?:-[a-zA-Z]*m|--message)(?:\s+|=))("(?:[^"\\]|\\.)*"|'[^']*')""")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1")


def inicio_do_comando(toks: list) -> int:
    i = 0
    while i < len(toks) and (ATRIBUICAO.match(toks[i]) or toks[i] in PREFIXOS):
        i += 1
    return i


def sem_mensagens_de_commit(comando: str) -> str:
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


def _analisar_por_texto(comando: str) -> list:
    comando = sem_mensagens_de_commit(comando)
    achados = [m for padrao, m in regras() if padrao.search(comando)]
    partes = []
    for seg in (s.strip() for s in SEPARADORES.split(comando)):
        if not seg:
            continue
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            toks = None
        partes.append(toks[inicio_do_comando(toks):] if toks is not None else None)

    if any(t is not None and cli_do_railway(t) for t in partes):
        achados.append(CLI_RAILWAY)
    # K2 e K4, por texto: expansao de variavel secreta em qualquer lugar, arquivo secreto lido, despejo, alias
    if re.search(r"\$\{?[#!]?(?:RAILWAY_TOKEN\w*|\w*_TOKEN_\w*)", comando):
        achados.append(f"expansao de variavel secreta — {DESENHO_0007}")
    for toks in (t for t in partes if t):
        prog = os.path.basename(toks[0])
        if prog == "env" and all(a.startswith("-") or ATRIBUICAO.match(a) for a in toks[1:]):
            achados.append(f"`env` imprime todas as variaveis de ambiente — {DESENHO_0007}")
        achados += [f"{a} — {DESENHO_0007}" for a in despejos(toks, False)]
        if prog not in SO_METADADO | ECO | {"source", "."} and any(caminho_secreto(a) for a in toks[1:]):
            achados.append(f"`{prog}` le um segredo — {DESENHO_0007}")
        achados += problemas_de_alias(toks)
    prot = protegidos()
    if prot is None:
        if PUSH_TEXTO.search(comando):
            achados.append(PUSH_LEGADO)
        return list(dict.fromkeys(achados))
    julgados = 0
    for toks in partes:
        args = argumentos_do_push(toks) if toks is not None else None
        if args is not None:
            julgados += 1
            achados += problemas_do_push(args, prot)
    if len(PUSH_TEXTO.findall(comando)) > julgados:
        achados.append(PUSH_NAO_JULGAVEL)
    return list(dict.fromkeys(achados))


def main() -> None:
    global CWD
    data = read_input()
    if tool_name(data) != "Bash":
        sys.exit(0)

    CWD = data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    command = (data.get("tool_input") or {}).get("command", "") or ""
    try:
        findings = analisar(command)
    except Exception as exc:  # exit 1 deixaria o comando passar: o guard que nao julga, recusa
        findings = [f"o guard quebrou ao julgar o comando ({type(exc).__name__}: {exc}) — rode um comando mais "
                    "simples; o defeito volta para o kit, com caso na suite"]

    if findings:
        dono = config().get("dono") or "o dono do repositorio"
        block(
            "comando bloqueado",
            findings + [f"comando: {command.strip()[:160]}"],
            f"Publicar na `main`, deploy fora da autonomia declarada e o irreversivel sao de {dono}.\n"
            "  • Comandos do dia a dia passam pelo Taskfile: `task dev`, `task test`, `task build`.\n"
            "  • Implantacao passa por `task implantacao:<verbo> -- <ambiente>` (desenho 0004).\n"
            "  • Push fora da `main`, quando liberado: `git push origin <branch>`, por extenso, sem force e sem alias.\n"
            "  • Segredo (`.env`, ~/.config/claude-implantacao, `$RAILWAY_TOKEN*`) nao se le: `task implantacao:*` usa a\n"
            "    credencial sem mostra-la; o valor, so o Gabriel (desenho 0007).\n"
            "  • Volume do Docker (o banco local de todos os produtos): `task limpar` do repositorio, se existir.\n"
            f"  • Se for para publicar na `main` de verdade, peca a {dono}. Ele executa.",
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
