"""A ponte entre os hooks vindos dos kits do claude-orchestrator (o guard; desenho 0004) e a `_hooklib.py` do repositório.

A frota tem `_hooklib` de idades diferentes: a do gateway não tem `config()`, outras não têm
`tool_name()` ou `target_file()`. Um guard que quebra ao importar não bloqueia nada — então os hooks
do kit importam daqui: o que a `_hooklib` do repositório tiver é usado (as mensagens e o config
continuam os dela); o que faltar ganha uma versão mínima, conservadora, com o mesmo contrato
(exit 2 bloqueia, a mensagem termina em "Como corrigir").

"Faltar" inclui quebrar: uma `_hooklib` que não importa (erro de sintaxe, import que falha lá
dentro) ou uma função dela que levanta exceção cai na versão mínima. E o `block` sempre termina em
exit 2, mesmo que o da biblioteca volte sem sair ou saia com outro código.

Também mora aqui a regra do destino protegido do push (`destino_protegido`), num lugar só: o guard a
usa para julgar o `git push` do agente e o adaptador a usa no `publicar` (desenho 0004, decisão 1).
"""

import fnmatch
import json
import os
import sys

try:
    import _hooklib as _lib
except Exception:  # sem _hooklib, ou uma que não importa: tudo vem das versões mínimas abaixo
    _lib = None

_AQUI = os.path.dirname(os.path.abspath(__file__))
_CONFIG = None


# ---------- a regra do push, compartilhada pelo guard e pelo adaptador ----------

def destino_protegido(destino: str, protegidos) -> bool:
    """O branch `destino` casa com algum item de `push.protegidos` (nome exato ou padrão fnmatch)?

    `refs/heads/main` e `main` são o mesmo destino. Sem lista de protegidos, nada casa — quem decide
    o que fazer sem ela (o modo antigo, nenhum push) é quem chama.
    """
    destino = str(destino or "")
    if destino.startswith("refs/heads/"):
        destino = destino[len("refs/heads/"):]
    return any(fnmatch.fnmatchcase(destino, str(p)) for p in (protegidos or []))


# ---------- as versões mínimas ----------

def _read_input() -> dict:
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def _config() -> dict:
    global _CONFIG
    if _CONFIG is None:
        caminho = os.environ.get("CLAUDE_HOOKS_CONFIG") or os.path.join(_AQUI, "config.json")
        try:
            with open(caminho, encoding="utf-8") as fh:
                dados = json.load(fh)
        except (OSError, ValueError):
            dados = {}
        _CONFIG = dados if isinstance(dados, dict) else {}
    return _CONFIG


def _tool_name(data: dict) -> str:
    return data.get("tool_name", "")


def _target_file(data: dict) -> str:
    return (data.get("tool_input") or {}).get("file_path", "") or ""


def _rel_path(data: dict) -> str:
    caminho = _target_file(data)
    raiz = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    try:
        return os.path.relpath(caminho, raiz).replace(os.sep, "/")
    except ValueError:
        return caminho.replace(os.sep, "/")


def _is_write_tool(data: dict) -> bool:
    return _tool_name(data) in ("Write", "Edit", "MultiEdit")


def _block(title: str, findings: list, howto: str) -> None:
    nome = str(_config().get("nome") or "projeto")
    print(f"\n[{nome}] BLOQUEADO — {title}\n", file=sys.stderr)
    for item in findings:
        print(f"  • {item}", file=sys.stderr)
    print(f"\nComo corrigir:\n{howto}\n", file=sys.stderr)
    sys.exit(2)


# ---------- a ponte ----------

def _de(nome, minimo, aceita=None):
    """A função da biblioteca, se existir e funcionar; senão a mínima. `aceita` confere o resultado."""
    f = getattr(_lib, nome, None)
    if not callable(f):
        return minimo

    def seguro(*a, **k):
        try:
            r = f(*a, **k)
        except SystemExit:
            raise
        except Exception:
            return minimo(*a, **k)
        return r if aceita is None or aceita(r) else minimo(*a, **k)

    return seguro


def _block_seguro(title: str, findings: list, howto: str) -> None:
    """O `block` da biblioteca (as mensagens são dela); se ele não sair com 2, a versão mínima sai."""
    f = getattr(_lib, "block", None)
    if callable(f):
        try:
            f(title, findings, howto)
        except SystemExit as saida:
            if saida.code == 2:
                raise
        except Exception:
            pass
    _block(title, findings, howto)


read_input = _de("read_input", _read_input, aceita=lambda r: isinstance(r, dict))
config = _de("config", _config, aceita=lambda r: isinstance(r, dict))
tool_name = _de("tool_name", _tool_name)
target_file = _de("target_file", _target_file)
rel_path = _de("rel_path", _rel_path)
is_write_tool = _de("is_write_tool", _is_write_tool)
block = _block_seguro
