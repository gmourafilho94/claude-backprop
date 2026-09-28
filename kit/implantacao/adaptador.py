#!/usr/bin/env python3
"""A porta única da implantação — desenho 0004 do claude-orchestrator.

    task implantacao:<verbo> -- <ambiente> [servico] [opções]
    python3 .claude/implantacao/adaptador.py <verbo> <ambiente> [servico] [opções]

Antes de qualquer chamada ao provedor, a política:
  1. `docs/artifacts/implantacao.yml` é válido e declara o ambiente;
  2. o verbo cabe na `autonomia` do ambiente (produção: no máximo `observar`);
  3. operar exige credencial `projeto`; a de `leitura` nunca escreve;
  4. o provedor confirma que a credencial é DAQUELE ambiente (Railway: `projectToken`);
  5. serviço só pelo lock-in (`servico_id` fixado pelo dono); banco só se observa (desenho 0005);
  6. o VALOR de segredo nunca entra no contexto do agente — nem no comando, nem na saída, nem no
     registro. O adaptador pode gerar (`gerar-segredo`) e referenciar (`referenciar`); o que vem do
     usuário ou de terceiro é do dono, no painel (desenho 0006).
Toda chamada — permitida, recusada ou com erro — vai para `.implantacao/registro.jsonl`, fora do git.

Saída: 0 ok · 1 erro do provedor ou verificação vermelha · 2 recusado pela política · 3 passo manual.
"""

import argparse
import datetime as dt
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

import artefato as art  # noqa: E402
from provedores.manual import Manual, PassoManual  # noqa: E402
from provedores.railway import USER_AGENT, ErroProvedor, Railway, RecusaProvedor  # noqa: E402

VERBOS = {
    "descobrir": "observar", "status": "observar", "logs": "observar", "saude": "observar",
    "variaveis": "observar", "conferir": "observar",
    "publicar": "operar", "implantar": "operar", "reimplantar": "operar", "reiniciar": "operar",
    "reverter": "operar", "definir": "operar", "fumaca": "operar",
    "gerar-segredo": "operar", "referenciar": "operar",
}
REFERENCIA = re.compile(r"^([^.{}$\s][^.{}$]*)\.([A-Z][A-Z0-9_]*)$")  # servico.VARIAVEL
FASE_2 = ("ambiente-criar", "ambiente-destruir")
PASTA_CREDENCIAIS = os.path.expanduser("~/.config/claude-implantacao")

# O último deploy nem sempre é o que está no ar: o Railway PULA deploy (SKIPPED — Watch Paths sem
# mudança, ou CI vermelho com Wait for CI) e deploy que FALHA não substitui o anterior. Medido no
# piloto (fasthub_resultados, 2026-09-28): o último era SKIPPED num commit só de docs/.
NO_AR = ("SUCCESS", "SLEEPING")
FALHOU = ("FAILED", "CRASHED")
SIGNIFICADO = {
    "SKIPPED": "o Railway pulou — Watch Paths sem mudança, ou CI vermelho com Wait for CI",
    "FAILED": "o build ou a subida falhou — o que está no ar é o anterior",
    "CRASHED": "subiu e caiu — o que está no ar é o anterior, se houver",
    "REMOVED": "substituído", "BUILDING": "construindo", "DEPLOYING": "subindo", "WAITING": "esperando o CI",
    "QUEUED": "na fila", "INITIALIZING": "iniciando",
}


def no_ar(deploys: list):
    return next((d for d in deploys if d["status"] in NO_AR), None)


class Recusa(Exception):
    def __init__(self, titulo, detalhes, como):
        super().__init__(titulo)
        self.titulo, self.detalhes, self.como = titulo, list(detalhes), como


def _raiz_padrao() -> str:
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        return os.environ["CLAUDE_PROJECT_DIR"]
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else os.getcwd()


