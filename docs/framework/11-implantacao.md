# 11. Implantação — o agente opera stage, dentro do que o artefato declara

O que os desenhos [0004](../desenho/0004-implantacao-declarada-com-autonomia-por-ambiente.md),
[0005](../desenho/0005-lock-in-de-servicos-no-projeto-compartilhado.md),
[0006](../desenho/0006-o-valor-do-segredo-nunca-passa-pelo-agente.md) e
[0007](../desenho/0007-a-base-do-guard-vale-em-todo-repositorio.md) estabeleceram, como está em
2026-09-28. O mecanismo é o [`kit/implantacao/`](../../kit/implantacao/README.md); o piloto e a frota,
em [`acompanhamento/`](../acompanhamento/implantacao-piloto.md).

## A ideia

Antes, o agente escrevia o runbook e o Gabriel executava. O erro só aparecia na execução: o 503 do
primeiro deploy do FastHub, os sete defeitos da subida do Resultados, um segredo que passou por mensagem.
Agora o agente **implanta, lê o log, confere e reverte em stage**. A `main` e a produção continuam do
humano.

## As peças

| Peça | Onde | Para quê |
|---|---|---|
| **O artefato** | `docs/artifacts/implantacao.yml` | Onde o produto implanta: provedor, serviços, ambientes, autonomia, credencial, lock-in |
| **O adaptador** | `.claude/implantacao/adaptador.py` | A porta única, `task implantacao:<verbo> -- <ambiente> [servico]`. Aplica a política antes de qualquer chamada ao provedor |
| **O guard** | `.claude/hooks/guard-dangerous-commands.py` | Push julgado pelo destino. Railway só pela porta. A base que vale em todo repositório (0007) |
| **O `check-implantacao`** | `.claude/hooks/` | Recusa escrever o artefato fora da regra |
| **O registro** | `.implantacao/registro.jsonl`, fora do git | Toda chamada, permitida ou recusada. É observação, não relato |

## A trava tem duas metades (0004 + 0005)

1. **A credencial fixa o ambiente.** O token de projeto do Railway vale para **um ambiente de um projeto**.
   O adaptador pergunta ao Railway de qual ambiente ele é (`projectToken`) antes de qualquer outra chamada.
   Produção não tem token de escrita nesta máquina.
2. **O lock-in fixa os serviços.** A frota divide um projeto (`Unifast Products`, 22 serviços), e o token de
   stage enxerga todos. No primeiro `descobrir`, o dono escolhe os serviços do repositório, e o artefato os
   fixa **por id**. Nenhuma mutação recebe id de fora do lock-in. Banco pertence ao repositório, mas só
   se observa.

Por isso **a credencial se nomeia pelo projeto e pelo ambiente** (`RAILWAY_TOKEN_UNIFAST_STAGE`), não pelo
repositório. Ela fica em `~/.config/claude-implantacao/<NOME>`, com permissão 600.

## Autonomia por ambiente

| Nível | O agente pode | Onde |
|---|---|---|
| `nenhuma` | nada no provedor | produção, enquanto não houver credencial só de leitura |
| `observar` | `descobrir`, `status`, `logs`, `saude`, `variaveis` (nomes), `conferir` | o ponto de partida de toda instalação; produção com credencial de leitura |
| `operar` | + `publicar`, `implantar`, `reimplantar`, `reiniciar`, `reverter`, `definir`, `gerar-segredo`, `referenciar`, `fumaca` | stage, **depois do lock-in** |
| `provisionar` | criar e destruir ambiente | fase 2 (exige token de conta) |

## O segredo (0006 + 0007)

**O que se protege é o valor, não a manipulação.**
- O agente **gera** (`gerar-segredo`, só para o que o `env.yml` marca `gerado: sim`).
- O agente **referencia** (`referenciar` grava `${{servico.VAR}}`).
- O agente **define** só o que é `segredo: não`.
- O valor nunca entra no contexto do agente: nem no comando, nem na saída, nem no registro.
- A base do guard recusa **ler** segredo (`.env`, `~/.config/claude-implantacao/`, `printenv` de token).
- O segredo que só o usuário ou um terceiro tem continua com o dono, no painel, selado.

## O push e a `main`

- O push é livre para qualquer branch, **exceto os protegidos** (`config.json → push.protegidos`, com
  padrão, como `release/*`). É dito por extenso (`git push origin <branch>`) e nunca com force.
- A `main` não chega por outra porta: `gh pr merge`, a API do GitHub e um alias do git que aponte para push
  são recusados.
- O stage anda pelo branch `stage`: o `publicar` faz push com árvore limpa e verificação verde, e o
  provedor constrói de lá.
- Chegar à `main` é decisão humana. O desenho seguinte é **a `main` só por PR**, revisado por outra sessão
  com outro modelo.

## O que o piloto provou (fasthub_resultados, 2026-09-28)

- **Todos os verbos funcionaram com o token de projeto:** `descobrir`, `status`, `logs`, `variaveis`,
  `definir`, `referenciar`, `implantar`, `reverter`, `reimplantar` e `publicar`. O `skipDeploys` segura o
  deploy.
- **As sete `IAM_*` entraram sem ninguém digitar segredo**, e o login pelo IAM funcionou em stage.
- **Cada leitura do mundo real corrigiu o kit.** Alguns exemplos:
  - o último deploy nem sempre é o que está no ar (SKIPPED);
  - o Railway cria um deploy novo ao reverter;
  - obrigatória condicional precisa de `exige` por ambiente;
  - o projeto é compartilhado, e daí veio o lock-in.

## O que ainda não é

- **Os comandos do loop (`/session-end`) não sabem implantar.** O CD em stage é pedido à sessão
  explicitamente, até a manutenção formalizar.
- **Produção não tem credencial de leitura** (OAuth `project:viewer`).
- **O coletor não lê o `registro.jsonl`.** As implantações do aceite são contadas à mão.
- **Mudança com migração não tem volta pelo `reverter`:** o rollback do Railway não desfaz esquema.
