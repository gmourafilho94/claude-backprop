# 0009 — O PR próprio: checar antes da revisão, resolver depois, e uma vigia que dispara os dois

- **Status:** aceito — 2026-10-16 (proposto e aceito no mesmo dia)
- **Decisores:** Gabriel, 2026-10-16, em quatro passos:
  - «vamos elaborar skills relativas à PRs, como um /resolve-pr e /auto-check-pr»: a checagem antes da
    revisão, no kit genérico, com o lucida primeiro;
  - «o pre flight deve fazer em uma sessão diferente […] para poder ter nada de contexto sobre o
    trabalho»: forma, contexto e mecânica, sem julgar o código;
  - «para o resolve-pr seria exatamente fazer a revisão, em sessão também a parte, para não ter
    interferência»;
  - os modelos por papel (Haiku, Sonnet e Opus), o PR de outro usuário como `/review-pr`, e «talvez um que
    fique escutando ativamente mudanças no PR para ativar os loops», que dispara até a parada.

  O loop principal fez o desenho.
- **Estende:** o capítulo 3 da referência (comandos). Não muda o `/review-pr`, que continua sendo do
  revisor.
- **Aplicado em:** `kit/pr/` (2026-10-16), com a suíte em `task kit:test`; instalação no lucida pendente

## Contexto

O framework tem comando para quem **revisa** um PR: o `/review-pr` do lucida, com revisores em paralelo,
compilador, `--post`, `--check` e `--close`. Ele proíbe corrigir, e está certo: revisor não corrige o que
revisa. Mas não há comando para quem é **autor** do PR. Em 2026-10-15/16 isso custou caro, de três jeitos.

