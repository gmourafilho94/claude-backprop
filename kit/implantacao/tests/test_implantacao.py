"""A suíte do desenho 0004: o artefato, a política do adaptador, o provedor Railway e os dois hooks.

Roda sem rede e sem credencial: o provedor é um dublê (`Falso`) ou o Railway com transporte falso.
No kit:        python3 -m unittest discover -s kit/implantacao/tests
Instalado:     task implantacao:test
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import artefato as art  # noqa: E402
from adaptador import Adaptador  # noqa: E402
from provedores.railway import Railway, RecusaProvedor  # noqa: E402

HOOKS = next(p for p in (os.path.join(BASE, "hooks"), os.path.join(BASE, "..", "hooks"))
             if os.path.exists(os.path.join(p, "check-implantacao.py")))

ARTEFATO = textwrap.dedent("""\
    versao: 1
    provedor: railway
    verificacao: "true"
    servicos:
      api:
        saude: /health
        env: { arquivo: docs/artifacts/env.yml, secao: variaveis }
        railway: { nome: produto_api, servico_id: 11111111-1111-4111-8111-111111111111 }
      web:
        saude: /
        railway: { nome: produto_web, servico_id: 22222222-2222-4222-8222-222222222222 }
      banco:
        tipo: banco
        railway: { nome: Produto_Postgres, servico_id: 33333333-3333-4333-8333-333333333333 }
    ambientes:
      stage:
        tipo: stage
        origem: { branch: stage }
        autonomia: operar
        credencial: { variavel: TOKEN_STAGE_TESTE, tipo: projeto }
        railway: { projeto_id: p1, ambiente_id: e-stage }
        fumaca: "test \\"$AMBIENTE\\" = stage"
      leitura:
        tipo: stage
        origem: { branch: stage }
        autonomia: observar
        credencial: { variavel: TOKEN_STAGE_TESTE, tipo: projeto }
      producao:
        tipo: producao
        origem: { branch: main }
        autonomia: observar
        credencial: { variavel: TOKEN_LEITURA_TESTE, tipo: leitura }
        railway: { projeto_id: p1, ambiente_id: e-prod }
      naprincipal:
        tipo: stage
        origem: { branch: main }
        autonomia: operar
        credencial: { variavel: TOKEN_STAGE_TESTE, tipo: projeto }
    """)

ENV_RESULTADOS = textwrap.dedent("""\
    variaveis:
      DATABASE_URL:
        obrigatoria: sim
      PORT:
        segredo: não
        padrao: 3001
      FIREBASE_PRIVATE_KEY:
        segredo: sim
      FIREBASE_API_KEY:
        segredo: não — é a apiKey pública da config web
      CHAVE_DE_SERVICO:
        segredo: "em produção, sim — e ela vive SÓ nas variáveis da Railway"
      SINAL_SEGREDO:
        segredo: sim
        gerado: sim
      CLIENTE_SEGREDO:
        segredo: sim
    """)

ENV_IAM = textwrap.dedent("""\
    servico_de_dominio:
      - { nome: DATABASE_URL, segredo: sim }
      - { nome: PORT, segredo: nao, padrao: "3100" }
      - nome: IAM_SINAIS_SEGREDO__<APLICACAO>
        segredo: sim
      - { nome: IAM_SINAIS_URL__<APLICACAO>, segredo: nao }
      - { nome: "IAM_SMTP_HOST, IAM_SMTP_PORTA", segredo: nao }
    emissor:
      - { nome: DATABASE_URL, segredo: nao }
    """)


def sh(*args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class Falso:
    """O provedor dublê: registra as chamadas e recusa escrita que o adaptador não liberou."""

    nome = "falso"

    def __init__(self):
        self.chamadas, self.escrita_liberada, self.credencial_ok = [], False, True
        self.vars = {"api": {"DATABASE_URL", "PORT", "RAILWAY_PUBLIC_DOMAIN", "SOBROU"}}
        self.lista = [{"id": "d2", "status": "SUCCESS", "sha": "abc", "criado": "", "url": None, "pode_reverter": True}]
        self.outros = {"keycloak-iam": {"IAM_CLIENTE_RESULTADOS_SEGREDO"}}
        self.valores = {}

    def _escrita(self, oque):
        assert self.escrita_liberada, f"escrita sem liberação: {oque}"
        self.chamadas.append(oque)

    def conferir_credencial(self, exigir_ids=True):
        self.chamadas.append("conferir")
        if not self.credencial_ok:
            raise RecusaProvedor("a credencial não é do ambiente", [], "troque a credencial")
        return {}

    def descobrir(self):
        return {"projeto": "Compartilhado", "projeto_id": "p1", "ambiente": "Stage", "ambiente_id": "e-stage",
                "servicos": {"11111111-1111-4111-8111-111111111111": "produto_api",
                             "22222222-2222-4222-8222-222222222222": "outro_nome",
                             "99999999-9999-4999-8999-999999999999": "outro-produto"}}

    def deploys(self, servico, n=5):
        self.chamadas.append(f"deploys:{servico}")
        return list(self.lista)

    def logs(self, servico, tipo="deploy", n=200, ultimo=False):
        self.chamadas.append(f"logs:{servico}:{'ultimo' if ultimo else 'no-ar'}")
        lista = self.lista
        alvo = lista[0] if ultimo else next((d for d in lista if d["status"] in ("SUCCESS", "SLEEPING")), None)
        return {"deploy": alvo, "ultimo": lista[0], "linhas": ["linha 1", "linha 2"]}

    def variaveis(self, servico):
        return set(self.vars.get(servico, set()))

    def dominios(self, servico):
        return []

    def implantar(self, servico, sha):
        self._escrita(f"implantar:{servico}:{sha[:7]}")
        return f"dep-{servico}"

    def reimplantar(self, servico):
        self._escrita(f"reimplantar:{servico}")
        return {"novo": "d8", "de": "d2"}

    def reiniciar(self, servico):
        self._escrita(f"reiniciar:{servico}")
        return "d2"

    def reverter(self, servico, para=None):
        self._escrita(f"reverter:{servico}")
        return {"novo": "d9", "de": para or "d1"}

    def definir(self, servico, nome, valor):
        self._escrita(f"definir:{servico}:{nome}")
        self.valores[nome] = valor

    def variavel_existe(self, servico_nome, variavel):
        return None if servico_nome not in self.outros else variavel in self.outros[servico_nome]


class Repo(unittest.TestCase):
    """Um repositório de verdade (git + remoto nu) com o artefato e um config de hooks."""

    push = {"protegidos": ["main"]}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = os.path.join(self.tmp.name, "repo")
        self.remoto = os.path.join(self.tmp.name, "remoto.git")
        sh("git", "init", "-q", "--bare", self.remoto, cwd=self.tmp.name)
        os.makedirs(os.path.join(self.raiz, "docs", "artifacts"))
        os.makedirs(os.path.join(self.raiz, ".claude", "hooks"))
        self.escrever("docs/artifacts/implantacao.yml", ARTEFATO)
        self.escrever("docs/artifacts/env.yml", ENV_RESULTADOS)
        cfg = {"nome": "teste", "dono": "o Gabriel"}
        if self.push is not None:
            cfg["push"] = self.push
        self.escrever(".claude/hooks/config.json", json.dumps(cfg))
        for c in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"], ["config", "user.name", "t"],
                  ["remote", "add", "origin", self.remoto], ["add", "."], ["commit", "-qm", "inicial"]):
            sh("git", *c, cwd=self.raiz)
        self.falso = Falso()
        os.environ.pop("CLAUDE_HOOKS_CONFIG", None)

    def tearDown(self):
        self.tmp.cleanup()

    def escrever(self, rel, texto):
        with open(os.path.join(self.raiz, rel), "w", encoding="utf-8") as fh:
            fh.write(texto)

    def rodar(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        rc = Adaptador(self.raiz, fabrica=lambda *a: self.falso, saida=out, erro=err).executar(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def registro(self):
        with open(os.path.join(self.raiz, ".implantacao", "registro.jsonl"), encoding="utf-8") as fh:
            return [json.loads(l) for l in fh]

    def escritas(self):
        return [c for c in self.falso.chamadas if c.split(":")[0] in
                ("implantar", "reimplantar", "reiniciar", "reverter", "definir")]


# ---------------------------------------------------------------- o artefato

class TestArtefato(unittest.TestCase):
    def test_o_artefato_de_verdade_e_valido(self):
        """No kit, o modelo; instalado, o `docs/artifacts/implantacao.yml` do próprio repositório."""
        candidatos = [os.path.join(BASE, "modelo", "implantacao.yml"),
                      os.path.join(BASE, "..", "..", art.CAMINHO)]
        alvo = next((c for c in candidatos if os.path.exists(c)), None)
        if alvo is None:
            self.skipTest("ainda não há artefato de implantação neste repositório")
        with open(alvo, encoding="utf-8") as fh:
            self.assertEqual(art.validar(art.ler_yaml(fh.read())), [], alvo)

    def test_producao_nao_opera(self):
        dados = art.ler_yaml(ARTEFATO.replace("autonomia: observar\n    credencial: { variavel: TOKEN_LEITURA_TESTE",
                                              "autonomia: operar\n    credencial: { variavel: TOKEN_LEITURA_TESTE"))
        self.assertTrue(any("produção" in p for p in art.validar(dados)))

    def test_producao_nao_aceita_token_de_projeto(self):
        dados = art.ler_yaml(ARTEFATO.replace("TOKEN_LEITURA_TESTE, tipo: leitura", "TOKEN_LEITURA_TESTE, tipo: projeto"))
        self.assertTrue(any("também implanta" in p for p in art.validar(dados)))

    def test_valor_com_forma_de_token_fora_de_id(self):
        dados = art.ler_yaml(ARTEFATO.replace("verificacao: \"true\"",
                                              "verificacao: \"true\"\nnota: 3f2a9c1e-1111-4a2b-9c3d-0123456789ab"))
        self.assertTrue(any("forma de token" in p for p in art.validar(dados)))

    def test_uuid_em_chave_id_e_aceito(self):
        dados = art.ler_yaml(ARTEFATO.replace("projeto_id: p1, ambiente_id: e-stage",
                                              "projeto_id: 3f2a9c1e-1111-4a2b-9c3d-0123456789ab, ambiente_id: e-stage"))
        self.assertEqual(art.validar(dados), [])

    def test_credencial_e_nome_nunca_valor(self):
        dados = art.ler_yaml(ARTEFATO.replace("variavel: TOKEN_STAGE_TESTE", "variavel: abc123", 1))
        self.assertTrue(any("NOME" in p for p in art.validar(dados)))

    def test_operar_sem_lock_in_e_invalido(self):
        sem = ARTEFATO.replace("servico_id: 11111111-1111-4111-8111-111111111111", "servico_id: <descobrir>")
        self.assertTrue(any("lock-in" in p for p in art.validar(art.ler_yaml(sem))))
        self.assertEqual(art.validar(art.ler_yaml(sem), exigir_lock_in=False), [])

    def test_so_observar_nao_exige_lock_in(self):
        sem = ARTEFATO.replace("servico_id: 11111111-1111-4111-8111-111111111111", "servico_id: <descobrir>")
        for troca in ("autonomia: operar",):
            sem = sem.replace(troca, "autonomia: observar")
        self.assertEqual(art.validar(art.ler_yaml(sem)), [])

    def test_provisionar_e_fase_2(self):
        dados = art.ler_yaml(ARTEFATO.replace("autonomia: operar", "autonomia: provisionar", 1))
        self.assertTrue(any("fase 2" in p for p in art.validar(dados)))


class TestSegredos(unittest.TestCase):
    def segredos(self, texto, secao):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "env.yml"), "w", encoding="utf-8") as fh:
                fh.write(texto)
            return art.Segredos(d, {"env": {"arquivo": "env.yml", "secao": secao}})

    def test_forma_de_mapa_do_resultados(self):
        s = self.segredos(ENV_RESULTADOS, "variaveis")
        self.assertEqual(s.classe("DATABASE_URL"), "?")          # sem marca: nunca liberado
        self.assertEqual(s.classe("PORT"), "nao")
        self.assertEqual(s.classe("FIREBASE_PRIVATE_KEY"), "sim")
        self.assertEqual(s.classe("FIREBASE_API_KEY"), "nao")    # "não — é a apiKey pública"
        self.assertEqual(s.classe("CHAVE_DE_SERVICO"), "sim")    # "em produção, sim"
        self.assertEqual(s.classe("NUNCA_DECLARADA"), "?")

    def test_gerado_so_com_marca_explicita(self):
        s = self.segredos(ENV_RESULTADOS, "variaveis")
        self.assertTrue(s.gerado("SINAL_SEGREDO"))
        self.assertFalse(s.gerado("CLIENTE_SEGREDO"))
        self.assertFalse(s.gerado("PORT"))

    def test_forma_de_lista_do_iam_com_modelos_e_virgulas(self):
        s = self.segredos(ENV_IAM, None)
        self.assertEqual(s.classe("PORT"), "nao")
        self.assertEqual(s.classe("IAM_SINAIS_SEGREDO__FASTHUB_RESULTADOS"), "sim")
        self.assertEqual(s.classe("IAM_SINAIS_URL__FASTHUB_RESULTADOS"), "nao")
        self.assertEqual(s.classe("IAM_SMTP_PORTA"), "nao")
        self.assertEqual(s.classe("DATABASE_URL"), "sim")        # duas marcas: vale a mais rigorosa
        self.assertTrue(s.declarada("IAM_SINAIS_URL__X"))


# ---------------------------------------------------------------- a política

class TestPolitica(Repo):
    def test_operar_acima_da_autonomia_e_recusado_antes_do_provedor(self):
        rc, _, err = self.rodar("reimplantar", "leitura", "api")
        self.assertEqual(rc, 2)
        self.assertIn("exige autonomia `operar`", err)
        self.assertEqual(self.falso.chamadas, [])

    def test_producao_nunca_implanta(self):
        rc, _, err = self.rodar("implantar", "producao", "api")
        self.assertEqual(rc, 2)
        self.assertIn("`observar`", err)
        self.assertEqual(self.escritas(), [])

    def test_producao_observa(self):
        rc, out, _ = self.rodar("status", "producao")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.escritas(), [])

    def test_credencial_de_outro_ambiente_para_tudo(self):
        self.falso.credencial_ok = False
        rc, _, err = self.rodar("status", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("não é do ambiente", err)
        self.assertEqual(self.falso.chamadas, ["conferir"])

    def test_provedor_a_definir_manda_perguntar(self):
        self.escrever("docs/artifacts/implantacao.yml", ARTEFATO.replace("provedor: railway", "provedor: a-definir"))
        rc, _, err = self.rodar("status", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("pergunte ao Gabriel", err)

    def test_ambiente_nao_declarado(self):
        rc, _, err = self.rodar("status", "qa")
        self.assertEqual(rc, 2)
        self.assertIn("não está declarado", err)

    def test_fase_2(self):
        rc, _, err = self.rodar("ambiente-criar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("fase 2", err)

    def test_definir_recusa_segredo_e_o_que_nao_tem_marca(self):
        for nome in ("FIREBASE_PRIVATE_KEY", "DATABASE_URL"):
            rc, _, err = self.rodar("definir", "stage", "api", f"{nome}=x")
            self.assertEqual(rc, 2, nome)
            self.assertIn("segredo: não", err)
        self.assertEqual(self.escritas(), [])

    def test_definir_o_que_e_explicitamente_nao_segredo(self):
        rc, out, _ = self.rodar("definir", "stage", "api", "PORT=3001")
        self.assertEqual(rc, 0)
        self.assertIn("definir:api:PORT", self.escritas())
        self.assertNotIn("3001", json.dumps(self.registro()[-1]))   # o valor não vai para o registro

    def test_definir_recusa_segredo_e_aponta_o_verbo_certo(self):
        rc, _, err = self.rodar("definir", "stage", "api", "CLIENTE_SEGREDO=x")
        self.assertEqual(rc, 2)
        self.assertIn("gerar-segredo", err)
        self.assertIn("referenciar", err)

    def test_gerar_segredo_nunca_mostra_nem_registra_o_valor(self):
        rc, out, err = self.rodar("gerar-segredo", "stage", "api", "SINAL_SEGREDO")
        self.assertEqual(rc, 0, err)
        valor = self.falso.valores["SINAL_SEGREDO"]
        self.assertGreaterEqual(len(valor), 60)
        with open(os.path.join(self.raiz, ".implantacao", "registro.jsonl"), encoding="utf-8") as fh:
            registro = fh.read()
        for onde in (out, err, registro):
            self.assertNotIn(valor, onde)
        self.assertIn("gerou SINAL_SEGREDO", registro)

    def test_gerar_segredo_so_do_que_e_nosso_gerar(self):
        for nome in ("CLIENTE_SEGREDO", "PORT", "DATABASE_URL"):
            rc, _, err = self.rodar("gerar-segredo", "stage", "api", nome)
            self.assertEqual(rc, 2, nome)
            self.assertIn("não é segredo gerado por nós", err)
        self.assertEqual(self.escritas(), [])

    def test_gerar_segredo_nao_sobrescreve_sem_rotacionar(self):
        self.falso.vars["api"].add("SINAL_SEGREDO")
        rc, _, err = self.rodar("gerar-segredo", "stage", "api", "SINAL_SEGREDO")
        self.assertEqual(rc, 2)
        self.assertIn("já existe", err)
        rc, _, _ = self.rodar("gerar-segredo", "stage", "api", "SINAL_SEGREDO", "--rotacionar")
        self.assertEqual(rc, 0)

    def test_referenciar_grava_a_referencia_e_confere_o_alvo(self):
        rc, out, err = self.rodar("referenciar", "stage", "api", "CLIENTE_SEGREDO", "keycloak-iam.IAM_CLIENTE_RESULTADOS_SEGREDO")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.falso.valores["CLIENTE_SEGREDO"], "${{keycloak-iam.IAM_CLIENTE_RESULTADOS_SEGREDO}}")

    def test_referenciar_recusa_o_que_resolveria_vazio(self):
        casos = (("keycloak-iam.NAO_EXISTE", "não tem"), ("servico-inexistente.X", "não existe no projeto"),
                 ("sem-ponto", "precisa de"))
        for alvo, esperado in casos:
            rc, _, err = self.rodar("referenciar", "stage", "api", "CLIENTE_SEGREDO", alvo)
            self.assertEqual(rc, 2, alvo)
            self.assertIn(esperado, err)
        rc, _, _ = self.rodar("referenciar", "stage", "api", "CLIENTE_SEGREDO", "keycloak-iam.NAO_EXISTE", "--sem-conferir")
        self.assertEqual(rc, 0)

    def test_segredo_no_banco_nao(self):
        rc, _, err = self.rodar("gerar-segredo", "stage", "banco", "X")
        self.assertEqual(rc, 2)
        self.assertIn("é banco", err)

    def test_variaveis_mostra_nomes_e_marca_o_que_sobrou(self):
        rc, out, _ = self.rodar("variaveis", "stage", "api")
        self.assertEqual(rc, 0)
        self.assertIn("SOBROU", out)
        self.assertIn("NÃO declarada", out)

    def test_conferir_separa_obrigatoria_de_opcional(self):
        self.falso.vars["api"] = {"PORT"}          # DATABASE_URL (obrigatoria: sim) fora
        rc, out, _ = self.rodar("conferir", "stage", "api")
        self.assertEqual(rc, 1)
        self.assertIn("✗ `DATABASE_URL` é obrigatória", out)
        linhas_opcionais = [l for l in out.splitlines() if "sem `obrigatoria: sim`" in l]
        self.assertEqual(len(linhas_opcionais), 1)  # as opcionais numa linha só
        self.assertIn("FIREBASE_PRIVATE_KEY", linhas_opcionais[0])

    def test_conferir_cobra_o_que_o_ambiente_exige(self):
        # FIREBASE_PRIVATE_KEY é "só sem emulador" no env.yml; em stage o artefato a exige
        self.escrever("docs/artifacts/implantacao.yml", ARTEFATO.replace(
            "    fumaca: \"test",
            "    exige: { api: [FIREBASE_PRIVATE_KEY] }\n    fumaca: \"test"))
        rc, out, _ = self.rodar("conferir", "stage", "api")
        self.assertEqual(rc, 1)
        self.assertIn("✗ `FIREBASE_PRIVATE_KEY` é exigida neste ambiente", out)
        with open(os.path.join(self.raiz, "docs/artifacts/implantacao.yml"), encoding="utf-8") as fh:
            self.assertIn("exige", fh.read())

    def test_exige_mal_formado_e_invalido(self):
        dados = art.ler_yaml(ARTEFATO)
        dados["ambientes"]["stage"]["exige"] = {"fantasma": ["X"], "api": ["nao-e-nome"]}
        problemas = art.validar(dados)
        self.assertTrue(any("não declarado" in p for p in problemas))
        self.assertTrue(any("não é nome de variável" in p for p in problemas))

    def test_conferir_acusa_variavel_nao_declarada(self):
        rc, out, _ = self.rodar("conferir", "stage", "api")
        self.assertEqual(rc, 1)
        self.assertIn("`SOBROU` está no provedor e não no env.yml", out)

    def test_registro_de_toda_chamada_e_fora_do_git(self):
        self.rodar("status", "stage")
        self.rodar("implantar", "producao", "api")
        reg = self.registro()
        self.assertEqual([r["resultado"] for r in reg], ["ok", "recusado"])
        self.assertEqual(sh("git", "status", "--porcelain", cwd=self.raiz), "")

    def test_banco_so_se_observa(self):
        for verbo in ("reimplantar", "reiniciar", "reverter", "implantar"):
            rc, _, err = self.rodar(verbo, "stage", "banco")
            self.assertEqual(rc, 2, verbo)
            self.assertIn("é banco", err)
        self.assertEqual(self.escritas(), [])
        rc, _, _ = self.rodar("status", "stage", "banco")
        self.assertEqual(rc, 0)

    def test_descobrir_roda_sem_lock_in_e_marca_o_que_esta_fixado(self):
        self.escrever("docs/artifacts/implantacao.yml",
                      ARTEFATO.replace("servico_id: 33333333-3333-4333-8333-333333333333", "servico_id: <descobrir>"))
        rc, out, err = self.rodar("descobrir", "stage")
        self.assertEqual(rc, 0, err)
        self.assertIn("✓ produto_api", out)
        self.assertIn("mudou de nome", out)          # o web fixado como produto_web aparece como outro_nome
        self.assertIn("· outro-produto", out)        # do projeto, fora do lock-in
        self.assertIn("não existe mais no projeto", out)  # o banco fixado em `<descobrir>`: id que o projeto não tem

    def test_sem_lock_in_nenhum_outro_verbo_roda(self):
        self.escrever("docs/artifacts/implantacao.yml",
                      ARTEFATO.replace("servico_id: 11111111-1111-4111-8111-111111111111", "servico_id: <descobrir>"))
        rc, _, err = self.rodar("status", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("lock-in", err)
        self.assertEqual(self.falso.chamadas, [])

    def _deploys(self, *status):
        self.falso.lista = [{"id": f"d{i}", "status": st, "sha": f"sha{i}", "criado": "", "url": None,
                             "pode_reverter": True} for i, st in enumerate(status)]

    def test_status_mostra_o_que_esta_no_ar_e_nao_o_pulado(self):
        self._deploys("SKIPPED", "SUCCESS")
        rc, out, _ = self.rodar("status", "stage", "banco")
        self.assertEqual(rc, 0)
        self.assertIn("no ar: sha1", out)
        self.assertIn("último: SKIPPED", out)
        self.assertIn("pulou", out)

    def test_logs_sao_do_no_ar_e_avisam_quando_o_ultimo_e_outro(self):
        self._deploys("FAILED", "SUCCESS")
        rc, out, _ = self.rodar("logs", "stage", "banco")
        self.assertEqual(rc, 0)
        self.assertIn("o no ar: d1 SUCCESS", out)
        self.assertIn("o último deploy é outro: FAILED", out)
        rc, out, _ = self.rodar("logs", "stage", "banco", "--ultimo")
        self.assertIn("o último: d0 FAILED", out)

    def test_conferir_nao_acusa_deploy_pulado(self):
        self._deploys("SKIPPED", "SUCCESS")
        rc, out, _ = self.rodar("conferir", "stage", "banco")
        self.assertEqual(rc, 0, out)
        self.assertIn("· último: SKIPPED", out)

    def test_conferir_acusa_deploy_que_falhou_mesmo_com_o_anterior_no_ar(self):
        self._deploys("FAILED", "SUCCESS")
        rc, out, _ = self.rodar("conferir", "stage", "banco")
        self.assertEqual(rc, 1)
        self.assertIn("✗ último: FAILED", out)

    def test_conferir_acusa_no_ar_que_nao_veio_do_branch_de_origem(self):
        self.rodar("publicar", "stage")                        # origin/stage = H0
        h0 = sh("git", "rev-parse", "HEAD", cwd=self.raiz)
        self.escrever("novo.txt", "x")
        sh("git", "add", ".", cwd=self.raiz)
        sh("git", "commit", "-qm", "na main, fora do stage", cwd=self.raiz)
        h1 = sh("git", "rev-parse", "HEAD", cwd=self.raiz)
        self.falso.lista = [{"id": "d1", "status": "SUCCESS", "sha": h1, "criado": "", "url": None, "pode_reverter": True}]
        rc, out, _ = self.rodar("conferir", "stage", "banco")
        self.assertEqual(rc, 1)
        self.assertIn("não está em origin/stage", out)
        self.falso.lista[0]["sha"] = h0
        rc, out, _ = self.rodar("conferir", "stage", "banco")
        self.assertEqual(rc, 0, out)

    def test_conferir_acusa_nada_no_ar(self):
        self._deploys("CRASHED", "REMOVED")
        rc, out, _ = self.rodar("conferir", "stage", "banco")
        self.assertEqual(rc, 1)
        self.assertIn("nada no ar", out)

    def test_fumaca_roda_com_o_ambiente(self):
        rc, _, _ = self.rodar("fumaca", "stage")
        self.assertEqual(rc, 0)


class TestPublicarEImplantar(Repo):
    def test_implantar_sha_nao_publicado_e_recusado(self):
        rc, _, err = self.rodar("implantar", "stage", "api")
        self.assertEqual(rc, 2)
        self.assertIn("não está publicado", err)
        self.assertEqual(self.escritas(), [])

    def test_publicar_e_implantar(self):
        rc, out, _ = self.rodar("publicar", "stage")
        self.assertEqual(rc, 0, out)
        head = sh("git", "rev-parse", "HEAD", cwd=self.raiz)
        self.assertEqual(sh("git", "rev-parse", "stage", cwd=self.remoto), head)
        rc, out, _ = self.rodar("implantar", "stage")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.escritas(), [f"implantar:api:{head[:7]}", f"implantar:web:{head[:7]}"])

    def test_publicar_na_main_e_recusado(self):
        rc, _, err = self.rodar("publicar", "naprincipal")
        self.assertEqual(rc, 2)
        self.assertIn("protegido", err)

    def test_publicar_com_arvore_suja_e_recusado(self):
        self.escrever("solto.txt", "x")
        rc, _, err = self.rodar("publicar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("não está limpa", err)

    def test_publicar_com_verificacao_vermelha_nao_empurra(self):
        self.escrever("docs/artifacts/implantacao.yml", ARTEFATO.replace('verificacao: "true"', 'verificacao: "false"'))
        sh("git", "commit", "-qam", "vermelho", cwd=self.raiz)
        rc, _, _ = self.rodar("publicar", "stage")
        self.assertEqual(rc, 1)
        self.assertEqual(subprocess.run(["git", "rev-parse", "--verify", "stage"], cwd=self.remoto,
                                        capture_output=True).returncode, 128)


class TestSemPushLiberado(Repo):
    push = None

    def test_publicar_sem_push_protegidos_no_config_e_recusado(self):
        rc, _, err = self.rodar("publicar", "stage")
        self.assertEqual(rc, 2)
        self.assertIn("ainda não liberou push", err)


# ---------------------------------------------------------------- o provedor Railway

class TestRailway(unittest.TestCase):
    AMB = {"railway": {"projeto_id": "p1", "ambiente_id": "e-stage"}}
    SERVICOS = {"api": {"railway": {"nome": "produto_api", "servico_id": "s1"}}, "solto": {}}
    PROJETO = {"s1": "produto_api", "s9": "outro-produto"}

    def prov(self, respostas, tipo="projeto"):
        self.enviados = []

        def transporte(url, cab, corpo):
            self.enviados.append((cab, json.loads(corpo)))
            return respostas.pop(0)

        return Railway("stage", self.AMB, self.SERVICOS, "tok", tipo, transporte=transporte)

    def test_credencial_de_outro_ambiente_e_recusada(self):
        p = self.prov([{"data": {"projectToken": {"projectId": "p1", "environmentId": "e-prod"}}}])
        with self.assertRaises(RecusaProvedor):
            p.conferir_credencial()
        self.assertIn("Project-Access-Token", self.enviados[0][0])

    def test_escrita_sem_liberacao_nao_chega_a_rede(self):
        p = self.prov([self._lista("SUCCESS")])
        p._servicos = dict(self.PROJETO)
        with self.assertRaises(RecusaProvedor):
            p.reimplantar("api")            # a listagem (leitura) sai; a mutação, não
        self.assertEqual(self._mutacoes(), [])
        with self.assertRaises(RecusaProvedor):
            p.definir("api", "PORT", "1")   # e a que vai direto à mutação não chega à rede
        self.assertEqual(len(self.enviados), 1)

    def test_credencial_de_leitura_nunca_escreve(self):
        p = self.prov([], tipo="leitura")
        p.escrita_liberada = True
        p._servicos = dict(self.PROJETO)
        with self.assertRaises(RecusaProvedor):
            p.definir("api", "PORT", "1")
        self.assertEqual(self.enviados, [])

    def test_erro_http_vira_erro_do_provedor(self):
        """403/1010 ganha nome próprio; qualquer outro código chega com o corpo, sem estourar."""
        import urllib.error
        from provedores import railway as rw
        for codigo, corpo, esperado in ((403, b"error code: 1010", "Cloudflare"), (500, b"boom", "HTTP 500")):
            erro = urllib.error.HTTPError(rw.URL, codigo, "x", {}, io.BytesIO(corpo))
            original = rw.urllib.request.urlopen
            rw.urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(erro)
            try:
                with self.assertRaises(rw.ErroProvedor) as ctx:
                    rw._transporte_http(rw.URL, {}, b"{}")
                self.assertIn(esperado, str(ctx.exception))
            finally:
                rw.urllib.request.urlopen = original
                erro.close()

    def test_toda_chamada_leva_user_agent_proprio(self):
        """Sem ele o Cloudflare do Railway devolve 403/1010 (medido no piloto, 2026-09-28)."""
        p = self.prov([{"data": {"projectToken": {"projectId": "p1", "environmentId": "e-stage"}}}])
        p.conferir_credencial()
        ua = self.enviados[0][0].get("User-Agent", "")
        self.assertTrue(ua and not ua.startswith("Python-urllib"), ua)

    def test_leitura_usa_bearer(self):
        p = self.prov([{"data": {"environment": {"id": "e-stage", "name": "stage"}}}], tipo="leitura")
        p.conferir_credencial()
        self.assertTrue(self.enviados[0][0]["Authorization"].startswith("Bearer "))

    def test_variaveis_devolve_so_nomes(self):
        p = self.prov([{"data": {"variables": {"PORT": "3001", "SEGREDO": "valor-que-nao-pode-sair"}}}])
        p._servicos = dict(self.PROJETO)
        nomes = p.variaveis("api")
        self.assertEqual(nomes, {"PORT", "SEGREDO"})
        self.assertNotIn("valor-que-nao-pode-sair", repr(nomes))

    def test_servico_sem_lock_in_nunca_e_achado_pelo_nome(self):
        p = self.prov([])
        p._servicos = dict(self.PROJETO)
        with self.assertRaises(RecusaProvedor) as ctx:
            p.logs("solto")
        self.assertIn("lock-in", ctx.exception.titulo)
        self.assertEqual(self.enviados, [])

    def test_servico_fixado_que_mudou_de_nome_e_recusado(self):
        p = self.prov([])
        p._servicos = {"s1": "renomeado", "s9": "outro-produto"}
        with self.assertRaises(RecusaProvedor) as ctx:
            p.logs("api")
        self.assertIn("mudou de nome", ctx.exception.titulo)

    def test_reverter_para_deploy_de_outro_servico_nao_sai(self):
        lista = {"data": {"deployments": {"edges": [
            {"node": {"id": "d-api-2", "status": "SUCCESS", "canRollback": True, "meta": {}}},
            {"node": {"id": "d-api-1", "status": "REMOVED", "canRollback": True, "meta": {}}}]}}}
        p = self.prov([lista])
        p.escrita_liberada = True
        p._servicos = dict(self.PROJETO)
        with self.assertRaises(RecusaProvedor):
            p.reverter("api", para="d-iam-7")
        mutacoes = [c for _, c in self.enviados if c["query"].lstrip().startswith("mutation")]
        self.assertEqual(mutacoes, [])

    def test_reverter_para_deploy_do_proprio_servico(self):
        lista = {"data": {"deployments": {"edges": [
            {"node": {"id": "d-api-2", "status": "SUCCESS", "canRollback": True, "meta": {}}},
            {"node": {"id": "d-api-1", "status": "REMOVED", "canRollback": True, "meta": {}}}]}}}
        depois = {"data": {"deployments": {"edges": [
            {"node": {"id": "d-api-3", "status": "DEPLOYING", "canRollback": False, "meta": {}}}]}}}
        p = self.prov([lista, {"data": {"deploymentRollback": True}}, depois])
        p.escrita_liberada = True
        p._servicos = dict(self.PROJETO)
        self.assertEqual(p.reverter("api", para="d-api-1"), {"novo": "d-api-3", "de": "d-api-1"})
        rollback = [c for _, c in self.enviados if "deploymentRollback" in c["query"]]
        self.assertEqual(rollback[0]["variables"], {"id": "d-api-1"})

    def _lista(self, *status):
        return {"data": {"deployments": {"edges": [
            {"node": {"id": f"d{i}", "status": st, "canRollback": True, "meta": {"commitHash": f"sha{i}"}}}
            for i, st in enumerate(status)]}}}

    def _mutacoes(self):
        return [c for _, c in self.enviados if c["query"].lstrip().startswith("mutation")]

    def test_reimplantar_refaz_o_no_ar_e_nao_o_pulado(self):
        p = self.prov([self._lista("SKIPPED", "SUCCESS"), {"data": {"deploymentRedeploy": {"id": "novo"}}}])
        p.escrita_liberada = True
        p._servicos = dict(self.PROJETO)
        self.assertEqual(p.reimplantar("api"), {"novo": "novo", "de": "d1"})
        (m,) = self._mutacoes()
        self.assertIn("deploymentRedeploy", m["query"])
        self.assertEqual(m["variables"], {"id": "d1"})

    def test_reiniciar_o_no_ar_e_nao_o_que_falhou(self):
        p = self.prov([self._lista("FAILED", "SUCCESS"), {"data": {"deploymentRestart": True}}])
        p.escrita_liberada = True
        p._servicos = dict(self.PROJETO)
        self.assertEqual(p.reiniciar("api"), "d1")
        self.assertEqual(self._mutacoes()[0]["variables"], {"id": "d1"})

    def test_sem_nada_no_ar_nao_refaz_nada(self):
        from provedores.railway import ErroProvedor
        p = self.prov([self._lista("CRASHED", "SKIPPED")])
        p.escrita_liberada = True
        p._servicos = dict(self.PROJETO)
        with self.assertRaises(ErroProvedor):
            p.reimplantar("api")
        self.assertEqual(self._mutacoes(), [])

    def test_logs_pegam_o_no_ar_e_nao_o_pulado(self):
        p = self.prov([self._lista("SKIPPED", "SUCCESS"), {"data": {"deploymentLogs": []}}])
        p._servicos = dict(self.PROJETO)
        r = p.logs("api")
        self.assertEqual(r["deploy"]["id"], "d1")
        self.assertEqual(self.enviados[-1][1]["variables"]["id"], "d1")

    def test_logs_do_ultimo_quando_pedido_e_recusa_sem_no_ar(self):
        from provedores.railway import ErroProvedor
        p = self.prov([self._lista("FAILED", "SUCCESS"), {"data": {"deploymentLogs": []}}])
        p._servicos = dict(self.PROJETO)
        self.assertEqual(p.logs("api", ultimo=True)["deploy"]["id"], "d0")
        p = self.prov([self._lista("CRASHED")])
        p._servicos = dict(self.PROJETO)
        with self.assertRaises(ErroProvedor) as ctx:
            p.logs("api")
        self.assertIn("--ultimo", str(ctx.exception))

    def test_definir_nao_redeploya(self):
        p = self.prov([{"data": {"variableUpsert": True}}])
        p.escrita_liberada = True
        p._servicos = dict(self.PROJETO)
        p.definir("api", "PORT", "3001")
        self.assertTrue(self.enviados[0][1]["variables"]["input"]["skipDeploys"])


# ---------------------------------------------------------------- os hooks

def hook(nome, payload, raiz, config=None):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=raiz)
    if config is not None:
        caminho = os.path.join(raiz, "config-teste.json")
        with open(caminho, "w", encoding="utf-8") as fh:
            json.dump(config, fh)
        env["CLAUDE_HOOKS_CONFIG"] = caminho
    r = subprocess.run([sys.executable, os.path.join(HOOKS, nome)], input=json.dumps(payload),
                       capture_output=True, text=True, env=env)
    return r.returncode, r.stderr


class TestCheckImplantacao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = self.tmp.name
        os.makedirs(os.path.join(self.raiz, "docs", "artifacts"))
        self.alvo = os.path.join(self.raiz, "docs", "artifacts", "implantacao.yml")
        with open(self.alvo, "w", encoding="utf-8") as fh:
            fh.write(ARTEFATO)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, conteudo, caminho=None):
        return hook("check-implantacao.py", {"tool_name": "Write", "tool_input": {
            "file_path": caminho or self.alvo, "content": conteudo}}, self.raiz)

    def test_artefato_valido_passa(self):
        self.assertEqual(self.write(ARTEFATO)[0], 0)

    def test_producao_operar_e_bloqueado(self):
        rc, err = self.write(ARTEFATO.replace("autonomia: observar\n    credencial: { variavel: TOKEN_LEITURA",
                                              "autonomia: operar\n    credencial: { variavel: TOKEN_LEITURA"))
        self.assertEqual(rc, 2)
        self.assertIn("Como corrigir", err)

    def test_edit_que_sobe_producao_e_bloqueado(self):
        rc, _ = hook("check-implantacao.py", {"tool_name": "Edit", "tool_input": {
            "file_path": self.alvo, "old_string": "autonomia: observar\n    credencial: { variavel: TOKEN_LEITURA",
            "new_string": "autonomia: operar\n    credencial: { variavel: TOKEN_LEITURA"}}, self.raiz)
        self.assertEqual(rc, 2)

    def test_token_colado_e_bloqueado(self):
        rc, _ = self.write(ARTEFATO + "\ntoken: 3f2a9c1e-1111-4a2b-9c3d-0123456789ab\n")
        self.assertEqual(rc, 2)

    def test_outro_arquivo_nao_e_julgado(self):
        self.assertEqual(self.write("autonomia: operar", os.path.join(self.raiz, "outro.yml"))[0], 0)


class TestBibliotecaAntiga(unittest.TestCase):
    """Os hooks do kit não podem cair com a _hooklib de um repositório mais antigo (o gateway não tem config())."""

    def setUp(self):
        import shutil
        self.tmp = tempfile.TemporaryDirectory()
        self.hooks = os.path.join(self.tmp.name, "hooks")
        os.makedirs(self.hooks)
        for nome in ("guard-dangerous-commands.py", "check-implantacao.py", "_kit_compat.py"):
            shutil.copy(os.path.join(HOOKS, nome), self.hooks)
        with open(os.path.join(self.hooks, "_hooklib.py"), "w", encoding="utf-8") as fh:
            fh.write("import json, sys\n"
                     "def read_input():\n    return json.load(sys.stdin)\n"
                     "def block(t, f, h):\n    print('[antiga] BLOQUEADO', t, 'Como corrigir:', h, file=sys.stderr); sys.exit(2)\n")
        artefato_dir = next(p for p in (os.path.join(HOOKS, ".."), os.path.join(HOOKS, "..", "implantacao"))
                            if os.path.exists(os.path.join(p, "artefato.py")))
        shutil.copy(os.path.join(artefato_dir, "artefato.py"), self.hooks)

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, nome, payload, config=None):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.tmp.name)
        env.pop("CLAUDE_HOOKS_CONFIG", None)
        if config is not None:
            with open(os.path.join(self.hooks, "config.json"), "w", encoding="utf-8") as fh:
                json.dump(config, fh)
        r = subprocess.run([sys.executable, os.path.join(self.hooks, nome)], input=json.dumps(payload),
                           capture_output=True, text=True, env=env)
        return r.returncode, r.stderr

    def test_guard_com_biblioteca_antiga_continua_bloqueando(self):
        rc, err = self.rodar("guard-dangerous-commands.py", {"tool_name": "Bash", "tool_input": {"command": "git push origin main"}})
        self.assertEqual(rc, 2, err)                      # sem config: modo antigo, nenhum push
        self.assertIn("BLOQUEADO", err)
        rc, _ = self.rodar("guard-dangerous-commands.py", {"tool_name": "Bash", "tool_input": {"command": "git push origin feat"}},
                           config={"push": {"protegidos": ["main"]}})
        self.assertEqual(rc, 0)                           # o config.json ao lado é lido mesmo sem config() na lib
        rc, _ = self.rodar("guard-dangerous-commands.py", {"tool_name": "Bash", "tool_input": {"command": "git status"}})
        self.assertEqual(rc, 0)

    def test_check_implantacao_com_biblioteca_antiga(self):
        alvo = os.path.join(self.tmp.name, "docs", "artifacts", "implantacao.yml")
        rc, err = self.rodar("check-implantacao.py", {"tool_name": "Write", "tool_input": {
            "file_path": alvo, "content": ARTEFATO.replace("autonomia: observar\n    credencial: { variavel: TOKEN_LEITURA",
                                                          "autonomia: operar\n    credencial: { variavel: TOKEN_LEITURA")}})
        self.assertEqual(rc, 2, err)


class TestGuard(unittest.TestCase):
    LIBERADO = {"nome": "teste", "push": {"protegidos": ["main"]}}
    LEGADO = {"nome": "teste"}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def rc(self, comando, config=None):
        return hook("guard-dangerous-commands.py", {"tool_name": "Bash", "tool_input": {"command": comando}},
                    self.tmp.name, config or self.LIBERADO)[0]

    def test_sem_config_de_push_nenhum_push_passa(self):
        self.assertEqual(self.rc("git push origin feat/x", self.LEGADO), 2)
        self.assertEqual(self.rc("git status", self.LEGADO), 0)

    def test_push_fora_da_main_passa(self):
        for c in ("git push origin feat/x", "git push -u origin stage", "git -C /r push origin stage",
                  "git push origin HEAD:stage", "FOO=1 git push origin feat", "git push --follow-tags origin stage",
                  "git add . && git commit -qm x && git push origin stage"):
            self.assertEqual(self.rc(c), 0, c)

    def test_main_e_protegida_por_qualquer_forma(self):
        for c in ("git push origin main", "git push origin HEAD:main", "git push origin HEAD:refs/heads/main",
                  "git -C /r push origin main", "git push origin stage && git push origin main",
                  "cd x; git push origin feat:main"):
            self.assertEqual(self.rc(c), 2, c)

    def test_force_amplo_apagar_e_implicito(self):
        for c in ("git push -f origin feat", "git push --force origin feat", "git push --force-with-lease origin feat",
                  "git push origin +feat", "git push -uf origin feat", "git push origin :feat", "git push -d origin feat",
                  "git push --all origin", "git push --mirror origin", "git push", "git push origin",
                  "git push origin HEAD", "git push origin $BRANCH", "git push origin $(git branch --show-current)"):
            self.assertEqual(self.rc(c), 2, c)

    def test_push_embutido_nao_pode_ser_julgado(self):
        self.assertEqual(self.rc('bash -c "git push origin stage"'), 2)
        self.assertEqual(self.rc('sh -c "git push origin main"; git push origin stage'), 2)

    def test_mensagem_de_commit_nao_e_push(self):
        for c in ('git commit -m "o guard julga git push origin main pelo destino"',
                  "git add . && git commit -qm 'nada de git push --force' && git push origin stage",
                  "git commit -q -F - <<'EOF'\nfeat: agora o git push origin main e recusado\n\nCorpo.\nEOF"):
            self.assertEqual(self.rc(c), 0, c)

    def test_texto_que_executa_continua_julgado(self):
        for c in ("bash <<'EOF'\ngit push origin main\nEOF",
                  'bash -c "git push origin main"',
                  "git commit -m 'x' && git push origin main",
                  'git commit -m "$(git push origin main)"',
                  'git commit -m "`git push origin main`"'):
            self.assertEqual(self.rc(c), 2, c)

    def test_protegido_por_padrao(self):
        cfg = {"nome": "t", "push": {"protegidos": ["main", "release/*"]}}
        self.assertEqual(self.rc("git push origin release/2026-10", cfg), 2)
        self.assertEqual(self.rc("git push origin feat/release", cfg), 0)

    def test_a_main_nao_chega_por_outra_porta(self):
        self.assertEqual(self.rc("gh pr merge 12 --squash"), 2)
        self.assertEqual(self.rc("gh api -X PUT repos/o/r/pulls/12/merge"), 2)

    def test_railway_so_pela_porta(self):
        for c in ("railway up", "railway variables", "npx @railway/cli up", "npx -y railway logs",
                  "curl -s https://backboard.railway.com/graphql/v2 -d '{}'"):
            self.assertEqual(self.rc(c), 2, c)
        for c in ("cat apps/api/railway.json", "grep -rn railway docs/", "task implantacao:status -- stage"):
            self.assertEqual(self.rc(c), 0, c)

    def test_a_base_continua(self):
        for c in ("git reset --hard", "git clean -fd", "npm publish", "kubectl apply -f x"):
            self.assertEqual(self.rc(c), 2, c)


if __name__ == "__main__":
    unittest.main()
