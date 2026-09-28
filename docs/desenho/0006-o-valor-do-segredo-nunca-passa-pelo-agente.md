# 0006 — O que se protege é o valor do segredo, não a manipulação

- **Status:** aceito — 2026-09-28
- **Decisores:** Gabriel (decisão: *"o que importa é o valor, não a manipulação"*) · loop principal (registro)
- **Revisa:** o [0004](0004-implantacao-declarada-com-autonomia-por-ambiente.md), na regra "valor de segredo
  continua sendo trabalho do Gabriel, uma vez, no painel" e no `definir` que "recusa nome marcado
  `segredo: sim`". O resto do 0004 e o [0005](0005-lock-in-de-servicos-no-projeto-compartilhado.md) continuam.
- **Aplicado em:** `kit/implantacao/` (este commit)

## Contexto

A subida da v1 do Resultados no stage parou nas sete `IAM_*`. Cinco não são segredo e o agente grava
com `definir`. As outras duas — `IAM_CLIENTE_SEGREDO` e `IAM_MAQUINA_SEGREDO` — ficavam com o Gabriel, no
painel, pela regra do 0004. O Gabriel observou que variável também se grava pela API, e que segredo
gerado para o fluxo de deploy pode sair de script (um `openssl rand` direto para o provedor), sem que
ninguém leia o valor. A regra do 0004 protegia a coisa errada: proibia o agente de **manipular** segredo,
quando o risco é o **valor** entrar no contexto do modelo — no comando, na saída, na transcrição, no
registro.

Nem todo segredo pode ser gerado. São três tipos:

| Tipo | Exemplo | Como entra |
|---|---|---|
| **Gerado por nós** — o valor é escolha do produto | `IAM_SINAIS_SEGREDO` (HMAC do sinal), segredo de sessão | gerado pelo adaptador |
| **Emitido por outro serviço do projeto** — o valor já existe lá | `IAM_CLIENTE_SEGREDO` = o do realm do IAM | referência do Railway: `${{keycloak-iam.IAM_CLIENTE_RESULTADOS_SEGREDO}}` |
| **Do usuário ou de terceiro** | chave da Asaas, da Routerfy; senha do Mongo | o dono, no painel, selado |

## Decisão

**O valor de segredo nunca entra no contexto do agente.** O adaptador pode gerar, gravar e referenciar
segredo; o que ele não faz é mostrar, registrar ou receber o valor pela linha de comando.

1. **`gerar-segredo`** (`operar`): só para variável marcada `segredo: sim` **e** `gerado: sim` no `env.yml`
   — sem a marca, recusa (negação por padrão). O valor nasce dentro do adaptador
   (`secrets.token_urlsafe(48)`, o equivalente ao `openssl rand` sem pipe nenhum), vai para a API com
   `skipDeploys`, e não é impresso nem registrado — o registro guarda "gerou NOME". Variável que já
   existe não é sobrescrita sem `--rotacionar`: trocar o valor quebra quem usa o atual.
2. **`referenciar`** (`operar`): grava `${{servico.VARIAVEL}}`. A referência não é segredo; o valor fica
   no Railway. Antes, confere que o serviço referenciado existe e que tem a variável — lendo só os
   **nomes**, só daquele serviço —, para não gravar referência que resolve vazio. Variável selada pode
   não ser listada: `--sem-conferir` pula a conferência, por escrito.
3. **`definir`** continua só para `segredo: não`, porque o valor passa pelo comando. Recusando segredo,
   aponta o verbo certo.
4. **O mesmo verbo serve ao CD.** `gerar-segredo` roda igual num job de CI com o token do ambiente vindo do
   secret do GitHub Actions — é o "script no CD" da decisão.
5. **Segredo do usuário ou de terceiro continua do dono**, no painel, selado.

## Consequências

- **O stage do Resultados pode ter as sete `IAM_*` sem o Gabriel digitar nenhuma**: cinco por `definir`,
  duas por `referenciar` ao IAM — se a referência a variável selada resolver (a testar).
- **Referência cria dependência entre produtos**: o Resultados passa a ler, em tempo de execução, uma
  variável do IAM. É o contrato que o `env.yml` do IAM já declara ("o Resultados também o recebe"); a
  conferência de nomes lê fora do lock-in, mas só nomes, só do serviço referenciado, e nunca escreve lá.
- **Segredo gerado fica legível pela API até ser selado.** O `gerar-segredo` avisa; selar pela API não está
  confirmado. O token de stage já é tratado como exposto — o raio continua sendo stage.
- **O Keycloak só lê as variáveis do realm na primeira importação.** Se o segredo do cliente foi trocado
  depois pelo admin, a referência aponta para o valor antigo — o sintoma é o login recusar.

## Alternativas rejeitadas

- **Manter a regra do 0004** (segredo só pelo painel). Protege a manipulação, não o valor, e deixa o loop
  do deploy dependendo do Gabriel para o que um script faz sem ninguém ler.
- **`definir` aceitando segredo.** O valor passaria pela linha de comando, pela transcrição e pelo
  histórico — exatamente o que se quer evitar.
- **Pipe do `openssl` para o adaptador.** Mesmo princípio, mas o comando com pipe é fácil de errar
  (`| tee`, `echo` para conferir) e o valor passa por um processo a mais. Gerar dentro do adaptador tira
  o pipe.
- **Copiar o valor do IAM para o Resultados** (ler de um, gravar no outro). O valor passaria pelo processo
  e ficaria duplicado, sem sincronia; a referência não copia nada.

## Como verificar

- Suíte do kit: o valor gerado não aparece na saída, no erro nem no registro; `gerar-segredo` recusa o que
  não é `gerado: sim` (inclusive segredo sem marca e não-segredo); não sobrescreve sem `--rotacionar`;
  `referenciar` grava a referência exata e recusa serviço inexistente, variável ausente e formato errado;
  `definir` recusando segredo aponta os dois verbos; banco recusa os dois.
- No piloto: as duas `IAM_*` de segredo do Resultados por `referenciar`, o login pelo IAM funcionando em
  stage, e nenhum valor de segredo nas transcrições (o coletor procura).
