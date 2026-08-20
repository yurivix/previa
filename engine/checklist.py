# -*- coding: utf-8 -*-
"""ESTAGIO 6 — checklist de instrucao.

A ficha diz o que derruba o pedido. O checklist diz o que fazer a respeito,
e quando.

As objecoes brutas do estagio 3 sao redundantes: em incapacidade, cinco
paragrafos diferentes dizem a mesma coisa sobre laudo particular. Aqui elas
sao agrupadas em EIXOS (respostas/<origem>.json) e o impacto de cada eixo e'
recontado no nivel do DOCUMENTO — somar os percentuais dos paragrafos contaria
a mesma sentenca varias vezes.

Percentual e' medido; providencia e' juizo juridico e nasce como rascunho.

Le: coorte (+ texto da origem), respostas/<origem>.json, padrao.
Escreve: checklist_item, O:/entregas/previa/checklists/*.md
"""
from __future__ import annotations

import argparse
import json
from importlib import import_module
from pathlib import Path

import db
import texto as T
from config import ENTREGAS

RAIZ = Path(__file__).resolve().parent
SAIDA = ENTREGAS.parent / "checklists"

# Eixo que aparece em menos de 8% das derrotas nao vira item: ocupa espaco no
# checklist do time sem mudar a taxa de exito.
MIN_PCT_EIXO = 8.0

# Eixo que aparece tanto nas derrotas quanto nas vitorias nao e' objecao: e'
# recital do marco legal, presente em toda sentenca do assunto. Sem esta
# margem, o checklist manda o time produzir prova contra um paragrafo que
# tambem esta em todas as sentencas que ele ganhou.
MIN_DELTA = 10.0

ROTULO_TIPO = {
    "prova": "PROVA A PRODUZIR",
    "pedido": "PEDIDO A FORMULAR",
    "triagem": "TRIAGEM — nao instruir",
    "reforco": "REFORCO — nao e' o que derruba",
}


def carregar_eixos(origem_id: str) -> list[dict]:
    caminho = RAIZ / "respostas" / f"{origem_id}.json"
    if not caminho.exists():
        raise SystemExit(f"base de respostas ausente: {caminho}")
    eixos = json.loads(caminho.read_text(encoding="utf-8"))["eixos"]
    for e in eixos:
        e["_padroes"] = [T.normalizar(p) for p in e["padroes"]]
    return eixos


def executar(ficha_id: str) -> None:
    con = db.conectar()
    linha = con.execute(
        "select origem, assunto, taxa_base from ficha where ficha_id = ?",
        (ficha_id,)).fetchone()
    if not linha:
        raise SystemExit(f"ficha inexistente: {ficha_id}")
    origem_id, assunto, taxa_base = linha
    origem = import_module(f"origens.{origem_id}")
    eixos = carregar_eixos(origem_id)

    rotulos = dict(con.execute(
        "select nr_processo, rotulo from coorte where ficha_id = ?", (ficha_id,)))

    docs = {"ganha": 0, "perde": 0}
    hits = {e["id"]: {"ganha": 0, "perde": 0} for e in eixos}
    cobertos = 0
    for nr, teor in origem.textos(origem.conectar(), list(rotulos)):
        lado = rotulos.get(nr)
        if not lado:
            continue
        docs[lado] += 1
        fundamentacao = T.normalizar(T.partes(teor)[0])
        casou = False
        for e in eixos:
            if any(p in fundamentacao for p in e["_padroes"]):
                hits[e["id"]][lado] += 1
                casou = True
        if casou and lado == "perde":
            cobertos += 1

    db.limpar(con, "checklist_item", ficha_id)
    itens = []
    for e in eixos:
        h = hits[e["id"]]
        pct_p = 100.0 * h["perde"] / max(docs["perde"], 1)
        pct_g = 100.0 * h["ganha"] / max(docs["ganha"], 1)
        if pct_p < MIN_PCT_EIXO or (pct_p - pct_g) < MIN_DELTA:
            continue
        itens.append((pct_p - pct_g, e, h, pct_p, pct_g))
        con.execute(
            "insert or replace into checklist_item (ficha_id, eixo, titulo, "
            "tipo, status, n_perde, n_ganha, pct_perde, pct_ganha) "
            "values (?,?,?,?,?,?,?,?,?)",
            (ficha_id, e["id"], e["titulo"], e["tipo"], e["status"],
             h["perde"], h["ganha"], round(pct_p, 1), round(pct_g, 1)))
    itens.sort(reverse=True, key=lambda x: x[0])
    con.commit()

    # Objecoes medidas que nenhum eixo explicou: e' a fila de curadoria.
    orfas = []
    for texto_obj, pl, po in con.execute(
            "select texto, pct_lado, pct_outro from padrao where ficha_id = ? "
            "and lado = 'perde' and coalesce(vazamento,0) = 0 "
            "order by pct_lado - pct_outro desc", (ficha_id,)):
        norm = T.normalizar(texto_obj)
        if not any(p in norm for e in eixos for p in e["_padroes"]):
            orfas.append((texto_obj, pl, po))

    cobertura = 100.0 * cobertos / max(docs["perde"], 1)
    out: list[str] = []
    out.append(f"# Checklist de instrução — {assunto}\n")
    out.append(f"Base: {docs['ganha'] + docs['perde']} sentenças · taxa-base de "
               f"êxito **{taxa_base:.1f}%** · os itens abaixo explicam "
               f"**{cobertura:.0f}% das derrotas**.\n")
    out.append("Os percentuais são medidos nas sentenças. As providências são "
               "juízo jurídico: item marcado ⚠ ainda não foi revisado por "
               "advogado.\n")
    out.append("---\n")

    for i, (_, e, h, pct_p, pct_g) in enumerate(itens, 1):
        marca = "⚠ " if e.get("status") != "validado" else ""
        out.append(f"## {i}. {marca}{e['titulo']}\n")
        out.append(f"`{ROTULO_TIPO.get(e['tipo'], e['tipo'])}` · aparece em "
                   f"**{pct_p:.0f}% das derrotas** ({h['perde']} sentenças) "
                   f"contra {pct_g:.0f}% das vitórias.\n")
        out.append(f"**Quando:** {e['momento']}\n")
        for prov in e["providencias"]:
            out.append(f"- [ ] {prov}")
        out.append("")

    if orfas:
        out.append("---\n")
        out.append("## Objeções ainda sem resposta definida\n")
        out.append("Medidas nas sentenças, mas sem eixo na base de respostas. "
                   "Cada uma que virar eixo aumenta a cobertura acima.\n")
        for texto_obj, pl, po in orfas[:8]:
            out.append(f"- **{pl:.0f}% das derrotas** × {po:.0f}% das vitórias — "
                       f"_{texto_obj.strip()[:220]}_")
        out.append("")

    out.append("---\n")
    out.append(f"Gerado de `{ficha_id}` · respostas em "
               f"`engine/respostas/{origem_id}.json`\n")
    out.append("Descreve o que foi decidido, não o que deve ser decidido. "
               "Não promete resultado.\n")

    SAIDA.mkdir(parents=True, exist_ok=True)
    destino = SAIDA / f"{ficha_id}.md"
    destino.write_text("\n".join(out), encoding="utf-8")
    print(f"[checklist] {destino}  ({len(itens)} itens, cobertura "
          f"{cobertura:.0f}%, {len(orfas)} objeções órfãs)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    executar(p.parse_args().ficha)
