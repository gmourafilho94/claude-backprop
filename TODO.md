# TODO — claude-orchestrator

A fila deste repositório, em ordem. Cada item tem dono, dependência, critério de pronto e o que ele
pode quebrar — o mesmo formato dos outros repos.

## 1. O piloto do backpropagation — o primeiro loop fechado
- **Dono:** Gabriel (abre) → gateway_unifast (`/expectativa` → implementação → `/confrontar`)
- **Depende de:** nada — está tudo instalado
- **Estado (2026-08-26): FECHOU.** M-0001 `005f39e`→`cc827fe`, CONFORME em 1 confronto, 30
  observações em `rodadas.csv`, primeira linha da tabela preenchida. O que o loop devolveu ao
  framework: (a) causa `R` real — `confrontar.py:69` trata `testes:` como caminho e o `TEMPLATE.md`
  se contradiz → vai para o kit (item 4); (b) `arquivos:` ampliado 10→16 depois da implementação,
  com motivo, **sem causa atribuída pelo qa-tester** → decidir na manutenção se isso é `E` (a
  expectativa subestimou o raio da mudança) e se o desenho permite ampliar no meio; (c) o veredito
  do inbox nunca foi dado — a ficha fechou com a proposta `aguardando-veredito`; (d) o `## Confronto`
  tem ~150 linhas — custo a medir. Falta: `contracts:propagate` no stack e a fase 4 no painel
  (loop 2); o LeadsHug é o terceiro
- **Pronto quando:** M-0001 fecha com `## Confronto`, veredito e `causa:`; a primeira linha da tabela
  de `docs/acompanhamento/fasthub-e-leadshug.md` preenchida; depois `contracts:propagate` no stack e a
  fase 4 reentra no `fast_hub_front`
- **Regras que incidem:** 3 (só o observável)

## 1a. Caminho de stage do FastHub — o que a cascata à mão está tocando (2026-08-31)
- **Dono:** Gabriel (decisões, ops) → loops disparados daqui por `claude -p`
- **Feito:** `main.ts` em `'::'` (`65b1680`); e2e do painel contra o stack 15/15 depois do M-0002; `family: 0`
  já existia (`ab47f50`); `deploy-railway.md` carimbado (`8ae4034`)
- **Decisão (2026-08-31):** contrato `limite-de-taxa-por-ip-atras-de-um-bff` aprovado **como está** —
  login chaveia por e-mail, IP fica na borda; **condição de ordem: a fase 2 (Cloudflare, Managed
  Challenge, runbook) provada antes de a fase 1 subir em stage**. Referências lidas: OWASP Credential
  Stuffing / Authentication, NIST 800-63B, Cloudflare rate limiting. Adição futura, contrato separado:
  senhas vazadas no cadastro
- **Loop 5 fechado (2026-09-01):** fase 1 do limite de taxa entregue no núcleo (`08d6c09`), ⛔ sem deploy antes
  da fase 2. **Efeito colateral no runbook de e-mail:** a prova §1.1 (11 requisições com XFF forjado esperando
  `429` de `email-publico`) deixa de valer quando a fase 1 subir — a prova passa a ser da regra do Cloudflare;
  a fase 2 reescreve o §1.1 (a sessão do núcleo já anotou isso no TODO de lá). Ficha pequena pendente:
  verificação 3 do ADR-0021 mirando `login-backoffice`
- **Decisão (2026-09-01): stage sobe de `047f41c` (antes da fase 1 do limite de taxa), com o limitador
  antigo — por produto atrás do BFF — aceito como limitação conhecida; a fase 1 + Cloudflare vão para a v2.**
  Infra (Atlas, Resend, Railway) é o Gabriel
- **Preparação do stage (2026-09-01):** `railway.json` do núcleo criado (`e513f1c` na main; faltava desde
  `ab47f50` — o runbook dizia "bloqueado pela trava 1"); branch `stage` do núcleo = `047f41c` + `85a2ab9`;
  branch `stage` do painel = `034d0a8`. **Pushadas em 2026-09-01** (gateway `origin/stage`=`85a2ab9`, painel
  `origin/stage`=`034d0a8`; a `main` do gateway no remoto ficou em `08d6c09`, um atrás de `e513f1c` — só o
  `railway.json`, que a `stage` já tem). `deploy-railway.md` carimbado (`7602b31`: trava 1 fechada, railway.json
  pronto, branches do primeiro deploy)
- **Primeiro deploy (2026-09-01):** 503 no cadastro = runbook errado ("não definir PORT" × `${{nucleo.PORT}}`);
  Railway injetou 8080. Correção: `PORT=3000` explícito + porta literal no painel; runbook em correção no stack.
  Pedido para o painel: o `catch` de `chamarNucleo` logar código/causa no servidor (ficha pequena)
