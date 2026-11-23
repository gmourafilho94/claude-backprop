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
FERRAMENTAS_IAC = ["railway"]   # cada uma tem o módulo dela em provedores/<nome>_iac.py (desenho 0010)
NOME_RECORTE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)


class ArtefatoInvalido(Exception):
    """Os problemas de um arquivo declarado — `caminho` diz QUAL (o implantacao.yml ou o env.yml apontado)."""

    def __init__(self, problemas, caminho: str = CAMINHO):
        super().__init__("; ".join(problemas))
        self.problemas, self.caminho = problemas, caminho


def ler_yaml(texto: str, caminho: str = CAMINHO):
    if yaml is None:
        raise ArtefatoInvalido(["PyYAML não está instalado (pip install pyyaml)"], caminho)
    try:
        return yaml.safe_load(texto) or {}
    except yaml.YAMLError as exc:
        raise ArtefatoInvalido([f"YAML inválido: {exc}"], caminho)


def carregar(raiz: str, caminho: str = CAMINHO, exigir_lock_in: bool = True) -> dict:
    alvo = os.path.join(raiz, caminho)
    if not os.path.exists(alvo):
        raise ArtefatoInvalido([f"{caminho} não existe — a implantação deste repositório não foi declarada"], caminho)
    with open(alvo, encoding="utf-8") as fh:
        dados = ler_yaml(fh.read(), caminho)
    problemas = validar(dados, exigir_lock_in)
    if problemas:
        raise ArtefatoInvalido(problemas, caminho)
    return dados


def nivel(nome: str) -> int:
    return NIVEIS.index(nome)


def tipo_do_servico(cfg) -> str:
    return (cfg or {}).get("tipo", "aplicacao") if isinstance(cfg, dict) else "aplicacao"


def _mapa(valor) -> dict:
    return valor if isinstance(valor, dict) else {}


def _nao_e_mapa(cfg: dict, chaves, onde: str) -> list:
    """As chaves presentes em `cfg` que deviam ser mapa e não são."""
    return [f"{onde}: `{k}` precisa ser um mapa" for k in chaves if k in cfg and cfg[k] is not None
            and not isinstance(cfg[k], dict)]


def validar(dados, exigir_lock_in: bool = True) -> list:
    """Os problemas do artefato, em frases. Lista vazia = válido. Nunca levanta exceção: forma
    errada em qualquer lugar vira problema listado (o hook que chama isto não pode quebrar).

    `exigir_lock_in=False` só para o `descobrir`: é ele que mostra os ids que o lock-in fixa.
    """
    if not isinstance(dados, dict):
        return ["o artefato não é um mapa YAML"]
    p = []
    provedor = dados.get("provedor")
    if not isinstance(provedor, str) or provedor not in PROVEDORES:
        p.append(f"provedor `{provedor}` desconhecido — use um de {PROVEDORES}")

    servicos = dados.get("servicos") or {}
    if not isinstance(servicos, dict):
        p.append("`servicos` precisa ser um mapa nome → configuração")
        servicos = {}
    for chave, cfg in servicos.items():
        if not isinstance(cfg, dict):
            p.append(f"serviço `{chave}` não é um mapa")
            continue
        if not isinstance(cfg.get("tipo", "aplicacao"), str) or tipo_do_servico(cfg) not in TIPOS_SERVICO:
            p.append(f"serviço `{chave}`: tipo `{cfg.get('tipo')}` desconhecido — use um de {TIPOS_SERVICO}")
        p.extend(_nao_e_mapa(cfg, ("railway", "env"), f"serviço `{chave}`"))
        arquivo = _mapa(cfg.get("env")).get("arquivo")
        if arquivo is not None and not isinstance(arquivo, str):
            p.append(f"serviço `{chave}`: `env.arquivo` é o caminho do env.yml")

    ambientes = dados.get("ambientes") or {}
    if not isinstance(ambientes, dict):
        return p + ["`ambientes` precisa ser um mapa nome → configuração"]
    for nome, amb in ambientes.items():
        if not isinstance(amb, dict):
            p.append(f"ambiente `{nome}` não é um mapa")
            continue
        p.extend(_nao_e_mapa(amb, ("railway", "urls"), f"ambiente `{nome}`"))
        tipo, autonomia = amb.get("tipo"), amb.get("autonomia", "nenhuma")
        if not isinstance(tipo, str):
            tipo = repr(tipo)
        if not isinstance(autonomia, str):
            p.append(f"ambiente `{nome}`: autonomia `{autonomia}` desconhecida — use uma de {NIVEIS}")
            continue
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

    opera = [n for n, a in ambientes.items() if isinstance(a, dict) and isinstance(a.get("autonomia"), str)
             and a["autonomia"] in NIVEIS and nivel(a["autonomia"]) >= nivel("operar")]
    verificacao = dados.get("verificacao")
    if opera and not (isinstance(verificacao, str) and verificacao.strip()):
        p.append(f"`verificacao` é obrigatória com `operar` ({', '.join(map(str, opera))}): é o comando que precisa "
                 "estar verde antes do `publicar` — ex.: `verificacao: task check` (desenho 0004, decisão 4)")
    if exigir_lock_in and provedor == "railway" and opera:
        for chave, cfg in servicos.items():
            sid = _mapa(_mapa(cfg).get("railway")).get("servico_id")
            if not isinstance(sid, str) or not UUID.fullmatch(sid):
                p.append(f"serviço `{chave}`: com `operar`, o lock-in é obrigatório — `railway.servico_id` com o id "
                         "que o `descobrir` mostra, fixado pelo dono do repositório (desenho 0005)")

    p.extend(validar_iac(dados.get("iac")))
    p.extend(_valores_com_forma_de_token(dados))
    return p


def validar_iac(iac) -> list:
    """A seção `iac:` (desenho 0010): a ferramenta, o arquivo de infra e o recorte deste repositório."""
    if iac is None:
        return []
    if not isinstance(iac, dict):
        return ["`iac` é um mapa {ferramenta, arquivo, recorte}"]
    p = []
    ferramenta, arquivo, recorte = iac.get("ferramenta"), iac.get("arquivo"), iac.get("recorte")
    if ferramenta not in FERRAMENTAS_IAC:
        p.append(f"`iac.ferramenta` é a ferramenta que lê o arquivo de infra — hoje: {', '.join(FERRAMENTAS_IAC)}")
    if not isinstance(arquivo, str) or not arquivo.strip() or os.path.isabs(arquivo) or ".." in arquivo.split("/"):
        p.append("`iac.arquivo` é o caminho do arquivo de infra, relativo à raiz (ex.: .railway/railway.ts)")
    if not isinstance(recorte, str) or not NOME_RECORTE.match(recorte):
        p.append("`iac.recorte` é o nome da parte da infra que é deste repositório (1–64 de A-Za-z0-9._-; no "
                 "Railway, o partial) — sem ele o plano é da infra inteira, e o apply apaga o que não está no "
                 "arquivo (desenho 0010)")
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
        env = _mapa(_mapa(servico_cfg).get("env"))
        arquivo = env.get("arquivo")
        if not arquivo:
            return
        try:
            with open(os.path.join(raiz, arquivo), encoding="utf-8") as fh:
                texto = fh.read()
        except OSError as exc:
            raise ArtefatoInvalido([f"{arquivo} não pôde ser lido ({exc.strerror or exc}) — é o env.yml que "
                                    f"`servicos.<serviço>.env.arquivo` aponta em {CAMINHO}"], arquivo)
        dados = ler_yaml(texto, arquivo)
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
