"""O provedor `manual`: os mesmos verbos, e cada um vira o passo que uma pessoa executa.

É o que torna o desenho agnóstico de verdade: um produto sem API de implantação (ou antes de ter
credencial) usa a mesma porta, e o adaptador diz o que falta e onde está o runbook.
"""


class PassoManual(Exception):
    pass


class Manual:
    nome = "manual"
    escrita_liberada = False

    def __init__(self, ambiente: str, runbook: str = None):
        self.ambiente, self.runbook = ambiente, runbook or "o runbook de implantação do repositório"

    def _passo(self, oque: str):
        raise PassoManual(f"{oque} no ambiente `{self.ambiente}` é passo de pessoa — veja {self.runbook}")

    def conferir_credencial(self, exigir_ids=True):
        return {}

    def descobrir(self):
        self._passo("descobrir os ids")

    def deploys(self, servico, n=5):
        self._passo(f"ver o status de `{servico}`")

    def logs(self, servico, tipo="deploy", n=200, ultimo=False):
        self._passo(f"ler os logs ({tipo}) de `{servico}`")

    def variaveis(self, servico):
        self._passo(f"listar as variáveis de `{servico}`")

    def dominios(self, servico):
        self._passo(f"achar o domínio de `{servico}` (ou declare `urls` no ambiente)")

    def implantar(self, servico, sha):
        self._passo(f"implantar `{servico}` em {sha[:10]}")

    def reimplantar(self, servico):
        self._passo(f"reimplantar `{servico}`")

    def reiniciar(self, servico):
        self._passo(f"reiniciar `{servico}`")

    def reverter(self, servico, para=None):
        self._passo(f"reverter `{servico}`")

    def definir(self, servico, nome, valor):
        self._passo(f"definir `{nome}` em `{servico}`")

    def variavel_existe(self, servico_nome, variavel):
        self._passo(f"conferir que `{servico_nome}` tem `{variavel}`")
