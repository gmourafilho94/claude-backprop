# kit/implantacao — a implantação declarada, com autonomia por ambiente

O mecanismo do [desenho 0004](../../docs/desenho/0004-implantacao-declarada-com-autonomia-por-ambiente.md),
com a revisão do [0005](../../docs/desenho/0005-lock-in-de-servicos-no-projeto-compartilhado.md): a
credencial fixa o ambiente, o **lock-in** fixa os serviços; e do [0006](../../docs/desenho/0006-o-valor-do-segredo-nunca-passa-pelo-agente.md):
o que se protege é o **valor** do segredo — o agente gera e referencia, sem nunca vê-lo.
É a primeira peça do kit que nasce **aqui** e não em `fast_hub_front/claude-framework/` (item 4 do
`TODO.md`). Chega nos repositórios por instalação, com commit **lá** (regra 4).

## O que tem

| Arquivo | Vai para | O que é |
|---|---|---|
| `adaptador.py` | `.claude/implantacao/` | A porta única: política (autonomia, credencial do ambiente certo, segredo), verbos, registro |
| `artefato.py` | `.claude/implantacao/` | Lê e valida `docs/artifacts/implantacao.yml`; classifica segredos a partir do `env.yml` |
| `provedores/railway.py` · `manual.py` | `.claude/implantacao/provedores/` | Railway pela API GraphQL; manual = os mesmos verbos como passo de pessoa |
| `tests/test_implantacao.py` | `.claude/implantacao/tests/` | 85 casos, sem rede e sem credencial |
| `hooks/check-implantacao.py` | `.claude/hooks/` | Recusa escrever o artefato fora da regra (produção acima de `observar`, token colado) |
| `hooks/guard-dangerous-commands.py` | `.claude/hooks/` (substitui) | O guard da frota com o **push julgado pelo destino** e o Railway só pela porta |
| `hooks/_kit_compat.py` | `.claude/hooks/` | A ponte para a `_hooklib` do repositório: usa o que ela tem e completa o que falta — o guard nunca cai por biblioteca antiga |
| `hooks/_hooklib.py` | — (não copiar) | Cópia da frota só para a suíte rodar aqui |
| `modelo/implantacao.yml` | `docs/artifacts/` | O artefato comentado |
| `modelo/Taskfile.yml` | `.claude/implantacao/Taskfile.yml` | Os verbos como `task implantacao:<verbo>` |
| `modelo/devops.md` | `.claude/agents/` | O agente dono da implantação |

Rodar aqui: `task kit:test`.

## Instalar num repositório

Numa sessão **do repositório alvo** (os hooks dele precisam ver cada escrita — só Write/Edit, nunca
`sed -i`/heredoc), com a **árvore limpa** (se não estiver, pare: duas mudanças não se misturam) e nenhuma
ficha `em-execucao`:

1. **Copiar** `adaptador.py`, `artefato.py`, `provedores/`, `tests/` e o `modelo/Taskfile.yml` para
   `.claude/implantacao/`; `hooks/check-implantacao.py`, `hooks/_kit_compat.py` e
   `hooks/guard-dangerous-commands.py` para `.claude/hooks/`. **Não** copiar `_hooklib.py`: o repositório
   tem a dele, e o `_kit_compat` completa o que faltar.
2. **O guard antigo tem regras próprias?** Compare com o guard de base da frota
   (`git -C ~/repositories/fasthub_resultados show 9a82aec^:.claude/hooks/guard-dangerous-commands.py`).
   Toda regra que o repositório acrescentou no código (Mongo remoto, `prisma migrate`, `dropDatabase`,
   `FLUSHALL`…) **migra para `config.json → comandos_bloqueados`**, com o `motivo` que ela tinha. É o que o
   próprio cabeçalho do guard pede: o que é do projeto vive no config, não no hook.
3. **`config.json`** dos hooks (crie se não existir, com `nome` e `dono`): `"push": {"protegidos": ["main"]}`
   (aceita padrão: `"release/*"`). Sem isso o guard novo fica no modo antigo (nenhum push) — de propósito.
4. **Critério de pronto do guard:** a suíte de hooks do repositório (`task hooks:test`) **continua verde**.
   Só os casos de push mudam, e de propósito: push fora da `main` passa a ser permitido; ajuste esses casos
   e acrescente um que prove que a `main` continua recusada.
5. **Taskfile** da raiz: `includes: { implantacao: ./.claude/implantacao/Taskfile.yml }`, e
   `task implantacao:test` dentro do `hooks:test`. Sem tarefa de verificação (`check`/`verificar`), crie
   uma `check` (lint, tipos, unidade, `hooks:test`) — é ela que o `publicar` roda.