**O pedido de resolver virou revisão.** Três vezes no mesmo dia (#195, #196, #199), o Gabriel pediu para
cuidar das revisões de um PR dele, e a sessão rodou o `/review-pr`, o único comando que existia. No #196,
isso pôs mais 26 threads num PR que já tinha 40 (memória `resolver-revisao-de-pr`). O fluxo que
funcionou foi montado à mão, daqui. Foram cinco rodadas do revisor no #196 até a aprovação, e 114 threads.

**As voltas mecânicas chegaram ao revisor.** O que custou uma volta inteira em algum dos três PRs, e que
uma checagem antes de pedir revisão teria pego:

| Volta | Onde | O que uma checagem mecânica vê |
|---|---|---|
| PR aberto contra a `main`, quando o lucida manda mirar a `staging` | #195, #196, #199 | base ≠ a base do repositório |
| Trocar a base não dispara o CI (`ci.yml` só escuta `opened`, `synchronize`, `reopened`) | #195, #199 | nenhum check no head atual |
| Conflito com a `staging`, que andou com o #185 | #195, #199 | `mergeable = CONFLICTING`, branch atrás da base |
| A porta 27018 da integração ocupada por outro produto | #195 | a porta fixa da suíte já em uso |
| A listagem de threads parou em 100 e mostrou "0 abertas" com 12 novas | #196, rodada 5 | paginação, que o `/review-pr` também não faz (`first: 50`) |
| As linhas citadas nas respostas apontavam para o commit anterior | #196, rodadas 3 a 5 | remapear `l.N` entre commits |

A primeira linha é regra do lucida, e não do framework. O ADR-0020 de lá (2026-10-13) manda todo PR mirar
a `staging`; a `main` só recebe a promoção `staging` → `main`, que se abre sozinha. Os três PRs foram
abertos contra a `main`, um bot de lá avisou, e a base foi trocada à mão. A checagem genérica é "o PR mira
a base que o repositório manda", e a base vem do config de cada um.

**O contexto do autor interferiu.** O autor sabe o que quis dizer, e o revisor só tem o PR. No #196, o
revisor apontou na rodada 5 que o ADR citava um "contrato da Fase 0+1" que não existe em lugar nenhum do
repositório. A sessão que escreveu o ADR conhecia o contrato, porque o tinha escrito. Quem lê o PR sem
esse contexto vê o buraco na primeira leitura. E as rodadas 2 a 5 do #196 foram resolvidas pela mesma
sessão que escreveu o ADR, julgando as threads sobre o próprio texto, com a conversa crescendo a cada
rodada.

E dois erros de julgamento que se repetiram:
- **A passada adversarial a cada rodada abria perguntas novas.** O que fechou foi a passada "só
  coerência" sobre o que a rodada mudou (memória `lucida-multi-tenancy-fase-0-1`).
- **Escolha de engenharia que muda o que o usuário vê passou como engenharia.** Na rodada 5 do #196, quatro
  delas (convite legado, teto da sala de espera, transição, botão novo) só não foram ao revisor sem aval
  porque a sessão parou antes do push.

## Decisão

### 1. Três peças, e o papel decide qual

| Peça | Para quê | Onde roda |
|---|---|---|
| `/preflight-pr [<n>]` | O PR está em condição de ser revisado? Antes de pedir revisão, ou a próxima rodada | sessão própria, disparada |
| `/resolve-pr <n>` | Atender a revisão de um PR **seu** | sessão própria, disparada |
| `/watch-pr` | Escutar os PRs e disparar o comando certo até a parada | a sessão ativa, com um script |

**PR de outro usuário é revisão, e fica com o `/review-pr`**, na sessão ativa, que tem o contexto da
revisão. O `/resolve-pr` não atende PR de outro: o primeiro passo dele confere se o autor do PR é o usuário
do `gh` e, se não for, para e aponta o `/review-pr`. Essa conferência é uma consulta à API, sem modelo. Se o
usuário pede "a review" de um PR que é dele e tem threads abertas, a sessão pergunta numa linha se é
revisar ou resolver.

### 2. Sessão própria: quem chama nunca faz o trabalho

O `/preflight-pr` e o `/resolve-pr` disparam `claude -p` no diretório do repositório (o resolve, no
worktree do PR). Quem chama tem o contexto do trabalho, e esse contexto é a interferência: ele lê no PR o
que quis dizer, e não o que está escrito. Um subagente da sessão que chama não serve, porque o prompt dele
é escrito por essa sessão, e o viés vai junto.

- **O que a sessão disparada recebe:** o número do PR e as instruções do kit. O `/resolve-pr` recebe também,
  a partir da segunda rodada, o relato da anterior (`.claude/reviews/pr-<n>-resolve.md`). O relato é
  estado do PR, como o `pr-<n>.md` do `/review-pr`: diz o que já foi decidido, para a rodada nova não
  reabrir. A intenção do autor que não está no PR, no código ou no relato não chega a ela. Se ela precisar
  dessa intenção para responder, a pergunta vira C (abaixo).
- **Quem chama faz a ponte:** traz a parada ao usuário e retoma a mesma sessão por `--resume` com as
  respostas e o aval.
- **Uma sessão nova por rodada.** Para a mesma troca de texto, retomar uma sessão longa custou US$ 44, e
  abrir uma nova, US$ 0,95 (o contrato do lucida, 2026-10-16).
- **Visibilidade:** todo disparo leva o vigia da transcrição (`scripts/vigia_do_disparo.py` daqui, ou o
  equivalente do kit), como os outros disparos da frota.

### 3. O modelo segue o papel

É a regra do guia de origem: Opus onde a decisão é ambígua e o erro é caro de reverter; Sonnet onde o padrão
está estabelecido; Haiku onde a tarefa é consulta. Cada papel é um agente do kit, com o `model` no
frontmatter.

| Papel | Modelo | Em qual peça | O que faz |
|---|---|---|---|
| `pr-forma` | Haiku | preflight | Confere a forma e a estrutura, item a item, contra a lista do kit |
| `pr-relator` | Sonnet | preflight | Monta o relato e escreve a descrição do PR que faltar ou estiver incompleta, como proposta |
| `pr-triador` | Haiku | resolve | Classifica cada thread nova em A, B, C ou D, com a evidência (`arquivo:linha` lido) |
| `pr-planejador` | Opus | resolve | Revisa toda classificação, reclassifica o que precisar, analisa e escreve o plano: o que muda, onde, e a resposta de cada thread |
| `pr-escritor` | Sonnet | resolve | Executa o plano: as correções no código ou no documento e as respostas. Não decide nada que não esteja no plano |

**O Haiku classifica e o Opus responde pela classificação.** A classificação que mais custa errar é
separar B de C. Isso é julgamento, e o Haiku é o modelo de consulta. Então:
- o `pr-triador` marca C na dúvida;
- o `pr-planejador` revisa toda classificação antes de planejar.

O custo de um C a mais é uma pergunta. O de um B errado é uma decisão de produto tomada sem o usuário.

### 4. O mecânico é script, e o julgamento é do agente

Coleta mecânica, debate humano, como no acompanhamento. Os scripts ficam em `.claude/pr/` e são testados
sem rede:

| Script | O que faz |
|---|---|
| `pr_threads.py listar <n>` | Todas as threads, **paginadas**, com abertura, última resposta, autor e se são do usuário. Separa as abertas, as novas desde um SHA e as **de outro revisor fechadas sem correção**, que também recebem resposta |
| `pr_threads.py responder <n> <arquivo.json>` | Posta as respostas e fecha **só as threads que o usuário abriu**. As de outro revisor ficam abertas para ele |
| `pr_threads.py remapear <de> <para> <arquivo>` | Troca cada `arquivo:l.N` citado pela linha equivalente no commit novo (difflib entre os dois) |
| `preflight_pr.py <n>` | As checagens da tabela do Contexto, com saída `OK \| AÇÃO \| FALHA` por item e o comando que corrige |
| `pr_estado.py <n>` | Autor, papel do usuário, head, base, `mergeable`, checks, revisões e threads desde a última leitura. É o que o `/watch-pr` compara |

**O que é de cada repositório vem do config, e não do comando:** o bloco `pr` do
`.claude/hooks/config.json`. Ele guarda:
- a base dos PRs;
- os eventos que disparam o CI;
- a tarefa de verificação;
- as portas fixas da suíte;
- os rótulos proibidos (no lucida, `agent`, que acorda a esteira do Álvaro);
- o prefixo do worktree;
- a política de atualização com a base.

Sem o bloco, o comando usa a base padrão do repositório e avisa.

### 5. `/preflight-pr`: revisável e bem montado

A sessão disparada lê o que o revisor vai ler, e só isso: título, descrição, commits, diff, threads e o
repositório no head do PR. Ela não edita código e não escreve no GitHub.

- **Forma e estrutura** (`pr-forma`, Haiku):
  - a descrição diz o que muda e por quê;
  - o diff faz o que a descrição diz, e não mais;
  - não há arquivo fora do escopo nem mudança solta;
  - o tamanho cabe numa revisão;
  - tudo que o PR cita (documento, ADR, contrato, issue, decisão) existe no repositório ou no link.
- **Mecânica** (`preflight_pr.py`): a base, o CI no head atual, o conflito com a base, o `git diff --check`,
  o rótulo proibido e a porta fixa ocupada.
- **Relato e descrição** (`pr-relator`, Sonnet): o relato item a item, que termina com "pronto para pedir
  revisão" ou com o que falta. Se a descrição é o que falta, a proposta dela vai junto, pronta para colar.
- **Não julga se o código está certo.** Isso é do revisor.
- **Quem corrige é a sessão do autor,** com o relato na mão. O que fica na máquina se corrige direto. O que
  escreve no GitHub é perguntado antes: trocar a base (com `gh api -X PATCH`, porque o `gh pr edit` falha
  no lucida), fechar e reabrir para disparar o CI, atualizar com a base, trocar a descrição.

### 6. `/resolve-pr`: o fluxo do #196, com as paradas no lugar

Os passos da sessão disparada:

1. **Isolamento:** lock no `.claude/reviews/pr-<n>.lock`, no mesmo lugar do `/review-pr`, porque resolver
   e revisar o mesmo PR em duas sessões colide. O worktree é o `../<repo>-resolve-pr-<n>`, no head.
2. **Atualizar com a base por merge** quando o PR já tem thread citando SHA. Os SHAs revisados ficam e não
   há force-push. Rebase só sem revisão nenhuma.
3. **Triagem** (`pr-triador`): cada thread nova, com o código conferido no head:
   - **A, mecânico:** aplica;
   - **B, engenharia clara:** aplica;
   - **C, muda o que o usuário vê ou é produto:** vira pergunta, numa pauta se passar de quatro;
   - **D, contestar:** vira resposta com o argumento.

   O critério do C é o efeito, e não o tamanho: uma escolha de engenharia que muda tela, fluxo, link ou
   permissão do usuário final é C.
4. **Análise e plano** (`pr-planejador`): confirma ou reclassifica cada item e escreve o plano.
5. **Execução** (`pr-escritor`): aplica o plano no worktree e redige as respostas.
6. **Verificação:** a tarefa de verificação do config, mais uma passada **só de coerência** do
   `pr-planejador` sobre o diff da rodada. Nunca uma revisão adversarial do PR inteiro.
7. **Parada:** a tabela thread → status → resposta em rascunho, as perguntas C e o commit local. Nada sai
   da máquina.
8. **Com o aval** (por `--resume`):
   - as respostas C entram no plano, e o `pr-escritor` as aplica;
   - push fast-forward, com `--force-with-lease` só se houve rebase;
   - as linhas remapeadas e a resposta em **toda** thread da rodada;
   - o fechamento só das threads do autor.

   Dívida que a rodada achou vira marcador `#ISSUE-<SLUG>` com título e corpo, e a issue se abre com o
   aval, sem rótulo proibido.
9. **O merge é do humano.** O comando entrega `gh api -X PUT …/merge -f sha=<head>` e para.
10. **`--close`:** remove o worktree e o lock. O relato fica em `.claude/reviews/pr-<n>-resolve.md`.

### 7. `/watch-pr`: escuta e dispara até a parada

Roda na sessão ativa: um `/loop` que chama o `pr_estado.py` sobre os PRs abertos do repositório em que o
usuário é autor ou revisor, e compara com a última leitura. Não há modelo na detecção.

| Evento | No PR do usuário | No PR de outro |
|---|---|---|
| Revisão nova ou thread nova | dispara o `/resolve-pr` até a parada (passo 7) e avisa | — |
| Commit novo | — | avisa, e sugere o `/review-pr --check` |
| CI vermelho no head, ou conflito com a base | dispara o `/preflight-pr` e avisa | — |
| Aprovado e `MERGEABLE` | avisa, com o comando de merge com `sha=` | — |

- **Nada sai da máquina pela vigia.** Push, resposta em thread, fechamento de thread e merge continuam pedindo
  o aval do usuário.
- **No PR de outro, a vigia só avisa,** porque o `--check` do `/review-pr` fecha threads, e isso é escrita
  no PR de outra pessoa.
- **Um disparo por PR de cada vez.** Evento novo durante um disparo em curso espera o fim dele, e o lock do
  passo 6.1 garante isso.

### 8. Nasce no kit e chega pelo lucida

`kit/pr/` fica aqui, com a suíte em `task kit:test`. A primeira instalação é no lucida, numa sessão
interativa lá, porque `.claude/**` do alvo não se escreve por `claude -p` (memória `mexer-na-frota-daqui`).
O commit é lá e passa pela revisão do time, porque o `/review-pr` é deles.

## Consequências

- **O pedido ambíguo deixa de cair no comando errado.** O papel é conferido por consulta, no primeiro passo,
  e não pela leitura do pedido.
- **O revisor vê menos voltas de forma e de mecânica, e não menos achados de código.** O `/preflight-pr`
  não substitui o revisor e não se sobrepõe ao `/review-pr`.
- **O Opus entra só onde decide.** No preflight não há Opus. No resolve, ele não lê o PR inteiro: lê a
  triagem com a evidência e o código que ela aponta. O volume de leitura fica com o Haiku e a escrita com o
  Sonnet.
- **O disparo herda os limites do `claude -p` medidos na frota** (capítulo 10 e memória
  `mexer-na-frota-daqui`):
  - o trust do diretório;
  - o teto de 600 s para tarefa de fundo, por isso os subagentes rodam em primeiro plano;
  - o `.claude/**` do alvo, que não se escreve por `claude -p`. Um PR que mexe em `.claude/**` não se
    resolve por disparo: o comando diz isso e para.
- **A vigia ocupa uma sessão.** O `/loop` precisa de uma sessão viva. Quem acompanha de fora pelo tmux
  (memória `acesso-remoto-tailscale-tmux`) vê os avisos lá.
- **O lucida ganha peças que o time não pediu.** Por isso a instalação lá passa por PR revisado, e o
  `/review-pr` deles não muda. A paginação que falta nele vira sugestão no mesmo PR.
- **O fluxo que hoje mora em memória vira texto versionado.** As memórias `resolver-revisao-de-pr` e
  `lucida-pr-pela-staging-e-resolver-revisao` passam a apontar para o comando.

## Alternativas rejeitadas

- **Fazer o trabalho na sessão de quem chama, ou num subagente dela.** É o leitor com mais contexto e, por
  isso, o que menos vê o buraco do contexto. No resolve, é o autor julgando as threads sobre o próprio texto.
- **Retomar a mesma sessão de resolver a cada rodada.** O contexto acumulado é justamente a interferência, e
  o custo cresce com ele.
- **O Haiku decidindo a classificação sozinho.** B contra C é julgamento, e o erro custa uma decisão de
  produto tomada sem o usuário.
- **Opus em tudo.** Paga o modelo caro para ler o PR inteiro e para escrever o que o plano já decidiu.
- **O `/resolve-pr` atender PR de outro usuário.** No PR de outro, o usuário é revisor, e revisor não
  corrige o que revisa.
- **O preflight também revisar o código.** Antecipa achados, mas duplica o `/review-pr` e custa os
  revisores duas vezes por rodada.
- **A vigia fazer o ciclo completo,** com push e resposta sem novo aval. Ficou até a parada.
- **Um modo `--resolve` no `/review-pr`, ou um único `/pr` com subcomandos.** O comando do revisor proíbe
  corrigir, e essa regra é boa. Juntar os papéis num arquivo esconde o papel atrás de uma flag, e o engano
  de 2026-10-15 foi justamente de papel. E o `/review-pr` é do time do lucida.
- **Tudo como prompt, sem script.** A paginação e o remapeamento de linhas erraram em silêncio quando
  feitos à mão. O que tem resposta certa é script com teste.
- **Escrever direto no lucida, sem kit.** O orchestrator mexe em mais de um repositório com PR revisado.
  Um comando que nasce num produto carrega o domínio dele (capítulo 7).

## O que fica em aberto

1. **O limite de tamanho do PR.** Linhas, arquivos, ou os dois. Começa sem limite e com o tamanho só
   relatado; o número sai dos PRs medidos.
2. **A cadência da vigia.** Começa em 10 min, que é a ordem de grandeza da resposta do pipeline do Álvaro.
   O número sai do primeiro uso.
3. **Onde a pauta das perguntas C mora no repositório alvo.** Hoje é um artifact daqui (memória
   `pauta-para-decisoes-em-lote`). No alvo pode ser o mesmo artifact ou uma lista na conversa.

## Como verificar

- **`task kit:test`, sem rede, com fixtures de resposta da API do GitHub:**
  - `listar` com 114 threads em duas páginas devolve as 12 abertas da segunda página. É o caso da rodada 5
    do #196, que a listagem de uma página só deu como "0 abertas";
  - `responder` fecha só as threads cujo comentário de abertura é do usuário, e mantém abertas as de outro
    login, mesmo com resposta postada;
  - `remapear` entre duas versões-fixture (sintéticas, porque o ADR do lucida é conteúdo de produto) leva
    cada `l.N` de linha que não mudou à mesma linha na versão nova, e a de linha reescrita ao começo do
    trecho que a substituiu. A prova contra o ADR real (`610d0d7` → `4cc53bb`) roda uma vez, à mão, no
    lucida;
  - `preflight_pr.py` devolve `AÇÃO` para base `main` com config `staging`, para head sem check depois de
    trocar a base, para `CONFLICTING` e para porta fixa ocupada, e `OK` para o PR limpo;
  - `pr_estado.py` entre duas leituras-fixture detecta revisão nova, commit novo, CI vermelho e aprovação, e
    o mapa do `/watch-pr` escolhe o comando da tabela da decisão 7;
  - o `/resolve-pr` num PR de outro autor para no primeiro passo, sem disparar.
- **Os modelos:** o frontmatter de cada agente do kit declara o modelo da tabela da decisão 3, e o teste
  confere.
- **A sessão própria:** o prompt de cada disparo é um arquivo do kit, e o teste confere o que ele recebe:
  - o do `/preflight-pr`, só `<n>`;
  - o do `/resolve-pr`, só `<n>` e o caminho do relato da rodada anterior.
- **Contra casos reais:**
  - **Preflight:** contra o #196 no `610d0d7`, o relato aponta o "contrato da Fase 0+1" citado e
    inexistente, o mesmo nit da rodada 5. Contra o #196 no `cb06f41`, com base `main`, aponta a base.
  - **Resolve:** a rodada 5 do #196 refeita a partir do `610d0d7` classifica como C as quatro escolhas que
    o Gabriel aprovou.
- **No lucida, no primeiro PR depois da instalação.** Observável pela API do GitHub:
  - o número de rodadas do revisor até a aprovação e as threads por rodada, comparados com o #195, o #196
    e o #199;
  - zero volta da tabela do Contexto apontada pelo revisor;
  - nenhuma thread de outro revisor fechada pelo autor.
- **O papel:** pedir "a review do PR <n>" num PR do próprio usuário com threads abertas. A sessão pergunta
  revisar ou resolver, e não posta nada.
