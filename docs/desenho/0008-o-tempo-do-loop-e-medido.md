# 0008 — O tempo do loop é medido, e o comparativo espera a amostra

- **Status:** aceito — 2026-09-29
- **Decisores:** Gabriel («adicione o tempo do loop completo como informação a ser registrada neste
  framework e utilizado como comparativo a ser definido», 2026-09-29) · loop principal (a definição dos
  marcos e o registro)
- **Estende:** o [0001](0001-backpropagation-do-framework.md). Ele mede se o loop acerta: o confronto,
  as causas. Este mede quanto o loop leva. O resto do 0001 continua.
- **Aplicado em:** `scripts/capturar_rodada.py`, `scripts/ver_rodadas.py` e a suíte, no mesmo commit

## Contexto

O acompanhamento registra se cada mudança chegou onde a expectativa dizia: status, escopo, testes,
veredito, causas. Não registra quanto ela levou para chegar.

Em 2026-09-29 o orchestrator passou a conduzir o loop do `fasthub_resultados` por `claude -p` no
diretório dele (framework, [capítulo 6](../framework/06-multi-repo.md)). Com isso o tempo ficou
visível:
- um disparo que só escreve uma expectativa leva ~30 min;
- um que implementa, confronta com mutação e fecha leva mais de uma hora;
- entre os disparos, a ficha espera a pessoa no gate.

Sem esse número guardado não há base para nada que se queira comparar depois, como ficha com e sem
gate, repositório com repositório, ou antes e depois de um ajuste de peso. O Gabriel pediu o registro
agora e deixou o comparativo para depois.

## Decisão

1. **O loop completo vai do começo da expectativa ao commit que fecha a ficha.**
   - **Começo:** a primeira escrita do arquivo da ficha (`Write`, `Edit` ou `MultiEdit`) em
     QUALQUER transcrição de `~/.claude/projects/`, das sessões e dos subagentes, casada pelo caminho
     absoluto.
     - A ficha é escrita pelo `qa-tester`, e a sessão que o chama pode ser a do orchestrator, e não a
       do repositório. Por isso a busca olha todas as pastas de projeto.
     - Repositórios diferentes têm fichas com o mesmo nome. Por isso o caminho é o absoluto.
     - Se essa escrita está numa transcrição de subagente, o começo é o **primeiro registro daquela
       transcrição**. O `qa-tester` escreve os testes antes e a ficha perto do fim, e a expectativa
       começou quando ele começou. Medido na M-0008 do Resultados: pela escrita da ficha seriam 5 min
       de expectativa; pelo começo do subagente, 39 min, o que bate com o relato dele.
   - **Fim:** o primeiro commit em que o `status` da ficha é `fechada`, pela data do commit.
   - **Sem a escrita em transcrição nenhuma** (transcrição apagada, ou ficha escrita fora do Claude
     Code), o começo é o commit da expectativa, e a linha diz isso.
2. **Duas parciais, cortadas no commit da expectativa:**
   - a **expectativa**, que inclui a espera da pessoa no gate;
   - a **execução**: a implementação, o confronto e o que o confronto pedir, até o fechamento.
3. **É tempo de relógio, e não de esforço.** Ele inclui a espera nos gates e as pausas entre sessões.
   Separar a espera humana do trabalho do agente fica para o comparativo (item 1 de *O que fica em
   aberto*).
4. **O registro é mecânico.** O `task rodada:capturar` grava uma linha por ficha fechada:
   - `etapa=loop` e `evento=tempo do loop`;
   - `resultado=medida`, um valor novo que o `task rodada:ver` não lista como achado a debater;
   - no `observado`, os minutos: `total N min; expectativa X min; execução Y min (de onde veio o
     começo)`;
   - na `evidencia`, os três marcos com a data.

   O `task rodada:ver` ganha a lista «Tempo do loop».

## Consequências

- **Toda ficha fechada ganha o número, inclusive as antigas**, na próxima captura. As da frota que já
  estão no `rodadas.csv` entram com uma linha a mais, e a idempotência não duplica.
- **Um subagente que escreve duas fichas de uma vez dá às duas o mesmo começo.** Foi o caso da M-0008 e
  da M-0009 do Resultados, em 2026-09-28. A segunda conta o trabalho da primeira. Uma ficha por
  expectativa, que é a prática desde 2026-09-29, evita isso.
- **A varredura lê todas as transcrições.** Hoje são 195 MB em 178 arquivos. O filtro pelo nome do
  arquivo, antes de decodificar o JSON, mantém isso em frações de segundo.
- **Ficha que nunca fecha não tem tempo.** Isso é deliberado: o loop que não terminou não tem duração.
  A ficha parada aparece pelo status, que já é medido.

## Alternativas rejeitadas

- **Só o git, do commit da expectativa ao fechamento.** Perde a expectativa inteira, a parte que mais
  pesa quando há gate: na M-0010, 140 dos 211 min.
- **A escrita da ficha como começo, sem olhar o subagente.** Mede o fim da expectativa, e não o começo
  (o caso da M-0008 acima).
- **A duração dos disparos do `claude -p`.** Só existe quando o loop é conduzido daqui, e uma ficha
  atravessa vários disparos, que podem misturar duas fichas.
- **Definir o comparativo agora.** Com três ou quatro fichas medidas, qualquer comparação vira a
  escolha de quem a define, e não um dado. É o mesmo raciocínio da manutenção adiada até ~10 loops
  ([capítulo 9](../framework/09-medicao-e-manutencao.md)).

## O que fica em aberto

1. **O comparativo.** Contra o que o tempo de uma ficha se compara: com a mediana do mesmo repositório,
   pelo tamanho da ficha (arquivos declarados, testes), com e sem gate, ou antes e depois de um ajuste.
   E se o tempo de espera humana entra ou sai; a transcrição tem as mensagens do usuário e os
   intervalos entre sessões para separar as duas coisas.
2. **O custo.** O `claude -p` devolve o custo em dólares de cada disparo, mas ainda não há lugar para
   ele no registro.

Os dois se decidem com amostra, na primeira sessão de manutenção.

## Como verificar

- `task rodada:test`: a fixture tem duas fichas fechadas, com as datas dos commits fixadas.
  - Uma nasce numa transcrição de subagente que começa 10 min antes de escrever a ficha. Espera-se
    `total 200 min; expectativa 130 min; execução 70 min`, com o começo do subagente.
  - A outra não aparece em transcrição nenhuma, e há uma isca com o mesmo nome de arquivo noutro
    repositório. Espera-se `total 70 min; expectativa 0 min`, com o começo no commit da expectativa.
  - A ficha em execução não tem linha de tempo.
- Contra o dado real, em 2026-09-29:
  `task rodada:capturar -- ~/repositories/fasthub_resultados M-0010 --dry-run` dá
  `total 211 min; expectativa 140 min; execução 70 min`.
