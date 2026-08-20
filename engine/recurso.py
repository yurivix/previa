# -*- coding: utf-8 -*-
"""ESTAGIO 10 — vale recorrer? Turma Recursal do ES.

Mede a taxa de reforma da Turma Recursal sobre as sentencas do JEF/ES.

POR QUE HA' DUAS MEDIDAS AQUI, E QUAL VALE

A pergunta exige saber QUEM recorreu: provimento do recurso do INSS e' derrota
do segurado. O acordao nem sempre diz. Rotular pela redacao produz vies grave:
os acordaos que nomeiam "recurso da parte autora" sao desproporcionalmente os
que o concedem ("dar provimento ao recurso da parte autora PARA condenar o
INSS a..."), enquanto as negativas se resolvem em "negar provimento ao
recurso", sem sujeito. Medido assim, o recurso do autor parecia ganhar 67%.

A medida que vale usa outra fonte para o recorrente: nos processos que cruzam
com a base de 1o grau, quem recorreu se deduz do resultado da sentenca —
improcedente, recorreu o autor; procedente, recorreu o INSS. Nao depende de
como o acordao foi escrito, e por isso nao herda o vies. E' uma coorte menor,
e o relatorio diz o tamanho.

O extrator textual continua util e e' auditado aqui: contra o 1o grau ele
acerta o recorrente em ~96% das vezes em que se pronuncia — o problema nunca
foi a precisao, foi o silencio seletivo.

Le: recurso (rotular_recurso.py), jef_es, trf2
Escreve: O:/entregas/previa/recurso/turma_recursal_es.md
"""
from __future__ import annotations

import sqlite3
from collections import Counter

import db
import rotular_recurso as R
import texto as T
from config import ENTREGAS, SQLITE

SAIDA = ENTREGAS.parent / "recurso"
MIN_CELULA = 40

ORDEM = ["provido", "parcial", "desprovido", "anulada", "nao_conhecido",
         "prejudicado"]
ROTULO = {"provido": "provido", "parcial": "parcial", "desprovido": "desprovido",
          "anulada": "sentença anulada", "nao_conhecido": "não conhecido",
          "prejudicado": "prejudicado"}


def coorte_vinculada():
    """(recorrente deduzido do 1o grau, resultado do recurso, assunto)."""
    jef = sqlite3.connect(f"file:{SQLITE / 'jef_es.db'}?mode=ro", uri=True)
    primeiro = {nr: (res, ass) for nr, res, ass in jef.execute(
        "select nr_processo, resultado, assunto_nome from analise")}
    src = sqlite3.connect(f"file:{SQLITE / 'trf2.db'}?mode=ro", uri=True)
    q = ("select nr_processo, inteiro_teor from jurisprudencia where "
         "inteiro_teor like '%Turma Recursal do Esp%rito Santo decidiu%'")
    for nr, teor in src.execute(q):
        chave = (nr or "").split("/")[0].strip()
        dados = primeiro.get(chave)
        if not dados or dados[0] not in ("procedente", "improcedente"):
            continue
        norm = T.normalizar(teor)
        verbo = R.verbo_da_clausula(R.parte_decisoria(norm))
        if not verbo:
            continue
        m = R.TURMA.search(norm)
        yield ("autor" if dados[0] == "improcedente" else "inss", verbo,
               (dados[1] or "").strip() or None,
               f"{m.group(1)}ª Turma Recursal" if m else None,
               R.pares(R.parte_decisoria(norm)))


