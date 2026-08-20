# -*- coding: utf-8 -*-
"""ESTAGIO 1 — coorte.

Define QUEM entra na ficha: processos de um assunto, rotulados ganha/perde.
Escreve: ficha, coorte.  Le: origem.

  python coorte.py --listar
  python coorte.py --assunto "Benefício por Incapacidade"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from importlib import import_module

import db
from config import MIN_N_CELULA


def slug(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return re.sub(r"-{2,}", "-", s)[:60]


def ficha_id(origem: str, assunto: str) -> str:
    return f"{origem}__{slug(assunto)}"


def executar(origem_id: str, assunto: str, desde: str | None, ate: str | None) -> str:
    origem = import_module(f"origens.{origem_id}")
    fid = ficha_id(origem_id, assunto)
    src = origem.conectar()
    con = db.conectar()

    db.limpar(con, "coorte", fid)
    db.limpar(con, "alerta", fid)

    n = {"ganha": 0, "perde": 0}
    datas: list[str] = []
    for reg in origem.coorte(src, assunto, desde, ate):
        n[reg["rotulo"]] += 1
        if reg.get("data"):
            datas.append(reg["data"])
        con.execute(
            "insert or replace into coorte "
            "(ficha_id, nr_processo, rotulo, resultado, magistrado, data) "
            "values (?,?,?,?,?,?)",
            (fid, reg["nr_processo"], reg["rotulo"], reg["resultado"],
             reg.get("magistrado"), reg.get("data")))

    total = n["ganha"] + n["perde"]
    if total == 0:
        con.rollback()
        sys.exit(f"assunto sem processos rotulados: {assunto!r}")

    taxa_base = 100.0 * n["ganha"] / total
    con.execute(
        "insert or replace into ficha (ficha_id, origem, assunto, periodo_ini, "
        "periodo_fim, n_ganha, n_perde, taxa_base, gerado_em, params_json) "
        "values (?,?,?,?,?,?,?,?,?,?)",
        (fid, origem_id, assunto, min(datas) if datas else None,
         max(datas) if datas else None, n["ganha"], n["perde"],
         round(taxa_base, 2), db.agora(),
         json.dumps({"desde": desde, "ate": ate,
                     "rotulo_ganha": list(origem.GANHA)}, ensure_ascii=False)))

    if min(n.values()) < MIN_N_CELULA:
        db.alerta(con, fid, "coorte", "alto",
                  f"lado minoritario com apenas {min(n.values())} casos — "
                  "a ficha vira exploratoria, nao recomendacao")
    con.commit()
    print(f"[coorte] {fid}: ganha={n['ganha']} perde={n['perde']} "
          f"taxa_base={taxa_base:.1f}%")
    return fid


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--origem", default="jef_es")
    p.add_argument("--assunto")
    p.add_argument("--desde")
    p.add_argument("--ate")
    p.add_argument("--listar", action="store_true")
    a = p.parse_args()

    origem = import_module(f"origens.{a.origem}")
    if a.listar:
        for nome, n in origem.assuntos(origem.conectar()):
            print(f"{n:6d}  {nome}")
        return
    if not a.assunto:
        p.error("--assunto e' obrigatorio (ou use --listar)")
    executar(a.origem, a.assunto, a.desde, a.ate)


if __name__ == "__main__":
    main()
