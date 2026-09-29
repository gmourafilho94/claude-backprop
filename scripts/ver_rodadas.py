#!/usr/bin/env python3
"""Resumo de docs/acompanhamento/rodadas.csv — o que se debate na sessão de manutenção."""
import collections
import csv
import os
import sys

CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "acompanhamento", "rodadas.csv")
filtro = sys.argv[1] if len(sys.argv) > 1 else ""
rows = [r for r in csv.DictReader(open(CSV, encoding="utf-8")) if not filtro or r["mudanca"] == filtro]
por = collections.defaultdict(lambda: collections.Counter())
causas = collections.defaultdict(lambda: collections.Counter())
for r in rows:
    k = (r["rodada"], r["repo"], r["mudanca"])
    por[k][r["resultado"]] += 1
    if r["causa_proposta"]:
        causas[k][r["causa_proposta"]] += 1
print(f"{'rod':>3} {'repo':22} {'mudança':8} {'conforme':>8} {'sinal':>6} {'lacuna':>7} {'pend.':>6}  causas propostas")
for k in sorted(por):
    c = por[k]
    print(f"{k[0]:>3} {k[1]:22} {k[2]:8} {c['conforme']:>8} {c['sinal']:>6} {c['lacuna'] + c['lacuna?']:>7} {c['pendente']:>6}  "
          + " ".join(f"{x}={n}" for x, n in sorted(causas[k].items())))
print(f"\n{len(rows)} observações; {sum(1 for r in rows if r['fonte'].startswith('observado'))} observadas, "
      f"{sum(1 for r in rows if r['fonte'] == 'relato')} relatadas")
loops = [r for r in rows if r["evento"] == "tempo do loop"]
if loops:
    # Só a medida (desenho 0008). O comparativo ainda não está definido, e por isso nada aqui é achado.
    print("\nTempo do loop (relógio, com a espera nos gates):")
    for r in loops:
        print(f"  {r['repo']:22} {r['mudanca']:8} {r['observado']}")
abertas = [r for r in rows if r["resultado"] in ("lacuna", "lacuna?", "sinal", "pendente")]
if abertas:
    print("\nPara debater:")
    for r in abertas:
        print(f"  [{r['resultado']:8}] {r['mudanca']} {r['causa_proposta'] or '-':3} {r['evento'][:60]} — {r['observado'][:100]}")
