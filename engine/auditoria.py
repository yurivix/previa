# -*- coding: utf-8 -*-
"""ESTAGIO 4b — auditoria de celula suspeita.

Quando taxas.py levanta um alerta, este estagio traz os autos para o olho
humano: amostra de processos daquela celula com o trecho onde o juiz decide.
Nenhum numero desta ficha deveria virar recomendacao sem passar por aqui.

  python auditoria.py --ficha jef_es__... --fator conclusao_laudo \
                      --valor "sem incapacidade" --rotulo ganha -n 5
"""
from __future__ import annotations

import argparse
from importlib import import_module

import db
import texto as T


def executar(ficha: str, fator: str, valor: str, rotulo: str, n: int) -> None:
    con = db.conectar()
    linha = con.execute("select origem from ficha where ficha_id = ?", (ficha,)).fetchone()
    if not linha:
        raise SystemExit(f"ficha inexistente: {ficha}")
    origem = import_module(f"origens.{linha[0]}")
    coluna = origem.FATORES.get(fator)
    if not coluna:
        raise SystemExit(f"fator desconhecido: {fator} (use um de {list(origem.FATORES)})")

    rotulos = dict(con.execute(
        "select nr_processo, rotulo from coorte where ficha_id = ?", (ficha,)))
    src = origem.conectar()

    alvos = []
    for reg in origem.registros(src, list(rotulos)):
        if rotulos.get(reg["nr_processo"]) != rotulo:
            continue
        if origem.valor_fator(reg, coluna) == valor:
            alvos.append(reg["nr_processo"])
        if len(alvos) >= n:
            break

    print(f"amostra de {len(alvos)} processos: {fator}={valor!r} rotulo={rotulo}\n")
    for nr, teor in origem.textos(src, alvos):
        fundamentacao, dispositivo = T.partes(teor)
        print("=" * 90)
        print(nr)
        print("  ...fundamentacao (final):", fundamentacao.strip()[-420:].replace("\n", " "))
        print("  DISPOSITIVO:", dispositivo.strip()[:420].replace("\n", " "))
        print()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    p.add_argument("--fator", required=True)
    p.add_argument("--valor", required=True)
    p.add_argument("--rotulo", default="ganha", choices=["ganha", "perde"])
    p.add_argument("-n", type=int, default=5)
    a = p.parse_args()
    executar(a.ficha, a.fator, a.valor, a.rotulo, a.n)
