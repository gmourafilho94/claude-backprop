# claude-orchestrator

> No GitHub: `gmourafilho94/claude-backprop`. A pasta local continua `claude-orchestrator`.

O repositório que **possui o framework** de trabalho com o Claude Code usado nos demais
repositórios de `~/repositories` — a fonte de verdade do *como trabalhamos*, separada da fonte de
verdade de cada domínio (que continua em cada repositório).

Hoje ele guarda o **desenho**, o **acompanhamento** e o **kit** ([`kit/base/`](kit/base/README.md), versão
em `kit/base/framework.json`, colhido da frota em 2026-11-23; mais `kit/implantacao/` e `kit/pr/`). O kit
antigo, `fast_hub_front/claude-framework/`, fica como histórico.

| Pasta | O que é |
|---|---|
| `docs/framework/` | **A referência completa do framework** — o que é cada peça, o loop da mudança, instalação, frota e lacunas |
| `docs/desenho/` | As decisões de desenho do framework — a mais recente é o **backpropagation**: expectativa → diff → causa → ajuste |
| `docs/acompanhamento/` | Onde medimos se o desenho funciona nos casos reais (FastHub e LeadsHug) |

Origem do framework: `gateway_unifast/GUIA-IMPLEMENTACAO.md` e
`gateway_unifast/docs/guides/framework-e-loop-multi-repo.md`. Auditoria da frota (2026-08-19):
<https://claude.ai/code/artifact/aab3e3ca-ee03-43ed-a43e-e071d01e25a1>.

## Como usar o framework

O framework é o modo de trabalhar com o Claude Code: cada mudança abre com uma **ficha** que diz o que deve
acontecer, e fecha com um **confronto** entre o esperado e o que o diff fez. A divergência ganha uma causa
(`E` expectativa, `I` implementação, `R` faltava regra, `D` decisão), e as causas que se repetem viram ajuste
do próprio framework ([desenho 0001](docs/desenho/0001-backpropagation-do-framework.md),
[0011](docs/desenho/0011-a-manutencao-e-promocao.md)).

### Instalar num repositório

A instalação acontece **no repositório alvo**, numa sessão interativa do Claude Code aberta lá. O `claude -p`
não escreve em `.claude/**`, e nada deste repositório escreve nos outros (regra 4).

1. Num branch do repositório alvo, com a árvore limpa, copie de [`kit/base/`](kit/base/README.md):
   - `claude/` para `.claude/`;
   - `docs/` para `docs/`;
   - as tasks de `modelo/Taskfile.framework.yml` para o `Taskfile.yml`.

   Num repositório já instalado, compare arquivo por arquivo: a regra de domínio fica, e o mecanismo novo
   entra por cima. O [`MANIFESTO.md`](kit/base/MANIFESTO.md) lista cada arquivo, de onde veio e o que ainda
   está «a decidir».
2. Grave `.claude/framework.json` com a versão do `kit/base/framework.json`. É essa versão que a manutenção
   compara depois.
3. Na primeira hora, siga o [capítulo 7](docs/framework/07-instalacao-e-kit.md#a-primeira-hora-depois-de-instalar):
   - o `CLAUDE.md` sem nenhum `AJUSTE:`, com as regras de domínio numeradas;
   - os comandos reais no `Taskfile.yml`;
   - o `config.json` dos hooks, com os comandos destrutivos da pilha, os caminhos sintéticos e as camadas;
   - o `settings.json`, com o `allow` da pilha e o `deny` do que é irreversível, e nunca `defaultMode`.
4. Rode `task hooks:test`. A suíte tem de estar verde, com casos contra o `config.json` real.
5. Faça o commit `chore(framework): instala o framework vX.Y.Z` **lá**, revisado.

Peças opcionais, cada uma com o seu README de instalação:

- [`kit/implantacao/`](kit/implantacao/README.md): deploy declarado, com autonomia por ambiente (0004) e a infra
  aplicada por plano (0010);
- [`kit/pr/`](kit/pr/README.md): o fluxo de PR próprio, com `/preflight-pr`, `/resolve-pr` e `/watch-pr` (0009).

### Rodar nos projetos: o loop de uma mudança

Dentro do repositório, numa sessão do Claude Code:

| Passo | O que você faz | O que o framework faz |
|---|---|---|
| 1. `/expectativa <pedido com origem>` | lê a ficha e os testes vermelhos, e aprova | o `qa-tester` cria `docs/mudancas/M-NNNN-*.md` com O quê, Como, `arquivos:` e Pronto quando, e escreve os testes que falham pelo motivo certo |
| 2. Implementar | acompanha | o hook de escopo recusa escrita fora de `arquivos:`; os guardrails barram segredo, comando destrutivo e quebra de fronteira |
| 3. `/confrontar M-NNNN` | lê o veredito | `task confrontar` compara o diff com a ficha, os mutantes provam os testes, e o `## Confronto` sai com CONFORME ou DIVERGE e a causa de cada divergência |
| 4. `/session-end` | aprova o commit | o diff é lido, a decisão vira ADR, o aprendizado vira doc, e o `TODO.md` é atualizado |

Para conduzir um repositório daqui, use `claude -p` no diretório dele, no branch de trabalho. A sessão é
dele, e você aprova nos pontos de parada. As regras desse modo estão no
[capítulo 6](docs/framework/06-multi-repo.md).

### Daqui: medir e manter

| Comando | Para quê |
|---|---|
| `task rodada:frota` | captura fichas, git, inbox e transcrições de todos os repositórios, só lendo, e faz append em `docs/acompanhamento/rodadas.csv`. Vai no cron, de 30 em 30 min; a linha está em [`fasthub-e-leadshug.md`](docs/acompanhamento/fasthub-e-leadshug.md) |
| `task rodada:capturar -- <repo> [M-NNNN]` | o mesmo, para um repositório ou uma ficha |
| `task rodada:ver` | resume o que há para debater |
| `task rodada:test` · `task kit:test` | as suítes do coletor e do kit |

A manutenção ([0011](docs/desenho/0011-a-manutencao-e-promocao.md)) compara o `.claude/` de cada instalação com
o kit. Para cada ajuste que nasceu num produto, você decide entre promover, manter local e descartar. O que
é promovido sobe para `kit/base/` com caso na suíte, a versão sobe, e o ajuste chega aos outros
repositórios pela próxima instalação feita lá.
