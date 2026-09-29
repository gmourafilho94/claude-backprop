"""O provedor Railway, pela API GraphQL pública (desenho 0004).

A trava tem duas metades (desenho 0005, que revisa o 0004):
  - a CREDENCIAL fixa projeto e ambiente: um token de projeto vale para um ambiente só, e
    `conferir_credencial` pergunta ao Railway de qual antes de qualquer outra chamada;
  - o LOCK-IN fixa os serviços: num projeto compartilhado o token enxerga todos, e este provedor só
    resolve serviço pelo `servico_id` que o dono fixou no artefato — nunca pelo nome.
Nenhuma mutação recebe id que não seja do lock-in (serviço) ou de uma listagem feita com ele (deploy).
Credencial de `leitura` (OAuth `project:viewer`) nunca manda mutação — o código recusa antes da rede.

Os nomes das operações vêm de docs.railway.com (2026-09-28). O que a documentação não confirma
está marcado `# NAO CONFIRMADO` e é o primeiro teste do piloto.
"""

import json
import urllib.error
import urllib.request

URL = "https://backboard.railway.com/graphql/v2"
NO_AR = ("SUCCESS", "SLEEPING")
# O Cloudflare na frente da API recusa o User-Agent padrão do urllib (`Python-urllib/3.x`) com
# HTTP 403 "error code: 1010", antes de olhar o token. Medido em 2026-09-28 (piloto no
# fasthub_resultados): sem User-Agent → 403/1010; com este → a API responde.
USER_AGENT = "claude-orchestrator-implantacao/0004"


class ErroProvedor(Exception):
    pass


class RecusaProvedor(Exception):
    """O provedor recusa por política (credencial de outro ambiente, escrita não liberada)."""

    def __init__(self, titulo, detalhes, como):
        super().__init__(titulo)
        self.titulo, self.detalhes, self.como = titulo, detalhes, como


