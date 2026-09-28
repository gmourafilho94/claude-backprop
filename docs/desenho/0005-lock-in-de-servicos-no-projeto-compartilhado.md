# 0005 — A trava tem duas metades: a credencial fixa o ambiente, o lock-in fixa os serviços

- **Status:** aceito — 2026-09-28
- **Decisores:** Gabriel (decisão, na sessão do piloto no fasthub_resultados) · loop principal (registro)
- **Revisa:** o [0004](0004-implantacao-declarada-com-autonomia-por-ambiente.md), na premissa "a trava real
  é a credencial" e na pré-condição "um projeto do Railway por produto". O resto do 0004 continua valendo.
- **Aplicado em:** `kit/implantacao/` (este commit); a cópia no fasthub_resultados vem por sessão lá

## Contexto

O 0004 contava com o token de projeto do Railway para limitar o alcance do agente: o token vale para
**um ambiente de um projeto**, então com um projeto por produto o token de stage do Resultados não
alcançaria o IAM. O primeiro `descobrir` do piloto (fasthub_resultados, `b58de88`) mostrou o contrário:
o token de stage é do ambiente `Stage` do projeto `Unifast Products`, que tem **22 serviços** da empresa
inteira — o IAM (`unifast-iam`, `keycloak-iam`, dois Postgres), o FastHub, o LeadsHug, o caderno e
outros. O token do IAM vai enxergar o mesmo projeto.

Separar um projeto por produto foi descartado pelo Gabriel: *a gestão ficaria caótica*. E a leitura do
adaptador achou dois furos que só importam nesse cenário, e que por isso o 0004 não viu:

1. o serviço era achado **pelo nome**, e sem `railway.nome` pelo nome da chave — num projeto de 22
   serviços, uma chave `Postgres` casa com o banco de outro produto;
2. `reverter --para <id>` mandava o id direto ao `deploymentRollback`, sem conferir que o deploy era do
   serviço: `task implantacao:reverter -- stage api --para <um deploy do IAM>` reverteria o IAM.

## Decisão

**A trava tem duas metades.** A **credencial** fixa projeto e ambiente — produção continua fora de
alcance porque o token é do ambiente de stage. O **lock-in** fixa os serviços: no primeiro `descobrir`,
o dono do repositório escolhe quais serviços do projeto pertencem ao repositório, e o artefato os grava
**por id**:

```yaml
servicos:
  api:
    railway: { nome: fasthub_relatorio_api, servico_id: <uuid> }
  banco:
    tipo: banco
    railway: { nome: Fasthub_Relatorio_Postgres, servico_id: <uuid> }
```

1. **Serviço só pelo id fixado.** O provedor nunca resolve serviço pelo nome. Sem `servico_id`, id que
   sumiu do projeto ou nome atual diferente do fixado → recusa, com **Como corrigir**.
2. **Nenhuma mutação recebe id de fora.** Todo id numa escrita é do lock-in (serviço) ou de uma
   listagem feita com ele (deploy). O `reverter --para` só aceita deploy que a listagem **daquele**
   serviço devolveu.
3. **`operar` exige o lock-in.** Provedor `railway` com algum ambiente em `operar` e serviço sem
   `servico_id` em formato de UUID → artefato inválido: o adaptador recusa e o `check-implantacao`
   bloqueia a escrita. A ordem do primeiro uso passa a ser: stage em `observar` → `descobrir` → o dono
   fixa os serviços → stage sobe para `operar`. O `descobrir` é o único verbo que roda sem lock-in —
   é ele que mostra os ids.
4. **Banco pertence ao repositório, mas só se observa** (`tipo: banco`): `status`, `logs`, `variaveis`
   (nomes), `conferir`. Reimplantar, reiniciar, reverter e mudar variável de banco não são verbos do
   agente; `implantar` sem serviço nomeado vai só para as aplicações.
5. **Mudar o lock-in é decisão do dono**, como mudar a autonomia.

A pré-condição "um projeto do Railway por produto" do 0004 sai; no lugar, o lock-in.

## Consequências

- **O limite entre produtos passa a ser código, não credencial.** O token de stage do Resultados
  continua capaz de mexer no stage do IAM; quem impede é o adaptador (lock-in) e o guard (nenhum acesso
  ao Railway fora da porta). É mais fraco que a credencial, e é aceito conscientemente: a alternativa
  foi rejeitada pelo custo de gestão.
- **O `descobrir` vira o momento de decisão humana** do primeiro uso, e depois o verificador: marca o
  que está fixado, o que ficou de fora, e acusa id que sumiu ou mudou de nome.
- **Todos os repositórios no mesmo projeto do Railway ganham o mesmo risco e a mesma trava.** O unifast_iam
  não roda verbo de `operar` antes do lock-in dele.

## Alternativas rejeitadas

- **Um projeto do Railway por produto** (a pré-condição do 0004). Fecharia o escopo pela credencial;
  rejeitada pelo Gabriel pela gestão de dezenas de projetos.
- **Autonomia `observar` em stage enquanto o projeto for compartilhado.** Seguro, mas o loop do deploy
  não fecha — que é o motivo do 0004 existir.
- **Lock-in pelo nome do serviço.** Nome muda no painel sem aviso, e nome parecido de outro produto casa.
- **Um hook que confira cada operação contra o produto.** O lock-in no adaptador faz o mesmo antes da
  rede, e o guard já impede a porta dos fundos.

## Como verificar

- Suíte do kit (`task kit:test`): serviço sem lock-in nunca é achado pelo nome; id fixado que mudou de
  nome é recusado; `reverter --para` com deploy de outro serviço não manda mutação nenhuma (transporte
  falso); o `descobrir` roda sem lock-in e marca fixado, fora e sumido; banco recusa os verbos de
  operar; `operar` sem `servico_id` torna o artefato inválido.
- No piloto: o `descobrir` do fasthub_resultados, depois do lock-in, mostra os três serviços dele com ✓
  e os outros 19 com ·; e o registro (`.implantacao/registro.jsonl`) de 10 implantações não tem
  operação sobre serviço fora do lock-in.
