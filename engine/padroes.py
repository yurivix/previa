# -*- coding: utf-8 -*-
"""ESTAGIO 3 — paragrafos-padrao.

Termo solto nao diz o que fazer; o paragrafo inteiro diz. Este estagio garimpa
o boilerplate: frases que se repetem em muitas sentencas de UM lado e quase
nao aparecem no outro. E' o texto pronto que o juiz cola para negar (ou para
conceder) — a objecao que a peticao precisa neutralizar antes.

Frases sao normalizadas por assinatura (numeros e acentos removidos) para que
"com 33 anos" e "com 47 anos" contem como a mesma frase.

Le: coorte (+ texto da origem).  Escreve: padrao.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from importlib import import_module

import db
import texto as T

# Frase que apenas apresenta o caso ou remete a peca dos autos nao e' objecao:
# repete-se por template de relatorio e polui a lista com ruido.
RUIDO = re.compile(
    r"^\s*(cuidam os autos|cuida-se|trata-se|vistos|relat[óo]rio|dispenso|"
    r"passo a decidir|decido|e[' ]?o relat|a parte autora ajuizou|"
    r"pretende a parte|postula a parte)", re.I)
CITACAO_AUTOS = re.compile(r"(evento\s*\d+|procadm|laudperi|anexo\d|out\d|nb\s*\d)", re.I)

MIN_PCT_LADO = 12.0     # aparece em ao menos 12% das sentencas do lado
MIN_RAZAO = 2.5         # e' ao menos 2,5x mais comum nesse lado
MAX_POR_LADO = 12


def executar(ficha: str) -> None:
    con = db.conectar()
    linha = con.execute("select origem from ficha where ficha_id = ?", (ficha,)).fetchone()
    if not linha:
        raise SystemExit(f"ficha inexistente: {ficha}")
    origem = import_module(f"origens.{linha[0]}")
    rotulos = dict(con.execute(
        "select nr_processo, rotulo from coorte where ficha_id = ?", (ficha,)))

    docs = {"ganha": 0, "perde": 0}
    dfreq = {"ganha": Counter(), "perde": Counter()}
    exemplo: dict[str, Counter] = defaultdict(Counter)

    for nr, teor in origem.textos(origem.conectar(), list(rotulos)):
        lado = rotulos.get(nr)
        if not lado:
            continue
        docs[lado] += 1
        fundamentacao, _ = T.partes(teor)
        vistas = set()
        for frase in T.frases(fundamentacao):
            if RUIDO.match(frase) or CITACAO_AUTOS.search(frase):
                continue
            sig = T.assinatura(frase)
            if len(sig) < 60:
                continue
            exemplo[sig][frase.strip()] += 1
            vistas.add(sig)
        dfreq[lado].update(vistas)

    db.limpar(con, "padrao", ficha)
    total_gravado = 0
    for lado, outro in (("perde", "ganha"), ("ganha", "perde")):
        candidatos = []
        for sig, n_lado in dfreq[lado].items():
            pct_lado = 100.0 * n_lado / max(docs[lado], 1)
            if pct_lado < MIN_PCT_LADO:
                continue
            n_outro = dfreq[outro][sig]
            pct_outro = 100.0 * n_outro / max(docs[outro], 1)
            if pct_lado < MIN_RAZAO * max(pct_outro, 0.4):
                continue
            candidatos.append((pct_lado - pct_outro, sig, n_lado, n_outro,
                               pct_lado, pct_outro))
        candidatos.sort(reverse=True)
        for _, sig, n_lado, n_outro, pct_lado, pct_outro in candidatos[:MAX_POR_LADO]:
            representante = exemplo[sig].most_common(1)[0][0]
            con.execute(
                "insert or replace into padrao (ficha_id, lado, texto, n_lado, "
                "n_outro, pct_lado, pct_outro, vazamento) "
                "values (?,?,?,?,?,?,?,?)",
                (ficha, lado, representante, n_lado, n_outro,
                 round(pct_lado, 1), round(pct_outro, 1),
                 int(T.frase_eh_vazamento(representante))))
            total_gravado += 1
    con.commit()
    print(f"[padroes] {ficha}: {total_gravado} paragrafos-padrao")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    executar(p.parse_args().ficha)