def _transporte_http(url, cabecalhos, corpo, timeout=30):
    req = urllib.request.Request(url, data=corpo, headers=cabecalhos, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        corpo_erro = exc.read()
        if exc.code == 403 and b"1010" in corpo_erro:
            raise ErroProvedor("HTTP 403/1010: o Cloudflare do Railway recusou a assinatura do cliente "
                               "(User-Agent) antes de olhar a credencial")
        if exc.code == 429:
            espera = exc.headers.get("Retry-After", "?")
            raise ErroProvedor(f"limite da API do Railway (429); tente de novo em {espera}s")
        raise ErroProvedor(f"HTTP {exc.code} da API do Railway: {corpo_erro.decode('utf-8', 'replace')[:300]}")
    except urllib.error.URLError as exc:
        raise ErroProvedor(f"sem rede até a API do Railway: {exc.reason}")


class Railway:
    nome = "railway"

    def __init__(self, ambiente: str, amb_cfg: dict, servicos_cfg: dict, token: str, tipo_credencial: str,
                 transporte=None):
        self.ambiente, self.amb, self.servicos_cfg = ambiente, amb_cfg, servicos_cfg or {}
        self.token, self.tipo = token, tipo_credencial
        self.ids = (amb_cfg or {}).get("railway") or {}
        self.transporte = transporte or _transporte_http
        self.escrita_liberada = False  # quem liga é o adaptador, depois da política
        self._servicos = None

    # ---------- transporte ----------
    def _gql(self, consulta: str, variaveis=None, escrita=False):
        if escrita and self.tipo != "projeto":
            raise RecusaProvedor("credencial de leitura não escreve", [f"ambiente: {self.ambiente}"],
                                 "Operar exige credencial `projeto` do ambiente; produção nunca opera (desenho 0004).")
        if escrita and not self.escrita_liberada:
            raise RecusaProvedor("escrita não liberada pela política", [f"ambiente: {self.ambiente}"],
                                 "Toda escrita passa pelo adaptador: `task implantacao:<verbo> -- <ambiente>`.")
        if self.tipo == "projeto":
            cab = {"Project-Access-Token": self.token}
        else:
            cab = {"Authorization": f"Bearer {self.token}"}
        cab["Content-Type"] = "application/json"
        cab["User-Agent"] = USER_AGENT
        corpo = json.dumps({"query": consulta, "variables": variaveis or {}}).encode("utf-8")
        resp = self.transporte(URL, cab, corpo)
        if resp.get("errors"):
            msgs = "; ".join(e.get("message", "?") for e in resp["errors"])
            raise ErroProvedor(f"a API do Railway respondeu erro: {msgs}")
        return resp.get("data") or {}

    # ---------- a trava ----------
    def conferir_credencial(self, exigir_ids=True) -> dict:
        """Pergunta ao Railway a que ambiente a credencial pertence. Não bateu → recusa."""
        if self.tipo == "projeto":
            dado = self._gql("query { projectToken { projectId environmentId } }")["projectToken"]
            real = {"projeto_id": dado.get("projectId"), "ambiente_id": dado.get("environmentId")}
        else:
            if not self.ids.get("ambiente_id"):
                raise RecusaProvedor("credencial de leitura sem ambiente declarado", [],
                                     "Declare `railway.projeto_id` e `railway.ambiente_id` do ambiente no artefato.")
            dado = self._gql("query($id: String!) { environment(id: $id) { id name } }",
                             {"id": self.ids["ambiente_id"]})["environment"]
            real = {"projeto_id": self.ids.get("projeto_id"), "ambiente_id": dado.get("id")}
        if not exigir_ids:
            return real
        faltam = [k for k in ("projeto_id", "ambiente_id") if not self.ids.get(k)]
        if faltam:
            raise RecusaProvedor("o artefato não diz a que ambiente do Railway este ambiente corresponde",
                                 [f"faltam em ambientes.{self.ambiente}.railway: {', '.join(faltam)}"],
                                 f"Rode `task implantacao:descobrir -- {self.ambiente}` e copie os ids para o artefato.")
        divergem = [f"{k}: artefato {self.ids[k]} × credencial {real[k]}" for k in ("projeto_id", "ambiente_id")
                    if self.ids[k] != real[k]]
        if divergem:
            raise RecusaProvedor(f"a credencial não é do ambiente `{self.ambiente}`", divergem,
                                 "A credencial de cada ambiente é gerada no painel do Railway, naquele ambiente. "
                                 "Troque a credencial — nunca o id no artefato para caber nela.")
        return real

    # ---------- leitura ----------
    def _projeto(self) -> dict:
        pid = self.ids.get("projeto_id") or self.conferir_credencial(exigir_ids=False)["projeto_id"]
        consulta = """query($id: String!) { project(id: $id) { id name
            services { edges { node { id name } } }
            environments { edges { node { id name } } } } }"""
        return self._gql(consulta, {"id": pid})["project"]

    def descobrir(self) -> dict:
        real = self.conferir_credencial(exigir_ids=False)
        proj = self._projeto()
        amb_nome = next((e["node"]["name"] for e in proj["environments"]["edges"]
                         if e["node"]["id"] == real["ambiente_id"]), "?")
        return {"projeto": proj["name"], "projeto_id": real["projeto_id"], "ambiente": amb_nome,
                "ambiente_id": real["ambiente_id"],
                "servicos": {e["node"]["id"]: e["node"]["name"] for e in proj["services"]["edges"]}}

    def _mapa_do_projeto(self) -> dict:
        """id → nome de todo serviço do projeto (o que a credencial enxerga)."""
        if self._servicos is None:
            proj = self._projeto()
            self._servicos = {e["node"]["id"]: e["node"]["name"] for e in proj["services"]["edges"]}
        return self._servicos

    def _servico_id(self, servico: str) -> str:
        """Só pelo lock-in. Sem id fixado, id que sumiu ou nome que mudou → recusa, nunca palpite."""
        fixado = (self.servicos_cfg.get(servico) or {}).get("railway") or {}
        sid, nome = fixado.get("servico_id"), fixado.get("nome")
        if not sid:
            raise RecusaProvedor(f"o serviço `{servico}` não tem lock-in", [f"servicos.{servico}.railway.servico_id ausente"],
                                 f"Rode `task implantacao:descobrir -- {self.ambiente}` e peça ao dono do repositório que "
                                 "fixe o id: só ele decide que serviço do projeto é deste repositório (desenho 0005).")
        mapa = self._mapa_do_projeto()
        if sid not in mapa:
            raise RecusaProvedor(f"o serviço fixado `{servico}` não existe mais no projeto", [f"servico_id: {sid}"],
                                 "Rode o `descobrir` e refaça o lock-in com o dono do repositório.")
        if nome and mapa[sid] != nome:
            raise RecusaProvedor(f"o serviço fixado `{servico}` mudou de nome no Railway",
                                 [f"fixado: {nome} · no Railway: {mapa[sid]}"],
                                 "Confirme com o dono que é o mesmo serviço e atualize `railway.nome` no artefato.")
        return sid

    def _chaves(self, servico):
        return {"projectId": self.ids["projeto_id"], "environmentId": self.ids["ambiente_id"],
                "serviceId": self._servico_id(servico)}

    def deploys(self, servico: str, n: int = 5) -> list:
        consulta = """query($n: Int, $input: DeploymentListInput!) { deployments(first: $n, input: $input) {
            edges { node { id status createdAt staticUrl canRollback meta } } } }"""
        dados = self._gql(consulta, {"n": n, "input": self._chaves(servico)})
        saida = []
        for e in dados["deployments"]["edges"]:
            no = e["node"]
            meta = no.get("meta") or {}
            saida.append({"id": no["id"], "status": no["status"], "criado": no.get("createdAt"),
                          "url": no.get("staticUrl"), "pode_reverter": bool(no.get("canRollback")),
                          "sha": meta.get("commitHash") if isinstance(meta, dict) else None})
        return saida

    def logs(self, servico: str, tipo: str = "deploy", n: int = 200, ultimo: bool = False) -> dict:
        """O log do deploy NO AR — ou, com `ultimo`, do último da lista (o que falhou, o que está subindo)."""
        lista = self.deploys(servico, 10)
        if not lista:
            return {"deploy": None, "ultimo": None, "linhas": []}
        alvo = lista[0] if ultimo else next((d for d in lista if d["status"] in NO_AR), None)
        if alvo is None:
            raise ErroProvedor(f"não há deploy no ar em `{servico}` — para o log do último ({lista[0]['status']}), use --ultimo")
        did = alvo["id"]
        if tipo == "http":
            consulta = """query($id: String!, $n: Int) { httpLogs(deploymentId: $id, limit: $n) {
                timestamp method path httpStatus totalDuration } }"""  # NAO CONFIRMADO: campos do httpLogs
            linhas = self._gql(consulta, {"id": did, "n": n})["httpLogs"]
            return {"deploy": alvo, "ultimo": lista[0], "linhas": [
                f"{l.get('timestamp')} {l.get('method')} {l.get('path')} {l.get('httpStatus')} {l.get('totalDuration')}ms"
                for l in linhas]}
        campo = "buildLogs" if tipo == "build" else "deploymentLogs"
        consulta = f"""query($id: String!, $n: Int) {{ {campo}(deploymentId: $id, limit: $n) {{
            timestamp severity message }} }}"""
        linhas = self._gql(consulta, {"id": did, "n": n})[campo]
        return {"deploy": alvo, "ultimo": lista[0],
                "linhas": [f"{l.get('timestamp')} {l.get('severity') or ''} {l.get('message')}" for l in linhas]}

    def variaveis(self, servico: str) -> set:
        """Só os NOMES. O Railway devolve os valores; eles não saem desta função."""
        consulta = """query($projectId: String!, $environmentId: String!, $serviceId: String) {
            variables(projectId: $projectId, environmentId: $environmentId, serviceId: $serviceId) }"""
        mapa = self._gql(consulta, self._chaves(servico))["variables"] or {}
        return set(mapa.keys())

    def variavel_existe(self, servico_nome: str, variavel: str):
        """Para o `referenciar`: o serviço referenciado existe no projeto, e tem a variável?

        Lê só os NOMES, e só do serviço referenciado — não é mutação, e o valor não sai daqui.
        Devolve None (serviço não existe), True ou False. Variável selada pode não ser listada
        pelo Railway (NAO CONFIRMADO) — por isso o verbo aceita `--sem-conferir`.
        """
        sid = next((i for i, n in self._mapa_do_projeto().items() if n == servico_nome), None)
        if sid is None:
            return None
        consulta = """query($projectId: String!, $environmentId: String!, $serviceId: String) {
            variables(projectId: $projectId, environmentId: $environmentId, serviceId: $serviceId) }"""
        mapa = self._gql(consulta, {"projectId": self.ids["projeto_id"], "environmentId": self.ids["ambiente_id"],
                                    "serviceId": sid})["variables"] or {}
        return variavel in mapa

    def dominios(self, servico: str) -> list:
        consulta = """query($projectId: String!, $environmentId: String!, $serviceId: String!) {
            domains(projectId: $projectId, environmentId: $environmentId, serviceId: $serviceId) {
            serviceDomains { domain } customDomains { domain } } }"""
        d = self._gql(consulta, self._chaves(servico))["domains"]
        return [x["domain"] for x in (d.get("customDomains") or []) + (d.get("serviceDomains") or [])]

    # ---------- escrita ----------
    def implantar(self, servico: str, sha: str) -> str:
        c = self._chaves(servico)
        consulta = """mutation($serviceId: String!, $environmentId: String!, $commitSha: String!) {
            serviceInstanceDeployV2(serviceId: $serviceId, environmentId: $environmentId, commitSha: $commitSha) }"""
        return self._gql(consulta, {"serviceId": c["serviceId"], "environmentId": c["environmentId"],
                                    "commitSha": sha}, escrita=True)["serviceInstanceDeployV2"]

    def _no_ar(self, servico: str) -> dict:
        """O deploy que está no ar (último SUCCESS), pela listagem do serviço — nunca o último da lista.

        Achado do piloto (fasthub_resultados, 2026-09-28): `serviceInstanceRedeploy` refez o último deploy,
        que era um SKIPPED; com Wait for CI, SKIPPED pode ser código com CI vermelho.
        """
        ativo = next((d for d in self.deploys(servico, 10) if d["status"] in NO_AR), None)
        if ativo is None:
            raise ErroProvedor(f"não há deploy no ar em `{servico}` para refazer ou reiniciar")
        return ativo

    def reimplantar(self, servico: str) -> dict:
        """Refaz o deploy NO AR (o mesmo commit), lendo as variáveis de agora. Confirmado no piloto (2026-09-28)."""
        ativo = self._no_ar(servico)
        novo = self._gql("mutation($id: String!) { deploymentRedeploy(id: $id) { id } }", {"id": ativo["id"]},
                         escrita=True)["deploymentRedeploy"]
        return {"novo": (novo or {}).get("id"), "de": ativo["id"]}

    def reiniciar(self, servico: str) -> str:
        ativo = self._no_ar(servico)
        self._gql("mutation($id: String!) { deploymentRestart(id: $id) }", {"id": ativo["id"]}, escrita=True)
        return ativo["id"]

    def reverter(self, servico: str, para: str = None) -> dict:
        """Volta para `para`, ou para o deploy bem-sucedido anterior ao atual. Confirmado no piloto (2026-09-28).

        O Railway cria um deploy NOVO a partir do antigo (sem build): a volta cita os dois.

        `para` só vale se estiver na listagem DESTE serviço: num projeto compartilhado, um id de deploy
        de outro produto reverteria o outro produto (achado do piloto, 2026-09-28).
        """
        lista = self.deploys(servico, 20)
        if para is not None:
            if para not in {d["id"] for d in lista}:
                raise RecusaProvedor("o deploy pedido não é deste serviço", [f"--para {para}", f"serviço: {servico}"],
                                     "Reverter só para um deploy que `task implantacao:status` lista para este serviço. "
                                     "Nenhuma mutação recebe id de fora do lock-in (desenho 0005).")
        else:
            # o no ar é o mesmo de `_no_ar`/`status`: SUCCESS ou SLEEPING (serviço dormindo continua no ar)
            atual = next((i for i, d in enumerate(lista) if d["status"] in NO_AR), None)
            alvo = next((d for d in lista[(atual or 0) + 1:] if d["pode_reverter"]), None) if atual is not None else None
            if alvo is None:
                raise ErroProvedor("não há deploy anterior que o Railway aceite reverter (canRollback)")
            para = alvo["id"]
        self._gql("mutation($id: String!) { deploymentRollback(id: $id) }", {"id": para}, escrita=True)
        depois = self.deploys(servico, 1)
        novo = depois[0]["id"] if depois and depois[0]["id"] not in {d["id"] for d in lista} else None
        return {"novo": novo, "de": para}

    def definir(self, servico: str, nome: str, valor: str):
        """Com skipDeploys: salvar variável não redeploya sozinho — quem implanta é o verbo. Confirmado no piloto."""
        c = self._chaves(servico)
        consulta = """mutation($input: VariableUpsertInput!) { variableUpsert(input: $input) }"""
        self._gql(consulta, {"input": {**c, "name": nome, "value": valor, "skipDeploys": True}}, escrita=True)
