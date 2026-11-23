"""A suíte do desenho 0010: o arquivo de infra, o plano e os verbos `planejar` e `aplicar`.

Sem rede e sem credencial: o CLI é um dublê (`CliFalso`), e o `CliRailway` roda com executor falso.
"""

import io
import json
import os
import unittest

import test_implantacao as base
import artefato as art
import iac
from adaptador import Adaptador
from provedores.railway import ErroProvedor
from provedores import railway_iac
from provedores.railway_iac import CliRailway

IAC = "iac: { ferramenta: railway, arquivo: .railway/railway.ts, recorte: produto }\n"

RAILWAY_TS = """import { defineRailway, github, preserve, project, service } from "railway/iac";

export const partial = "produto";

export default defineRailway(() => {
  const api = service("produto_api", {
    source: github("org/produto", { branch: "stage", rootDirectory: "/apps/api" }),
    env: { PORT: "3001", FIREBASE_PRIVATE_KEY: preserve(), DATABASE_URL: "${{Produto_Postgres.DATABASE_URL}}" },
  });
  return project("Compartilhado", { variables: { managed: false }, resources: [api] });
});
"""

AMB = {"railway": {"ambiente_id": "e"}}


def recurso(nome, tipo="service"):
    return {"address": f"{tipo}.{nome}", "type": tipo, "name": nome}


def plano(mudancas=(), recursos=None, projeto="p1", ambiente="e-stage", managed=False, diagnosticos=()):
    return {"ok": True, "command": "plan",
            "currentEnvironment": {"projectId": projeto, "projectName": "Compartilhado", "environmentId": ambiente,
                                   "environmentName": "Stage", "configEtag": "etag1"},
            "changeSet": {"changes": list(mudancas)},
            "desiredGraph": {"resources": [recurso("produto_api")] if recursos is None else list(recursos)},
            "variablePolicy": {"managed": managed}, "diagnostics": list(diagnosticos)}


def mudanca(resumo, severidade="safe", tipo="resource.update", detalhes=("deploy.healthcheckPath (null → \"/\")",)):
    return {"summary": resumo, "severity": severidade, "kind": tipo, "details": list(detalhes)}


class CliFalso:
    def __init__(self, resposta=None, aplicado=None):
        self.resposta = resposta or plano()
        self.aplicado = aplicado or {"ok": True, "deploymentId": "dep-1"}
        self.chamadas = []

    def planejar(self, arquivo, amb, fixar=None):
        self.chamadas.append(("planejar", arquivo, amb["railway"]["ambiente_id"], fixar))
        if fixar:
            with open(fixar, "w", encoding="utf-8") as fh:
                fh.write("{}")
        return self.resposta

    def aplicar(self, fixado):
        self.chamadas.append(("aplicar", fixado, os.path.exists(fixado)))
        return self.aplicado


