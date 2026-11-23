"""A política do arquivo de infra e do plano (desenho 0010). Não conhece ferramenta nenhuma.

A política vale para qualquer infra declarada: o recorte do repositório, o alvo conferido, o lock-in, sem
destrutivo, sem banco, sem segredo literal. Quem sabe ler o arquivo e o plano de uma ferramenta é o módulo
dela (`provedores/<ferramenta>_iac.py`), que entrega o plano numa forma só:

    {"ok": bool, "erro": str, "rotulo": str, "versao": str,
     "alvo": {<campo>: <valor>},                      # de onde o plano é, nos mesmos campos de `alvo_esperado`
     "recursos": [{"endereco": str, "classe": "aplicacao" | "banco" | "outro"}],
     "mudancas": [{"resumo": str, "detalhes": [str], "endereco": str | None, "classe": str,
                   "destrutiva": bool, "severidade": str}],
     "variaveis_gerenciadas": bool,
     "diagnosticos": [{"texto": str, "bloqueia": bool}]}

O módulo da ferramenta expõe: `problemas_do_recorte(texto, recorte)`, `literais(texto)`, `lock_in(dados)`,
`DICA_LOCK_IN`, `problemas_do_ambiente(nome, amb)`, `alvo_esperado(amb)`, `ler_plano(bruto)`, `DICA_ARQUIVO`
e `abrir(raiz, token)` (um objeto com `planejar(arquivo, amb, fixar=None)` e `aplicar(fixado)`).

Nada aqui levanta exceção por forma errada: vira problema listado (o hook não pode quebrar).
"""

import importlib

import artefato as art


def ferramenta(dados):
    """O módulo da ferramenta que `iac.ferramenta` declara, ou None se o artefato não declara uma conhecida."""
    nome = ((dados or {}).get("iac") or {}).get("ferramenta") if isinstance((dados or {}).get("iac"), dict) else None
    if nome not in art.FERRAMENTAS_IAC:
        return None
    return importlib.import_module(f"provedores.{nome}_iac")


def _classes_de_segredo(dados, raiz) -> list:
    return [art.Segredos(raiz, cfg) for cfg in ((dados or {}).get("servicos") or {}).values()
            if isinstance(cfg, dict) and isinstance(cfg.get("env"), dict)]


def problemas_do_arquivo(texto: str, dados, raiz: str) -> list:
    """O que o arquivo de infra não pode ter, dado o artefato: recorte errado e valor literal de segredo."""
    f = ferramenta(dados)
    if f is None:
        return art.validar_iac((dados or {}).get("iac")) or ["`iac.ferramenta` não é uma ferramenta que o kit conhece"]
    p = list(f.problemas_do_recorte(texto or "", (dados.get("iac") or {}).get("recorte")))
    try:
        classes = _classes_de_segredo(dados, raiz)
    except art.ArtefatoInvalido as exc:
        return p + [f"o env.yml não pôde ser lido para saber o que é segredo: {'; '.join(exc.problemas)}"]
    vistos = set()
    for nome, _valor in f.literais(texto or ""):
        if nome in vistos:
            continue
        rotulos = [s.classe(nome) for s in classes]
        if "nao" in rotulos and "sim" not in rotulos:
            continue
        vistos.add(nome)
        p.append(f"`{nome}` recebe um valor literal, e o env.yml não a marca `segredo: não` — segredo não entra "
                 f"no arquivo versionado (desenho 0006): {f.DICA_SEGREDO}")
    return p


def ler_plano(bruto, dados) -> dict:
    """O plano da ferramenta na forma única. Ferramenta desconhecida vira plano que não foi feito."""
    f = ferramenta(dados)
    if f is None:
        return {"ok": False, "erro": "`iac.ferramenta` não é uma ferramenta que o kit conhece"}
    return f.ler_plano(bruto)


def julgar_plano(bruto, dados, amb) -> tuple:
    """(recusas, avisos). Recusa = o `aplicar` não aplica; aviso = só se mostra."""
    f = ferramenta(dados)
    plano = ler_plano(bruto, dados)
    if plano.get("ok") is not True:
        return [f"a ferramenta não planejou: {str(plano.get('erro'))[:300]}"], []
    recusas, avisos = [], []

    alvo = plano.get("alvo") or {}
    for campo, (rotulo, esperado) in f.alvo_esperado(amb or {}).items():
        if not esperado:
            recusas.append(f"o ambiente não declara `{rotulo}` — sem ele não há como conferir de onde é o plano")
        elif alvo.get(campo) != esperado:
            recusas.append(f"o plano é de `{alvo.get(campo)}`, e o artefato declara `{rotulo}: {esperado}`")

    fixados = f.lock_in(dados)
    for r in plano.get("recursos") or []:
        if r["endereco"] not in fixados:
            recusas.append(f"`{r['endereco']}` está no arquivo e fora do lock-in — {f.DICA_LOCK_IN} (desenho 0005)")

    for m in plano.get("mudancas") or []:
        resumo = m.get("resumo") or "?"
        if m.get("destrutiva"):
            recusas.append(f"mudança `{m.get('severidade')}`: {resumo} — destrutiva fica com o dono, no terminal dele")
        if m.get("endereco") is None:
            recusas.append(f"não sei qual recurso esta mudança toca: {resumo}")
        elif m.get("classe") == "banco":
            recusas.append(f"mudança em banco ({m['endereco']}): {resumo} — banco só se observa; quem aplica é o "
                           "dono (0005)")

    if plano.get("variaveis_gerenciadas"):
        recusas.append("o arquivo passa a ser dono das variáveis — isso é decisão nova (desenho 0010)")

    for d in plano.get("diagnosticos") or []:
        (recusas if d.get("bloqueia") else avisos).append(f"diagnóstico da ferramenta: {d.get('texto')}")
    return recusas, avisos
