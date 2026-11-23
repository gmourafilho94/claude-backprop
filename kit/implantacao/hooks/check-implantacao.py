#!/usr/bin/env python3
"""BLOQUEIA a escrita que deixaria `docs/artifacts/implantacao.yml` fora da regra (desenho 0004).

O teto de produção é `observar`, com credencial `leitura`; credencial é NOME de variável, nunca o
valor; UUID só em chave `*_id`. A regra é a mesma que o adaptador cobra (`artefato.validar`), e este
hook é a camada que avisa ANTES de alguém escrever a regra errada — a trava principal continua sendo
a credencial, que o arquivo não concede.

Falha fechado: se o próprio hook quebrar (biblioteca que não importa, artefato.py ausente, exceção ao
julgar) numa escrita do artefato, a escrita é recusada com exit 2 — exit 1 o Claude Code trata como
aviso e deixa a escrita passar. Escrita em outro arquivo não é assunto deste hook e passa.

Desenho 0010: quando o artefato declara `iac:`, a escrita do arquivo de infra (`iac.arquivo`) também é
julgada — o arquivo precisa declarar o recorte do artefato (sem ele o plano seria da infra inteira), e
segredo não entra como literal. Quem sabe ler o arquivo é o módulo da `iac.ferramenta`. Sem `iac:` no
artefato, o arquivo de infra não é assunto deste hook.

Não existe escape por comentário: autonomia é decisão do dono do repositório.
"""

import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
CAMINHO = "docs/artifacts/implantacao.yml"   # o mesmo de artefato.CAMINHO — aqui para julgar mesmo sem ele
_ENTRADA = None


def entrada() -> dict:
    """O JSON do Claude Code, lido uma vez (o caminho de falha precisa dele depois)."""
    global _ENTRADA
    if _ENTRADA is None:
        try:
            dados = json.load(sys.stdin)
        except Exception:
            dados = {}
        _ENTRADA = dados if isinstance(dados, dict) else {}
    return _ENTRADA


def _raiz(data: dict) -> str:
    return os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()


def _relativo(data: dict):
    if data.get("tool_name") not in ("Write", "Edit", "MultiEdit"):
        return None
    alvo = (data.get("tool_input") or {}).get("file_path") or ""
    raiz = _raiz(data)
    try:
        return os.path.relpath(os.path.normpath(os.path.join(raiz, alvo)), raiz).replace(os.sep, "/")
    except ValueError:
        return None


def e_o_artefato(data: dict) -> bool:
    return _relativo(data) == CAMINHO


def _artefato_em_disco(data: dict):
    try:
        with open(os.path.join(_raiz(data), CAMINHO), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def talvez_o_arquivo_de_infra(data: dict) -> bool:
    """Barato, antes de importar qualquer coisa: o artefato tem `iac:` e cita o nome do arquivo escrito."""
    rel, texto = _relativo(data), _artefato_em_disco(data)
    if rel is None or texto is None or not re.search(r"^iac\s*:", texto, re.M):
        return False
    return os.path.basename(rel) in texto


def julgar_arquivo_de_infra(data, art, block, target_file) -> None:
    """Sai sempre: 0 se a escrita não é do arquivo de infra ou está na regra, 2 (pelo `block`) se não está."""
    raiz = _raiz(data)
    dados = art.ler_yaml(_artefato_em_disco(data) or "")
    cfg = dados.get("iac") if isinstance(dados, dict) else None
    if not isinstance(cfg, dict) or not isinstance(cfg.get("arquivo"), str):
        sys.exit(0)
    if os.path.normpath(cfg["arquivo"]).replace(os.sep, "/") != _relativo(data):
        sys.exit(0)
    texto = texto_resultante(data, target_file)
    if texto is None:
        sys.exit(0)
    import iac  # noqa: E402
    problemas = art.validar_iac(cfg) or iac.problemas_do_arquivo(texto, dados, raiz)
    if problemas:
        f = iac.ferramenta(dados)
        block("o arquivo de infra ficaria fora da regra do desenho 0010", problemas,
              "O recorte é o do `iac.recorte` do artefato, e segredo não entra como valor literal."
              + (f"\n  {f.DICA_ARQUIVO}" if f else ""))
    sys.exit(0)


def texto_resultante(data, target_file):
    """O arquivo como ficaria depois da escrita. None quando o Edit não casa — ele falha sozinho."""
    ti = data.get("tool_input") or {}
    if data.get("tool_name") == "Write":
        return ti.get("content") or ""
    try:
        with open(target_file(data), encoding="utf-8") as fh:
            atual = fh.read()
    except OSError:
        atual = ""
    edicoes = ti.get("edits") if data.get("tool_name") == "MultiEdit" else [ti]
    for e in edicoes or []:
        antigo, novo = e.get("old_string", ""), e.get("new_string", "")
        if antigo and antigo not in atual:
            return None
        atual = atual.replace(antigo, novo) if e.get("replace_all") else atual.replace(antigo, novo, 1)
    return atual


def main() -> None:
    data = entrada()
    infra = not e_o_artefato(data) and talvez_o_arquivo_de_infra(data)
    if not e_o_artefato(data) and not infra:
        sys.exit(0)

    sys.path.insert(0, AQUI)
    for candidato in (os.path.join(AQUI, "..", "implantacao"), os.path.join(AQUI, "..")):
        if os.path.exists(os.path.join(candidato, "artefato.py")):
            sys.path.insert(0, os.path.abspath(candidato))
            break
    from _kit_compat import block, config, target_file  # noqa: E402  (a _hooklib do repo, com o que faltar)
    import artefato as art  # noqa: E402

    if infra:
        julgar_arquivo_de_infra(data, art, block, target_file)
    texto = texto_resultante(data, target_file)
    if texto is None:
        sys.exit(0)
    dono = config().get("dono") or "o dono do repositório"
    try:
        dados = art.ler_yaml(texto)
    except art.ArtefatoInvalido as exc:
        block("implantacao.yml ficaria ilegível", exc.problemas, "Corrija o YAML antes de gravar.")
    problemas = art.validar(dados)
    if problemas:
        block(
            "implantacao.yml ficaria fora da regra do desenho 0004",
            problemas,
            f"Produção: autonomia no máximo `observar`, credencial `leitura`. Credencial é o NOME da variável.\n"
            f"  Provedor, ambientes e autonomia são decisões de {dono} — se é para mudar, é ele quem pede.",
        )
    sys.exit(0)


def falhar_fechado(exc: BaseException) -> None:
    if not e_o_artefato(entrada()) and not talvez_o_arquivo_de_infra(entrada()):
        print(f"[implantacao] aviso — check-implantacao quebrou fora do artefato ({type(exc).__name__}: {exc})",
              file=sys.stderr)
        sys.exit(0)
    print(f"\n[implantacao] BLOQUEADO — o check-implantacao quebrou ao julgar {CAMINHO}\n", file=sys.stderr)
    print(f"  • {type(exc).__name__}: {exc}", file=sys.stderr)
    print("\nComo corrigir:\nA escrita do artefato fica recusada até o hook voltar a julgar (falha fechado). Confira que "
          "`.claude/hooks/_kit_compat.py` e `.claude/implantacao/artefato.py` estão instalados e importam "
          "(`task implantacao:test`); a correção do hook volta para o kit, com caso na suíte.\n", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as erro:  # noqa: BLE001 — falhar fechado é o ponto
        falhar_fechado(erro)
