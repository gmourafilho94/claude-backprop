"""Utilidades compartilhadas pelos hooks. (Cópia da frota — fasthub_resultados, 2026-09-28 — para a suíte do kit rodar aqui; a instalação NÃO copia este arquivo: o repositório já tem o dele.)

Contrato do Claude Code:
  - stdin recebe um JSON com tool_name, tool_input, cwd.
  - exit 0  -> segue o fluxo.
  - exit 2  -> BLOQUEIA e devolve o stderr ao modelo, que le e corrige sozinho.

Regra de ouro das mensagens de bloqueio: toda mensagem termina com "Como corrigir".
Hook que so diz "nao" faz o modelo tentar de novo do mesmo jeito.

NADA especifico do projeto mora aqui nem nos outros hooks — o que e do projeto vive em
`.claude/hooks/config.json`, ao lado deste arquivo. Trocar de projeto e trocar aquele JSON.
Para testar com outra configuracao, aponte `CLAUDE_HOOKS_CONFIG` para o arquivo desejado.
"""

import json
import os
import sys

CONTENT_KEYS = ("content", "new_string", "new_str")

PADRAO = {
    "nome": "projeto",
    "dono": "o dono do repositorio",
    "fronteira": {"ativa": False},
    "segredos": {"storage_do_browser": True},
    "caminhos_sinteticos": ["test/", "tests/", ".claude/hooks/tests/", "../"],
    "docs": {"idioma": "pt-BR"},
    "comandos_bloqueados": [],
    "inbox": {"dir": "docs/inbox", "artefatos": "docs/artifacts"},
}

_CACHE = None


def config() -> dict:
    """Le `config.json` uma vez por processo. Ausente ou quebrado -> so os padroes.

    Config quebrada NAO derruba o hook de proposito: um JSON com virgula sobrando nao pode
    desligar o guardrail em silencio. O hook segue com o padrao e o comportamento fica
    conservador, nao permissivo.
    """
    global _CACHE
    if _CACHE is not None:
        return _CACHE

    caminho = os.environ.get("CLAUDE_HOOKS_CONFIG") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config.json"
    )
    dados = {}
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            dados = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        if os.path.exists(caminho):
            print(f"[hooks] aviso — config.json ilegivel ({exc}); usando padroes", file=sys.stderr)

    _CACHE = {**PADRAO, **(dados if isinstance(dados, dict) else {})}
    return _CACHE


def nome_do_projeto() -> str:
    return str(config().get("nome") or PADRAO["nome"])


def read_input() -> dict:
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def tool_name(data: dict) -> str:
    return data.get("tool_name", "")


def target_file(data: dict) -> str:
    return (data.get("tool_input") or {}).get("file_path", "") or ""


def rel_path(data: dict) -> str:
    """Caminho relativo a raiz do projeto, com barras normais."""
    path = target_file(data)
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    try:
        return os.path.relpath(path, root).replace(os.sep, "/")
    except ValueError:
        return path.replace(os.sep, "/")


def added_text(data: dict) -> str:
    """Somente o texto que esta ENTRANDO no arquivo.

    Nao inspecionamos o arquivo inteiro de proposito: o hook julga o que o modelo escreveu
    agora, nao a divida que ja existia no repositorio.
    """
    ti = data.get("tool_input") or {}
    parts = []
    for key in CONTENT_KEYS:
        value = ti.get(key)
        if isinstance(value, str):
            parts.append(value)
    for edit in ti.get("edits") or []:
        if isinstance(edit, dict):
            for key in CONTENT_KEYS:
                value = edit.get(key)
                if isinstance(value, str):
                    parts.append(value)
    return "\n".join(parts)


def is_write_tool(data: dict) -> bool:
    return tool_name(data) in ("Write", "Edit", "MultiEdit")


def caminho_sintetico(path: str) -> bool:
    """Onde valor com forma de segredo e chamada fora de lugar sao legitimos: teste e fixture."""
    return path.startswith(tuple(config().get("caminhos_sinteticos") or ()))


def strip_code_fences(text: str) -> str:
    """Remove blocos ``` e trechos `inline` — codigo em doc nao segue regra de prosa."""
    out, in_fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append("")
            continue
        if in_fence:
            out.append("")
            continue
        cleaned, backtick = [], False
        for ch in line:
            if ch == "`":
                backtick = not backtick
                continue
            cleaned.append(" " if backtick else ch)
        out.append("".join(cleaned))
    return "\n".join(out)


def block(title: str, findings: list, howto: str) -> None:
    print(f"\n[{nome_do_projeto()}] BLOQUEADO — {title}\n", file=sys.stderr)
    for item in findings:
        print(f"  • {item}", file=sys.stderr)
    print(f"\nComo corrigir:\n{howto}\n", file=sys.stderr)
    sys.exit(2)


def warn(title: str, message: str) -> None:
    print(f"[{nome_do_projeto()}] aviso — {title}: {message}", file=sys.stderr)
    sys.exit(0)
