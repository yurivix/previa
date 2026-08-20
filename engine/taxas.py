# -*- coding: utf-8 -*-
"""ESTAGIO 4 — taxas por fator pre-decisao.

Aqui esta o preditor de verdade. Palavra e' sintoma; o que move o resultado e'
fato: o que o laudo concluiu, se houve pericia, quem julga. So entram fatores
conhecidos ANTES da sentenca (ver FATORES no adaptador da origem) — incluir
dib/rmi/honorarios daria previsao perfeita e inutil.

`lift` = taxa da celula / taxa-base da coorte. 1,00 = indiferente.

Le: coorte (+ fatores da origem).  Escreve: taxa, alerta.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from importlib import import_module

import db
from config import MIN_N_CELULA


def executar(ficha: str) -> None:
    con = db.conectar()
    linha = con.execute(
        "select origem, taxa_base from ficha where ficha_id = ?", (ficha,)).fetchone()
    if not linha:
        raise SystemExit(f"ficha inexistente: {ficha}")
    origem_id, taxa_base = linha
    origem = import_module(f"origens.{origem_id}")

    rotulos = dict(con.execute(
        "select nr_processo, rotulo from coorte where ficha_id = ?", (ficha,)))

    # celulas[fator][valor] = [n, n_ganha]
    celulas: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for reg in origem.registros(origem.conectar(), list(rotulos)):
        lado = rotulos.get(reg["nr_processo"])
        if not lado:
            continue
        for fator, coluna in origem.FATORES.items():
            valor = origem.valor_fator(reg, coluna)
            if valor is None:
                valor = "(nao informado)"
            celula = celulas[fator][valor]
            celula[0] += 1
            celula[1] += int(lado == "ganha")

    db.limpar(con, "taxa", ficha)
    db.limpar(con, "alerta", ficha)
    n_solidas = 0
    for fator, valores in celulas.items():
        for valor, (n, n_ganha) in valores.items():
            if n < 10:
                continue
            pct = 100.0 * n_ganha / n
            lift = pct / taxa_base if taxa_base else 0.0
            con.execute(
                "insert or replace into taxa (ficha_id, fator, valor, n, "
                "n_ganha, pct_exito, lift) values (?,?,?,?,?,?,?)",
                (ficha, fator, valor, n, n_ganha, round(pct, 1), round(lift, 2)))
            if n >= MIN_N_CELULA and (lift >= 1.3 or lift <= 0.7):
                n_solidas += 1

    # Celula degenerada (100% ou 0% com amostra grande) quase nunca e' achado
    # juridico: e' campo mal extraido que correlaciona com o resultado. Precisa
    # ser barrada antes de virar recomendacao ou feature de modelo.
    for fator, valores in celulas.items():
        for valor, (n, n_ganha) in valores.items():
            if n < MIN_N_CELULA:
                continue
            pct = 100.0 * n_ganha / n
            if pct in (0.0, 100.0):
                db.alerta(con, ficha, "taxas", "alto",
                          f"{fator}='{valor}' tem {pct:.0f}% de exito em {n} "
                          "casos — celula degenerada, provavel defeito de "
                          "extracao do campo, nao efeito juridico")

    # Contradicao factual: laudo negativo com muita procedencia (ou o inverso)
    # normalmente significa extracao ruidosa ou procedencia parcial de periodo
    # preterito. Marcar para conferencia humana antes de virar recomendacao.
    for valor, (n, n_ganha) in celulas.get("conclusao_laudo", {}).items():
        if n < MIN_N_CELULA:
            continue
        pct = 100.0 * n_ganha / n
        negativo = "sem incapacidade" in valor.lower()
        if negativo and pct > 25:
            db.alerta(con, ficha, "taxas", "alto",
                      f"laudo '{valor}' com {pct:.1f}% de exito em {n} casos — "
                      "conferir se e' ruido da extracao ou procedencia parcial "
                      "de periodo preterito (rode auditoria.py)")
    con.commit()
    print(f"[taxas] {ficha}: {sum(len(v) for v in celulas.values())} celulas, "
          f"{n_solidas} com efeito solido")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    executar(p.parse_args().ficha)
