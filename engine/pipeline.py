# -*- coding: utf-8 -*-
"""Orquestrador — encadeia os estagios.

Existe por conveniencia, nao por acoplamento: cada estagio continua rodavel
sozinho, e refazer um so nao obriga a refazer os outros.

  python pipeline.py --assunto "BPC Deficiente"
  python pipeline.py --todos --minimo 300
"""
from __future__ import annotations

import argparse
from importlib import import_module

import checklist
import coorte
import excel
import ficha
import juiz
import padroes
import taxas
import termos


def rodar(origem_id: str, assunto: str, desde: str | None,
          ate: str | None, com_excel: bool = False) -> str:
    fid = coorte.executar(origem_id, assunto, desde, ate)
    termos.executar(fid)
    padroes.executar(fid)
    taxas.executar(fid)
    ficha.executar(fid)
    checklist.executar(fid)
    juiz.executar(fid)
    if com_excel:
        excel.executar(fid)
    return fid


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--origem", default="jef_es")
    p.add_argument("--assunto")
    p.add_argument("--todos", action="store_true")
    p.add_argument("--minimo", type=int, default=300,
                   help="amostra minima do assunto quando se usa --todos")
    p.add_argument("--excel", action="store_true",
                   help="tambem gera a planilha (requer openpyxl)")
    p.add_argument("--desde")
    p.add_argument("--ate")
    a = p.parse_args()

    if a.todos:
        origem = import_module(f"origens.{a.origem}")
        alvos = [nome for nome, _ in origem.assuntos(origem.conectar(), a.minimo)]
    elif a.assunto:
        alvos = [a.assunto]
    else:
        p.error("informe --assunto ou --todos")

    for assunto in alvos:
        print(f"\n=== {assunto} ===")
        try:
            rodar(a.origem, assunto, a.desde, a.ate, a.excel)
        except SystemExit as e:
            print(f"  pulado: {e}")

    if a.excel and a.todos:
        excel.panorama()


if __name__ == "__main__":
    main()