6. **`settings.json`**: `check-implantacao.py` no `PreToolUse` de `Write|Edit|MultiEdit` (depois do escopo da
   mudança). No `deny`, troque um `Bash(git push*)` inteiro por `Bash(git push --force*)`, `Bash(git push -f*)`,
   `Bash(git push origin main*)`, `Bash(git push origin HEAD:main*)`. No `allow`, `Bash(git push origin *)`.
   O `autoMode` ganha: "stage é operado pelo `task implantacao:*` dentro da autonomia do artefato; produção e a
   `main` são do humano".
7. **`docs/artifacts/implantacao.yml`** a partir do modelo: serviços com `saude` e `env` (banco com
   `tipo: banco`), `stage` em **`observar`**, `producao` em `nenhuma`. **O nome da credencial segue o projeto e o
   ambiente do provedor, não o repositório** (`RAILWAY_TOKEN_<PROJETO>_<AMBIENTE>`, ex.:
   `RAILWAY_TOKEN_UNIFAST_STAGE`): todos os repositórios do mesmo projeto usam o mesmo token — quem separa um
   produto do outro é o lock-in (0005). O stage só sobe para `operar` depois do lock-in (primeiro uso, abaixo).
8. **`env.yml`**: se não existir, crie a partir do `.env.example`. Toda variável que vai para o provedor com
   `segredo: sim|não` **explícito** (sem marca, o `definir` recusa); segredo cujo valor é escolhido pelo produto
   (chave HMAC, segredo de sessão) com `gerado: sim` só se o dono concordar. As marcas são propostas no commit
   e aprovadas pelo dono.
9. **Agente `devops`** a partir do modelo, com o `AJUSTE:` preenchido (se já existir, traga as regras e a
   tabela de verbos do modelo, mantendo o que é do repositório).
10. **CI** (`.github/workflows/ci.yml`): se não houver, crie; se houver, acrescente `stage` ao `on: push`. É
    pré-requisito do *Wait for CI* no Railway.
11. `task hooks:test` e `task implantacao:test` verdes; commit
    `feat(implantacao): a porta única dos desenhos 0004–0006 — artefato, adaptador, guard por destino`.

## O que é do dono do repositório (uma vez)

- [ ] **O lock-in**, no primeiro `descobrir`: escolher quais serviços do projeto são deste repositório
      (o token de projeto enxerga o projeto inteiro — no `Unifast Products`, 22 serviços). É decisão sua,
      como a autonomia (desenho 0005).
- [ ] Gerar o **token de projeto do ambiente stage** no Railway (Project Settings → Tokens, escolhendo
      o ambiente) e gravar em `~/.config/claude-implantacao/<NOME>` com `chmod 600`. Nunca na conversa.
- [ ] **Selar** os segredos de stage no Railway (a API passa a não devolver o valor).
- [ ] Depois do CI no ar: ligar **Wait for CI** nos serviços de stage.
- [ ] Produção: fica `nenhuma` até existir uma credencial OAuth `project:viewer` (fase seguinte).

## Primeiro uso — os testes que a documentação do Railway não confirma

Em ordem, registrando cada resultado no acompanhamento (`docs/acompanhamento/implantacao-piloto.md`):

1. `task implantacao:descobrir -- stage` → copie `projeto_id`/`ambiente_id` para o artefato. O dono
   escolhe os serviços do repositório na lista, e cada um recebe `railway: { nome, servico_id }`. Só
   então o stage sobe para `operar`. Rode o `descobrir` de novo: os fixados aparecem com ✓.
2. `task implantacao:status -- stage` e `conferir` → o estado de verdade; o que o `conferir` acusar é
   o primeiro achado.
3. `task implantacao:publicar -- stage` e, sem implantar, `status` depois de um minuto: apareceu deploy
   novo sozinho? (Responde se o auto-deploy está ligado — a contradição dos runbooks.)
4. `task implantacao:implantar -- stage` → `saude` → `fumaca`.
5. `definir` de uma variável `segredo: não` com o **mesmo valor** que já tem em stage (o runbook diz
   qual) → o token de projeto escreve variável?
6. `reverter` e depois `implantar` de novo → o token de projeto reverte? **Nunca através de uma
   migração:** o rollback do Railway volta imagem e variáveis, não o esquema do banco — reverter para
   antes de uma migração põe código velho contra banco novo. Teste entre dois deploys sem migração.

Se um campo GraphQL marcado `# NAO CONFIRMADO` em `provedores/railway.py` falhar, a correção volta
para **cá**, com caso na suíte — nunca só na cópia instalada.