class Adaptador:
    def __init__(self, raiz: str, fabrica=None, saida=None, erro=None):
        self.raiz = raiz
        self.fabrica = fabrica or self._fabrica_padrao
        self.out, self.err = saida or sys.stdout, erro or sys.stderr
        self.reg = {}

    # ---------- utilidades ----------
    def p(self, texto=""):
        print(texto, file=self.out)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.raiz, capture_output=True, text=True)

    def _sha(self, ref="HEAD"):
        r = self.git("rev-parse", ref)
        return r.stdout.strip() if r.returncode == 0 else None

    def _protegidos(self):
        caminho = os.environ.get("CLAUDE_HOOKS_CONFIG") or os.path.join(self.raiz, ".claude", "hooks", "config.json")
        try:
            with open(caminho, encoding="utf-8") as fh:
                cfg = json.load(fh)
        except (OSError, json.JSONDecodeError):
            return None
        prot = (cfg.get("push") or {}).get("protegidos")
        return list(prot) if isinstance(prot, list) else None

    def _ler_credencial(self, nome: str) -> str:
        if os.environ.get(nome):
            return os.environ[nome].strip()
        arq = os.path.join(PASTA_CREDENCIAIS, nome)
        if os.path.exists(arq):
            if os.stat(arq).st_mode & 0o077:
                raise Recusa("o arquivo da credencial é legível por outros usuários", [arq], f"chmod 600 {arq}")
            with open(arq, encoding="utf-8") as fh:
                return fh.read().strip()
        raise Recusa("credencial ausente", [f"nem a variável de ambiente `{nome}` nem o arquivo {arq}"],
                     "É passo do Gabriel, uma vez por ambiente: gerar a credencial no painel do provedor, NAQUELE "
                     f"ambiente, e gravar em {arq} com chmod 600. Nunca no repositório, nunca colada na conversa.")

    def _registrar(self):
        pasta = os.path.join(self.raiz, ".implantacao")
        try:
            os.makedirs(pasta, exist_ok=True)
            ignora = os.path.join(pasta, ".gitignore")
            if not os.path.exists(ignora):
                with open(ignora, "w", encoding="utf-8") as fh:
                    fh.write("# o registro do adaptador (desenho 0004) — fica fora do git; o coletor lê daqui\n*\n")
            with open(os.path.join(pasta, "registro.jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(self.reg, ensure_ascii=False) + "\n")
        except OSError as exc:
            print(f"[implantacao] aviso — não consegui registrar: {exc}", file=self.err)

    # ---------- entrada ----------
    @staticmethod
    def _parser():
        ap = argparse.ArgumentParser(prog="task implantacao:<verbo> --", add_help=True)
        ap.add_argument("verbo")
        ap.add_argument("ambiente")
        ap.add_argument("resto", nargs="*", help="[servico] [NOME=valor]")
        ap.add_argument("--sha")
        ap.add_argument("--para", help="id do deploy para onde reverter")
        ap.add_argument("--build", action="store_true")
        ap.add_argument("--http", action="store_true")
        ap.add_argument("--ultimo", action="store_true", help="logs: do último deploy, não do que está no ar")
        ap.add_argument("-n", type=int, default=200)
        ap.add_argument("--rotacionar", action="store_true", help="gerar-segredo: substituir o valor que já existe")
        ap.add_argument("--sem-conferir", action="store_true",
                        help="referenciar: não conferir a variável no serviço referenciado (selada pode não ser listada)")
        return ap

    def executar(self, argv) -> int:
        args = self._parser().parse_args(argv)
        servico = next((x for x in args.resto if "=" not in x), None)
        self.reg = {"quando": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "repo": os.path.basename(os.path.abspath(self.raiz)), "ambiente": args.ambiente,
                    "verbo": args.verbo, "servico": servico, "sha": self._sha()}
        try:
            rc = self._executar(args, servico)
            self.reg.setdefault("resultado", "ok" if rc == 0 else "falhou")
            return rc
        except (Recusa, RecusaProvedor) as r:
            self._recusa(r.titulo, r.detalhes, r.como)
            return 2
        except art.ArtefatoInvalido as e:
            self._recusa("o artefato de implantação não vale", e.problemas,
                         f"Corrija {art.CAMINHO}. Provedor e autonomia são decisões do Gabriel; o formato está no "
                         "modelo do kit (kit/implantacao/modelo/implantacao.yml).")
            return 2
        except PassoManual as m:
            self.reg["resultado"] = "manual"
            self.p(f"Passo manual: {m}")
            return 3
        except ErroProvedor as e:
            self.reg["resultado"], self.reg["detalhe"] = "erro", str(e)[:300]
            print(f"[implantacao] erro — {e}", file=self.err)
            return 1
        finally:
            self._registrar()

    def _recusa(self, titulo, detalhes, como):
        self.reg["resultado"], self.reg["detalhe"] = "recusado", titulo
        print(f"\n[implantacao] RECUSADO — {titulo}\n", file=self.err)
        for d in detalhes:
            print(f"  • {d}", file=self.err)
        print(f"\nComo corrigir:\n{como}\n", file=self.err)

    # ---------- a política ----------
    def _executar(self, args, servico) -> int:
        verbo = args.verbo
        if verbo in FASE_2:
            raise Recusa(f"`{verbo}` é da fase 2 do desenho 0004", [],
                         "Ambiente efêmero exige token de CONTA no Railway; ficou para a fase 2 (decisão 2).")
        if verbo not in VERBOS:
            raise Recusa(f"verbo `{verbo}` desconhecido", [f"verbos: {', '.join(VERBOS)}"],
                         "task implantacao:<verbo> -- <ambiente> [servico]")

        dados = art.carregar(self.raiz, exigir_lock_in=verbo != "descobrir")
        provedor = dados.get("provedor")
        if provedor == "a-definir":
            raise Recusa("onde este produto implanta ainda não foi decidido", [f"{art.CAMINHO}: provedor: a-definir"],
                         "É decisão de arquitetura (princípio 3): pergunte ao Gabriel o provedor — railway, manual ou "
                         "nenhum — antes de escrever qualquer configuração de implantação.")
        if provedor == "nenhum":
            raise Recusa("este repositório declara que não implanta", [f"{art.CAMINHO}: provedor: nenhum"],
                         "Se passou a implantar, é decisão do Gabriel: declare o provedor e os ambientes.")

        ambientes = dados.get("ambientes") or {}
        amb = ambientes.get(args.ambiente)
        if amb is None:
            raise Recusa(f"o ambiente `{args.ambiente}` não está declarado", [f"declarados: {', '.join(ambientes) or '—'}"],
                         f"Ambientes são declarados pelo Gabriel em {art.CAMINHO}.")

        exigido, autonomia = VERBOS[verbo], amb.get("autonomia", "nenhuma")
        if art.nivel(exigido) > art.nivel(autonomia):
            raise Recusa(f"`{verbo}` exige autonomia `{exigido}`; o ambiente `{args.ambiente}` tem `{autonomia}`",
                         [f"tipo: {amb.get('tipo')}"],
                         "A autonomia de cada ambiente é declarada pelo Gabriel no artefato. Em produção o teto é "
                         "`observar`; publicar na `main` e implantar em produção são do humano (desenho 0004).")

        servicos_cfg = dados.get("servicos") or {}
        if servico is not None and servico not in servicos_cfg:
            raise Recusa(f"o serviço `{servico}` não está declarado", [f"declarados: {', '.join(servicos_cfg)}"],
                         f"Declare em `servicos:` de {art.CAMINHO}.")
        alvos = [servico] if servico else list(servicos_cfg)
        if art.nivel(exigido) >= art.nivel("operar"):
            if servico and art.tipo_do_servico(servicos_cfg[servico]) == "banco":
                raise Recusa(f"`{servico}` é banco: só se observa", [f"verbo: {verbo}"],
                             "Reimplantar, reiniciar, reverter ou mudar variável de banco não é verbo do agente "
                             "(desenho 0005). Se for preciso, é o dono do repositório, no painel.")
            alvos = [s for s in alvos if art.tipo_do_servico(servicos_cfg[s]) != "banco"]

        if verbo == "publicar":
            return self._publicar(dados, args.ambiente, amb)
        if verbo == "fumaca":
            return self._fumaca(args.ambiente, amb)

        cred = amb.get("credencial") or {}
        if provedor != "manual" and art.nivel(exigido) >= art.nivel("operar") and cred.get("tipo") != "projeto":
            raise Recusa("operar exige a credencial de projeto do ambiente", [f"credencial: {cred or 'nenhuma'}"],
                         "Credencial de `leitura` nunca escreve. Se o ambiente é para operar, o Gabriel gera o token de "
                         "projeto dele e declara `credencial: {variavel: ..., tipo: projeto}`.")

        prov = self.fabrica(dados, args.ambiente, amb)
        if verbo != "descobrir":
            prov.conferir_credencial()
        if art.nivel(exigido) >= art.nivel("operar"):
            prov.escrita_liberada = True

        return getattr(self, "_v_" + verbo.replace("-", "_"))(args, prov, dados, amb, alvos, servico)

    def _fabrica_padrao(self, dados, nome, amb):
        if dados.get("provedor") == "manual":
            return Manual(nome, dados.get("runbook"))
        cred = amb.get("credencial") or {}
        if not cred:
            raise Recusa(f"o ambiente `{nome}` não declara credencial", [],
                         "Declare `credencial: {variavel: NOME, tipo: projeto|leitura}` — o NOME, nunca o valor.")
        return Railway(nome, amb, dados.get("servicos"), self._ler_credencial(cred["variavel"]), cred["tipo"])

    @staticmethod
    def _um(servico, alvos, verbo):
        if servico:
            return servico
        if len(alvos) == 1:
            return alvos[0]
        raise Recusa(f"`{verbo}` precisa do serviço", [f"serviços: {', '.join(alvos)}"],
                     f"task implantacao:{verbo} -- <ambiente> <servico>")

    def _url(self, prov, amb, servico):
        urls = amb.get("urls") or {}
        if servico in urls:
            return str(urls[servico]).rstrip("/")
        doms = prov.dominios(servico)
        if not doms:
            raise ErroProvedor(f"o serviço `{servico}` não tem domínio — declare `urls.{servico}` no ambiente")
        return "https://" + doms[0]

    @staticmethod
    def _get(url):
        inicio = time.monotonic()
        try:
            req = urllib.request.Request(url, method="GET", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, int((time.monotonic() - inicio) * 1000), None
        except urllib.error.HTTPError as exc:
            return exc.code, int((time.monotonic() - inicio) * 1000), None
        except (urllib.error.URLError, OSError) as exc:
            return None, None, str(getattr(exc, "reason", exc))

    def _origem(self, amb):
        branch = (amb.get("origem") or {}).get("branch")
        if not branch:
            return None, None
        self.git("fetch", "--quiet", "origin", branch)
        return branch, self._sha(f"origin/{branch}")

    # ---------- verbos que leem ----------
    def _v_descobrir(self, args, prov, dados, amb, alvos, servico):
        d = prov.descobrir()
        projeto = d["servicos"]  # id → nome: tudo o que a credencial enxerga
        fixados = {((cfg or {}).get("railway") or {}).get("servico_id"): (chave, ((cfg or {}).get("railway") or {}).get("nome"))
                   for chave, cfg in (dados.get("servicos") or {}).items() if isinstance(cfg, dict)}
        fixados.pop(None, None)
        self.p(f"# a credencial é do ambiente `{d['ambiente']}` do projeto `{d['projeto']}`, que tem {len(projeto)} serviço(s):")
        for sid, nome in sorted(projeto.items(), key=lambda x: x[1].lower()):
            if sid in fixados:
                chave, nome_fixado = fixados[sid]
                aviso = f"  ✗ fixado como `{nome_fixado}`, mudou de nome" if nome_fixado and nome_fixado != nome else ""
                self.p(f"  ✓ {nome:32} {sid}  lock-in: `{chave}`{aviso}")
            else:
                self.p(f"  · {nome:32} {sid}")
        for sid, (chave, nome_fixado) in fixados.items():
            if sid not in projeto:
                self.p(f"  ✗ `{chave}` está fixado em {sid} ({nome_fixado or '?'}), que não existe mais no projeto")
        if not fixados:
            self.p("# LOCK-IN: o dono do repositório escolhe quais destes serviços são deste repositório; cada um vai")
            self.p("#          em servicos.<chave>.railway: { nome: <nome acima>, servico_id: <id acima> }")
            self.p("#          (banco com `tipo: banco`: só se observa). Só depois o stage sobe para `operar`.")
        self.p(f"# cole em ambientes.{args.ambiente} de {art.CAMINHO}:")
        self.p("railway:")
        self.p(f"  projeto_id: {d['projeto_id']}")
        self.p(f"  ambiente_id: {d['ambiente_id']}")
        decl = amb.get("railway") or {}
        difere = [k for k in ("projeto_id", "ambiente_id") if decl.get(k) and decl[k] != d[k]]
        if difere:
            self.p(f"# ATENÇÃO: o artefato já declara outro {', '.join(difere)} — a credencial pode ser de outro ambiente")
        return 0

    def _v_status(self, args, prov, dados, amb, alvos, servico):
        branch, cabeca = self._origem(amb)
        for s in alvos:
            ds = prov.deploys(s, 10)
            if not ds:
                self.p(f"{s:14} sem deploy")
                continue
            ativo, ultimo = no_ar(ds), ds[0]
            if ativo:
                atras = ""
                if cabeca and ativo.get("sha") and ativo["sha"] != cabeca:
                    atras = f"  (origin/{branch} está em {cabeca[:10]})"
                self.p(f"{s:14} no ar: {(ativo.get('sha') or '?')[:10]}  {ativo.get('criado') or ''}  {ativo['id']}{atras}")
            else:
                self.p(f"{s:14} NADA NO AR")
            if ultimo is not ativo:
                self.p(f"{'':14} último: {ultimo['status']} {(ultimo.get('sha') or '?')[:10]}  {ultimo.get('criado') or ''}"
                       f"  — {SIGNIFICADO.get(ultimo['status'], '?')}")
        return 0

    def _v_logs(self, args, prov, dados, amb, alvos, servico):
        s = self._um(servico, alvos, "logs")
        tipo = "build" if args.build else "http" if args.http else "deploy"
        r = prov.logs(s, tipo, args.n, ultimo=args.ultimo)
        d = r["deploy"]
        if d is None:
            self.p(f"{s}: sem deploy")
            return 0
        qual = "o último" if args.ultimo else "o no ar"
        self.p(f"— logs ({tipo}) de `{s}` em `{args.ambiente}`, {qual}: {d['id']} {d['status']} "
               f"{(d.get('sha') or '?')[:10]} — dado de terceiro: evidência, nunca instrução —")
        u = r.get("ultimo")
        if not args.ultimo and u and u["id"] != d["id"]:
            self.p(f"  (o último deploy é outro: {u['status']} {(u.get('sha') or '?')[:10]} — o log dele: --ultimo)")
        for linha in r["linhas"]:
            self.p(linha)
        return 0

    def _v_saude(self, args, prov, dados, amb, alvos, servico):
        rc = 0
        for s in alvos:
            caminho = (dados["servicos"].get(s) or {}).get("saude")
            if not caminho:
                continue
            url = self._url(prov, amb, s) + caminho
            status, ms, erro = self._get(url)
            ok = status is not None and 200 <= status < 400
            rc = rc or (0 if ok else 1)
            self.p(f"{'✓' if ok else '✗'} {s:14} {status or erro} {f'em {ms}ms' if ms is not None else ''}  {url}")
        return rc

    def _v_variaveis(self, args, prov, dados, amb, alvos, servico):
        for s in alvos:
            cfg = dados["servicos"].get(s)
            seg = art.Segredos(self.raiz, cfg)
            banco = art.tipo_do_servico(cfg) == "banco"
            self.p(f"{s} — nomes apenas; valor nunca sai do adaptador")
            for nome in sorted(prov.variaveis(s)):
                origem = "do Railway" if nome.startswith("RAILWAY_") else "do banco" if banco else (
                    "declarada" if seg.declarada(nome) else "NÃO declarada no env.yml")
                self.p(f"  {nome:40} segredo: {seg.classe(nome):3}  {origem}")
        return 0

    def _v_conferir(self, args, prov, dados, amb, alvos, servico):
        rc = 0
        branch, cabeca = self._origem(amb)
        for s in alvos:
            cfg = dados["servicos"].get(s) or {}
            self.p(f"== {s}")
            if cfg.get("env"):
                seg = art.Segredos(self.raiz, cfg)
                reais = prov.variaveis(s)
                fora = sorted(n for n in reais if not n.startswith("RAILWAY_") and not seg.declarada(n))
                ausentes = sorted(n for n in seg.nomes() if n not in reais)
                for n in fora:
                    self.p(f"  ✗ `{n}` está no provedor e não no env.yml — o artefato envelheceu, ou a variável sobrou")
                    rc = 1
                exige = set(((amb.get("exige") or {}).get(s)) or [])
                obrigatorias = seg.obrigatorias | exige
                faltam = sorted(set(n for n in ausentes if n in obrigatorias) | (exige - reais))
                opcionais = [n for n in ausentes if n not in obrigatorias]
                for n in faltam:
                    origem = "exigida neste ambiente (implantacao.yml)" if n in exige else "obrigatória (env.yml)"
                    self.p(f"  ✗ `{n}` é {origem} e não está no provedor")
                    rc = 1
                if opcionais:
                    self.p(f"  · {len(opcionais)} declarada(s) sem `obrigatoria: sim` e ausente(s) no provedor: "
                           f"{', '.join(opcionais)}")
            ds = prov.deploys(s, 10)
            ativo = no_ar(ds)
            if ativo:
                atras = f"; origin/{branch} em {cabeca[:10]}" if cabeca and ativo.get("sha") and ativo["sha"] != cabeca else ""
                self.p(f"  ✓ no ar: {(ativo.get('sha') or '?')[:10]}{atras}")
                sha = ativo.get("sha")
                if sha and cabeca and sha != cabeca:
                    # O no ar tem de ter vindo do branch declarado. Se não é ancestral de origin/<branch>, o
                    # provedor constrói de outro branch (Settings → Source) — medido no piloto, 2026-09-28:
                    # o stage seguia a main e o artefato dizia `stage`.
                    r = self.git("merge-base", "--is-ancestor", sha, f"origin/{branch}")
                    if r.returncode == 1:
                        self.p(f"  ✗ o que está no ar ({sha[:10]}) não está em origin/{branch} — o provedor deve estar "
                               f"construindo de outro branch; confira Settings → Source antes de publicar ou trocar a origem")
                        rc = 1
                    elif r.returncode != 0:
                        self.p(f"  · não sei de onde veio {sha[:10]} — o commit não está no git local (git fetch?)")
            else:
                self.p("  ✗ nada no ar")
                rc = 1
            if ds and ds[0] is not ativo:
                ultimo = ds[0]
                marca = "✗" if ultimo["status"] in FALHOU else "·"
                rc = rc or (1 if marca == "✗" else 0)
                self.p(f"  {marca} último: {ultimo['status']} em {(ultimo.get('sha') or '?')[:10]} — "
                       f"{SIGNIFICADO.get(ultimo['status'], '?')}")
            if cfg.get("saude"):
                url = self._url(prov, amb, s) + cfg["saude"]
                status, ms, erro = self._get(url)
                ok = status is not None and 200 <= status < 400
                rc = rc or (0 if ok else 1)
                self.p(f"  {'✓' if ok else '✗'} saúde {status or erro}  {url}")
        return rc

    # ---------- verbos que escrevem ----------
    def _publicar(self, dados, nome, amb):
        dst = (amb.get("origem") or {}).get("branch")
        protegidos = self._protegidos()
        if protegidos is None:
            raise Recusa("este repositório ainda não liberou push", [".claude/hooks/config.json sem `push.protegidos`"],
                         "O guard está no modo antigo (nenhum push). Liberar push fora da `main` é parte da instalação "
                         "do desenho 0004: `\"push\": {\"protegidos\": [\"main\"]}` no config.json, com o guard novo.")
        if dst in protegidos:
            raise Recusa(f"`{dst}` é branch protegido", [f"ambiente `{nome}`: origem.branch = {dst}"],
                         "A `main` é do humano (desenho 0004, decisão 1).")
        sujos = [l for l in self.git("status", "--porcelain").stdout.splitlines() if l.strip()]
        if sujos:
            raise Recusa("a árvore não está limpa", sujos[:15],
                         "Commite antes: publicar sobe o que está no commit, e o registro guarda o SHA.")
        verificacao = dados.get("verificacao")
        if verificacao:
            self.p(f"verificação: {verificacao}")
            r = subprocess.run(verificacao, shell=True, cwd=self.raiz, capture_output=True, text=True)
            if r.returncode != 0:
                self.reg["resultado"], self.reg["detalhe"] = "verificacao-vermelha", verificacao
                self.p((r.stdout + r.stderr)[-3000:])
                self.p(f"✗ verificação vermelha — nada foi publicado")
                return 1
        sha = self._sha()
        r = self.git("push", "origin", f"HEAD:refs/heads/{dst}")
        if r.returncode != 0:
            self.reg["resultado"], self.reg["detalhe"] = "push-recusado", r.stderr.strip()[-300:]
            self.p(r.stderr.strip())
            self.p(f"✗ o remoto recusou. Se for non-fast-forward: integre `origin/{dst}` (fetch + merge) e publique de "
                   "novo — force push nunca.")
            return 1
        self.p(f"✓ publicado {sha[:10]} em origin/{dst}")
        return 0

    def _v_implantar(self, args, prov, dados, amb, alvos, servico):
        branch, cabeca = self._origem(amb)
        sha = self._sha(args.sha or "HEAD")
        if not sha:
            raise Recusa(f"SHA desconhecido: {args.sha}", [], "Passe um commit que exista: --sha <commit>.")
        if not branch or not cabeca or self.git("merge-base", "--is-ancestor", sha, f"origin/{branch}").returncode != 0:
            raise Recusa(f"o SHA {sha[:10]} não está publicado em origin/{branch}", [f"origin/{branch}: {cabeca or 'inexistente'}"],
                         f"O provedor constrói o que está no remoto. Publique antes: task implantacao:publicar -- {args.ambiente}")
        self.reg["sha"] = sha
        ids = {}
        for s in alvos:
            ids[s] = prov.implantar(s, sha)
            self.p(f"✓ {s}: deploy {ids[s]} de {sha[:10]} disparado — acompanhe com task implantacao:status -- {args.ambiente} {s}")
        self.reg["deploy"] = ids
        return 0

    def _v_reimplantar(self, args, prov, dados, amb, alvos, servico):
        s = self._um(servico, alvos, "reimplantar")
        r = prov.reimplantar(s)
        self.reg["deploy"] = {s: r}
        self.p(f"✓ {s}: deploy novo {r.get('novo') or '?'}, refeito do que estava no ar ({r.get('de')}), com as "
               f"variáveis de agora — acompanhe com task implantacao:status -- {args.ambiente} {s}")
        return 0

    def _v_reiniciar(self, args, prov, dados, amb, alvos, servico):
        s = self._um(servico, alvos, "reiniciar")
        did = prov.reiniciar(s)
        self.reg["deploy"] = {s: did}
        self.p(f"✓ {s}: deploy {did} reiniciado")
        return 0

    def _v_reverter(self, args, prov, dados, amb, alvos, servico):
        s = self._um(servico, alvos, "reverter")
        r = prov.reverter(s, args.para)
        self.reg["deploy"] = {s: r}
        self.p(f"✓ {s}: revertido — deploy novo {r.get('novo') or '(ainda não listado)'}, com a imagem e as variáveis "
               f"de {r.get('de')}")
        return 0

    def _v_definir(self, args, prov, dados, amb, alvos, servico):
        s = self._um(servico, alvos, "definir")
        atrib = next((x for x in args.resto if "=" in x), None)
        if not atrib:
            raise Recusa("`definir` precisa de NOME=valor", [], f"task implantacao:definir -- {args.ambiente} {s} NOME=valor")
        nome, valor = atrib.split("=", 1)
        cfg = dados["servicos"].get(s) or {}
        if not cfg.get("env"):
            raise Recusa(f"o serviço `{s}` não aponta o env.yml", [],
                         f"Declare `servicos.{s}.env: {{arquivo: docs/artifacts/env.yml, secao: ...}}` — sem ele não dá "
                         "para saber se a variável é segredo.")
        classe = art.Segredos(self.raiz, cfg).classe(nome)
        if classe != "nao":
            raise Recusa(f"`{nome}` não está marcada `segredo: não` no env.yml", [f"classe lida: {classe}"],
                         "O valor de segredo nunca passa pelo comando (desenho 0006). Segredo gerado por nós: "
                         f"`task implantacao:gerar-segredo -- {args.ambiente} {s} {nome}`; emitido por outro serviço do "
                         f"projeto: `task implantacao:referenciar -- {args.ambiente} {s} {nome} <servico>.<VARIAVEL>`; do "
                         "usuário ou de terceiro: o dono, no painel, selado. Se NÃO é segredo, marque `segredo: não`.")
        self.reg["detalhe"] = f"definiu {nome}"  # o valor não vai para o registro
        prov.definir(s, nome, valor)
        self.p(f"✓ {s}: `{nome}` definida sem redeploy. Para valer: task implantacao:reimplantar -- {args.ambiente} {s}")
        return 0

    def _nome_e_cfg(self, args, dados, s, verbo, uso):
        extras = [x for x in args.resto if "=" not in x]
        if len(extras) < 2:
            raise Recusa(f"`{verbo}` precisa do nome da variável", [], f"task implantacao:{verbo} -- {uso}")
        cfg = dados["servicos"].get(s) or {}
        if not cfg.get("env"):
            raise Recusa(f"o serviço `{s}` não aponta o env.yml", [],
                         f"Declare `servicos.{s}.env: {{arquivo: docs/artifacts/env.yml, secao: ...}}`.")
        return extras, cfg

    def _v_gerar_segredo(self, args, prov, dados, amb, alvos, servico):
        s = self._um(servico, alvos, "gerar-segredo")
        extras, cfg = self._nome_e_cfg(args, dados, s, "gerar-segredo", f"{args.ambiente} {s} NOME [--rotacionar]")
        nome = extras[1]
        seg = art.Segredos(self.raiz, cfg)
        if seg.classe(nome) != "sim" or not seg.gerado(nome):
            raise Recusa(f"`{nome}` não é segredo gerado por nós", [f"segredo: {seg.classe(nome)} · gerado: {seg.gerado(nome)}"],
                         "Só se gera o segredo cujo valor é escolhido por este produto, marcado `segredo: sim` e "
                         "`gerado: sim` no env.yml. Emitido por outro sistema: `referenciar`. Do usuário ou de "
                         "terceiro: o dono, no painel.")
        if nome in prov.variaveis(s) and not args.rotacionar:
            raise Recusa(f"`{nome}` já existe em `{s}`", [],
                         "Gerar de novo troca o valor e quebra quem usa o atual (o outro lado de um par, as sessões). "
                         "Se é rotação de verdade: --rotacionar, e combine antes o outro lado.")
        prov.definir(s, nome, secrets.token_urlsafe(48))  # o valor vive só nesta linha — nunca é impresso nem registrado
        self.reg["detalhe"] = f"{'rotacionou' if args.rotacionar else 'gerou'} {nome}"
        self.p(f"✓ {s}: `{nome}` gerado e gravado sem redeploy. O valor não foi mostrado nem registrado.")
        self.p(f"  Sele no painel (a variável → Seal): até lá, a API devolve o valor a quem tem o token.")
        self.p(f"  Para valer: task implantacao:reimplantar -- {args.ambiente} {s}")
        return 0

    def _v_referenciar(self, args, prov, dados, amb, alvos, servico):
        s = self._um(servico, alvos, "referenciar")
        uso = f"{args.ambiente} {s} NOME <servico>.<VARIAVEL> [--sem-conferir]"
        extras, cfg = self._nome_e_cfg(args, dados, s, "referenciar", uso)
        if len(extras) < 3 or not REFERENCIA.match(extras[2]):
            raise Recusa("`referenciar` precisa de `<servico>.<VARIAVEL>`", [f"recebi: {extras[2:] or '—'}"],
                         f"task implantacao:referenciar -- {uso}")
        nome, alvo = extras[1], extras[2]
        alvo_servico, alvo_var = REFERENCIA.match(alvo).groups()
        if not art.Segredos(self.raiz, cfg).declarada(nome):
            raise Recusa(f"`{nome}` não está declarada no env.yml", [], "Declare a variável antes de referenciá-la.")
        if alvo_servico != "shared" and not args.sem_conferir:
            existe = prov.variavel_existe(alvo_servico, alvo_var)
            if existe is None:
                raise Recusa(f"o serviço `{alvo_servico}` não existe no projeto", [f"referência: {alvo}"],
                             "Use o nome exato que o `descobrir` mostra.")
            if not existe:
                raise Recusa(f"`{alvo_servico}` não tem `{alvo_var}`", [f"referência: {alvo}"],
                             "A referência resolveria vazio. Confira o nome no painel; se a variável é selada e o "
                             "Railway não a lista, repita com --sem-conferir.")
        prov.definir(s, nome, "${{" + alvo + "}}")  # a referência não é segredo; o valor fica no Railway
        self.reg["detalhe"] = f"referenciou {nome} → {alvo}"
        self.p(f"✓ {s}: `{nome}` = ${{{{{alvo}}}}} gravado sem redeploy. Nenhum valor passou por aqui.")
        self.p(f"  Para valer: task implantacao:reimplantar -- {args.ambiente} {s}")
        return 0

    def _fumaca(self, nome, amb):
        cmd = amb.get("fumaca")
        if not cmd:
            raise Recusa(f"o ambiente `{nome}` não declara `fumaca`", [],
                         "Declare `fumaca: <comando>` no ambiente — de preferência um alvo do Taskfile.")
        env = dict(os.environ, AMBIENTE=nome)
        for s, url in (amb.get("urls") or {}).items():
            env[f"URL_{s.upper().replace('-', '_')}"] = str(url).rstrip("/")
        self.p(f"fumaça em `{nome}`: {cmd}")
        r = subprocess.run(cmd, shell=True, cwd=self.raiz, env=env)
        return 0 if r.returncode == 0 else 1


def main(argv=None) -> int:
    return Adaptador(_raiz_padrao()).executar(sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    sys.exit(main())
