"""Lê `docs/artifacts/implantacao.yml` e o `env.yml` que ele aponta (desenho 0004).

Duas funções públicas importam para quem usa:

  - `validar(dados)` devolve a lista de problemas do artefato — o adaptador recusa se houver algum,
    e o hook `check-implantacao.py` recusa a escrita que os cria. Uma regra, dois lugares que a cobram.
  - `Segredos(raiz, servico)` diz, por nome de variável, se ela é segredo: "sim", "nao" ou "?".
    Só "nao" explícito libera `definir` — negação por padrão.
"""

import os
import re

try:
    import yaml
except ImportError:  # pragma: no cover - o ambiente da frota tem PyYAML
    yaml = None

CAMINHO = "docs/artifacts/implantacao.yml"
NIVEIS = ["nenhuma", "observar", "operar", "provisionar"]
TIPOS = ["local", "efemero", "stage", "producao"]
PROVEDORES = ["railway", "manual", "nenhum", "a-definir"]
CREDENCIAIS = ["projeto", "leitura"]
TIPOS_SERVICO = ["aplicacao", "banco"]  # banco pertence ao repositório, mas só se observa (desenho 0005)
NOME_VARIAVEL = re.compile(r"^[A-Z][A-Z0-9_]*$")
NOME_OU_MODELO = re.compile(r"^[A-Z][A-Z0-9_]*(?:<[A-Z0-9_]+>[A-Z0-9_]*)*$")
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)


class ArtefatoInvalido(Exception):
    def __init__(self, problemas):
        super().__init__("; ".join(problemas))
        self.problemas = problemas


def ler_yaml(texto: str):
    if yaml is None:
        raise ArtefatoInvalido(["PyYAML não está instalado (pip install pyyaml)"])
    try:
        return yaml.safe_load(texto) or {}
    except yaml.YAMLError as exc:
        raise ArtefatoInvalido([f"YAML inválido: {exc}"])


def carregar(raiz: str, caminho: str = CAMINHO, exigir_lock_in: bool = True) -> dict:
    alvo = os.path.join(raiz, caminho)
    if not os.path.exists(alvo):
        raise ArtefatoInvalido([f"{caminho} não existe — a implantação deste repositório não foi declarada"])
    with open(alvo, encoding="utf-8") as fh:
        dados = ler_yaml(fh.read())
    problemas = validar(dados, exigir_lock_in)
    if problemas:
        raise ArtefatoInvalido(problemas)
    return dados


def nivel(nome: str) -> int:
    return NIVEIS.index(nome)


def tipo_do_servico(cfg) -> str:
    return (cfg or {}).get("tipo", "aplicacao") if isinstance(cfg, dict) else "aplicacao"