class RepoIac(base.Repo):
    def setUp(self):
        super().setUp()
        self.escrever("docs/artifacts/implantacao.yml", base.ARTEFATO + IAC)
        os.makedirs(os.path.join(self.raiz, ".railway"))
        self.escrever(".railway/railway.ts", RAILWAY_TS)
        base.sh("git", "add", ".", cwd=self.raiz)
        base.sh("git", "commit", "-qm", "iac", cwd=self.raiz)
        self.cli = CliFalso()

    def rodar(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        rc = Adaptador(self.raiz, fabrica=lambda *a: self.falso, fabrica_iac=lambda *a: self.cli,
                       saida=out, erro=err).executar(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def commitar(self, rel, texto):
        self.escrever(rel, texto)
        base.sh("git", "commit", "-qam", rel, cwd=self.raiz)

    def aplicou(self):
        return [c for c in self.cli.chamadas if c[0] == "aplicar"]


class TestArtefatoIac(unittest.TestCase):
    def test_secao_valida(self):
        self.assertEqual(art.validar_iac({"ferramenta": "railway", "arquivo": ".railway/railway.ts",
                                          "recorte": "fasthub-resultados"}), [])

    def test_recorte_ausente_ou_invalido(self):
        for recorte in (None, "", "com espaço", "x" * 65):
            self.assertTrue(art.validar_iac({"ferramenta": "railway", "arquivo": ".railway/railway.ts",
                                             "recorte": recorte}), recorte)

    def test_arquivo_fora_da_raiz(self):
        for arquivo in ("/etc/railway.ts", "../outro/railway.ts", ""):
            self.assertTrue(art.validar_iac({"ferramenta": "railway", "arquivo": arquivo, "recorte": "p"}), arquivo)

    def test_a_ferramenta_e_declarada_e_nunca_suposta(self):
        for ferramenta in (None, "", "terraform", "Railway"):
            p = art.validar_iac({"ferramenta": ferramenta, "arquivo": ".railway/railway.ts", "recorte": "p"})
            self.assertTrue(any("iac.ferramenta" in x for x in p), ferramenta)

    def test_o_validar_do_artefato_cobra_a_secao(self):
        dados = art.ler_yaml(base.ARTEFATO + "iac: { ferramenta: railway, arquivo: .railway/railway.ts }\n")
        self.assertTrue(any("iac.recorte" in p for p in art.validar(dados)))


class TestArquivo(unittest.TestCase):
    def test_le_o_partial_nas_formas_do_ts(self):
        for linha in ('export const partial = "produto";', "export const partial: string = 'produto'",
                      "  export const partial = `produto`", 'export const PARTIAL = "produto"',
                      'export const Partial = "produto"'):
            self.assertEqual(railway_iac.recorte_do_arquivo(linha), "produto", linha)
        self.assertIsNone(railway_iac.recorte_do_arquivo('// export const partial = "produto"\nconst partial = "x"'))

    def test_dois_partials_no_mesmo_arquivo_recusa(self):
        texto = 'export const partial = "produto"\nexport const PARTIAL = "outro"\n'
        self.assertIn("2 vezes", railway_iac.problemas_do_recorte(texto, "produto")[0])

    def test_lock_in_por_tipo(self):
        dados = art.ler_yaml(base.ARTEFATO)
        self.assertEqual(railway_iac.lock_in(dados), {"service.produto_api": "api", "service.produto_web": "web",
                                              "database.Produto_Postgres": "banco"})


class TestJulgarPlano(unittest.TestCase):
    def setUp(self):
        dados = art.ler_yaml(base.ARTEFATO + IAC)
        self.dados, self.amb = dados, dados["ambientes"]["stage"]

    def julgar(self, p):
        return iac.julgar_plano(p, self.dados, self.amb)

    def test_plano_limpo_passa(self):
        self.assertEqual(self.julgar(plano([mudanca("Update produto_api build.builder")])), ([], []))

    def test_o_nome_mais_longo_ganha(self):
        recs = [recurso("produto_api"), recurso("produto_api_worker")]
        dados = art.ler_yaml((base.ARTEFATO + IAC).replace("nome: produto_web", "nome: produto_api_worker"))
        r, _ = iac.julgar_plano(plano([mudanca("Update produto_api_worker deploy.x")], recs), dados, self.amb)
        self.assertEqual(r, [])

    def test_diagnostico_de_aviso_nao_recusa(self):
        r, a = self.julgar(plano(diagnosticos=[{"severity": "warning", "message": "x"}]))
        self.assertEqual(r, [])
        self.assertEqual(len(a), 1)

    def test_diagnostico_sem_nivel_recusa(self):
        r, _ = self.julgar(plano(diagnosticos=["algo"]))
        self.assertTrue(r)

    def test_plano_que_o_cli_nao_fez(self):
        r, _ = self.julgar({"ok": False, "error": "boom"})
        self.assertIn("boom", r[0])

    def test_ambiente_sem_ids_recusa(self):
        r, _ = iac.julgar_plano(plano(), self.dados, {"railway": {}})
        self.assertEqual(len(r), 2)


class TestPlanejar(RepoIac):
    def test_sem_mudanca_sai_0(self):
        rc, out, _ = self.rodar("planejar", "stage")
        self.assertEqual(rc, 0, out)
        self.assertIn("a infra está igual ao arquivo", out)
        self.assertEqual(self.cli.chamadas, [("planejar", ".railway/railway.ts", "e-stage", None)])

    def test_com_mudanca_sai_1_e_mostra(self):
        self.cli.resposta = plano([mudanca("Update produto_api deploy.healthcheckPath")])
        rc, out, _ = self.rodar("planejar", "stage")
        self.assertEqual(rc, 1)
        self.assertIn("Update produto_api deploy.healthcheckPath", out)
        self.assertIn('null → "/"', out)
        self.assertEqual(self.aplicou(), [])

    def test_e_observar_passa_da_autonomia_onde_so_se_observa(self):
        """`leitura` é `observar`: passa da autonomia e para nos ids, que esse ambiente do teste não declara."""
        rc, _, err = self.rodar("planejar", "leitura")
        self.assertEqual(rc, 2)
        self.assertNotIn("exige autonomia", err)
        self.assertIn("não declara `railway.ambiente_id`", err)

    def test_mostra_o_que_o_aplicar_recusaria(self):
        self.cli.resposta = plano(recursos=[recurso("produto_api"), recurso("outro-produto")])
        rc, out, _ = self.rodar("planejar", "stage")
        self.assertEqual(rc, 1)
        self.assertIn("`service.outro-produto` está no arquivo e fora do lock-in", out)

    def test_sem_secao_iac_recusa(self):
        self.commitar("docs/artifacts/implantacao.yml", base.ARTEFATO)
        rc, _, err = self.rodar("planejar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("não declara `iac:`", err)
        self.assertEqual(self.cli.chamadas, [])

    def test_sem_arquivo_recusa_e_nao_manda_migrar(self):
        os.remove(os.path.join(self.raiz, ".railway", "railway.ts"))
        rc, _, err = self.rodar("planejar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("não existe", err)
        self.assertIn("Nunca `railway config migrate --apply`", err)

    def test_arquivo_sem_partial_nao_chega_ao_cli(self):
        self.commitar(".railway/railway.ts", RAILWAY_TS.replace('export const partial = "produto";\n', ""))
        rc, _, err = self.rodar("planejar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("projeto inteiro", err)
        self.assertEqual(self.cli.chamadas, [])

    def test_partial_diferente_do_artefato(self):
        self.commitar(".railway/railway.ts", RAILWAY_TS.replace('partial = "produto"', 'partial = "outro"'))
        rc, _, err = self.rodar("planejar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("`outro`", err)

    def test_a_ferramenta_nao_depende_do_provedor_da_implantacao(self):
        """Repositório de infra não implanta nada (`provedor: nenhum`) e tem arquivo de infra."""
        for provedor in ("manual", "nenhum"):
            self.commitar("docs/artifacts/implantacao.yml",
                          (base.ARTEFATO + IAC).replace("provedor: railway", f"provedor: {provedor}"))
            rc, out, err = self.rodar("planejar", "stage")
            self.assertEqual(rc, 0, provedor + out + err)

    def test_sem_iac_o_provedor_nenhum_segue_recusando(self):
        self.commitar("docs/artifacts/implantacao.yml", base.ARTEFATO.replace("provedor: railway", "provedor: nenhum"))
        rc, _, err = self.rodar("planejar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("não implanta", err)

    def test_ferramenta_desconhecida_recusa_antes_de_tudo(self):
        self.commitar("docs/artifacts/implantacao.yml", base.ARTEFATO + IAC.replace("railway,", "terraform,"))
        rc, _, err = self.rodar("planejar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("iac.ferramenta", err)
        self.assertEqual(self.cli.chamadas, [])

    def test_a_implantacao_nao_e_chamada(self):
        """Os verbos do arquivo de infra não constroem o provedor da implantação."""
        out, err = io.StringIO(), io.StringIO()
        def nunca(*a):
            raise AssertionError("o provedor da implantação foi construído")
        rc = Adaptador(self.raiz, fabrica=nunca, fabrica_iac=lambda *a: self.cli, saida=out, erro=err).executar(
            ["planejar", "stage"])
        self.assertEqual(rc, 0, err.getvalue())


class TestAplicar(RepoIac):
    def test_aplica_o_plano_fixado_e_apaga_o_arquivo(self):
        self.cli.resposta = plano([mudanca("Update produto_api build.builder")])
        rc, out, _ = self.rodar("aplicar", "stage")
        self.assertEqual(rc, 0, out)
        (_, _, _, fixado), (_, aplicado, existia) = self.cli.chamadas
        self.assertEqual(fixado, aplicado)
        self.assertTrue(existia)
        self.assertFalse(os.path.exists(fixado))
        self.assertTrue(fixado.startswith(os.path.join(self.raiz, ".implantacao")))
        reg = self.registro()[-1]
        self.assertEqual(reg["iac"], {"ferramenta": "railway", "recorte": "produto", "mudancas": 1, "recusas": 0,
                                      "versao": "etag1", "deploy": "dep-1"})
        self.assertEqual(reg["resultado"], "ok")

    def test_sem_mudanca_aplica_assim_mesmo_para_ter_a_posse(self):
        rc, _, _ = self.rodar("aplicar", "stage")
        self.assertEqual(rc, 0)
        self.assertEqual(len(self.aplicou()), 1)

    def test_onde_so_se_observa_recusa(self):
        rc, _, err = self.rodar("aplicar", "leitura")
        self.assertEqual(rc, 2)
        self.assertIn("exige autonomia `operar`", err)
        self.assertEqual(self.cli.chamadas, [])

    def test_producao_recusa(self):
        self.assertEqual(self.rodar("aplicar", "producao")[0], 2)
        self.assertEqual(self.cli.chamadas, [])

    def test_arvore_suja_recusa_antes_do_cli(self):
        self.escrever(".railway/railway.ts", RAILWAY_TS + "// solto\n")
        rc, _, err = self.rodar("aplicar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("não está limpa", err)
        self.assertEqual(self.cli.chamadas, [])

    def recusa(self, resposta, trecho):
        self.cli.resposta = resposta
        rc, out, err = self.rodar("aplicar", "stage")
        self.assertEqual(rc, 2, out + err)
        self.assertIn(trecho, err)
        self.assertEqual(self.aplicou(), [])
        self.assertFalse([f for f in os.listdir(os.path.join(self.raiz, ".implantacao")) if f.startswith("plano-")])

    def test_recurso_fora_do_lock_in(self):
        self.recusa(plano(recursos=[recurso("produto_api"), recurso("keycloak-iam")]), "`service.keycloak-iam`")

    def test_volume_fica_fora_ate_ter_lock_in(self):
        self.recusa(plano(recursos=[recurso("produto_api"), recurso("vol-1", "volume")]), "`volume.vol-1`")

    def test_mudanca_destrutiva(self):
        self.recusa(plano([mudanca("Delete produto_api", "destructive", "resource.delete")]), "destrutiva")

    def test_mudanca_em_banco(self):
        self.recusa(plano([mudanca("Update Produto_Postgres networking")],
                          [recurso("produto_api"), recurso("Produto_Postgres", "database")]), "banco só se observa")

    def test_mudanca_sem_dono_conhecido(self):
        self.recusa(plano([mudanca("Update algo-que-nao-esta-no-arquivo x")]), "não sei qual recurso")

    def test_plano_de_outro_ambiente(self):
        self.recusa(plano(ambiente="e-prod"), "o plano é de `e-prod`")

    def test_variaveis_managed(self):
        self.recusa(plano(managed=True), "dono das variáveis")

    def test_apply_que_falha_sai_1(self):
        self.cli.aplicado = {"ok": False, "error": "conflito de etag"}
        rc, out, _ = self.rodar("aplicar", "stage")
        self.assertEqual(rc, 1)
        self.assertIn("conflito de etag", out)
        self.assertEqual(self.registro()[-1]["resultado"], "erro")


class TestSegredoNoArquivo(RepoIac):
    def test_literal_de_segredo_recusa(self):
        self.commitar(".railway/railway.ts", RAILWAY_TS.replace("FIREBASE_PRIVATE_KEY: preserve()",
                                                                'FIREBASE_PRIVATE_KEY: "-----BEGIN"'))
        rc, _, err = self.rodar("planejar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("`FIREBASE_PRIVATE_KEY` recebe um valor literal", err)
        self.assertEqual(self.cli.chamadas, [])

    def test_literal_de_variavel_nao_declarada_recusa(self):
        self.commitar(".railway/railway.ts", RAILWAY_TS.replace('PORT: "3001"', 'PORT: "3001", NOVA_CHAVE: "x"'))
        self.assertEqual(self.rodar("planejar", "stage")[0], 2)

    def test_nao_segredo_e_referencia_passam(self):
        self.assertEqual(self.rodar("planejar", "stage")[0], 0)

    def test_o_token_nunca_sai_na_saida_nem_no_registro(self):
        token = "f3a9c1e2-1111-4a2b-9c3d-0123456789ab"
        os.environ["TOKEN_STAGE_TESTE"] = token
        original = railway_iac.CliRailway

        class Vazador:
            def __init__(self, raiz, tok):
                self.tok = tok

            def planejar(self, *a, **k):
                raise ErroProvedor(f"401 para o token {self.tok} e o pedaço {self.tok[:12]}")

        try:
            railway_iac.CliRailway = Vazador
            out, err = io.StringIO(), io.StringIO()
            rc = Adaptador(self.raiz, fabrica=lambda *a: self.falso, saida=out, erro=err).executar(["planejar", "stage"])
        finally:
            railway_iac.CliRailway = original
            os.environ.pop("TOKEN_STAGE_TESTE", None)
        self.assertEqual(rc, 1)
        tudo = out.getvalue() + err.getvalue() + json.dumps(self.registro())
        self.assertNotIn(token, tudo)
        self.assertNotIn(token[:12], tudo)


class TestCliRailway(unittest.TestCase):
    def setUp(self):
        self.visto = []

    def executor(self, saida, rc=0, err=""):
        def rodar(argv, env, cwd):
            self.visto.append((argv, env, cwd))
            return rc, saida, err
        return rodar

    def test_token_no_ambiente_e_nunca_no_comando(self):
        cli = CliRailway("/r", "tok-123", executor=self.executor(json.dumps(plano())), binario="/bin/railway")
        cli.planejar(".railway/railway.ts", {"railway": {"ambiente_id": "e-stage"}}, fixar="/r/.implantacao/p.json")
        argv, env, cwd = self.visto[0]
        self.assertEqual(argv, ["/bin/railway", "config", "plan", "--json", "--file", ".railway/railway.ts",
                                "--environment", "e-stage", "--out", "/r/.implantacao/p.json"])
        self.assertNotIn("tok-123", " ".join(argv))
        self.assertEqual(env["RAILWAY_TOKEN"], "tok-123")
        self.assertEqual(env["_"], "/bin/railway")
        self.assertEqual(cwd, "/r")

    def test_outra_credencial_do_railway_nao_passa_para_o_cli(self):
        os.environ["RAILWAY_API_TOKEN"] = "conta"
        try:
            CliRailway("/r", "t", executor=self.executor("{}"), binario="/bin/railway").aplicar("/r/p.json")
        finally:
            os.environ.pop("RAILWAY_API_TOKEN")
        argv, env, _ = self.visto[0]
        self.assertNotIn("RAILWAY_API_TOKEN", env)
        self.assertEqual(argv[2:], ["apply", "--json", "--yes", "--plan", "/r/p.json"])

    def test_opcao_proibida_nao_chega_ao_subprocesso(self):
        cli = CliRailway("/r", "t", executor=self.executor("{}"), binario="/bin/railway")
        for opcao in ("--show-values", "--confirm-destructive", "--decrypt-variables", "--include-variables"):
            with self.assertRaises(ErroProvedor):
                cli._rodar("plan", opcao)
        self.assertEqual(self.visto, [])

    def test_sem_json_vira_erro_com_o_fim_da_saida(self):
        cli = CliRailway("/r", "t", executor=self.executor("", 1, "requires Railway CLI 5.42.1"), binario="/bin/railway")
        with self.assertRaises(ErroProvedor) as ctx:
            cli.planejar("a", AMB)
        self.assertIn("5.42.1", str(ctx.exception))

    def test_sem_binario(self):
        cli = CliRailway("/r", "t", executor=self.executor("{}"))
        cli.binario = None
        with self.assertRaises(ErroProvedor):
            cli.planejar("a", AMB)


class TestHookDoArquivoDeInfra(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = self.tmp.name
        os.makedirs(os.path.join(self.raiz, "docs", "artifacts"))
        self.artefato(base.ARTEFATO + IAC)
        with open(os.path.join(self.raiz, "docs", "artifacts", "env.yml"), "w", encoding="utf-8") as fh:
            fh.write(base.ENV_RESULTADOS)
        self.alvo = os.path.join(self.raiz, ".railway", "railway.ts")

    def tearDown(self):
        self.tmp.cleanup()

    def artefato(self, texto):
        with open(os.path.join(self.raiz, "docs", "artifacts", "implantacao.yml"), "w", encoding="utf-8") as fh:
            fh.write(texto)

    def write(self, conteudo):
        return base.hook("check-implantacao.py", {"tool_name": "Write", "tool_input": {
            "file_path": self.alvo, "content": conteudo}}, self.raiz)

    def test_arquivo_certo_passa(self):
        self.assertEqual(self.write(RAILWAY_TS), (0, ""))

    def test_sem_partial_bloqueia(self):
        rc, err = self.write(RAILWAY_TS.replace('export const partial = "produto";\n', ""))
        self.assertEqual(rc, 2)
        self.assertIn("projeto inteiro", err)

    def test_segredo_literal_bloqueia(self):
        rc, err = self.write(RAILWAY_TS.replace("FIREBASE_PRIVATE_KEY: preserve()", "FIREBASE_PRIVATE_KEY: 'x'"))
        self.assertEqual(rc, 2)
        self.assertIn("FIREBASE_PRIVATE_KEY", err)

    def test_sem_iac_no_artefato_nao_e_assunto_do_hook(self):
        self.artefato(base.ARTEFATO)
        self.assertEqual(self.write("nada de partial")[0], 0)

    def test_sem_artefato_nao_e_assunto_do_hook(self):
        os.remove(os.path.join(self.raiz, "docs", "artifacts", "implantacao.yml"))
        self.assertEqual(self.write("nada de partial")[0], 0)

    def test_o_arquivo_e_o_que_o_artefato_declara_com_aspas_ou_sem(self):
        for forma in ("'.railway/railway.ts'", '"./.railway/railway.ts"'):
            self.artefato(base.ARTEFATO + IAC.replace(".railway/railway.ts", forma))
            self.assertEqual(self.write("nada de partial")[0], 2, forma)

    def test_outro_arquivo_nao_e_assunto_do_hook(self):
        rc, _ = base.hook("check-implantacao.py", {"tool_name": "Write", "tool_input": {
            "file_path": os.path.join(self.raiz, ".railway", "outro.ts"), "content": "nada de partial"}}, self.raiz)
        self.assertEqual(rc, 0)

    def test_ferramenta_desconhecida_bloqueia_a_escrita_do_arquivo(self):
        self.artefato(base.ARTEFATO + IAC.replace("railway,", "terraform,"))
        rc, err = self.write(RAILWAY_TS)
        self.assertEqual(rc, 2)
        self.assertIn("iac.ferramenta", err)

    def test_edit_que_tira_o_partial_bloqueia(self):
        os.makedirs(os.path.dirname(self.alvo))
        with open(self.alvo, "w", encoding="utf-8") as fh:
            fh.write(RAILWAY_TS)
        rc, _ = base.hook("check-implantacao.py", {"tool_name": "Edit", "tool_input": {
            "file_path": self.alvo, "old_string": 'export const partial = "produto";', "new_string": ""}}, self.raiz)
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
