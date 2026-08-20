# -*- coding: utf-8 -*-
"""ESTAGIO 2 — termos discriminantes.

Compara o vocabulario da FUNDAMENTACAO entre os dois lados da coorte com
log-odds-ratio sob prior Dirichlet informativo (Monroe et al., 2008). O prior
e' o proprio corpus: sem ele, termo raro que aparece 3x de um lado so viraria
"o mais discriminante", que e' o erro classico de contar palavra crua.

Le: coorte (+ texto da origem).  Escreve: termo.

  python termos.py --ficha jef_es__beneficio-por-incapacidade
"""
from __future__ import annotations

import argparse
import math
from collections import Counter
from importlib import import_module

import db
import texto as T
from config import MIN_FREQ_TERMO

TOP_POR_LADO = 80


def log_odds(a: Counter, b: Counter, prior: Counter, min_freq: int) -> dict[str, float]:
    n_a, n_b, n_p = sum(a.values()), sum(b.values()), sum(prior.values())
    alpha0 = n_p
    z: dict[str, float] = {}
    for w, fp in prior.items():
        ya, yb = a.get(w, 0), b.get(w, 0)
        if ya + yb < min_freq:
            continue
        aw = fp * alpha0 / n_p
        na, nb = ya + aw, yb + aw
        delta = math.log(na / (n_a + alpha0 - na)) - math.log(nb / (n_b + alpha0 - nb))
        z[w] = delta / math.sqrt(1.0 / na + 1.0 / nb)
    return z


def executar(ficha: str) -> None:
    con = db.conectar()
    linha = con.execute("select origem from ficha where ficha_id = ?", (ficha,)).fetchone()
    if not linha:
        raise SystemExit(f"ficha inexistente: {ficha} (rode coorte.py antes)")
    origem = import_module(f"origens.{linha[0]}")

    rotulos = dict(con.execute(
        "select nr_processo, rotulo from coorte where ficha_id = ?", (ficha,)))
    src = origem.conectar()

    freq = {"ganha": Counter(), "perde": Counter()}
    docs = {"ganha": 0, "perde": 0}
    df = {"ganha": Counter(), "perde": Counter()}

    sem_corte = 0
    for nr, teor in origem.textos(src, list(rotulos)):
        lado = rotulos.get(nr)
        if not lado:
            continue
        docs[lado] += 1
        fundamentacao, dispositivo = T.partes(teor)
        if not dispositivo:
            sem_corte += 1
        grams = T.ngramas(fundamentacao)
        freq[lado].update(grams)
        df[lado].update(set(grams))

    prior = freq["ganha"] + freq["perde"]
    z = log_odds(freq["ganha"], freq["perde"], prior, MIN_FREQ_TERMO)
    ordenado = sorted(z.items(), key=lambda kv: kv[1])
    selecionados = ordenado[:TOP_POR_LADO] + ordenado[-TOP_POR_LADO:]

    db.limpar(con, "termo", ficha)
    for termo, score in selecionados:
        lado = "ganha" if score > 0 else "perde"
        con.execute(
            "insert or replace into termo (ficha_id, termo, lado, z, df_ganha, "
            "df_perde, pct_ganha, pct_perde, vazamento) values (?,?,?,?,?,?,?,?,?)",
            (ficha, termo, lado, round(score, 2),
             df["ganha"][termo], df["perde"][termo],
             round(100.0 * df["ganha"][termo] / max(docs["ganha"], 1), 1),
             round(100.0 * df["perde"][termo] / max(docs["perde"], 1), 1),
             int(T.eh_vazamento(termo))))

    total_docs = docs["ganha"] + docs["perde"]
    if total_docs and 100.0 * sem_corte / total_docs > 10:
        db.alerta(con, ficha, "termos", "alto",
                  f"em {100.0*sem_corte/total_docs:.0f}% das sentencas o "
                  "dispositivo nao foi localizado: o texto decisorio entrou na "
                  "fundamentacao e os termos do lado vencedor estao contaminados")

    n_vaz = sum(1 for t, s in selecionados if s > 0 and T.eh_vazamento(t))
    if n_vaz > TOP_POR_LADO * 0.3:
        db.alerta(con, ficha, "termos", "medio",
                  f"{n_vaz} dos {TOP_POR_LADO} termos do lado vencedor sao "
                  "vazamento do dispositivo — o lado 'ganha' diz pouco sobre "
                  "o que escrever na peticao")
    con.commit()
    print(f"[termos] {ficha}: {len(selecionados)} termos "
          f"({n_vaz} marcados como vazamento)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    executar(p.parse_args().ficha)
