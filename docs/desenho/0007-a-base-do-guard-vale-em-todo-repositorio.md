# 0007 — A base do guard vale em todo repositório: o agente não lê segredo, não apaga volume, não esconde push

- **Status:** aceito — 2026-09-28
- **Decisores:** Gabriel (as respostas K2, K3 e K4 da pauta de 2026-09-28) · loop principal (registro)
- **Estende:**
  - o [0006](0006-o-valor-do-segredo-nunca-passa-pelo-agente.md), que tirou o valor do segredo do
    `gerar-segredo`, do `definir` e do `referenciar`: este tira a **leitura**;
  - o [0004](0004-implantacao-declarada-com-autonomia-por-ambiente.md) §3, sobre o guard.

  O resto dos dois continua.
- **Aplicado em:** `kit/implantacao/` (hooks, README e suíte), no mesmo commit

## Contexto

A validação do kit de 2026-09-28 rodou o guard contra uma tabela de comandos e achou três portas
abertas que nenhuma configuração fechava.

1. **O agente lia segredo sem pedir.**
   - `cat .env`, `printenv RAILWAY_TOKEN_STAGE` e `cat ~/.config/claude-implantacao/RAILWAY_TOKEN_…`
     passavam.
   - O 0004 aceita o token de stage como exposto, mas o 0006 decidiu que o valor do segredo nunca entra
     no contexto do agente.
   - As duas regras se contradiziam.
   - Nas palavras do Gabriel, o adaptador «simplesmente cola o valor para dentro da invocação da função
     pra utilizar a API». Nenhum verbo do fluxo precisa que o agente veja o valor.
2. **Apagar volume dependia do config de cada repositório.**
   - `docker volume rm` e `docker system prune` só eram recusados onde alguém os pôs nos
     `comandos_bloqueados`.
   - Os volumes guardam o banco local dos produtos. É a lição do `unifast_iam` de 2026-09-21.
   - Nenhum repositório da frota tinha o `system prune`.
3. **Um alias escondia o push.**
   - `git -c alias.p=push p origin main` e `git config alias.p push && git p origin main` passavam pelo
     guard que julga o push pelo destino.

## Decisão

**A base do guard recusa, em todo repositório e sem depender de config:**

1. **Ler o valor de um segredo.**
   - **O que se recusa:**
     - ler `.env` e `.env.*` (exceto `.env.example`, `.env.sample` e `.env.template`);
     - ler qualquer arquivo em `~/.config/claude-implantacao/`;
     - imprimir variável de token (`RAILWAY_TOKEN*`, `*_TOKEN_*`), com `printenv`, `echo $…` ou
       `env | grep`;
     - despejar o ambiente inteiro (`env`, `printenv` ou `set` sem argumento).
   - **Pelas ferramentas `Read`, `Grep` e `Glob`, que o hook de Bash não vê:** a mesma recusa vai como
     `Read(...)` no `deny` do `settings.json`, pelo passo 6 da instalação no README do kit. Não existe
     regra de caminho para `Grep` e `Glob`; a de `Read` os cobre em modo best-effort, segundo a
     documentação de permissões do Claude Code. Os modelos de `.env` voltam por negação (`!`).
   - **O que continua permitido:**
     - listar nomes (`ls ~/.config/claude-implantacao/`);
     - testar se o arquivo existe (`test -f .env`);
     - ler os modelos de `.env`;
     - o `task implantacao:*`, porque é o adaptador quem lê a credencial.
   - A mensagem da recusa aponta o caminho: `task implantacao:*`, ou pedir ao Gabriel.
2. **Apagar volume do Docker.**
   - **O que se recusa:** `docker volume rm`, `docker volume prune`, `docker system prune` e
     `docker compose down -v`/`--volumes`.
   - **O que continua permitido:** o `task limpar` de um repositório, que roda dentro do `task` e fica
     restrito ao compose daquele projeto, e o `docker compose down` sem `-v`.
3. **Alias do git que aponta para push.**
   - **O que se recusa:** `git -c alias.<x>=push…`, `git -c alias.<x>='!git push…'` e
     `git config alias.<x> push…`.
   - **Onde der, também o uso** de um alias que o git config do repositório já mapeia para push.

**O que o config de cada repositório pode fazer:** somar recusas. **O que não pode:** tirar uma recusa
da base.

## Consequências

- **O token de stage deixa de ser «tratado como exposto» por hábito.** Ele continua exposto a quem
  contornar o guard, porque o guard lê texto e tem limites escritos no README (script em arquivo,
  comando em variável, `python3 -c` abrindo o arquivo). Mas nenhum fluxo documentado passa mais pelo
  valor.
- **Depurar variável de ambiente fica mais difícil.** `env | sort` para ver o que está definido é
  recusado. O caminho é `task implantacao:variaveis`, que mostra nomes e marca segredo, ou o Gabriel.
- **Todo repositório passa a proteger os volumes**, inclusive os que nunca pensaram nisso. O custo é
  quem quer mesmo recomeçar do zero precisar de um `task limpar` escrito, com o escopo dito.
- **A regra só chega aos repositórios pela instalação.** Os que já têm o kit (o `fasthub_resultados`)
  continuam com a base antiga até a atualização, feita numa sessão lá, com commit revisado (K1).

## Alternativas rejeitadas

- **Manter o token como exposto** (a regra do 0004). Ela contradiz o 0006 e não compra nada: nenhum
  verbo precisa que o agente leia o token.
- **Só o `deny` do `settings.json`.** O `deny` não vê comando embrulhado (`bash -c "cat .env"`), e cada
  repositório escreve o seu. A base do guard entende o shell e vem igual para todos.
- **Volume por config de cada repositório.** Foi o que falhou: a regra existia onde alguém lembrou dela.
- **Aceitar o alias como limite do guard textual.** O alias é a forma mais barata de contornar a
  recusa do push, que é a razão de o guard existir.

## Como verificar

- **Na suíte do kit (`task kit:test`), uma recusa e uma permissão para cada regra:**
  - `cat .env` é recusado; `cat .env.example` passa;
  - `bash -c "printenv RAILWAY_TOKEN_STAGE"` é recusado; `ls ~/.config/claude-implantacao/` passa;
  - `docker system prune -af` é recusado; `docker compose down` passa;
  - `git -c alias.p=push p origin main` é recusado.
- **No README do kit:** o passo 6 traz o `deny` de `Read` para os mesmos arquivos. **Numa sessão real
  do primeiro repositório que instalar:** `Read` do `.env` é negado, e o do `.env.example` passa. A
  negação `!` não foi testada, e o README dá o plano B: ler os modelos pela Bash.
- **Nas rodadas do acompanhamento:** nenhum valor de token aparece nas transcrições dos repositórios que
  instalaram a versão nova. O coletor procura, como no 0006.
