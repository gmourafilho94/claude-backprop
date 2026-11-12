---
description: Atender a revisão de um PR seu — uma sessão própria tria, planeja e aplica, e para antes de tudo que sai da máquina (desenho 0009)
allowed-tools: Bash, Read, Write
argument-hint: "<PR> | --close"
---

**Argumento:** $ARGUMENTS

Você **não** resolve nesta sessão: ela só despacha, traz a parada ao usuário e retoma com as respostas
dele. Quem resolve é uma sessão nova, no worktree do PR, que não carrega esta conversa.

## O papel primeiro

- **PR de outro usuário é revisão:** use o `/review-pr`. O `disparar.py` recusa (saída 3) e diz isso.
- **Pediram "a review" de um PR seu que tem threads abertas?** Pergunte numa linha: revisar
  (`/review-pr`) ou resolver (este)?
- **O PR mexe em `.claude/**`?** (`gh pr diff <n> --name-only`) A sessão disparada não escreve lá. Diga
  isso e pare: esse PR se resolve numa sessão interativa.

## A rodada

1. **Disparo**, em segundo plano (leva de 10 a 60 min):
   `python3 .claude/pr/disparar.py resolve <n> --executar`.
   Ele confere o papel e o lock, monta o worktree `../<repo>-resolve-pr-<n>` e grava o lock. Saída 3 é
   recusa: mostre o motivo e pare.
2. **Visibilidade.** Arme o vigia sobre a transcrição da sessão disparada, se o repositório tiver um
   (`scripts/vigia_do_disparo.py` no orchestrator), para o usuário ver os agentes acionados.
3. **A parada.** Quando terminar, apresente ao usuário, nesta ordem:
   - as **perguntas C**, com opções, efeito e recomendação. Se forem mais de quatro, numa pauta para
     responder de uma vez;
   - a tabela das threads com as respostas em rascunho;
   - os marcadores `#ISSUE-<SLUG>` propostos;
   - o commit local e a verificação.

   O relato está também em `.claude/reviews/pr-<n>-resolve.md`.
4. **Confira o efeito das recomendações** antes de levá-las: uma recomendação que muda o que o usuário
   final vê é decisão do usuário, mesmo vinda do Opus.

## A retomada

Com as respostas do usuário:

1. Escreva num arquivo (no scratchpad) a mensagem de retomada: as respostas às perguntas C, uma por linha
   e pelo número, e, **só se o usuário autorizou o push com todas as letras**, a frase "push autorizado".
   Abra as issues dos marcadores aprovados daqui (`gh issue create`, nunca com rótulo proibido pelo
   config) e ponha os números na mensagem, para a sessão trocar os marcadores.
2. Retome, em segundo plano:
   `python3 .claude/pr/disparar.py retomar <n> <arquivo> --executar` (o settings não pré-aprova o
   `disparar.py`: o pedido de permissão é a confirmação do usuário), com `--com-push` só se o push foi
   autorizado. Sem essa flag, a sessão retomada não tem a permissão do push nem do `responder`.
3. Apresente o que foi postado, quantas threads foram fechadas, quais ficaram abertas (as de outro
   revisor) e o **comando de merge**. O merge é do usuário: não o execute.

## `--close`

`python3 .claude/pr/disparar.py fechar <n>`: remove os worktrees e o lock desta sessão. Os relatos ficam
em `.claude/reviews/`, e a próxima rodada os lê.

Se o worktree tem commit que não subiu (a rodada parou antes do push), o `fechar` recusa (saída 3) e lista
os SHAs. Mostre isso ao usuário: ou ele retoma com o push, ou autoriza perder a rodada, e só então rode
`fechar <n> --descartar`.
