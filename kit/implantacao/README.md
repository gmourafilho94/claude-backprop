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
| `adaptador.py` | `.claude/implantacao/` | A porta única: política (autonomia, credencial do ambiente certo, segredo), verbos, registro (com o SHA e se a árvore estava limpa) |
| `artefato.py` | `.claude/implantacao/` | Lê e valida `docs/artifacts/implantacao.yml` (forma errada vira problema, nunca exceção); classifica segredos a partir do `env.yml` |
| `iac.py` | `.claude/implantacao/` | A política do arquivo de infra e do plano ([desenho 0010](../../docs/desenho/0010-a-infra-e-declarada-e-aplicada-por-plano.md)), sem conhecer ferramenta: o recorte, o alvo e o lock-in conferidos no plano, banco e destrutivo fora, segredo nunca literal |
| `provedores/railway.py` · `manual.py` | `.claude/implantacao/provedores/` | Railway pela API GraphQL; manual = os mesmos verbos como passo de pessoa (o `publicar` imprime o comando) |
| `provedores/railway_iac.py` | `.claude/implantacao/provedores/` | A ferramenta `railway` do 0010: lê o `railway.ts` (o partial, os literais), traduz o plano do CLI para a forma do `iac.py` e roda o `railway config plan\|apply --json` em subprocesso, com o token só no ambiente do processo |
| `modelo/railway.ts` | `.railway/railway.ts` | O ponto de partida do arquivo de infra no Railway: o partial e dois serviços, com o que o `railway.json` declarava |
| `tests/test_implantacao.py` · `test_iac.py` | `.claude/implantacao/tests/` | 177 casos, sem rede e sem credencial |
| `hooks/check-implantacao.py` | `.claude/hooks/` | Recusa escrever o artefato fora da regra (produção acima de `observar`, token colado); se quebrar, recusa (falha fechado) |
| `hooks/guard-dangerous-commands.py` | `.claude/hooks/` (substitui) | O guard da frota com o **push julgado pelo destino** e o Railway só pela porta; recusa ler segredo (0007), apagar volume do Docker e alias que esconde push. Lê o comando como o shell: desembrulha `bash -c`, `eval`, `timeout`, `xargs`, `sudo`…; mensagem de commit, `echo` e padrão do `grep` são texto |
| `hooks/_kit_compat.py` | `.claude/hooks/` | A ponte para a `_hooklib` do repositório: usa o que ela tem e completa o que falta ou quebra — o guard nunca cai por biblioteca antiga. E a regra do destino protegido, a mesma no guard e no `publicar` |
| `hooks/_hooklib.py` | — (não copiar) | Cópia da frota só para a suíte rodar aqui |
| `modelo/implantacao.yml` | `docs/artifacts/` | O artefato comentado |
| `modelo/Taskfile.yml` | `.claude/implantacao/Taskfile.yml` | Os verbos como `task implantacao:<verbo>` |
| `modelo/devops.md` | `.claude/agents/` | O agente dono da implantação |

Rodar aqui: `task kit:test`.

### Códigos de saída

O adaptador sai com 0 (ok), 1 (falha: provedor, verificação vermelha, erro inesperado), 2 (recusado pela
política) ou 3 (passo manual). O `task` troca todo código diferente de 0 por 201 — só `task -x` passa o código
adiante, e no task 3.51 nenhuma opção do Taskfile ou do `.taskrc.yml` faz isso. Então: **use
`task -x implantacao:<verbo>`** quando o código importa (script, CI), e leia a última linha do adaptador, que
diz a classe em qualquer caso: `[implantacao] resultado: OK | FALHA | RECUSADO | PASSO MANUAL (saída N)`.

### O que o guard lê, e o que não lê