def validar(dados, exigir_lock_in: bool = True) -> list:
    """Os problemas do artefato, em frases. Lista vazia = válido.

    `exigir_lock_in=False` só para o `descobrir`: é ele que mostra os ids que o lock-in fixa.
    """
    if not isinstance(dados, dict):
        return ["o artefato não é um mapa YAML"]
    p = []
    provedor = dados.get("provedor")
    if provedor not in PROVEDORES:
        p.append(f"provedor `{provedor}` desconhecido — use um de {PROVEDORES}")

    servicos = dados.get("servicos") or {}
    if provedor not in ("nenhum", "a-definir") and not isinstance(servicos, dict):
        p.append("`servicos` precisa ser um mapa nome → configuração")
        servicos = {}
    for chave, cfg in servicos.items():
        if not isinstance(cfg, dict):
            p.append(f"serviço `{chave}` não é um mapa")
        elif tipo_do_servico(cfg) not in TIPOS_SERVICO:
            p.append(f"serviço `{chave}`: tipo `{cfg.get('tipo')}` desconhecido — use um de {TIPOS_SERVICO}")

    ambientes = dados.get("ambientes") or {}
    if not isinstance(ambientes, dict):
        return p + ["`ambientes` precisa ser um mapa nome → configuração"]
    for nome, amb in ambientes.items():
        if not isinstance(amb, dict):
            p.append(f"ambiente `{nome}` não é um mapa")
            continue
        tipo, autonomia = amb.get("tipo"), amb.get("autonomia", "nenhuma")
        if tipo not in TIPOS:
            p.append(f"ambiente `{nome}`: tipo `{tipo}` desconhecido — use um de {TIPOS}")
        if autonomia not in NIVEIS:
            p.append(f"ambiente `{nome}`: autonomia `{autonomia}` desconhecida — use uma de {NIVEIS}")
            continue
        if tipo == "producao" and nivel(autonomia) > nivel("observar"):
            p.append(f"ambiente `{nome}` é produção: autonomia no máximo `observar` (desenho 0004, decisão 3)")
        if autonomia == "provisionar":
            p.append(f"ambiente `{nome}`: `provisionar` é da fase 2 do desenho 0004 — ainda não existe")

        cred = amb.get("credencial")
        if cred is not None:
            if not isinstance(cred, dict):
                p.append(f"ambiente `{nome}`: `credencial` é um mapa {{variavel, tipo}} — nunca o valor")
            else:
                var, ctipo = cred.get("variavel"), cred.get("tipo")
                if not isinstance(var, str) or not NOME_VARIAVEL.match(var):
                    p.append(f"ambiente `{nome}`: `credencial.variavel` é o NOME de uma variável (MAIÚSCULAS_COM_TRAÇO)")
                if ctipo not in CREDENCIAIS:
                    p.append(f"ambiente `{nome}`: `credencial.tipo` é `projeto` ou `leitura`")
                if tipo == "producao" and ctipo == "projeto":
                    p.append(f"ambiente `{nome}` é produção: token de projeto também implanta — só credencial `leitura`")
        elif nivel(autonomia) > nivel("nenhuma") and provedor == "railway":
            p.append(f"ambiente `{nome}`: autonomia `{autonomia}` sem `credencial` declarada")

        exige = amb.get("exige")
        if exige is not None:
            if not isinstance(exige, dict) or any(not isinstance(v, list) for v in exige.values()):
                p.append(f"ambiente `{nome}`: `exige` é um mapa serviço → [NOMES] (o que é obrigatório NESTE ambiente)")
            else:
                for srv, nomes in exige.items():
                    if srv not in servicos:
                        p.append(f"ambiente `{nome}`: `exige.{srv}` — serviço não declarado")
                    for n in nomes:
                        if not isinstance(n, str) or not NOME_VARIAVEL.match(n):
                            p.append(f"ambiente `{nome}`: `exige.{srv}` tem `{n}`, que não é nome de variável")

        if nivel(autonomia) >= nivel("operar"):
            origem = amb.get("origem") or {}
            if not isinstance(origem, dict) or not isinstance(origem.get("branch"), str):
                p.append(f"ambiente `{nome}`: `operar` exige `origem.branch` (o branch que o provedor constrói)")

    opera = any(isinstance(a, dict) and a.get("autonomia") in NIVEIS and nivel(a["autonomia"]) >= nivel("operar")
                for a in ambientes.values())
    if exigir_lock_in and provedor == "railway" and opera:
        for chave, cfg in servicos.items():
            sid = ((cfg or {}).get("railway") or {}).get("servico_id") if isinstance(cfg, dict) else None
            if not isinstance(sid, str) or not UUID.fullmatch(sid):
                p.append(f"serviço `{chave}`: com `operar`, o lock-in é obrigatório — `railway.servico_id` com o id "
                         "que o `descobrir` mostra, fixado pelo dono do repositório (desenho 0005)")

    p.extend(_valores_com_forma_de_token(dados))
    return p


def _valores_com_forma_de_token(no, chave="", caminho="") -> list:
    """UUID só é aceito em chave `*_id` (id de projeto/ambiente é público; token do Railway também é UUID)."""
    achados = []
    if isinstance(no, dict):
        for k, v in no.items():
            achados += _valores_com_forma_de_token(v, str(k), f"{caminho}.{k}" if caminho else str(k))
    elif isinstance(no, list):
        for i, v in enumerate(no):
            achados += _valores_com_forma_de_token(v, chave, f"{caminho}[{i}]")
    elif isinstance(no, str) and UUID.search(no) and not chave.endswith("_id"):
        achados.append(f"`{caminho}` tem valor com forma de token — só `*_id` leva UUID; credencial nunca entra no artefato")
    return achados


