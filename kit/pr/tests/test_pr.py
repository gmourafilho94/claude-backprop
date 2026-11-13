"""A suíte do kit/pr (desenho 0009, «Como verificar»). Sem rede, sem `gh`, sem `claude`."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT))

import disparar  # noqa: E402
import pr_estado  # noqa: E402
import pr_threads  # noqa: E402
import preflight_pr  # noqa: E402
from _gh import ErroGh, GitHub  # noqa: E402

USUARIO, REVISOR = "autor", "revisor"


class GhFalso(GitHub):
    """Responde do que foi gravado e registra o que seria escrito."""

    def __init__(self, paginas=None, prs=None, pr=None):
        self._repo, self._login = "org/repo", USUARIO
        self.paginas = paginas or []
        self.prs = prs or []
        self.pr = pr or {}
        self.escritas: list[tuple] = []
        self.consultas = 0

    def graphql(self, consulta, variaveis):
        if consulta.strip().startswith("mutation"):
            self.escritas.append(("fechar", variaveis["id"]))
            return {}
        pagina = self.paginas[self.consultas]
        self.consultas += 1
        return pagina

    def api(self, caminho, metodo="GET", campos=None):
        self.escritas.append((metodo, caminho, (campos or {}).get("body")))
        return {}

    def pr_view(self, n, campos):
        return dict(self.pr, number=n)

    def pr_list(self, campos):
        return self.prs

    def git(self, *args, aceitar=(0,)):
        self.escritas.append(("git",) + args)
        return ""


class ExecutorFalso:
    """O `gh.ex` dos comandos locais de git; devolve a saída gravada para o primeiro argumento que casar."""

    def __init__(self, saidas=None, falha_em=None):
        self.saidas = saidas or {}
        self.falha_em = falha_em
        self.chamadas: list[tuple] = []

    def rodar(self, args, cwd=None, **_):
        self.chamadas.append((tuple(args), cwd))
        if self.falha_em and self.falha_em in args:
            raise ErroGh("saída 1")
        for chave, saida in self.saidas.items():
            if chave in args:
                return saida
        return ""


class GhQueFalha(GhFalso):
    """Falha na escrita de número `na` (1-based), contando respostas e fechamentos."""

    def __init__(self, na, **kw):
        super().__init__(**kw)
        self.na, self.n_escritas = na, 0

    def _talvez_falhe(self):
        self.n_escritas += 1
        if self.n_escritas == self.na:
            raise ErroGh("HTTP 502")

    def graphql(self, consulta, variaveis):
        if consulta.strip().startswith("mutation"):
            self._talvez_falhe()
        return super().graphql(consulta, variaveis)

    def api(self, caminho, metodo="GET", campos=None):
        if metodo == "POST":
            self._talvez_falhe()
        return super().api(caminho, metodo, campos)


def thread(i, abriu, resolvida, ultimo=None, em="2026-10-16T19:15:38Z"):
    no = lambda autor: {"nodes": [{"databaseId": 1000 + i, "author": {"login": autor},  # noqa: E731
                                   "createdAt": em, "body": f"comentário {i}"}]}
    return {"id": f"PRRT_{i}", "isResolved": resolvida, "isOutdated": False, "path": "docs/adr.md",
            "line": i, "originalLine": i, "abertura": no(abriu), "ultima": no(ultimo or abriu)}


def pagina(nodes, proxima=None):
    return {"repository": {"pullRequest": {"reviewThreads": {
        "pageInfo": {"hasNextPage": proxima is not None, "endCursor": proxima}, "nodes": nodes}}}}


class Threads(unittest.TestCase):
    def test_pagina_ate_o_fim(self):
        # o caso da rodada 5 do lucida #196: 114 threads, as 12 abertas na segunda página
        p1 = [thread(i, REVISOR, True, USUARIO) for i in range(100)]
        p2 = [thread(100 + i, REVISOR, True, USUARIO) for i in range(2)] + \
             [thread(102 + i, REVISOR, False) for i in range(12)]
        gh = GhFalso(paginas=[pagina(p1, "c1"), pagina(p2)])
        ts = pr_threads.listar(gh, 196)
        self.assertEqual(len(ts), 114)
        self.assertEqual(gh.consultas, 2)
        self.assertEqual(len(pr_threads.separar(ts, USUARIO, None)["abertas"]), 12)

    def test_separa_novas_e_fechadas_sem_resposta(self):
        ts = pr_threads.listar(GhFalso(paginas=[pagina([
            thread(1, REVISOR, False, em="2026-10-16T19:15:00Z"),              # nova
            thread(2, REVISOR, False, em="2026-10-15T10:00:00Z"),              # anterior ao corte
            thread(3, REVISOR, False, USUARIO, em="2026-10-16T19:20:00Z"),     # já respondida
            thread(4, REVISOR, True, em="2026-10-16T19:15:00Z"),               # fechada sem resposta
            thread(5, USUARIO, True, em="2026-10-16T19:15:00Z"),               # do usuário, fechada
        ])]), 196)
        s = pr_threads.separar(ts, USUARIO, "2026-10-16T19:00:00Z")
        self.assertEqual([t["thread"] for t in s["novas"]], ["PRRT_1"])
        self.assertEqual([t["thread"] for t in s["fechadas_sem_resposta"]], ["PRRT_4"])

    def test_responde_todas_e_fecha_so_as_do_usuario(self):
        gh = GhFalso(paginas=[pagina([thread(1, USUARIO, False), thread(2, REVISOR, False)])])
        feito = pr_threads.responder(gh, 196, [{"thread": "PRRT_1", "corpo": "feito em x:1"},
                                               {"thread": "PRRT_2", "corpo": "feito em x:2"}])
        respostas = [e for e in gh.escritas if e[0] == "POST"]
        self.assertEqual(len(respostas), 2)
        self.assertIn("comments/1001/replies", respostas[0][1])
        self.assertEqual([e for e in gh.escritas if e[0] == "fechar"], [("fechar", "PRRT_1")])
        self.assertEqual([f["fechada"] for f in feito], [True, False])

    def test_falha_no_meio_para_e_registra_o_que_ja_foi_feito(self):
        # A1 do #267: o traceback não dizia o que já tinha sido postado
        gh = GhQueFalha(3, paginas=[pagina([thread(1, USUARIO, False), thread(2, REVISOR, False),
                                            thread(3, REVISOR, False)])])
        vistos = []
        with self.assertRaises(pr_threads.ErroResponder) as ctx:
            pr_threads.responder(gh, 196, [{"thread": f"PRRT_{i}", "corpo": f"r{i}"} for i in (1, 2, 3)],
                                 ao_registrar=vistos.append)
        # escritas: responder 1, fechar 1, responder 2 (falha)
        self.assertEqual([f["resultado"] for f in ctx.exception.feito], ["respondida", "falhou"])
        self.assertEqual(ctx.exception.feito[-1]["passo"], "responder")
        self.assertEqual(vistos, ctx.exception.feito)  # cada passo saiu na hora
        self.assertFalse(any("PRRT_3" in str(e) for e in gh.escritas))

    def test_falha_ao_fechar_diz_que_a_resposta_entrou(self):
        gh = GhQueFalha(2, paginas=[pagina([thread(1, USUARIO, False)])])
        with self.assertRaises(pr_threads.ErroResponder) as ctx:
            pr_threads.responder(gh, 196, [{"thread": "PRRT_1", "corpo": "r1"}])
        falha = ctx.exception.feito[-1]
        self.assertEqual((falha["passo"], falha["postada"]), ("fechar", True))

    def test_rodar_de_novo_nao_reposta_e_so_fecha(self):
        # a rodada anterior postou "comentário 1" e caiu antes de fechar
        gh = GhFalso(paginas=[pagina([thread(1, USUARIO, False, USUARIO)])])
        feito = pr_threads.responder(gh, 196, [{"thread": "PRRT_1", "corpo": "comentário 1"}])
        self.assertEqual([e for e in gh.escritas if e[0] == "POST"], [])
        self.assertEqual(gh.escritas, [("fechar", "PRRT_1")])
        self.assertEqual((feito[0]["resultado"], feito[0]["fechada"]), ("já respondida", True))

    def test_respostas_fora_do_formato_param_antes_de_postar(self):
        # A11 do #267
        self.assertIsNone(pr_threads.validar_respostas([{"thread": "PRRT_1", "corpo": "ok"}]))
        for ruim in ({"thread": "PRRT_1"}, [{"thread": "PRRT_1"}], [{"thread": "PRRT_1", "corpo": " "}],
                     ["PRRT_1"], [{"thread": 1, "corpo": "x"}]):
            self.assertIsNotNone(pr_threads.validar_respostas(ruim), ruim)
        with tempfile.TemporaryDirectory() as d:
            arq = Path(d) / "respostas.json"
            for conteudo in ('[{"thread": "PRRT_1", "corpo": "ok"}, {"corpo": "sem thread"}]', "não é json"):
                arq.write_text(conteudo)
                with redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(pr_threads.main(["responder", "196", str(arq)]), 2)
                self.assertIn("Nada foi postado", err.getvalue())

    def test_dry_run_nao_escreve(self):
        gh = GhFalso(paginas=[pagina([thread(1, USUARIO, False)])])
        pr_threads.responder(gh, 196, [{"thread": "PRRT_1", "corpo": "x"}], dry_run=True)
        self.assertEqual(gh.escritas, [])


class Remapear(unittest.TestCase):
    ANTES = ["a", "b", "c", "d", "e", "f"]
    DEPOIS = ["a", "novo 1", "novo 2", "b", "C reescrita", "d", "f"]

    def test_mapa(self):
        m = pr_threads.mapa_de_linhas(self.ANTES, self.DEPOIS)
        self.assertEqual(m[1], 1)   # igual
        self.assertEqual(m[2], 4)   # igual, deslocada pela inserção
        self.assertEqual(m[3], 5)   # reescrita → começo do trecho novo
        self.assertEqual(m[4], 6)
        self.assertEqual(m[5], 7)   # apagada → a linha seguinte
        self.assertEqual(m[6], 7)

    def test_reescrita_de_varias_linhas_vai_linha_a_linha(self):
        # A10 do #267: trecho de 3 linhas reescrito em 2; a k-ésima vai para a k-ésima, a sobra para a última
        m = pr_threads.mapa_de_linhas(["a", "x1", "x2", "x3", "z"], ["a", "y1", "y2", "z"])
        self.assertEqual([m[2], m[3], m[4], m[5]], [2, 3, 3, 4])

    def test_texto(self):
        m = pr_threads.mapa_de_linhas(self.ANTES, self.DEPOIS)
        t = "veja l.2-4 e adr.md:6; outro.ts:2 fica"
        self.assertEqual(pr_threads.remapear_texto(t, m, "docs/adr.md"), "veja l.4-6 e adr.md:7; outro.ts:2 fica")


class Preflight(unittest.TestCase):
    LIMPO = {"number": 7, "baseRefName": "staging", "mergeable": "MERGEABLE", "labels": [],
             "body": "Muda a regra X porque Y. " * 5, "additions": 10, "deletions": 2, "changedFiles": 1,
             "statusCheckRollup": [{"name": "ci", "status": "COMPLETED", "conclusion": "SUCCESS"}],
             "headRefOid": "abc", "isDraft": False, "files": [{"path": "src/a.ts"}]}
    CFG = {"base": "staging", "rotulos_proibidos": ["agent"], "portas": [27018], "ci_ignora": ["*.md"]}

    def estados(self, pr, ocupada=False, dc=""):
        itens = preflight_pr.checar(pr, self.CFG, "org/repo", "main", dc, sonda_porta=lambda p: ocupada)
        return {i["checagem"]: i["estado"] for i in itens}

    def test_limpo(self):
        self.assertEqual(set(self.estados(self.LIMPO).values()), {"OK"})

    def test_base_errada(self):
        e = self.estados(dict(self.LIMPO, baseRefName="main"))
        self.assertEqual(e["base"], "AÇÃO")

    def test_sem_check_depois_de_trocar_a_base(self):
        self.assertEqual(self.estados(dict(self.LIMPO, statusCheckRollup=[]))["ci"], "AÇÃO")

    def test_sem_check_em_pr_so_de_docs_esta_certo(self):
        pr = dict(self.LIMPO, statusCheckRollup=[], files=[{"path": "docs/adr/0013.md"}, {"path": "README.md"}])
        e = self.estados(pr, ocupada=True)
        self.assertEqual((e["ci"], e["porta 27018"]), ("OK", "OK"))

    def test_sem_base_no_config_nao_propoe_troca(self):
        # o caso real do lucida #196: a padrão do repositório é a `main`, e o PR mira a `staging`
        itens = preflight_pr.checar(self.LIMPO, {}, "org/repo", "main", "", sonda_porta=lambda p: False)
        base = next(i for i in itens if i["checagem"] == "base")
        self.assertEqual((base["estado"], base["comando"]), ("AÇÃO", None))

    def test_conflito(self):
        self.assertEqual(self.estados(dict(self.LIMPO, mergeable="CONFLICTING"))["conflito"], "AÇÃO")

    def test_porta_ocupada(self):
        self.assertEqual(self.estados(self.LIMPO, ocupada=True)["porta 27018"], "AÇÃO")

    def test_rotulo_proibido_e_ci_vermelho(self):
        e = self.estados(dict(self.LIMPO, labels=[{"name": "agent"}], statusCheckRollup=[
            {"name": "ci", "status": "COMPLETED", "conclusion": "FAILURE"}]))
        self.assertEqual((e["rotulos"], e["ci"]), ("FALHA", "FALHA"))

    def test_descricao_curta_e_diff_check(self):
        e = self.estados(dict(self.LIMPO, body="ajustes"), dc="a.md:3: trailing whitespace.")
        self.assertEqual((e["descricao"], e["diff_check"]), ("AÇÃO", "AÇÃO"))


class Estado(unittest.TestCase):
    def pr(self, n=1, autor=USUARIO, head="h1", revisoes=0, ci="SUCCESS", mergeable="MERGEABLE",
           decisao="", revisores=()):
        reviews = [{"author": {"login": REVISOR}}] * revisoes + [{"author": {"login": r}} for r in revisores]
        return {"number": n, "title": f"PR {n}", "author": {"login": autor}, "headRefOid": head,
                "baseRefName": "staging", "mergeable": mergeable, "reviewDecision": decisao,
                "statusCheckRollup": [{"name": "ci", "conclusion": ci}], "reviews": reviews,
                "reviewRequests": [], "isDraft": False}

    def rodar(self, antes, agora):
        anterior, _ = pr_estado.ler(GhFalso(prs=antes), {})
        _, evs = pr_estado.ler(GhFalso(prs=agora), anterior)
        return [(e["pr"], e["evento"], e["acao"]) for e in evs]

    def test_rascunho_aprovado_so_avisa_quando_fica_pronto(self):
        # A8 do #267: o PUT .../merge devolve 405 em rascunho
        rascunho = dict(self.pr(decisao="APPROVED"), isDraft=True)
        self.assertEqual(self.rodar([self.pr()], [rascunho]), [])
        self.assertEqual(self.rodar([rascunho], [self.pr(decisao="APPROVED")]),
                         [(1, "aprovado", "avisar_merge")])

    def test_primeira_leitura_sem_evento(self):
        self.assertEqual(pr_estado.ler(GhFalso(prs=[self.pr(revisoes=3)]), {})[1], [])

    def test_revisao_nova_dispara_resolve(self):
        self.assertEqual(self.rodar([self.pr()], [self.pr(revisoes=1)]), [(1, "revisao_nova", "resolve")])

    def test_ci_vermelho_e_conflito_disparam_preflight(self):
        evs = self.rodar([self.pr()], [self.pr(ci="FAILURE", mergeable="CONFLICTING")])
        self.assertEqual(evs, [(1, "ci_vermelho", "preflight"), (1, "conflito", "preflight")])

    def test_aprovado_avisa_merge(self):
        self.assertEqual(self.rodar([self.pr()], [self.pr(decisao="APPROVED")]),
                         [(1, "aprovado", "avisar_merge")])

    def test_pr_de_outro_so_sugere_check(self):
        antes = [self.pr(2, REVISOR, "h1", revisores=[USUARIO])]
        agora = [self.pr(2, REVISOR, "h2", revisores=[USUARIO], revisoes=1)]
        self.assertEqual(self.rodar(antes, agora), [(2, "commit_novo", "sugerir_check")])

    def test_pr_de_outro_que_nao_revisei_fica_fora(self):
        self.assertEqual(self.rodar([self.pr(3, "terceiro")], [self.pr(3, "terceiro", "h2")]), [])


class Disparo(unittest.TestCase):
    def setUp(self):
        import os
        self._cache = tempfile.TemporaryDirectory()
        self._xdg = os.environ.get("XDG_CACHE_HOME")
        os.environ["XDG_CACHE_HOME"] = self._cache.name

    def tearDown(self):
        import os
        if self._xdg is None:
            os.environ.pop("XDG_CACHE_HOME", None)
        else:
            os.environ["XDG_CACHE_HOME"] = self._xdg
        self._cache.cleanup()

    def test_prompts_so_recebem_o_permitido(self):
        for tipo, permitidos in disparar.PERMITIDOS.items():
            texto = (disparar.PROMPTS / f"{tipo}.md").read_text()
            self.assertEqual(disparar.marcadores(texto), permitidos, tipo)
        self.assertEqual(disparar.PERMITIDOS["preflight"], {"PR", "KIT"})
        self.assertEqual(disparar.PERMITIDOS["resolve"], {"PR", "KIT", "RELATO"})

    def test_prompt_que_pede_mais_e_recusado(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "preflight.md").write_text("PR {{PR}} e a conversa {{CONTEXTO}}")
            original = disparar.PROMPTS
            disparar.PROMPTS = Path(d)
            try:
                with self.assertRaises(ValueError):
                    disparar.montar_prompt("preflight", {"PR": "1", "KIT": "k"})
            finally:
                disparar.PROMPTS = original

    def test_modelos_por_papel(self):
        esperado = {"pr-forma": "haiku", "pr-relator": "sonnet", "pr-triador": "haiku",
                    "pr-planejador": "opus", "pr-escritor": "sonnet"}
        for nome, modelo in esperado.items():
            self.assertEqual(disparar.ler_agente(nome)["model"], modelo, nome)
        self.assertEqual(set(disparar.agentes_json("resolve")), {"pr-triador", "pr-planejador", "pr-escritor"})

    def test_push_e_respostas_so_com_o_aval(self):
        sem = disparar.ferramentas("resolve", {}, "feat/x", False)
        com = disparar.ferramentas("resolve", {}, "feat/x", True)
        self.assertFalse(any("git push" in f or "responder" in f for f in sem))
        self.assertIn("Bash(git push origin HEAD:feat/x)", com)
        self.assertFalse(any(f in ("Edit", "Write") for f in disparar.ferramentas("preflight", {}, "x", False)))

    def test_resolve_em_pr_de_outro_para_no_primeiro_passo(self):
        gh = GhFalso(pr={"author": {"login": REVISOR}, "state": "OPEN", "headRefName": "x",
                         "headRefOid": "h", "baseRefName": "staging"})
        with tempfile.TemporaryDirectory() as d, redirect_stderr(io.StringIO()) as err:
            codigo = disparar.main(["resolve", "9", "--executar"], gh=gh, raiz=Path(d))
        self.assertEqual(codigo, 3)
        self.assertIn("/review-pr", err.getvalue())
        self.assertEqual(gh.escritas, [])  # nem worktree, nem lock

    def test_lock_de_revisao_em_curso_recusa(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d) / "repo"
            (raiz / ".claude" / "reviews").mkdir(parents=True)
            wt = Path(d) / "repo-review-pr-9"
            wt.mkdir()
            (raiz / ".claude" / "reviews" / "pr-9.lock").write_text(f"session: /tmp/outra\nworktree: {wt}\n")
            with self.assertRaises(disparar.Recusa):
                disparar.conferir_lock(raiz, 9, wt)

    def test_comando_sem_executar_so_imprime(self):
        gh = GhFalso(pr={"author": {"login": USUARIO}, "state": "OPEN", "headRefName": "x",
                         "headRefOid": "h", "baseRefName": "staging"})
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()) as out:
            codigo = disparar.main(["resolve", "9"], gh=gh, raiz=Path(d) / "repo")
        self.assertEqual(codigo, 0)
        self.assertIn("claude -p", out.getvalue())
        self.assertIn("--model sonnet", out.getvalue())
        self.assertEqual(gh.escritas, [])

    def _fechar(self, argv, rev_list):
        gh = GhFalso()
        gh.ex = ExecutorFalso({"rev-list": rev_list})
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d) / "repo"
            raiz.mkdir()
            disparar.caminho_worktree(raiz, "resolve", 9).mkdir()
            with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
                codigo = disparar.main(argv, gh=gh, raiz=raiz)
        removeu = any(e[:3] == ("git", "worktree", "remove") for e in gh.escritas)
        return codigo, removeu, err.getvalue()

    def test_fechar_recusa_commit_que_nao_subiu(self):
        # A2 do #267: o worktree é destacado, e o remove deixava o commit só como objeto solto
        codigo, removeu, err = self._fechar(["fechar", "9"], "abc123def456\n")
        self.assertEqual(codigo, 3)
        self.assertFalse(removeu)
        self.assertIn("abc123def", err)
        self.assertIn("--descartar", err)

    def test_fechar_sem_commit_solto_remove(self):
        self.assertEqual(self._fechar(["fechar", "9"], "")[:2], (0, True))

    def test_fechar_descartar_remove_mesmo_com_commit_solto(self):
        self.assertEqual(self._fechar(["fechar", "9", "--descartar"], "abc123\n")[:2], (0, True))

    CFG = {"instalacao": "pnpm install --frozen-lockfile"}
    PR = {"headRefOid": "h1"}

    def _preparar(self, ex):
        gh = GhFalso()
        gh.ex = ex
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d) / "repo"
            raiz.mkdir()
            wt = disparar.preparar_worktree(gh, "resolve", 9, self.PR, raiz, self.CFG)
            return gh, wt

    def test_worktree_novo_do_resolve_e_instalado(self):
        # A7 do #267: sem node_modules, o `task check` da sessão morria no typecheck
        ex = ExecutorFalso()
        gh, wt = self._preparar(ex)
        self.assertIn((("pnpm", "install", "--frozen-lockfile"), str(wt)), ex.chamadas)
        self.assertIn(("git", "worktree", "add", "--detach", str(wt), "h1"), gh.escritas)
        fs = disparar.ferramentas("resolve", dict(self.CFG, verificacao="task check"), "feat/x", False)
        self.assertIn("Bash(pnpm install --frozen-lockfile)", fs)
        self.assertNotIn("Bash(pnpm install --frozen-lockfile)", disparar.ferramentas("preflight", self.CFG, "x", False))

    def test_instalacao_que_falha_recusa_o_disparo(self):
        with self.assertRaises(disparar.Recusa):
            self._preparar(ExecutorFalso(falha_em="install"))

    def test_sem_instalacao_no_config_nao_instala(self):
        gh = GhFalso()
        gh.ex = ExecutorFalso()
        with tempfile.TemporaryDirectory() as d:
            disparar.preparar_worktree(gh, "resolve", 9, self.PR, Path(d), {})
        self.assertEqual(gh.ex.chamadas, [])

    def _retomar(self, estado):
        gh = GhFalso(pr={"author": {"login": USUARIO}, "state": "OPEN", "headRefName": "x",
                         "headRefOid": "h", "baseRefName": "staging"})
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d) / "repo"
            (raiz / ".claude" / "reviews").mkdir(parents=True)
            (Path(d) / "msg.md").write_text("push autorizado")
            if estado is not None:
                (raiz / ".claude" / "reviews" / "pr-9-resolve.json").write_text(json.dumps(estado))
            with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
                codigo = disparar.main(["retomar", "9", str(Path(d) / "msg.md")], gh=gh, raiz=raiz)
        return codigo, err.getvalue()

    def test_retomar_sem_rodada_anterior_recusa(self):
        # A9 do #267
        codigo, err = self._retomar(None)
        self.assertEqual(codigo, 3)
        self.assertIn("comece com `resolve`", err)

    def test_retomar_depois_do_fechar_recusa(self):
        codigo, err = self._retomar({"session_id": "s", "worktree": "/nao/existe/repo-resolve-pr-9"})
        self.assertEqual(codigo, 3)
        self.assertIn("não existe mais", err)


class Permissoes(unittest.TestCase):
    """A3 do #267: o que sai da máquina (push, resposta em thread, disparo) não é pré-aprovado."""

    SETTINGS = KIT.parent / "settings.json"

    @unittest.skipUnless(SETTINGS.exists(), "fora de um repositório instalado")
    def test_allow_so_libera_os_scripts_de_leitura(self):
        allow = json.loads(self.SETTINGS.read_text())["permissions"]["allow"]
        do_kit = [a for a in allow if ".claude/pr/" in a]
        self.assertTrue(do_kit)
        for a in do_kit:
            self.assertNotIn("*)", a.replace(" *)", ""), f"glob amplo no allow: {a}")
            self.assertFalse(any(x in a for x in ("disparar", "responder", "remapear")), a)


if __name__ == "__main__":
    unittest.main()