Cada comando simples (`&&`, `;`, `|`, subshell, `$( )`, crase, heredoc) é julgado por si, depois de
desembrulhado: `bash|sh|zsh|dash|ksh -c "…"`, `eval` e `env -S` têm a string lida como comando (até 6 níveis;
mais fundo, recusa), e `timeout`, `xargs`, `nice`, `nohup`, `stdbuf`, `time`, `command`, `exec`, `sudo` e `env`
saem da frente. Vale para o CLI do Railway, o `git push` (julgado pelo destino) e os `comandos_bloqueados` do
config. É texto, e não comando: toda `-m`/`--message` do `git commit|tag|merge|stash|notes`, título e corpo do
`gh pr|issue|release`, o heredoc lido por `git`/`gh`, `$(cat <<'EOF' … EOF)`, e — quando a saída vai para a
tela ou para `grep`/`head`/`wc`… — o que `echo`/`printf` imprimem, o padrão do `grep`/`rg` e o heredoc do `cat`.
Heredoc sem aspas (`<<EOF`) expande: `$( )` dentro dele é julgado. Comando que o leitor não consegue ler (aspas
sem fechar) volta para o julgamento antigo, por texto. **Não lê:** script em arquivo (`bash x.sh`), comando
montado em variável (`$CMD`), `find -exec`, e o CLI do Railway dentro de `ssh`/`docker exec`.

Além do push e do Railway, a base do guard recusa:

- **Leitura de segredo (desenho 0007):** qualquer comando que leia `.env`/`.env.*` (menos `.env.example`,
  `.env.sample`, `.env.template`), o cofre `~/.config/claude-implantacao/` ou `/proc/<pid>/environ` — `cat`,
  `less`, `head`, `grep`, `sed -n`, `awk`, `cp`, `base64`, `xxd`, `diff`, `curl -d @.env`, `git show HEAD:.env`,
  `< .env`, e o `cd` para dentro do cofre; a expansão de variável `RAILWAY_TOKEN*` ou `*_TOKEN_*` em qualquer lugar
  (`echo $X`, `"${X}"`, heredoc sem aspas, mensagem de commit entre aspas duplas); `printenv` dela; `env`,
  `printenv`, `set`, `export -p` e `declare -p` sem argumento (despejam tudo); e `source .env` seguido de
  impressão. Passa: `task implantacao:*` (o adaptador lê a credencial sem mostrá-la), o que só vê metadado (`ls`,
  `test -f`, `[ -f ]`, `stat`, `chmod`), escrever o `.env` (`cp .env.example .env`, `>> .env`, `sed -i`, `task
  env:init`) e `source .env` que só carrega (`source .env && npm run dev`). Não lê: `grep -r` sem caminho (lê o
  `.env` da árvore sem nomeá-lo), glob que não começa por `.env` (`cat .e*`), variável secreta com outro nome.
- **Volume do Docker:** `docker volume rm|remove|prune`, `docker system prune` (qualquer opção) e `docker compose
  down -v|--volumes` — os volumes guardam o banco local de todos os produtos. O caminho é o `task limpar` do
  repositório, no escopo do projeto compose dele (roda dentro do `task`, que o guard não vê). `docker compose down`
  sem `-v` passa.
- **Alias do git que esconde push:** `git -c alias.<x>=push …` (ou `'!git push …'`), `git config [--global]
  alias.<x> push` (ou `'!…push…'`, também `git config set`), e o uso de `git <x>` quando o `git config
  --get-regexp ^alias\.` do diretório diz que `<x>` é push (inclusive alias de alias e `git -C <dir>`).

## O arquivo de infra (desenho 0010)

`task -x implantacao:planejar -- <ambiente>` (nível `observar`) e `task -x implantacao:aplicar -- <ambiente>`
(nível `operar`). Os dois exigem no artefato:

```yaml
iac: { ferramenta: railway, arquivo: .railway/railway.ts, recorte: <nome-do-repositorio> }
```

- **`ferramenta`** é quem lê o arquivo. Ela é declarada, nunca suposta. Hoje o kit tem `railway`; cada
  ferramenta é um módulo `provedores/<nome>_iac.py`, e a política do `iac.py` é a mesma para todas.