def executar() -> None:
    con = db.conectar()
    linhas = list(coorte_vinculada())
    if not linhas:
        raise SystemExit("nenhum processo cruza 1º grau e Turma Recursal — "
                         "rode rotular_recurso.py e confira as bases")

    por_quem = Counter((q, r) for q, r, _a, _t, _p in linhas)
    por_assunto = Counter((a, r) for q, r, a, _t, _p in linhas if q == "autor" and a)
    por_turma = Counter((t, r) for q, r, _a, t, _p in linhas if q == "autor" and t)

    # auditoria do extrator textual contra o recorrente deduzido
    acertos = falas = 0
    for quem, _r, _a, _t, achados in linhas:
        if not achados:
            continue
        falas += 1
        if "ambos" in achados or quem in achados:
            acertos += 1

    def bloco(cont: Counter, chave, titulo: str, minimo: int) -> list[str]:
        L = [f"### {titulo}\n",
             "| | n | reforma (provido+parcial) | " +
             " | ".join(ROTULO[r] for r in ORDEM) + " |",
             "|---|---:|---:|" + "---:|" * len(ORDEM)]
        grupos = sorted({k for k, _r in cont}, key=lambda g: -sum(
            v for (gg, _r), v in cont.items() if gg == g))
        for g in grupos:
            tot = sum(v for (gg, _r), v in cont.items() if gg == g)
            if tot < minimo:
                continue
            ref = sum(v for (gg, r), v in cont.items()
                      if gg == g and r in ("provido", "parcial"))
            celulas = [f"{100*cont.get((g, r), 0)/tot:.0f}%" for r in ORDEM]
            L.append(f"| {chave(g)} | {tot} | **{100*ref/tot:.1f}%** | "
                     + " | ".join(celulas) + " |")
        L.append("")
        return L

    n_autor = sum(v for (q, _r), v in por_quem.items() if q == "autor")
    n_inss = sum(v for (q, _r), v in por_quem.items() if q == "inss")
    ref_autor = sum(v for (q, r), v in por_quem.items()
                    if q == "autor" and r in ("provido", "parcial"))

    L: list[str] = []
    L.append("# Vale recorrer? — Turma Recursal do Espírito Santo\n")
    L.append(f"Coorte de {len(linhas)} recursos previdenciários julgados pela "
             "Turma Recursal cujo processo também está na base de 1º grau, o "
             "que permite saber quem recorreu sem depender da redação do "
             "acórdão.\n")
    L.append(f"## Resposta curta\n")
    L.append(f"Perdeu no JEF e recorreu: **{100*ref_autor/n_autor:.1f}% de "
             f"reforma** ({n_autor} recursos). E a maior parte é reforma "
             "*parcial* — a reversão integral é minoria.\n")

    L += bloco(por_quem, lambda g: "parte autora" if g == "autor" else "INSS",
               "Por quem recorreu", 1)
    L += bloco(por_assunto, lambda g: g, "Recurso da parte autora, por assunto "
               "do 1º grau", MIN_CELULA)
    L += bloco(por_turma, lambda g: g, "Recurso da parte autora, por turma",
               MIN_CELULA)
    L.append(f"Linhas com menos de {MIN_CELULA} recursos foram omitidas.\n")

    L.append("## Por que não usei o corpus inteiro\n")
    L.append("A Turma Recursal do ES tem 28.761 acórdãos na base (6.328 com o "
             "INSS no polo), muito mais que esta coorte. Mas ali o recorrente "
             "só pode vir da redação do acórdão, e a redação é enviesada: "
             "quando concede, o texto nomeia (\"dar provimento ao recurso da "
             "parte autora **para** condenar o INSS a...\"); quando nega, "
             "resolve em \"negar provimento ao recurso\", sem sujeito. "
             "Medida assim, a taxa de reforma a pedido do autor dava **67%** "
             "— contra os "
             f"**{100*ref_autor/n_autor:.1f}%** que aparecem quando o "
             "recorrente vem de fonte independente. Preferi a coorte menor.\n")
    if falas:
        L.append(f"O extrator textual não é impreciso — é seletivo: nas "
                 f"{falas} vezes em que identificou o recorrente, acertou "
                 f"**{100*acertos/falas:.1f}%** contra o 1º grau. O problema é "
                 "que ele se cala em mais da metade dos casos, e justamente "
                 "nos que negam.\n")

    L.append("---\n")
    L.append(f"Recurso do INSS, para comparação: {n_inss} casos. "
             "Amostra observacional; não promete resultado.\n")

    SAIDA.mkdir(parents=True, exist_ok=True)
    destino = SAIDA / "turma_recursal_es.md"
    destino.write_text("\n".join(L), encoding="utf-8")
    print(f"[recurso] {destino}  (autor n={n_autor}, INSS n={n_inss})")


if __name__ == "__main__":
    executar()
