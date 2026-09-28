"""A ponte entre os hooks do kit/implantacao e a `_hooklib.py` do repositório (desenho 0004).

A frota tem `_hooklib` de idades diferentes: a do gateway não tem `config()`, outras não têm
`tool_name()` ou `target_file()`. Um guard que quebra ao importar não bloqueia nada — então os hooks
do kit importam daqui: o que a `_hooklib` do repositório tiver é usado (as mensagens e o config
continuam os dela); o que faltar ganha uma versão mínima, conservadora, com o mesmo contrato
(exit 2 bloqueia, a mensagem termina em "Como corrigir").
"""

import json
import os
import sys

try:
    import _hooklib as _lib
except ImportError:  # repositório sem _hooklib: tudo vem das versões mínimas abaixo
    _lib = None

_AQUI = os.path.dirname(os.path.abspath(__file__))
_CONFIG = None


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
        except (OSError, json.JSONDecodeError):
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


def _de(nome, minimo):
    return getattr(_lib, nome, None) or minimo


read_input = _de("read_input", _read_input)
config = _de("config", _config)
tool_name = _de("tool_name", _tool_name)
target_file = _de("target_file", _target_file)
rel_path = _de("rel_path", _rel_path)
is_write_tool = _de("is_write_tool", _is_write_tool)
block = _de("block", _block)
