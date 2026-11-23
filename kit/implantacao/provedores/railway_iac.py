"""A ferramenta `railway` do desenho 0010: o `.railway/railway.ts` e o `railway config plan|apply`, em JSON.

Aqui mora tudo o que é do Railway: o que é o recorte (o *named partial*), como se lê o arquivo, como o
plano do CLI vira a forma única de `iac.py`, e o subprocesso. A política não mora aqui.

O token vai no ambiente do processo (`RAILWAY_TOKEN`, o de projeto, que vale para um ambiente só) — nunca
no comando nem na saída. Nenhuma chamada daqui leva as opções que mostram ou gravam valor, nem a que
libera o destrutivo: elas são recusadas aqui mesmo, antes do subprocesso.

Medido em 2026-11-16 (CLI 5.74.0, SDK `railway` 3.17.0):
  - sem `export const partial = "…"` o Railway planeja o projeto inteiro, e recurso omitido é APAGADO no apply;
  - o SDK confere a versão do CLI por `$_`; com outro programa ali (um `timeout`, um pipe) o plano falha
    com «requires Railway CLI 5.42.1». Por isso `_` vai apontando para o binário;
  - o `plan --json` sai 0 com mudança pendente: quem diz se há mudança é o `changeSet`;
  - a mudança não traz o endereço do recurso: lê-se do resumo.
"""

import json
import os
import re
import shutil
import subprocess

import artefato as art
from provedores.railway import ErroProvedor

# O Railway aceita o export com três nomes: `partial`, `PARTIAL` e `Partial` (README que o `config pull` gera).
PARTIAL = re.compile(r"""^[ \t]*export\s+const\s+(?:partial|PARTIAL|Partial)\s*(?::\s*string\s*)?=\s*(["'`])([^"'`\n]*)\1""", re.M)
# `NOME: "literal"` — a chave em MAIÚSCULAS recebendo string. A referência do Railway (`${{svc.VAR}}`) não é valor.
ATRIBUICAO = re.compile(r"""(?<![A-Za-z0-9_])["']?([A-Z][A-Z0-9_]*)["']?\s*:\s*(["'`])((?:\\.|(?!\2).)*)\2""")
REFERENCIA = re.compile(r"^\\?\$\{\{[^{}]+\}\}$")
SEGURAS = ("safe",)
PALAVRAS_DESTRUTIVAS = ("delete", "remove", "destroy", "replace")
TIPOS_COM_LOCK_IN = {"aplicacao": "service", "banco": "database"}
TIPOS_DE_BANCO = ("database", "postgres", "redis", "mysql", "mongo")
PROIBIDAS = ("--show-values", "--decrypt-variables", "--confirm-destructive", "--include-variables", "--force")
TEMPO = 600

DICA_LOCK_IN = "só `service.<nome>` e `database.<nome>` de `servicos:` do artefato"
DICA_SEGREDO = "vai como `preserve()` (o valor fica no Railway) ou referência `${{servico.VAR}}`"
DICA_ARQUIVO = ("Escreva-o à mão, com `export const partial` e só os recursos do lock-in. Nunca "
                "`railway config migrate --apply`: ele gera o projeto inteiro e mexe no painel.")


# ---------- o arquivo ----------
def recortes_do_arquivo(texto: str) -> list:
    return [m.group(2) for m in PARTIAL.finditer(texto or "")]


def recorte_do_arquivo(texto: str):
    achados = recortes_do_arquivo(texto)
    return achados[0] if achados else None


def problemas_do_recorte(texto: str, recorte) -> list:
    achados = recortes_do_arquivo(texto)
    if not achados:
        return [f"o arquivo não declara `export const partial = \"{recorte}\"` — sem ele o plano é do projeto "
                "inteiro, e o apply apaga todo recurso que não está no arquivo"]
    if len(achados) > 1:
        return [f"o arquivo declara o partial {len(achados)} vezes ({', '.join(achados)}) — um arquivo, um partial"]
    if achados[0] != recorte:
        return [f"o partial do arquivo é `{achados[0]}`, e o artefato declara `recorte: {recorte}`"]
    return []


def literais(texto: str):
    """(NOME, valor) de cada variável que recebe string no arquivo; a referência a outro serviço não conta."""
    for m in ATRIBUICAO.finditer(texto or ""):
        if not REFERENCIA.match(m.group(3).strip()):
            yield m.group(1), m.group(3)


# ---------- o artefato ----------
def lock_in(dados) -> dict:
    """endereço do Railway (`service.<nome>`, `database.<nome>`) → chave do serviço no artefato."""
    enderecos = {}
    for chave, cfg in ((dados or {}).get("servicos") or {}).items():
        if not isinstance(cfg, dict):
            continue
        nome = ((cfg.get("railway") or {}) if isinstance(cfg.get("railway"), dict) else {}).get("nome")
        if isinstance(nome, str) and nome:
            enderecos[f"{TIPOS_COM_LOCK_IN[art.tipo_do_servico(cfg)]}.{nome}"] = chave
    return enderecos


def _ids(amb) -> dict:
    ids = (amb or {}).get("railway")
    return ids if isinstance(ids, dict) else {}


def problemas_do_ambiente(nome: str, amb) -> list:
    if not _ids(amb).get("ambiente_id"):
        return [f"o ambiente `{nome}` não declara `railway.ambiente_id` — rode `task implantacao:descobrir -- "
                f"{nome}` e cole os ids no artefato"]
    return []