# ---------- segredos ----------

def _classe(valor) -> str:
    if valor is None:
        return "?"
    if isinstance(valor, bool):
        return "sim" if valor else "nao"
    texto = str(valor).strip().lower()
    primeira = re.split(r"[\s,;:—–-]+", texto, maxsplit=1)[0]
    if primeira in ("nao", "não", "no", "false"):
        return "nao"
    if primeira in ("sim", "yes", "true"):
        return "sim"
    return "sim" if re.search(r"\bsim\b", texto) else "?"


RIGOR = {"sim": 2, "?": 1, "nao": 0}


class Segredos:
    """Quais variáveis do serviço são segredo, lidas do env.yml.

    `gerado: sim` ao lado de `segredo: sim` marca o segredo cujo valor é escolhido por nós (chave HMAC,
    segredo de sessão): só esse o adaptador gera (`gerar-segredo`, desenho 0006). Sem a marca, não gera.

    Aceita as duas formas da frota: mapa `NOME: {segredo: sim}` (fasthub_resultados) e lista
    `- {nome: NOME, segredo: nao}` (unifast_iam), inclusive nomes-modelo (`X__<APLICACAO>`) e
    vários nomes numa entrada separados por vírgula. O mesmo nome duas vezes vale pelo mais rigoroso.
    """

    def __init__(self, raiz: str, servico_cfg: dict):
        self.exatos, self.modelos, self.gerados, self.modelos_gerados = {}, [], set(), []
        self.obrigatorias = set()  # só `obrigatoria: sim` explícito; "com as outras", "só sem emulador" não contam
        env = (servico_cfg or {}).get("env") or {}
        arquivo = env.get("arquivo") if isinstance(env, dict) else None
        if not arquivo:
            return
        with open(os.path.join(raiz, arquivo), encoding="utf-8") as fh:
            dados = ler_yaml(fh.read())
        secao = env.get("secao")
        if secao:
            dados = dados.get(secao) if isinstance(dados, dict) else None
        self._coletar(dados)

    def _registrar(self, nome: str, valor, gerado=None, obrigatoria=None):
        classe = _classe(valor)
        if "<" not in nome and _classe(obrigatoria) == "sim":
            self.obrigatorias.add(nome)
        e_gerado = _classe(gerado) == "sim"
        if "<" in nome:
            padrao = re.compile("^" + re.sub(r"<[A-Z0-9_]+>", "[A-Z0-9_]+", nome) + "$")
            self.modelos.append((padrao, classe, nome))
            if e_gerado:
                self.modelos_gerados.append(padrao)
            return
        if e_gerado:
            self.gerados.add(nome)
        atual = self.exatos.get(nome)
        if atual is None or RIGOR[classe] > RIGOR[atual]:
            self.exatos[nome] = classe

    def _coletar(self, no):
        if isinstance(no, dict):
            nome = no.get("nome")
            if isinstance(nome, str):
                for parte in nome.split(","):
                    parte = parte.strip()
                    if NOME_OU_MODELO.match(parte):
                        self._registrar(parte, no.get("segredo"), no.get("gerado"), no.get("obrigatoria"))
                return
            for k, v in no.items():
                if isinstance(k, str) and NOME_OU_MODELO.match(k) and isinstance(v, dict):
                    self._registrar(k, v.get("segredo"), v.get("gerado"), v.get("obrigatoria"))
                else:
                    self._coletar(v)
        elif isinstance(no, list):
            for item in no:
                self._coletar(item)

    def classe(self, nome: str) -> str:
        if nome in self.exatos:
            return self.exatos[nome]
        for padrao, classe, _ in self.modelos:
            if padrao.match(nome):
                return classe
        return "?"

    def gerado(self, nome: str) -> bool:
        """Segredo cujo valor é nosso para gerar — só com `gerado: sim` explícito."""
        return nome in self.gerados or any(p.match(nome) for p in self.modelos_gerados)

    def declarada(self, nome: str) -> bool:
        return nome in self.exatos or any(p.match(nome) for p, _, _ in self.modelos)

    def nomes(self) -> list:
        return sorted(self.exatos)