- **Pendente do Gabriel:** fase 2 (Cloudflare); runbook de e-mail (checklist:
  <https://claude.ai/code/artifact/65ee856d-2a30-4506-b2e3-39de6f92680d>); `TODO.md` e
  `docker-compose.yml` sujos no stack desde 25/08

## 1b. O coletor da rodada — feito em 2026-08-26, falta cobrir o fechamento
- **Dono:** loop principal
- **Estado:** `task rodada:capturar` lê ficha, git, inbox e transcrição; 13 relatos + 7 observações
  automáticas na rodada 1. O que ainda não captura: paradas para aprovação (quantas vezes o modelo
  parou e esperou), tempo por etapa, `task confrontar` colado no confronto, e a coluna
  `reclassificadas por pessoa` (nasce na manutenção — item 8)
- **Falta no coletor (2026-08-27):** contrato em `rascunhos/`/ADR `proposto` que toca arquivos de ficha
  recente (colisão entre sessões paralelas — caso ADR-0026 × M-0001); `depende_de_contrato` vazio com
  contrato anterior `em-andamento` no mesmo follower
- **Estado (2026-08-31):** 4 loops fechados (núcleo M-0001, painel M-0001, núcleo inline `::`, painel M-0002),
  ~110 observações; os loops 3 e 4 foram disparados daqui por `claude -p` em sessão própria do repo, com a
  pessoa aprovando nos pontos de parada — a cascata à mão, com o orchestrator como mão
- **Três lacunas medidas em 2026-09-28, na primeira captura do `fasthub_resultados` (M-0001 a M-0007,
  45 observações):**
  - **o veredito é o PRIMEIRO confronto.** As quatro fichas que fecharam CONFORME depois de um
    re-confronto (M-0001, M-0002, M-0004, M-0005) entram como DIVERGE. É o "falta cobrir o fechamento"
    deste item, agora com caso;
  - **as causas saem zeradas nas sete** (`E=0 I=0 R=0 D=0`), com o confronto cheio de `E` e `R`
    atribuídos: o qa-tester as escreve em tabela e em prosa, e o parser não as lê;
  - **a transcrição é procurada no projeto do repositório alvo**, e o loop destas sete fichas rodou a
    partir do `claude-orchestrator`: a transcrição dele está em `~/.claude/projects/` do orchestrator.
    O que o coletor achou foi a de OUTRA sessão, a que rodou dentro do Resultados.
- **Rodada de 2026-10-02 — o coletor consertado e o lucida dentro:**
  - **Atribuição por janela.** Cada evento da transcrição vai para uma ficha só (do nascimento dela ao commit
    que a fecha; subagente que cita `M-NNNN` vai para essa). Antes, a sessão inteira era pendurada em cada
    ficha do dia: o Resultados daria 569 linhas, e deu 106. O que cai fora de toda janela é `sessao:<id>`,
    com resumo. As transcrições dos subagentes entram pelos hooks que negaram — 15 negações nesta rodada.
  - **As causas do `## Confronto` são lidas** nos formatos que o `qa-tester` usa (caso de cada um na suíte).
    São um piso: ele escreve de ~20 jeitos, e o formato fixo está na pauta (D2).
  - **O loop por PR:** `.claude/reviews/pr-*.json` + o último veredito do `pr-*.md` + o merge no git (na main
    ou na pilha). O `rodada:frota` varre também `.claude/reviews/`.
  - **O csv limpo:** 101 linhas de transcrição do Resultados recapturadas pela janela, 4 vereditos que as
    fichas não sustentavam, 6 eventos da M-0002 pendurados na M-0001 do gateway e do painel (transcrição já
    apagada, sem recaptura), e as 13 linhas de veredito refeitas com as causas. 308 → 387.
  - **O cron nunca foi instalado** (o daemon roda; falta a linha) — por isso 11 fichas fechadas estavam fora
    do csv. E as transcrições somem em 30 dias. Ambos na pauta (F1, F2).
- **Pronto quando:** M-0001 fecha e `task rodada:ver` mostra a rodada inteira sem linha escrita à mão
- **Cron (2026-08-26):** `task rodada:frota` varre todos os repos com fichas; a linha do crontab está
  no `README` do acompanhamento. Rodar de 30 em 30 min captura o estado intermediário (working tree)
  que um `git log` depois não devolve

## 2. Este repositório sob o próprio framework
- **Dono:** loop principal (`.claude/**` nunca é delegado)
- **Depende de:** nada
- **Pronto quando:** `.claude/settings.json` (allow do loop, deny, sem `defaultMode`), `guard` +
  `check-docs-pt-br` com `config.json`, `task hooks:test` verde, `/session-end`
- **Regras que incidem:** 4, 5

## 3. Como medir sem viés — decidir antes do segundo loop
- **Dono:** Gabriel (reflexão em andamento) → desenho `0002-*`
- **Depende de:** 1 (uma amostra real para olhar)
- **Pronto quando:** `docs/desenho/0002-medicao-imparcial.md` aceito: baseline antes do piloto, o que
  é observado vs. relatado, confirmação cega da causa, log de bloqueios dos hooks, e o que o
  `task doctor` conta
- **Regras que incidem:** 2, 3

## 4. Extrair o kit para cá
> **2026-11-23: `kit/base/` 0.1.0 colhido da frota** (`d168934`), com 29 arquivos, origem e «a decidir» no
> `MANIFESTO.md` e 122 casos verdes em `task kit:test`. A 0.2.0 traz a varredura do raio no `/expectativa`.
> Ainda faltam: `testes:` com `arquivo::nome`, o `.pyc` no `auto-test-runner`, `instalar.py`/`verificar.py`, os
> oito itens «a decidir» e a primeira instalação por sessão num repositório.

- **Dono:** loop principal
- **Depende de:** 2
- **Pronto quando:** `kit/` com template, presets, `instalar.py`/`verificar.py` (de
  `fast_hub_front/claude-framework/`) mais o que a rodada de 2026-08-24 produziu: `check-bu-scope`
  parametrizado, `check-arvores-congeladas`, `sufixos_sinteticos`, `auto-test-runner` por app,
  `artifact-reminder` por config, `docs/mudancas/` + `/expectativa` + `/confrontar` + hook de escopo,
  CI com `guardrails`; manifesto `.claude/framework.json` com versão. **Duas peças novas, da
  instalação no `unifast_databricks` (2026-09-09):** (a) `check-camadas.py` — hook de direção de
  dependência dirigido por `config.json -> camadas` (`{arquivos, camada, proibido}`), com 13 casos
  em `tests/camadas.sh`; generaliza para qualquer "camada A não conhece camada B", não só medalhão;
  (b) o `check-secrets.py` **não pega** credencial devolvida por `return` (só atribuição
  `NOME = "valor"`) — o `configs.py` de lá tinha e-mail e senha num `except` e nenhum hook viu. A
  busca por AST ficou no teste de lá e precisa virar hook. **Correção herdada do loop 1
  (causa R, M-0001 do gateway):** `testes:` no formato `arquivo > describe > it` e `confrontar.py`
  conferindo `describe`/`it` no arquivo em vez de `os.path.exists`; o `TEMPLATE.md:11-12` com um
  formato só. O coletor daqui (`capturar_rodada.py`) já separa em ` > ` — não deixar os dois divergirem.
  **A `campo()` precisa cortar o `#` em todo campo da ficha:** o `expectativa_commit:` em 2026-10-05 e o
  `arquivos:` em 2026-11-09 (M-0020 do `unifast_iam`). Ver `10-lacunas-conhecidas.md`, «Lacunas do próprio kit»
  **Da M-0001 do `unifast_databricks` (2026-11-09), três somas:**
  - o `campo()` deu DIVERGE falso também ali;
  - o formato pytest `arquivo::nome` em `testes:` precisa valer, ao lado do `arquivo > describe > it`;
  - o `auto-test-runner.sh` passou `.pyc` de `__pycache__` ao pytest («no tests ran») e bloqueou a edição.

  **Da M-0003 do `unifast_databricks` (2026-11-11):** a task `confrontar` do `Taskfile.yml` não repassa
  `{{.CLI_ARGS}}`. `task confrontar -- M-0003` ignora o id, procura só fichas `em-execucao`/`confrontada`
  e responde «Nenhuma mudança em execução». O kit precisa do alvo como
  `python3 .claude/hooks/confrontar.py {{.CLI_ARGS}}`. Na mesma saída, o `status:` veio com o comentário
  do frontmatter colado: é a `campo()` de novo.

  **Da M-0007 do `unifast_databricks` (2026-11-12), três reincidências e uma nova:**
  - `confrontar.py:69` deu DIVERGE falso com `arquivo::teste` em `testes:` (o formato pytest, de novo);
  - o hook de escopo leu um `# comentário` no `arquivos:` como parte do caminho (a `campo()`, de novo);
  - o `auto-test-runner.sh` passou `.pyc` ao pytest outra vez;
  - **nova:** a edição de `.ipynb` gera diff cosmético (metadados e formatação de células) além da
    mudança pedida, o que suja o diff lido no confronto. Falta regra ou hook para notebook.

  **Do `orbit`, M-0012..M-0015 (2026-11-11/12):**
  - o hook de escopo une o `arquivos:` de todas as fichas `em-execucao`. Duas fichas em paralelo só
    ficam separadas se os conjuntos de arquivos forem disjuntos;
  - subagente (`react-frontend`, M-0014) editou por Bash (`cat >>`, `cp`), mesmo com a regra no prompt
    da sessão. A regra precisa ir no prompt de cada subagente, ou o Bash precisa de hook;
  - o `auto-test-runner.sh` dá «BLOQUEADO» falso em `.html`;
  - `--resume` de sessão longa para um ajuste pequeno custou US$ 14,23 (só tirar os `TEXTO:`).
    Para ajuste pequeno, sessão nova com o contexto no prompt;
  - a sessão `claude -p` não tem web. Fato externo (preço, política de dados) é o orchestrator quem
    mede e entrega num arquivo, como no `m0013-medidos.md`;
  - o CI do template: o `upload-artifact` travou depois dos testes verdes e segurou o deploy (Railway
    com «Wait for CI»). O passo das capturas fica com `if: failure()`, `timeout-minutes` e
    `continue-on-error` (`orbit` `f8d7d29`).

  **Do `orbit`, M-0021 (2026-11-19):** o `react-frontend` caiu num laço de «Output token limit hit», 11 vezes em
  30 min, sem commit. Ele tentava redigitar num Write o SVG do manual, que tem um `<metadata>` C2PA em base64. O
  vigia não viu, porque só mostra marcos; o orchestrator parou a sessão e retomou com «nenhum Write acima de ~3 KB».
  Três regras a levar para o kit:
  - a importação de marca limpa os metadados do SVG antes da ficha, como o PDF que vira SVG/PNG;
  - o prompt do subagente diz que arquivo grande nasce pequeno e cresce por Edit;
  - o `vigia_do_disparo.py` avisa quando há 3 ou mais «Output token limit hit» no mesmo subagente.

  **Do `fasthub_resultados`, M-0257 (2026-11-16; decisão do Gabriel na pauta pós-v1: «Regra no kit»):**
  - o confronto rodou só os arquivos da ficha. A ficha mudou o texto de uma linha de log, e um e2e
    fora da lista comparava essa linha por igualdade. São 6 vermelhos, pegos só pelo e2e inteiro
    rodado do orchestrator antes do merge. Regra a levar: quando a ficha muda um texto que se compara
    (log, mensagem, código de erro), o confronto procura o prefixo no repositório todo com `grep` e
    roda os arquivos que o citam. A M-0258 já aplicou a regra à mão.

  **Duas peças a levar para o kit:**
  - `config.json -> git_push: "branch-de-trabalho"` no `guard-dangerous-commands.py`, para repositório
    com fluxo de branch e PR. Bloqueia main/master, `--force`/`+ref`, `--delete`/`:ref`,
    `--mirror`/`--all`/`--tags`/`--prune` e push sem destino. Sem a chave, nada muda. Os casos estão em `tests/run.sh` de lá;
  - o `/expectativa` cita `docs/references/subagent-checklist.md`, e o arquivo não foi instalado.
- **Regras que incidem:** 1, 4

## 5. `task doctor` da frota
- **Dono:** loop principal
- **Depende de:** 3, 4
- **Pronto quando:** roda `verificar.py` contra todos os repos e imprime a matriz da auditoria de
  2026-08-19 (peças, versão do kit, `defaultMode` versionado, allow curinga, hook sem teste, local.json
  inchado, artefato atrasado, kanban parado, TODO vs. último commit) + os contadores do backprop
- **Regras que incidem:** 3, 4

## 6. `task fila` e `task cascata` no fasthub-stack
- **Dono:** tech-lead (desenho `0003-*`) → fasthub-stack
- **Achado de 2026-08-31 (loop 3, disparado por `claude -p` daqui):** os hooks do repo **rodam** na
  sessão `-p` (sonda: `git push --dry-run` bloqueado pelo guard), mas sem trust o **allowlist é ignorado**
  e o classificador do modo auto decide cada comando. E a edição foi por `sed -i` (Bash), invisível aos
  hooks `Write|Edit` — o modo auto instrui isso. Antes de qualquer `task cascata`: (1) trust por repo em
  `~/.claude.json`; (2) sonda de hook no início de cada disparo; (3) hook de conteúdo também sobre `Bash`
  que escreve (sed -i/heredoc/`>`), ou `git diff` pós-sessão como verificação — o hook não vê o sed
- **Feito à mão em 2026-09-29, por decisão do Gabriel:** uma sessão daqui por repositório, que aciona o
  loop dele e recebe o resultado. O `fasthub_resultados` rodou M-0010 a M-0012 inteiras numa sessão
  `-p` retomada a cada gate: 6 disparos, 290 turnos e ~US$ 112, pela soma do que cada disparo
  relatou. Os disparos que implementam e confrontam levaram de 70 a 97 min cada.
  - A receita está no capítulo 6, «A cascata».
  - As três travas desta entrada funcionaram: *trust*, sonda (guard recusou o push na `main`) e o
    `git log`/`git status` lido depois de cada disparo.
  - Dois limites novos: a allowlist não libera Write/Edit (`--permission-mode acceptEdits`), e o `-p`
    mata tarefa de fundo aos 600 s (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` e subagente em primeiro
    plano).
  - O que falta para `task cascata`: automatizar o disparo e a retomada; e o hook de conteúdo sobre
    Bash, porque a escrita por heredoc voltou a acontecer (item 8).
- **Depende de:** 1 (o loop precisa funcionar antes de ser disparado sem humano)
- **Pronto quando:** `task fila` agrega contrato × lado × fase × `estado:` × confronto dos três repos;
  `task cascata SLUG=` propaga e dispara `claude -p` por follower com inbox pendente, em branch
  `contrato/<slug>`, nunca push, com relatório — primeira rodada contra `o-convite-nasce-com-grant`
- **Regras que incidem:** 1, 4

## 7. O canal reverso — o follower propõe, o núcleo decide, a ficha espera (desenho `0002` ou `0003`)
- **Dono:** Gabriel (decisão) → loop principal (desenho)
- **Depende de:** 1, e de uma **segunda** ocorrência (uma é ruído — 0001)
- **Contexto (debate de 2026-08-26):** a vontade de produto nasce onde o usuário está — o painel. Por
  isso a proposta consumidor → núcleo (`gateway_unifast/docs/inbox/`, criada 2026-08-25) não é atalho
  para aproveitar leitura cara: é **o canal por onde produto entra**. O núcleo nunca origina produto;
  origina decisão técnica (ADR) e devolve veredito. O contrato é o ponto de encontro
- **Pronto quando:** desenho aceito com três decisões: (a0) **aceitar um `conflito:`** — o loop 2 mostrou a lacuna e o modelo inventou a saída (estado→pendente →
  propagate → em-andamento, sessão do follower rodando task no stack). Candidato: `task contracts:aceitar <slug>`
  no stack, que regrava o sha e exige uma linha "li a mudança" no inbox — e o hook do follower recusa
  commit com `conflito:` presente, ponto; (a) o inbox reverso como canal de primeira
  classe — quem pode escrever nele, README do gateway reescrito, o veredito volta por
  `avisos:propagate`; (b) a ficha ganha `bloqueada_por:` apontando para a proposta, e o `/session-end`
  fecha sessão com ficha bloqueada sem chamar de DIVERGE; (c′) **worktree por loop** — duas sessões na mesma working tree do núcleo (M-0001 fechando enquanto o
  0026 era escrito) é a dor de 05/08 de volta; `contrato/<slug>` vira worktree, não só branch; (c) `task fila` mostra, por fase, dono ×
  estado da ficha × o que a bloqueia — "quanto falta" lido dos arquivos, nunca editado. Verificação:
  fase 4 do convite reentra no painel depois da fase 1 e a fila mostra o contrato passando a entregue
- **Regras que incidem:** 1, 2, 4

## 8. Sessão de manutenção — o passo de atualização dos pesos
> **2026-11-23: o desenho 0011 (proposto) troca a forma deste item.** A manutenção deixa de ser pauta de
> perguntas e vira diff de promoção, kit × instalação, com você decidindo item a item. O item 11 é o
> caminho. O que está abaixo fica como inventário de candidatos para a primeira promoção.

- **Dono:** Gabriel + loop principal
- **Decisão do Gabriel (2026-08-31): adiada.** Dois loops não bastam para decidir nada sobre a forma de
  trabalhar; a primeira manutenção só depois de uma amostra maior (o 0001 fala em dez). Até lá: loops
  completos, coleta pelo cron, e **nenhum peso do framework muda** — inclusive os dois diffs que o
  painel propôs no `/session-end` (TEMPLATE, README do inbox), descartados
- **Depende de:** ≥ 2 loops fechados — **DESBLOQUEADO em 2026-08-28**: loop 2 fechado (fase 3 sem achado
  crítico). Entrada extra: no `/session-end` o modelo editou `TEMPLATE.md` e `inbox/README.md` (ajuste de
  peso dentro do loop, normalizando o próprio contorno do conflito) — o commit está à espera do Gabriel;
  a recomendação é commitar sem esses dois e trazê-los para cá como proposta. Primeiro candidato a causa repetida: **frontmatter da ficha admite prosa e o
  verificador mecânico só lê caminho** (núcleo `testes:` → R; painel `artefatos:` → E). A manutenção
  decide: é a mesma causa? o ajuste é no TEMPLATE, no parser, ou nos dois? e a reclassificação
  começa aqui (o núcleo disse R, o painel disse E)
- **Entradas de 2026-09-23 — `fasthub_resultados`, dois loops fechados (M-0001 e M-0002).** O
  repositório rodou o rito inteiro pela primeira vez, e devolveu duas causas com evidência
  reproduzível. Ambas são de MECANISMO, e por isso vêm para cá:
  - **`E` — "a ficha exige o que ela mesma proíbe tocar": terceira ocorrência da família.** M-0001
    pedia o artefato `api.yml` no **Pronto quando** e não o punha em `arquivos:`; M-0002 mandava ler
    a variável "no `ambiente` como as outras" e não punha `ambiente.ts`. O hook recusaria as duas
    correções. Junta com o `arquivos:` ampliado 10→16 do M-0001 do gateway (item 1, alínea b), que
    ficou sem causa atribuída — **aqui o qa-tester atribuiu `E` nas duas**, e o padrão é o mesmo:
    a lista é escrita antes de se saber o raio, e o **Como** cita arquivos que a lista não tem.
    Candidato a ajuste: derivar de `artefatos:` e do mapa `config.json` os arquivos que a ficha
    **obriga** a tocar, e recusar a ficha que os exige sem declará-los — em vez de descobrir no
    confronto.
  - **`R` — o escopo declarado não é verificado de fato: dois furos distintos.**
    (1) `confrontar.py` **isenta** os arquivos de `testes:` da checagem de escopo (`declarados =
    testes | artefatos` entra na exceção), então um teste ajustado para o diff passar não aparece em
    nenhuma das duas listas do relatório — que é exatamente o que o `docs/mudancas/README.md` diz
    que o confronto existe para impedir. Corrobora o achado do loop 1 do gateway sobre `testes:` em
    `confrontar.py` (item 1, alínea a), por outro caminho.
    (2) **Os sete guardrails de escrita do kit são `PreToolUse` de `Write|Edit|MultiEdit`.** Escrita
    por `Bash` — `sed -i`, `tee`, `cat >`, heredoc de `python3` — passa por baixo da camada inteira:
    escopo da mudança, escopo do produtor, fronteira, segredos, docs pt-BR, log de linha e camada do
    pipeline. Evidência desta sessão: o loop principal tocou `ambiente.ts` fora do escopo por
    heredoc **sem nada barrar**, e o qa-tester editou fichas por Bash a sessão inteira. Não é caminho
    exótico — o ambiente recomenda preferir Bash para edição mecânica. **Guardrail que some quando se
    troca de ferramenta para a mesma tarefa é convenção com nome de trava**, e isso vale para toda a
    frota, não só para este produto.
- **Entrada de 2026-09-24 — `fasthub_resultados`, M-0003 (a verificação do ID token, à mão).**
  **A mutação achou o que a leitura não achou.** O qa-tester aplicou treze mutações à implementação;
  a bateria aprovada no gate matou as nove clássicas, e **quatro sobreviveram** — todas lacunas da
  EXPECTATIVA (`E`, as três dele, nenhuma do código): a ordem "assinatura antes do corpo" exigida
  pela metade, o argumento do `exp` não estendido a `iat`/`nbf`, a base64url frouxa que o Node
  aceita em silêncio, e a fronteira do `exp` errada por um segundo contra a RFC 7519. Nenhuma virou
  defeito porque a mutação pegou antes. **Candidato a ajuste:** tornar a mutação da implementação
  parte FIXA do `/confrontar` — hoje é algo que o qa-tester decide fazer, e desta vez decidiu. Dois
  arranjos que ele inventou e valem avaliar para o kit: o oráculo descartável validando a bateria
  ANTES do gate (achou nela dois testes que se contradiziam), e os casos do confronto em arquivo
  SEPARADO do da expectativa, para "nenhum teste aprovado mudou" continuar verificável byte a byte.
  E o ponto cego do `confrontar.py` (arquivo de teste fora das duas listas) apareceu pela quarta vez.
- **Entradas de 2026-09-28 — `fasthub_resultados`, quatro loops fechados (M-0004 a M-0007: o login, a
  tela, a janela e o sinal do IAM).** Todos CONFORME no fim; dois passaram por DIVERGE antes. Os
  achados, sem classificar (a manutenção segue adiada):
  - **A mutação achou o que a leitura não achou pela sexta ficha seguida** (M-0002 a M-0007) — 43, 21+6,
    44 e 39 mutantes; 8, 4, 2 e 4 sobreviventes, todos lacunas da EXPECTATIVA e nenhum do código.
    Desde a M-0005 ela entra **autorizada de antemão no gate** (G4, J5, S3), porque na M-0004 o
    classificador de permissões negou o primeiro mutante e a volta até o Gabriel custou uma rodada.
    Reforça o candidato da M-0003: mutação FIXA no `/confrontar`, e a autorização como pergunta
    fixa do gate — ou uma regra de permissão escopada a `arquivos:`.
  - **`R` — rodado de outro diretório, o loop fica sem os guardrails do repositório alvo.** Esta
    sessão rodou a partir do `claude-orchestrator`, que não tem hooks, e escreveu no Resultados.
    Evidência: na M-0005 o qa-tester aplicou um mutante em `main.tsx`, **fora** de `arquivos:` e da
    autorização do gate, e nada barrou; ele mesmo restaurou e registrou. A leitura dele: o hook de
    escopo lê as fichas do projeto da sessão, não as do repositório alvo. É o mesmo desenho da cascata
    à mão do item 1a — o orchestrator como mão —, e ele tira a trava justamente de quem muta código de
    autenticação.
  - **`R` — escrita por shell fora dos hooks: quarta ocorrência** (o `git stash` da medição na M-0004;
    o `git rm` do SDK e o `npm install` do lockfile na M-0005). Nova nuance: **remover arquivo e
    regenerar lockfile não têm equivalente em `Write`/`Edit`**, então "editar só por Write/Edit" não
    fecha a regra. Ou o guard cobre o Bash, ou a ficha declara essas operações.
  - **Três perguntas que o qa-tester inventou e que valem para o template da expectativa:**
    - "o que esta mudança toca e já falhava de algum jeito?" — nasceu do W9b da M-0005: a tela dizia
      "saiu" com o `DELETE` falhando e a sessão viva;
    - "o que o caminho de preparo do teste deixa pronto e que a produção pode não ter?" — na M-0007 ela
      pegou o `rawBody` antes do gate, e ainda assim o `cookieParser` e o CORS da linha de baixo do
      `test/ambiente.ts` escaparam para a mutação. **Ela precisa ser aplicada ao arquivo de preparo
      linha a linha**;
    - formato estrito se prova com "o valor certo, mais lixo", e não com lixo puro: sem isso a âncora
      da regex não é testada (M-0007, `t` e `v1`).
  - **`E` — teste que monta objeto interno por literal amarra o tipo dele.** Com "nenhum teste muda
    depois da expectativa", um `new Emissor({...})` escrito na M-0004 obrigou a M-0006 a afrouxar o tipo
    do construtor.
  - **`E` — o raio, mesmo medido por oráculo, ainda escapa na documentação.** A M-0005 achou cinco
    arquivos que a lista candidata não tinha; a M-0006 perdeu o `schema.yml` (achado pela M-0007) e
    dois "503" que a M-0005 deixou para trás — o `grep` do confronto procurou o nome do arquivo que
    saiu (`config.js`), e não as palavras do comportamento que mudou. **Sobra de documentação se caça
    pelo comportamento antigo, não pelo arquivo antigo.**
  - **O qa-tester lendo o desenho do loop principal funciona:** cinco correções de FATO na ADR-0017
    antes do gate, uma delas um defeito real (o `LEAST` do Postgres dando tolerância a carimbo nulo).
  - **O coletor não viu nada disso** — ver o item 1b, entrada de 2026-09-28.
- **Entradas de 2026-09-29 — `fasthub_resultados`, M-0010 a M-0012, conduzidas daqui por `claude -p`**
  (capítulo 6, «A cascata»). As três fecharam CONFORME, com mutação (29/31, 34/35 e 37/39 mortos). Os
  tempos de loop, pelo desenho 0008: 211, 75 e 77 min.
  - **`R`, com duas ocorrências e o sinal já dado: a doutrina «hooks não rodam em subagent» está
    errada.** Ela está em `fast_hub_front/claude-framework/README.md:111`, no `template/TODO.md:16`,
    no `tech-lead.md:34` e no CLAUDE.md do Resultados.
    - O lucida mediu o contrário em 2026-08-17/18 (memória `hooks-rodam-em-subagent`).
    - No Resultados, o `qa-tester` da M-0011 e o da M-0012 tiveram escrita recusada pelo
      `check-escopo-da-mudanca`. A ficha precisou ir a `confrontada` antes de ele criar os testes
      `*.confronto.*`.
    - Ajuste proposto: corrigir o texto no kit; e o hook de escopo deixar o `qa-tester` escrever
      teste de confronto com a ficha em execução.
  - **`R` — o `task confrontar` acusa DIVERGE que não é do diff.** Três formas, nas M-0008 a M-0010:
    - o intervalo `expectativa..HEAD` arrasta os arquivos de outra ficha quando os commits se
      intercalam;
    - os testes `*.confronto.*` do `qa-tester` contam como fora do escopo;
    - a árvore de trabalho traz os arquivos da ficha seguinte, ainda sem commit.

    Ajuste proposto: olhar os commits da ficha, e não o intervalo, e ignorar os testes de confronto.
    Mitigado desde 2026-09-29 pela regra de uma ficha por vez.
  - **`R` — escrita por heredoc, de novo.** Um `qa-tester` escreveu o `api-falsa.ts` por heredoc
    (disparo 1 da M-0010), mesmo com a regra no prompt. O diff saiu igual ao de um Edit, mas os hooks
    não viram. É a mesma entrada do item 6 (hook de conteúdo sobre Bash que escreve).
  - **`D` — a pergunta da mutação no gate.** Esquecida na M-0008 e na M-0009, e o classificador negou
    os mutantes. Feita da M-0010 em diante, e a mutação rodou inteira. Candidata a pergunta fixa do
    `/expectativa`.
  - **O coletor lia o PRIMEIRO veredito da seção. Corrigido em 2026-09-30.** A M-0010 e a M-0013
    tiveram confronto (DIVERGE) e re-confronto (CONFORME), e o `rodadas.csv` registrou DIVERGE nas
    duas.
    - O coletor agora lê o último veredito, e aceita palavra entre «Veredito» e os dois-pontos, como em
      «Veredito final:». Há caso na suíte.
    - As duas linhas erradas saíram do csv, e as certas entraram.
  - **O `subagent-checklist.md`, que o `/expectativa` manda colar, não existe no Resultados.** A sessão
    montou o bloco a partir do CLAUDE.md. É item do kit (item 4).
- **Manutenção 1 aberta em 2026-10-02**, a pedido do Gabriel, com 29 fichas fechadas (Resultados 21, IAM 4,
  gateway 2, painel 2) e as 12 revisões de PR do lucida. Pauta: <https://claude.ai/artifact/JnK3f1DdYWdA2UgqjrgSAe>
  — blocos A (abrir ou não) a G (o veículo) e H, a classificação cega de 12 divergências. Causas com letra:
  E 46, R 18, I 13, D 9, `?` 1. A amostra é quase toda do Resultados, conduzido daqui; os outros repositórios
  do FastHub não têm commit desde 1º/09. Respondidas até 2026-10-03: A1 «só classificar agora» (ajustes
  adiados) e B1 «só medir». Na pauta v2, duas notas do Gabriel vindas da sessão do Resultados: os «gates de
  implementação» na D1, como ajuste do `/expectativa` e do TEMPLATE (colide com a A1 — perguntado), e os
  disparos da sessão de produto na G1. **O resto esperando.**
- **Pauta recriada em 2026-10-08** (o link antigo deixou de abrir): A1 e B1 regravadas no banco novo. **A pauta
  está aberta; o Gabriel decide no fim de semana.**
- **Em 2026-10-09, a pauta foi juntada à do crm-pdca-azcon (D1 a D13) num link só**, na conta em que o Gabriel
  trabalha agora: <https://claude.ai/artifact/FGYc9Sa6r9SiS1VSaGFMnH>. Os links de 2026-10-08 eram da outra conta. A1
  e B1 estão gravadas lá. No `db`, a coleção é `respostas`: as da manutenção com o id de sempre (A1…G1, H01…H12) e as
  do Azcon como `AZ-D1`…`AZ-D13`.
  - Em 2026-10-09, o Gabriel respondeu a parte do Azcon (as 13 com a opção (a); a D12 vira ficha lá). A parte 1, a
    manutenção, ele decide em outro momento, sem data. Ela fica aberta no mesmo link. A comparação da classificação cega (a chave está na memória
  `manutencao-1-pauta-2026-10-02`) e o registro das decisões ficam para a sessão seguinte.
- **Três achados do `task confrontar`, vindos do TODO do Resultados** (l.690-699 de lá, movidos para cá por
  decisão do Gabriel na avaliação do TODO de 2026-10-06). Todos são do kit:
  - **(2)** o comentário de `expectativa_commit:` no `TEMPLATE.md` é lido como valor. Já está em
    `docs/framework/10-lacunas-conhecidas.md` (`d1e57da`);
  - **(5)** `artefatos:` é comparado por nome exato (`confrontar.py:70`), e não expande glob. A M-0013
    declarou `docs/adr/0023-*.md` e saiu DIVERGE com a ADR escrita. Já é um dos cinco pontos da C3 da pauta;
  - **(6)** o confronto não acusa um item de `arquivos:` que o «Como» pede e que ficou **sem diff**. Na M-0013,
    o `TODO.md` só foi visto pelo `qa-tester`. **Novo:** candidato a sexto ponto da C3.
- **Entradas de 2026-10-07 — `fasthub_resultados`, M-0042 a M-0046:**
  - **`R` — o confronto mede até o `HEAD`, de novo:**
    - Na M-0045, o gate partiu a ficha B em duas, M-0045 e M-0046. As duas rodaram em sequência, na mesma
      sessão.
    - O mecânico da M-0045 lista como FORA os 14 arquivos da M-0046.
    - A mitigação «uma ficha por vez» (2026-09-29) não segura quando o próprio gate parte a ficha. Isso reforça
      o ajuste já proposto acima: olhar os commits da ficha, e não o intervalo.
  - **`E` — a expectativa afirma o que um caso prova sem conferir no código:**
    - Na M-0043, a ficha disse que todo subconjunto da fonte passava de 4 KiB, sem medir.
    - Na M-0044, a ficha disse que um caso mataria o mutante 2, e os dados não separavam as versões.
    - Os dois foram achados pelo confronto. Candidato a pergunta do `/expectativa`: «cada "o caso X prova Y"
      foi rodado contra um mutante antes do gate?» (o oráculo descartável da M-0003, acima).
- **Entradas de 2026-10-08 — `fasthub_resultados`, M-0047 a M-0060:**
  - **`E` — a mesma família, de novo, agora num teste de junção.** O e2e da M-0057 semeava o `objectId` igual
    ao id da fatura. A contagem casava pelo campo errado (no Mongo, o `objectId` é o id do evento) e passou
    verde; em stage contou 3 onde havia mais de mil.
    - A regra que a M-0058 escreveu: num teste de junção, os dois lados da chave têm valores diferentes de
      todo outro campo candidato.
    - Candidato a item fixo do `/expectativa`.
  - **`R` — a escrita por Bash, de novo, mesmo com a regra no prompt:** um `printf` na M-0050 e um `sed -i` na
    M-0058, os dois numa seção ou no `status:` da ficha, e a própria sessão os admitiu. É a entrada do item 6
    (hook de conteúdo sobre Bash que escreve).
  - **`R` — um subagente em segundo plano não tem Bash.** Na M-0054, o `qa-tester` do confronto disparado em
    fundo teve o Bash negado na primeira chamada e voltou sem fazer nada; em primeiro plano, funcionou.
    Desde então o prompt pede «em primeiro plano».
  - **Operação — o limite de uso no meio do confronto.** A M-0056 morreu com «You've hit your weekly limit»
    durante a mutação. A retomada foi por `--resume`, depois de conferir que `git diff HEAD -- apps` vinha
    vazio, e com o confronto refeito do começo; não sobrou mutante.
    - O vigia passou a acusar `⛔ limite de uso atingido` (`scripts/vigia_do_disparo.py`).
  - **O motor de stage achou defeitos que nenhum teste denunciava:** o desempate pelo id do evento (M-0057) e
    o lembrete que derrubava o pago (M-0058).
    - Os dois foram achados por consultas de contagem que o Gabriel rodou em stage, e não pelo loop.
    - Candidato a ajuste: o loop ganhar uma leitura de contagem em stage (sem dado) para diagnosticar,
      no lugar de depender do humano rodar SQL.
  - **`R` — a suíte parcial escondeu um vermelho por cinco fichas (2026-10-09, M-0062).** Desde a M-0057, as
    fichas do pipeline rodavam só os e2e do pipeline, e o `coletor-routerfy-vazio` › «(c)» quebrou com o `bigint`
    do `ultimoEventoSeq` no `JSON.stringify` sem ninguém ver. Só a suíte inteira da M-0062 o achou.
    - Candidato a ajuste: o fechamento exige a suíte inteira (ou um hook que a confira), e não a do recorte.
- **Entradas de 2026-10-16/17 — `fasthub_resultados` M-0088 a M-0091 e `unifast_iam` M-0005 a M-0007, por `claude -p`:**
  - **`E` três vezes seguidas, a mesma forma: a expectativa não varre os testes antigos que a mudança
    contradiz.**
    - Na M-0090, um caso da M-0087 trocava a organização de um produtor com `Acesso` de cliente e esperava 200.
      Pela ficha nova, isso é um 409.
    - Na M-0091, dois casos dependiam da organização do produtor ir ao IAM.
    - Na M-0088, foram três desvios do dublê.

    Nas três, o escopo foi ampliado e quem escreveu a expectativa reescreveu os casos depois. Candidato a item
    fixo do `/expectativa`: procurar nos testes existentes os que afirmam o comportamento que a ficha muda, e
    listá-los antes do gate.
  - **O hook de escopo segurou um mutante (M-0091).** O mutante do escopo em `acesso.service.ts`, fora de
    `arquivos:`, foi barrado. Só entrou depois que a ficha virou `confrontada`. É observação, não lacuna: a
    cerca funciona também contra o `qa-tester`.
  - **Operação — o resultado do `claude -p` pode ser só um ponteiro.** O `result` da M-0090 disse «o relato
    completo está na mensagem anterior», e foi preciso ler a transcrição. Candidato a linha fixa no prompt de
    disparo: «o relato inteiro vai na última mensagem».
  - **Desenho antes de ficha poupou código.** A ADR-0035 foi proposta, reescrita e aceita em ~6 h, e superada
    em parte pela ADR-0036 no dia seguinte. As premissas mudaram com as respostas do Gabriel na pauta (o
    titular, o cliente que convida, uma organização por cliente). Nenhuma linha de código nasceu para o que
    caiu. A única porta que já estava aberta em stage, o convite do parceiro (M-0088), fechou com 0 usos
    (M-0089).
- **Entradas de 2026-10-19/22 — `fasthub_resultados` M-0101 a M-0124 e `unifast_iam` M-0007 a M-0010, por
  `claude -p` (capturadas em 2026-10-22):**
  - **O conceito errado só apareceu na conferência do Gabriel contra o Databricks.** O produtor `01kg856…`
    em 06/10: 6 recebimentos no Resultados, 7 transações no Databricks (uma fatura paga duas vezes na
    Routerfy). A diferença levou à redefinição «fluxo de caixa é transação, contrato é fatura» e às M-0122 a
    M-0124. É a segunda vez (depois da M-0057/58) que a conferência humana em stage acha o que nenhum teste
    denunciava: reforça o candidato da leitura de contagem em stage pelo loop.
  - **`?/I` na M-0121 — o critério do prompt estava errado.** O orchestrator escreveu «a taxa da Eduzz cai
    abaixo de 38,46%» para a G9 opção B; tirar do denominador as vencidas fora do atraso faz a taxa **subir**.
    A sessão mediu o contrário e relatou; nada quebrou. Candidato a ajuste: no prompt, a direção esperada
    de um agregado vem com a conta que a justifica, ou não vem.
  - **G9 ao pé da letra (M-0120), corrigida pela M-0121.** A resposta do Gabriel foi aplicada literalmente
    e ele a reinterpretou depois de ver o efeito. Em mudança de métrica, a pergunta do gate deve vir com
    um caso concreto de antes × depois, não só a regra.
  - **Conferir o sinal no emissor real (IAM M-0009).** O sinal que o orchestrator sugeriu no prompt («a
    tarefa de definir senha pendente na conta») não existe no Keycloak: a ação vai dentro do link. A sessão
    testou contra o Keycloak de verdade e trocou por «a conta tem senha cadastrada». Com um dublê, a ficha
    passaria nos testes e falharia no uso. Candidato a regra do `/expectativa`: sinal de sistema externo
    sugerido no prompt é hipótese até ser lido no emissor real.
  - **Operação — `tail --pid=<o próprio PID>` (M-0103).** Para esperar a suíte em fundo, a sessão usou um
    comando que só termina com o próprio processo; perdeu ~10 min até o tempo limite. Os prompts passaram a
    proibir e a indicar a notificação da ferramenta ou um `until` curto. Candidato a hook do kit.
  - **Operação — o vigia na transcrição velha.** O prompt foi escrito antes de a sessão anterior terminar, e
    o `find -newer <prompt>` achou a transcrição dela. Correção: `touch` no prompt logo antes do disparo (vai
    para o `06-multi-repo.md`).
  - **Operação — o limite de uso no meio da expectativa (M-0124).** Dois arquivos sujos e coerentes; a
    retomada por `--resume` com o prompt mandando conferir o `git diff` e chamar o `qa-tester` de novo
    terminou a ficha sem refazer nada. Confirma o caminho da M-0056.
  - **Operação — o token do Railway.** O provedor invalidou os tokens de API (22/10, 04:39Z); «Project Token
    not found» por horas. O `! read -rs T && printf … > arquivo` não gravou no terminal do Gabriel; ele
    editou o arquivo num editor. O `kit/implantacao` precisa de um jeito de gravar o token que funcione
    (e de dizer «token inválido» em vez de «not found» genérico).
  - **Artefato com `db` para gente de fora** só grava para quem é Editor por e-mail e sem link público (o
    runbook de QA do Resultados, 2026-10-20). Vai para a referência de artefatos quando houver uma.
- **Pronto quando:** primeira manutenção registrada no acompanhamento, com causa confirmada às cegas e
  pelo menos um ajuste de agente/skill/hook nascido de causa repetida (com caso na suíte)
- **Regras que incidem:** 2, 3

## 9. Implantação declarada, com autonomia por ambiente (desenho `0004`, aceito em 2026-09-28)
- **Dono:** loop principal (kit, feito) → sessão de cada piloto (instalação) → Gabriel (token de stage,
  segredos selados, Wait for CI)
- **Feito (2026-09-28):** `kit/implantacao/` — adaptador, provedores railway/manual, `check-implantacao`,
  guard com push por destino, modelos (artefato, Taskfile, `devops`), 47 casos verdes (`task kit:test`),
  conferidos também num layout instalado. Plano e prompts em `docs/acompanhamento/implantacao-piloto.md`
- **Decisões:** push livre exceto `main`; efêmeros na fase 2; produção só leitura (`nenhuma` até a
  credencial OAuth `project:viewer`); pilotos fasthub_resultados e unifast_iam em paralelo
- **Piloto (2026-09-28):** fasthub_resultados instalado (`9a82aec`) e com o User-Agent (`b58de88`); o
  `descobrir` passou e mostrou o projeto **compartilhado** (`Unifast Products`, 22 serviços). Desenho
  `0005` (lock-in de serviços por id, banco só observa, `reverter --para` só da listagem do serviço) no
  kit; falta a cópia no Resultados, o lock-in dos três serviços, e só então `operar`
- **Desenho `0006` (2026-09-28):** o que se protege é o valor do segredo — `gerar-segredo` (só `gerado: sim`,
  nunca mostra nem registra) e `referenciar` (`${{servico.VAR}}`, confere o alvo pelos nomes) no kit
- **Estado do piloto (2026-09-28):** Resultados com a parte mecânica provada (todos os verbos contra o Railway
  real; 12 escritas do agente em stage, nenhuma fora dele; 4 das 10 implantações do aceite); credencial única
  `RAILWAY_TOKEN_UNIFAST_STAGE` para o projeto inteiro; o Firebase sai de vez (sessão de produto de lá)
- **Falta aqui:** o coletor (`task rodada:capturar`) ler o `.implantacao/registro.jsonl` de cada repositório,
  como o 0004 promete — hoje as implantações do aceite são contadas à mão
- **A frota (sinalizada em 2026-09-28, sem o databricks):** plano, notas e prompts em
  `docs/acompanhamento/implantacao-frota.md` — onda 1 (fast_hub_front, LeadsHug, caderno), 1b (IAM, quando
  a árvore limpar), 2 (gateway em `observar` até decidir o stage; jira sem serviço ainda). O kit ganhou o
  `_kit_compat` (guard não cai com `_hooklib` antiga), a regra "o que é do projeto migra para o config", e o
  guard deixou de confundir mensagem de commit com push
- **Validação e correção (2026-09-28, noite):**
  - **A validação do kit achou:**
    - o CLI do Railway passando embrulhado (`bash -c`, `eval`, `timeout`, `xargs`);
    - `gh workflow run` sem barreira;
    - falso positivo em toda segunda `-m` e no `$(cat <<'EOF' …)`;
    - `publicar` sem `verificacao` e cego a protegido por padrão (`release/*`);
    - crash, com a escrita passando, num artefato malformado;
    - o valor gerado vazando se a API o ecoar.
  - **Tudo foi corrigido com caso na suíte (85 → 117).** O guard passou a ler o comando como o shell.
    O desenho `0007` (a base do guard: não ler segredo, não apagar volume, alias não esconde push) foi
    aplicado no mesmo commit.
  - **O `task` troca os códigos 2 e 3 por 201; só `task -x` os preserva.** A última linha do adaptador
    diz a classe do resultado.
- **Falta, da correção:**
  - levar ao Resultados numa sessão lá, com commit revisado. Decidido pelo Gabriel (K1). A cópia de lá
    não tem o `_kit_compat.py`, de que o adaptador agora depende;
  - testar o `deny` de `Read` (e a negação `!` do `.env.example`) numa sessão real.
- **crm-pdca-azcon no stage (2026-10-12/13):** o kit está instalado lá pela sessão interativa do Gabriel (`854fbaf`,
  idêntico ao daqui, ADR-0011 de lá). O lock-in dos três serviços está em `8b8db10`, escolhido por ele, e o stage está no ar
  em `https://crmazconweb-stage.up.railway.app` com a M-0025 (`a071879`). Foram três achados no caminho, todos já com
  correção:
  - **o CI sem PyYAML:** o `check-implantacao` recusa o artefato só no GitHub. Corrigido lá em `2230707`; o README do kit
    agora avisa (`bbd3294`);
  - **`urls: { web: }` em branco virava `None/api/saude`:** quebrava a `saude`, o `conferir` e a `fumaca` com `ValueError`.
    Corrigido no kit em `bbd3294`, com 3 casos (117 → 120);
  - **a borda da Railway tem dois saltos** (`<cliente>, 46.151.194.x`) e descarta o `X-Forwarded-For` do cliente. Com o
    `trust proxy` = 1, todo mundo era um IP só. O CRM passou a usar 2 (M-0025, ADR-0012 de lá). **O Resultados e os outros
    produtos Nest no mesmo projeto provavelmente têm o mesmo defeito: conferir.**

  E duas lições de painel, que entraram no runbook de lá:
  - o *Start Command* errado deixa o deploy *SUCCESS* sem o processo subir; o sinal de que subiu é a linha do Nest;
  - o nome privado é o que o serviço ganhou ao nascer do repositório, então só a referência `${{svc.RAILWAY_PRIVATE_DOMAIN}}`
    é segura.
- **Falta, do CRM:**
  - copiar o `adaptador.py` corrigido (`bbd3294`) para lá numa sessão interativa (sem pressa: desde `0f4014a` as `urls` do
    stage estão preenchidas, e a `saude` de lá passa);
  - o §6.5 do runbook com o aparelho B, de outra rede: da minha, a 21ª deu 429, e o forjado e o repetido não mudaram a
    contagem;
  - a decisão sobre o token do convite que fica no *HTTP Logs* da borda;
  - ~~subir a `autonomia` do stage para `operar`~~ — feito em 2026-10-13 (`0f4014a`), decisão do Gabriel; a produção segue
    `nenhuma`, porque não existe;
  - o Resend: não há código de envio. O convite é link copiado pelo admin (ADR-0003, item 4); o Resend é só da recuperação de
    senha, o item 7 do TODO de lá, que espera a `RESEND_API_KEY` e o remetente.
- **Depende de:** o lock-in do IAM (mesmo projeto do Railway). A árvore dele limpou em 2026-09-28
- **Contexto:** nenhum repositório implanta por CI; todo deploy é o Gabriel seguindo runbook; os runbooks
  se contradizem sobre `PORT` e auto-deploy; o 503 de 2026-09-01 só foi diagnosticado porque o Gabriel
  leu o log. Nos três repositórios de código do FastHub não há padrão `railway` nem no guard nem no deny
- **Pronto quando:** os quatro testes empíricos do Railway registrados no acompanhamento (token de projeto
  escreve variável? reverte? `projectToken` responde? auto-deploy ligado?); suíte do adaptador verde com
  provedor falso; piloto com 10 implantações em stage pelo agente e zero operação fora da autonomia no
  `registro.jsonl`
- **Regras que incidem:** 1, 2, 4

## 10. A infra declarada e aplicada por plano (desenho `0010`, proposto em 2026-11-16, reescrito em 2026-11-17)
- **Dono:** Gabriel (aceitar o 0010; Production) → loop principal (kit) → sessão em cada repositório (ficha)
- **Prazo de fora:** o Railway deixa de ler `railway.json` em **2026-12-01**
- **Feito (2026-11-16):** sondagem só de leitura num clone do Resultados (o 0010, Contexto); `planejar` e
  `aplicar` no `kit/implantacao` (`iac.py`, `provedores/railway_iac.py`, hook do `railway.ts`), 49 casos novos
  em `tests/test_iac.py`; o `planejar` do kit contra o Stage deu as 4 mudanças da sondagem, sem recusa
- **Reescrito neutro de ferramenta (2026-11-17), pela pergunta 10 da pauta do Mongo:** o artefato declara
  `iac: {ferramenta, arquivo, recorte}`; a política mora no `iac.py`, sem nome de ferramenta; o Railway é o
  módulo `provedores/railway_iac.py` (aceita `partial`/`PARTIAL`/`Partial` e recusa dois no arquivo); os
  verbos não passam pelo `provedor:` e valem num repositório de infra com `provedor: nenhum`; `modelo/railway.ts`
  novo; 177 casos verdes. O `planejar` neutro contra o Stage, num clone, repetiu as 4 mudanças, sem recusa
- **Falta, em ordem:**
  1. o Gabriel aceita o 0010 (ou muda); depois, o commit do 0010 e do kit;
  2. Production: `railway config migrate status` com o login dele — quais serviços ainda leem `railway.json`;
  3. Resultados: ficha que instala o kit novo, `iac:` no artefato, `.railway/railway.ts` à mão, SDK `railway`
     no `package.json` da raiz, `aplicar` em stage, `railway.json` removido — e responde se o token de projeto
     roda o `apply`;
  4. LeadsHug (o Stage segue a `main`) e crm-pdca-azcon, do mesmo jeito;
  5. os que só leem em Production (gateway, fast_hub_front, iam ×2, jira-bitrix-sync, a confirmar no item 2):
     o Gabriel aplica, o arquivo vem do repositório.
- **Pronto quando:** `railway config migrate status` sem nenhum serviço em Config as Code no Stage e no
  Production, antes de 2026-12-01; `partials list` com um partial por repositório
- **Regras que incidem:** 1, 2, 4

## 11. A manutenção é promoção (desenho `0011`, proposto em 2026-11-23)
- **Dono:** Gabriel (aceitar o 0011; decidir cada item do diff) → loop principal (kit, task, pauta)
- **Depende de:** `kit/base/` com versão (item 4; extração iniciada em 2026-11-23)
- **Feito (2026-11-23):** o coletor atribui o worktree vinculado ao repositório principal (`nome_do_repo()`,
  com caso na suíte). No csv, 1.077 duplicatas do `fasthub_resultados-metriczz` saíram, e 557 linhas
  passaram ao Resultados.
- **Falta, em ordem:**
  1. o Gabriel aceita o 0011 (ou muda);
  2. `task kit:divergencia -- <repo>`, com as três pontas (kit na versão instalada × instalação × kit atual)
     e a evidência de cada item: commit, `causa:` e linhas do csv;
  3. a primeira pauta de promoção, do Resultados e de mais um repositório. O primeiro candidato é o `E` do
     raio: `arquivos:` foi ampliado depois da expectativa em 118 de 318 fichas, em 8 repositórios (Resultados
     80/224, Azcon 22/39, orbit 6/19, IAM 5/21);
  4. a classificação cega da manutenção (H01–H12 da pauta de 02/10, ainda sem resposta) e a taxa na tabela;
  5. o cron da coleta, uma linha no crontab do Gabriel. Ainda não está instalado.
- **Pronto quando:** a primeira promoção fecha com um item vindo de dois repositórios ou mais, a versão do
  kit sobe e é instalada em outro repositório por sessão lá
- **Regras que incidem:** 2, 3, 4

---

## Decisões pendentes do Gabriel (fora deste repo, registradas em 2026-08-24)
- integrify_front: adotar (preset do caderno) ou arquivar.
- Mover os contratos parados no kanban (LeadsHug, whatsflow).
- Reconciliar `lucida-mind` standalone com o clone aninhado no monorepo.
- **lucida PR #199 (2026-10-16)** — o conflito com a `staging` foi resolvido por merge em `cf85d8c`, com push.
  O ADR do PR virou 0021 e a regra virou 5.9. O CI deu 7/7, o PR está aprovado e MERGEABLE, e a integração
  local deu 520/520 (precisa de `ABACATEPAY_WEBHOOK_SECRET` no ambiente). Achados da staging que o
  `security-auditor` viu: #214 (código de 7 dígitos como credencial no aceite do convite) e #215
  (`submissionId` em andamento no `exam-card`). Revisão do Álvaro pedida de novo sobre o merge.
  Falta: o Gabriel mesclar. Depois, remover o worktree `../lucida-fix-pr-199`.
- **lucida PR #216 (2026-10-16)** — os contratos da Fase 0+1, alinhados ao ADR-0013 mesclado (`da56f25`,
  sessão `7e80e7f7`). Estão numa branch limpa, `docs/contrato-multi-tenancy-fase-0-1`, saída da staging, só
  com os 2 arquivos, no worktree `../lucida-contrato-fase-0-1`. Base `staging`, revisão do Álvaro pedida. A
  branch antiga `docs/contrato-fase-0-1` fica só local: ela carrega uma cópia velha do #199.
- **lucida PR #217 (2026-10-16)** — errata do ADR-0013 (`83fc238`, sessão `9604e6b3`, worktree
  `../lucida-adr-0013-errata`): D2 renomear pela API (5.8), allow-list do #195 no lugar do
  `beforeUpdateOrganization`, matriz da D6 dividida (ver notas sem plano, como diz a A5), A16 com a exclusão da P2.
  Revisão do Álvaro pedida. Em aberto, decisão do Gabriel: editar o formulário fiscal da org sem plano?
  O fato 1 cita linhas velhas do `auth.ts`.
- **Achados de frota dos PRs #195/#196/#199 do lucida (2026-10-15/16):**
  - A porta 27018 colide entre projetos: a integração do lucida (porta fixa, ADR-0009) e o `resultados-mongo`
    do compose do Resultados. Falta registrar as portas fixas da frota.
  - O `/review-pr` do lucida só revisa. Atender revisão no PR próprio (aplicar, responder, fechar) é outro
    fluxo, feito à mão daqui três vezes (memória `resolver-revisao-de-pr`). Virou o `kit/pr/` (desenho 0009,
    2026-10-16). Instalado no lucida pelo #267, mesclado em 2026-11-13. **Desde 2026-11-13 o lucida é tocado
    por outro sócio**: a medição do primeiro PR com o kit instalado não sai mais desta mesa; os itens abaixo
    que dependem de rodada no lucida esperam outro alvo (ou o relato do sócio).
  - **Vigia improvisado: `gh pr list --author <login>` volta vazio no lucida (2026-11-13).** Um laço de
    vigia feito à mão passou 3 h sem ver PR nenhum e perdeu a aprovação do #267. O `pr_estado.py` do kit
    filtra o autor no Python e não é afetado; a regra para script avulso é a mesma: filtrar no `jq` e rodar
    o laço uma vez à mão antes de deixar em background.
  - **A primeira leitura do `pr_estado.py` engole o estado que já pede ação (lucida #199, 2026-10-20).** A
    aprovação da rodada 2 chegou minutos antes de a vigia gravar a base, e as duas voltas seguintes não
    acusaram nada. Só vi a aprovação conferindo o PR direto. Falta: a primeira leitura emitir os PRs que já
    estão em estado de ação (aprovado e sem conflito, mudanças pedidas sem resposta, CI vermelho), com teste.
  - **Primeiro uso real do `disparar.py resolve` (lucida, 2026-10-22).** Rodou do checkout principal do lucida
    sem o kit instalado lá: worktree `../lucida-monorepo-resolve-pr-<n>`, lock no `.claude/reviews/` (que é
    ignorado), relato em `~/.cache/claude-pr/`. O #221 fechou a rodada em US$ 1,63, parou no commit local e
    devolveu tabela, pergunta C e `respostas.json`. A triagem deu C para a A5 e a A6, e o planejador as
    reviu para B: é uma medida do `pr-triador`.
  - **O classificador recusou 4 de 5 disparos idênticos** ("External System Writes"; passou só o #221). Em
    seguida recusou até um `cat` da saída junto com um `ls` do diretório do relato. Hipótese não medida: o
    prompt da rodada carrega a seção de retomada (push, `responder`), e o classificador lê o disparo pelo
    pior caso. Falta: separar o prompt da rodada do da retomada (a rodada sem nenhuma instrução de escrita
    externa), medir de novo e, se persistir, documentar em `10-lacunas-conhecidas.md` com a regra de
    permissão que o Gabriel escolher.
  - **A retomada com `--com-push` não pede a revisão de novo (lucida, 2026-10-26).** O kit foi instalado no
    lucida pelo PR #267, e os disparos de 26/10 passaram no classificador (rodada e retomada separadas, 7 de 7).
    Os sete PRs da rodada (#216, #221, #233, #237, #242, #255, #256) ficaram com o push feito e as threads
    respondidas, mas ninguém voltou a pedir a revisão ao Álvaro. Sem esse pedido, o `rendeira` não roda, e os PRs
    ficaram parados a tarde inteira, até a conferência à mão. Falta: a retomada com push pede a revisão
    de novo (`POST .../requested_reviewers`) a quem deixou `CHANGES_REQUESTED`, entra na lista de ferramentas
    do `--com-push` e fica com teste. O classificador recusou esse mesmo `POST` rodado daqui
    («Unrequested Commit in a Connected App»), então ele precisa estar no aval do push.
  - **O resolve parte de um head atrás da base sem avisar (lucida #237, 2026-10-26).** O head estava 13
    commits atrás da `staging`, e o #230, já mesclado, fechava a A1. A sessão reimplementou a A1 com outra
    resposta (400 onde o #230 dá 404), e só a leitura do relato daqui pegou isso. Falta: a rodada mesclar a base
    antes da triagem, ou pelo menos o triador ler o `git log HEAD..origin/<base>` dos arquivos tocados pelas
    threads.
  - **O resolve só enxerga threads; achado escrito no corpo da revisão passa batido (lucida #284, 2026-10-27).**
    A revisão do Álvaro trouxe A1 numa thread e A2 (link de verificação antigo dando 404) só na lista do
    corpo da revisão. A triagem tratou só a A1 e o relato não citou a A2; foi a leitura daqui que pegou, e a
    A2 entrou na retomada passada à mão, com a resposta num comentário geral do PR. Falta: o triador ler também
    o corpo das revisões com `CHANGES_REQUESTED`/`COMMENTED` desde o último push, tratar cada achado de lá como
    item da tabela, e o `responder` saber responder fora de thread. Nota da mesma manhã: quando a retomada traz
    no prompt «peça a revisão de novo», a sessão pede pela API REST e o classificador deixa (4 de 4). O
    `POST` só é recusado rodado daqui.
  - **A revisão do #267 entrou no kit (2026-11-12, `9297bdb` aqui, `861f115` no lucida).** O Álvaro pediu
    seis mudanças em 27/10, e o PR ficou parado 16 dias. Agora o `responder` registra cada passo e pode ser
    rodado de novo sem repostar, o `fechar` recusa worktree com commit que não subiu, o allow libera só os
    scripts de leitura, o texto da thread é tratado como dado de terceiro, e o `task pr:test` entra no
    `check` e no CI. A segunda rodada (A7–A11, `1859cfc` aqui, `9da17aa` lá) foi aprovada, e o #267 foi
    mesclado na `staging` do lucida em 2026-11-13 (`1d440ca`): o kit/pr está instalado lá. Medido na mesma sessão:
    `gh pr edit --add-reviewer` falha (o GraphQL dele ainda lê o `projectCards`, do Projects clássico, que foi
    descontinuado), e o `POST .../requested_reviewers` funciona. O item da retomada que pede a revisão de
    novo tem que usar o REST.
- **O lucida não tem o `kit/implantacao` (2026-10-19/20).** Para ler os logs de staging (cadastro com Google
  e e-mail de verificação), a proposta foi seguir o Resultados: token de projeto restrito a `staging` em
  `~/.config/claude-implantacao/RAILWAY_TOKEN_LUCIDA_STAGING` e o kit instalado por sessão interativa lá.
  Ainda é decisão do Gabriel. A diferença para o Resultados: o lucida já declara a infraestrutura no
  `.railway/railway.ts` (ADR-0020), e o `definir`/`referenciar` do kit seria uma segunda forma de escrever
  variável. A recomendação foi o kit só observar e reimplantar, com variável por PR no `railway.ts`. Pende
  também: o `@railway/cli` 5.66.0 ficou instalado global daqui e não entra nesse padrão (`npm rm -g`).
- **Comando do alvo não roda como Skill dentro do `claude -p` (lucida, 2026-10-19, sessão `658c579b`):**
  medido em 2026-10-21. O comando com `allowed-tools` no frontmatter pede permissão para o Skill, e o `-p`
  nega. O disparo passa a levar `--allowedTools Skill` (capítulo 6, «A cascata»; capítulo 10, «Comando
  com `allowed-tools` no `-p`»). O `kit/pr` passa a própria lista em `--allowedTools` e não chama comando do alvo como Skill, então não muda.
- O aviso do núcleo sem frontmatter (`o-nucleo-escuta-em-0000…`) não propaga.