- **`recorte`** é a parte da infra que é deste repositório. No Railway é o *named partial*, e o arquivo
  precisa ter `export const partial = "<recorte>"`.

O `planejar` sai 0 sem mudança e 1 com mudança pendente ou com o que o `aplicar` recusaria. O `aplicar` exige
a árvore limpa, planeja com o plano fixado em arquivo e aplica **aquele** plano. Ele aplica mesmo sem mudança,
porque o primeiro apply é o que reivindica a posse. A política recusa: recurso fora do lock-in (volume e
bucket incluídos), mudança destrutiva, mudança em banco, o arquivo virar dono das variáveis e plano de outro
alvo. Os dois verbos não passam pelo `provedor:` da implantação, e por isso valem também num repositório de
infra com `provedor: nenhum`.

### No Railway

**Sem o partial, o plano é do projeto inteiro e o apply apaga todo recurso que não está no arquivo** (no
`Unifast Products`, 26 serviços de 10 produtos). O repositório precisa do SDK no `package.json` da raiz
(`railway`, 3.17.0 medido) e do CLI 5.42.1 ou mais novo (5.74.0 medido). O arquivo se escreve **à mão**, a
partir do `modelo/railway.ts`, só com o que é do lock-in. Nunca `railway config migrate --apply`: ele gera o
projeto inteiro e limpa o Config File no painel. Para ver o que o painel tem hoje, o dono roda
`railway config pull` num clone descartável, e copia de lá só os serviços do repositório.

## Instalar num repositório

Numa sessão **do repositório alvo** (os hooks dele precisam ver cada escrita — só Write/Edit, nunca
`sed -i`/heredoc), com a **árvore limpa** (se não estiver, pare: duas mudanças não se misturam) e nenhuma
ficha `em-execucao`:

1. **Copiar** `adaptador.py`, `artefato.py`, `iac.py`, `provedores/`, `tests/` e o `modelo/Taskfile.yml` para
   `.claude/implantacao/`; `hooks/check-implantacao.py`, `hooks/_kit_compat.py` e
   `hooks/guard-dangerous-commands.py` para `.claude/hooks/`. **Não** copiar `_hooklib.py`: o repositório
   tem a dele, e o `_kit_compat` completa o que faltar. O `_kit_compat.py` é obrigatório também para o
   adaptador: o `publicar` usa dele a regra do branch protegido (a mesma do guard) e, sem ele, recusa.
   Instalação anterior a 2026-09-28 (o fasthub_resultados) não tem o `_kit_compat.py`: na atualização, ele entra.
2. **O guard antigo tem regras próprias?** Compare com o guard de base da frota
   (`git -C ~/repositories/fasthub_resultados show 9a82aec^:.claude/hooks/guard-dangerous-commands.py`).
   Toda regra que o repositório acrescentou no código (Mongo remoto, `prisma migrate`, `dropDatabase`,
   `FLUSHALL`…) **migra para `config.json → comandos_bloqueados`**, com o `motivo` que ela tinha. É o que o
   próprio cabeçalho do guard pede: o que é do projeto vive no config, não no hook.
3. **`config.json`** dos hooks (crie se não existir, com `nome` e `dono`): `"push": {"protegidos": ["main"]}`
   (aceita padrão: `"release/*"`). Sem isso o guard novo fica no modo antigo (nenhum push) — de propósito.
4. **Critério de pronto do guard:** a suíte de hooks do repositório (`task hooks:test`) **continua verde**.
   Só os casos de push mudam, e de propósito: push fora da `main` passa a ser permitido — inclusive embrulhado
   (`bash -c "git push origin stage"`), que agora é lido e julgado pelo destino; ajuste esses casos e acrescente
   um que prove que a `main` continua recusada. Caso da suíte do repositório que esperava bloqueio de texto
   (`echo "git push"`, `grep "railway up"`, mensagem de commit) passa a ser permitido, também de propósito.
