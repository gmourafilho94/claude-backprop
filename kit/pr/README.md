# kit/pr — o PR próprio: checar, resolver, vigiar

O mecanismo do [desenho 0009](../../docs/desenho/0009-o-pr-proprio-checar-resolver-vigiar.md). São três
peças para o **autor** de um PR, ao lado do `/review-pr`, que continua sendo do revisor:

| Peça | Para quê | Onde roda |
|---|---|---|
| `/preflight-pr [<n>]` | O PR está revisável e bem montado? (forma, contexto, mecânica; não julga o código) | sessão própria, disparada |
| `/resolve-pr <n>` | Atender a revisão de um PR **seu**: triar, planejar, aplicar, responder | sessão própria, uma por rodada |
| `/watch-pr` | Escutar os PRs e disparar o comando certo até a parada | sessão ativa, em `/loop` |

PR de outro usuário é revisão: `/review-pr`. Nada sai da máquina sem o aval do usuário (push, resposta,
fechamento de thread, issue). O merge é sempre do usuário.

## O que tem

| Arquivo | Vai para | O que é |
|---|---|---|
| `_gh.py` | `.claude/pr/` | A porta única para `gh` e `git`, e a leitura do bloco `pr` do config (`_gh.py config`) |
| `pr_threads.py` | `.claude/pr/` | `listar` (paginado), `responder` (fecha só as do usuário), `remapear` (`l.N` entre commits) |
| `preflight_pr.py` | `.claude/pr/` | A mecânica: base, CI no head, conflito, rótulo, descrição, tamanho, `diff --check`, portas |
| `pr_estado.py` | `.claude/pr/` | O estado dos PRs e os eventos desde a última leitura, já com a ação da vigia |
| `disparar.py` | `.claude/pr/` | Papel, lock, worktree, agentes e ferramentas permitidas; chama `claude -p` e guarda relato e `session_id` |
| `prompts/preflight.md` · `resolve.md` | `.claude/pr/prompts/` | O procedimento das sessões disparadas. Só recebem `{{PR}}`, `{{KIT}}` e, no resolve, `{{RELATO}}` |
| `agentes/*.md` | `.claude/pr/agentes/` | `pr-forma` (haiku), `pr-relator` (sonnet), `pr-triador` (haiku), `pr-planejador` (opus), `pr-escritor` (sonnet). Vão no disparo por `--agents`, e não de `.claude/agents/`: o branch do PR pode ser anterior à instalação |
| `comandos/*.md` | `.claude/commands/` | Os três comandos da sessão do autor, que só despacham |
| `modelo/config-pr.json` | bloco `pr` do `.claude/hooks/config.json` | O que é do repositório |
| `tests/test_pr.py` | `.claude/pr/tests/` | A suíte, sem rede (`task kit:test` aqui) |

## Como o disparo funciona

```
sessão do autor ── /resolve-pr 196
   └─ disparar.py resolve 196 --executar      (checkout principal)
        ├─ papel: o autor do PR é o usuário do gh?           não → saída 3, "use o /review-pr"
        ├─ lock .claude/reviews/pr-196.lock                  revisão em curso → saída 3
        ├─ worktree ../<repo>-resolve-pr-196, destacado no head
        ├─ relato anterior → ~/.cache/claude-pr/<repo>/pr-196/relato-anterior.md
        └─ claude -p <prompts/resolve.md> --agents <agentes> --allowedTools <lista> (cwd = worktree)
              triador (haiku) → planejador (opus) → escritor (sonnet) → coerência (opus) → PARADA
   ← relato em .claude/reviews/pr-196-resolve.md, session_id em pr-196-resolve.json
sessão do autor ── perguntas C ao usuário, aval do push
   └─ disparar.py retomar 196 <respostas> [--com-push] --executar     (--resume da mesma sessão)
```

- **O `--allowedTools` é o limite do disparo.** O preflight só lê. O resolve escreve e faz commit, mas
  `git push origin HEAD:<branch>` e `pr_threads.py responder` só entram na retomada com `--com-push`.