def alvo_esperado(amb) -> dict:
    """campo do plano → (como o artefato o chama, o valor declarado)."""
    ids = _ids(amb)
    return {"projeto": ("railway.projeto_id", ids.get("projeto_id")),
            "ambiente": ("railway.ambiente_id", ids.get("ambiente_id"))}


# ---------- o plano ----------
def _alvo_da_mudanca(mudanca: dict, nomes: dict):
    for chave in ("address", "resource", "target"):
        if isinstance(mudanca.get(chave), str):
            return mudanca[chave]
    resumo = str(mudanca.get("summary") or "")
    for nome in sorted(nomes, key=len, reverse=True):
        if re.search(rf"(?:^|\s){re.escape(nome)}(?:\s|$)", resumo):
            return nomes[nome]
    return None


def _classe(endereco) -> str:
    tipo = str(endereco or "").split(".")[0]
    return "banco" if tipo in TIPOS_DE_BANCO else "aplicacao" if tipo == "service" else "outro"


def ler_plano(bruto) -> dict:
    """O JSON do `railway config plan --json` na forma única de `iac.py`."""
    if not isinstance(bruto, dict) or bruto.get("ok") is not True:
        b = bruto if isinstance(bruto, dict) else {}
        return {"ok": False, "erro": str(b.get("error") or b.get("message") or bruto)}
    atual = bruto.get("currentEnvironment") or {}
    recursos, nomes = [], {}
    for r in ((bruto.get("desiredGraph") or {}).get("resources")) or []:
        if not isinstance(r, dict):
            continue
        endereco = r.get("address") or f"{r.get('type')}.{r.get('name')}"
        if r.get("name"):
            nomes[str(r["name"])] = endereco
        recursos.append({"endereco": endereco, "classe": _classe(endereco)})
    mudancas = []
    for m in ((bruto.get("changeSet") or {}).get("changes")) or []:
        if not isinstance(m, dict):
            continue
        severidade, tipo = str(m.get("severity") or "?"), str(m.get("kind") or "").lower()
        endereco = _alvo_da_mudanca(m, nomes)
        mudancas.append({"resumo": m.get("summary") or m.get("kind") or "?", "detalhes": list(m.get("details") or []),
                         "endereco": endereco, "classe": _classe(endereco),
                         "destrutiva": severidade not in SEGURAS or any(p in tipo for p in PALAVRAS_DESTRUTIVAS),
                         "severidade": f"{severidade}/{tipo}" if tipo else severidade})
    diagnosticos = []
    for d in bruto.get("diagnostics") or []:
        nivel = str((d.get("severity") or d.get("level") or "") if isinstance(d, dict) else "").lower()
        diagnosticos.append({"texto": d.get("message") if isinstance(d, dict) else d,
                             "bloqueia": nivel not in ("info", "warning", "warn", "hint")})
    return {"ok": True, "rotulo": f"`{atual.get('projectName')}` / `{atual.get('environmentName')}`",
            "versao": atual.get("configEtag"),
            "alvo": {"projeto": atual.get("projectId"), "ambiente": atual.get("environmentId")},
            "recursos": recursos, "mudancas": mudancas,
            "variaveis_gerenciadas": bool((bruto.get("variablePolicy") or {}).get("managed")),
            "diagnosticos": diagnosticos}


# ---------- o subprocesso ----------
def _executor_padrao(argv, env, cwd):
    try:
        r = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=TEMPO)
    except subprocess.TimeoutExpired:
        raise ErroProvedor(f"o CLI do Railway passou de {TEMPO}s")
    return r.returncode, r.stdout, r.stderr


class CliRailway:
    def __init__(self, raiz: str, token: str, executor=None, binario=None):
        self.raiz, self.token = raiz, token
        self.executor = executor or _executor_padrao
        self.binario = binario or os.environ.get("RAILWAY_CLI") or shutil.which("railway")

    def _rodar(self, *args) -> dict:
        proibidas = [a for a in args if a.split("=")[0] in PROIBIDAS]
        if proibidas:
            raise ErroProvedor(f"opção que o adaptador nunca passa: {', '.join(proibidas)}")
        if not self.binario:
            raise ErroProvedor("o CLI do Railway não está instalado nesta máquina (npm i -g @railway/cli, 5.42.1 ou "
                               "mais novo) — e o SDK `railway` precisa estar no package.json do repositório")
        env = {k: v for k, v in os.environ.items() if not k.startswith("RAILWAY_")}
        env.update(RAILWAY_TOKEN=self.token, _=self.binario)
        rc, out, err = self.executor([self.binario, "config", *args], env, self.raiz)
        try:
            dados = json.loads(out)
        except (TypeError, ValueError):
            linhas = [l for l in (str(err) + "\n" + str(out)).splitlines() if l.strip()
                      and "agent tooling" not in l and "setup agent" not in l]
            raise ErroProvedor(f"o CLI do Railway saiu {rc} sem JSON: {' | '.join(linhas[-6:])[:600]}")
        if not isinstance(dados, dict):
            raise ErroProvedor("o CLI do Railway devolveu JSON que não é objeto")
        dados.setdefault("ok", rc == 0)
        return dados

    def planejar(self, arquivo: str, amb, fixar: str = None) -> dict:
        args = ["plan", "--json", "--file", arquivo, "--environment", _ids(amb)["ambiente_id"]]
        if fixar:
            args += ["--out", fixar]
        return self._rodar(*args)

    def aplicar(self, fixado: str) -> dict:
        return self._rodar("apply", "--json", "--yes", "--plan", fixado)


def abrir(raiz: str, token: str):
    return CliRailway(raiz, token)