5. **Taskfile** da raiz: `includes: { implantacao: ./.claude/implantacao/Taskfile.yml }`, e
   `task implantacao:test` dentro do `hooks:test`. Sem tarefa de verificação (`check`/`verificar`), crie
   uma `check` (lint, tipos, unidade, `hooks:test`) — é ela que o `publicar` roda.
6. **`settings.json`**: `check-implantacao.py` no `PreToolUse` de `Write|Edit|MultiEdit` (depois do escopo da
   mudança). No `deny`, troque um `Bash(git push*)` inteiro por `Bash(git push --force*)`, `Bash(git push -f*)`,
   `Bash(git push origin main*)`, `Bash(git push origin HEAD:main*)`. No `allow`, `Bash(git push origin *)`.
   O `autoMode` ganha: "stage é operado pelo `task implantacao:*` dentro da autonomia do artefato; produção e a
   `main` são do humano".

   **Segredo fora das ferramentas de arquivo (desenho 0007).** O guard só vê a `Bash`; `Read`, `Grep` e `Glob`
   se fecham no `deny`, nesta ordem (a negação `!` só abre exceção nas regras listadas **antes** dela, no mesmo
   arquivo):

   ```json
   "deny": [
     "Read(./.env)",
     "Read(./.env.*)",
     "Read(**/.env)",
     "Read(**/.env.*)",
     "Read(!.env.example)",
     "Read(!.env.sample)",
     "Read(!.env.template)",
     "Read(~/.config/claude-implantacao/**)"
   ]
   ```

   Não existe `Grep(caminho)` nem `Glob(caminho)`: o Claude Code aceita a regra, nunca a consulta e avisa no
   início da sessão. Quem fecha o `Grep` e o `Glob` é a própria regra de `Read` ("best-effort", diz a
   documentação — também para `@arquivo` no prompt). `allow` não abre exceção em `deny`; só o `!`. Se a versão
   do Claude Code do repositório não aplicar a negação, o `.env.example` fica negado ao `Read` e se lê pela `Bash`
   (`cat .env.example`, que o guard deixa passar).
7. **`docs/artifacts/implantacao.yml`** a partir do modelo: serviços com `saude` e `env` (banco com
   `tipo: banco`), `stage` em **`observar`**, `producao` em `nenhuma`. **O nome da credencial segue o projeto e o
   ambiente do provedor, não o repositório** (`RAILWAY_TOKEN_<PROJETO>_<AMBIENTE>`, ex.:
   `RAILWAY_TOKEN_UNIFAST_STAGE`): todos os repositórios do mesmo projeto usam o mesmo token — quem separa um
   produto do outro é o lock-in (0005). O stage só sobe para `operar` depois do lock-in (primeiro uso, abaixo).
   Com algum ambiente em `operar`, `verificacao:` (ex.: `task check`) é obrigatória — sem ela o artefato não
   vale e o `publicar` recusa.
8. **`env.yml`**: se não existir, crie a partir do `.env.example`. Toda variável que vai para o provedor com
   `segredo: sim|não` **explícito** (sem marca, o `definir` recusa); segredo cujo valor é escolhido pelo produto
   (chave HMAC, segredo de sessão) com `gerado: sim` só se o dono concordar. As marcas são propostas no commit
   e aprovadas pelo dono.
9. **Agente `devops`** a partir do modelo, com o `AJUSTE:` preenchido (se já existir, traga as regras e a
   tabela de verbos do modelo, mantendo o que é do repositório).
10. **CI** (`.github/workflows/ci.yml`): se não houver, crie; se houver, acrescente `stage` ao `on: push`. É
    pré-requisito do *Wait for CI* no Railway. **O runner precisa do PyYAML** (`python -m pip install
    'pyyaml==6.0.2'` depois do `setup-python`): o `artefato.py` lê o `implantacao.yml` com ele, e o
    `check-implantacao.py` recusa o artefato sem ele — na máquina passa, no CI o `hooks:test` falha (crm-pdca-azcon,
    2026-10-12, corrigido em `2230707`).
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