- **Arquivos de trabalho fora de `.claude/**`:** o `claude -p` não escreve lá. O relato anterior e as
  respostas da sessão ficam em `~/.cache/claude-pr/<repo>/pr-<n>/`; o `disparar.py`, que é Python, grava o
  relato em `.claude/reviews/`.
- **`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`** no disparo, e os subagentes em primeiro plano: o `claude -p`
  corta tarefa de fundo aos 600 s.
- **`PR_KIT_CONFIG`** aponta para o config do checkout principal, porque o worktree é o head do PR.

## Instalar num repositório

Numa sessão **interativa do repositório alvo** (o `claude -p` não escreve `.claude/**`), com a árvore
limpa, num branch, e com commit e PR revisado **lá**:

1. **Copiar** `_gh.py`, `pr_threads.py`, `preflight_pr.py`, `pr_estado.py`, `disparar.py`, `prompts/`,
   `agentes/` e `tests/` para `.claude/pr/`; `comandos/*.md` para `.claude/commands/`.
2. **Config:** o bloco de `modelo/config-pr.json` no `.claude/hooks/config.json`, ajustado:
   - `base`: a base dos PRs. **Obrigatória**: sem ela o preflight não sabe a base certa (a padrão do
     repositório pode ser justamente a errada — no lucida é a `main`, e os PRs miram a `staging`);
   - `ci_eventos` e `ci_ignora`: copiados do `on:` do workflow de CI (`paths-ignore`);
   - `verificacao`: a tarefa que o escritor roda (`task check`, `pnpm test:unit`…);
   - `instalacao`: o comando que põe as dependências no worktree do resolve antes do disparo
     (`pnpm install --frozen-lockfile`, `uv sync`…). Sem ele, o worktree novo não tem as pastas
     ignoradas e a verificação morre na primeira rodada (A7 do lucida #267). Vazio só em repositório
     sem dependência instalada;
   - `portas`: as portas fixas da suíte;
   - `rotulos_proibidos`: no lucida, `agent`;
   - `limite_linhas`: opcional; sem ele, o tamanho só é relatado.
3. **`.gitignore`:** `.claude/reviews/` (o lucida já tem).
4. **Comando que já existe com o mesmo nome?** Compare antes de sobrescrever. O `/review-pr` **não** é
   tocado. Se ele não pagina as threads (`first: 50`), proponha a correção no mesmo PR, como sugestão ao
   time.
5. **`settings.json`:** nada obrigatório. O disparo leva a própria lista de ferramentas. Para a sessão do
   autor, libere **só os scripts de leitura**: `python3 .claude/pr/preflight_pr.py *`,
   `python3 .claude/pr/pr_estado.py *`, `python3 .claude/pr/pr_threads.py listar *` e
   `python3 .claude/pr/_gh.py config`. **Nunca** `python3 .claude/pr/*`: ele pré-aprova o
   `disparar.py retomar --com-push`, que faz push e posta nas threads, e o pedido de permissão é a
   confirmação do usuário (A3 do lucida #267; o teste `Permissoes` confere).
6. **Testes no portão do repositório:** uma tarefa `pr:test`
   (`python3 -m unittest discover -s .claude/pr/tests -t .claude/pr/tests`) chamada pelo `check` e um
   passo no CI. Sem isso, a suíte só roda à mão (A5 do lucida #267).
7. **Critério de pronto:** `task pr:test` verde, e `python3 .claude/pr/preflight_pr.py <um PR aberto>`
   com a base `OK`.

## Primeiro uso, e o que medir

O "Como verificar" do desenho tem duas partes que só o uso real fecha:
- o preflight disparado contra um PR real (o custo de um disparo, e se ele acha a citação inexistente);
- no primeiro PR depois da instalação: rodadas até a aprovação, threads por rodada, voltas mecânicas
  apontadas pelo revisor e nenhuma thread de outro revisor fechada pelo autor.
