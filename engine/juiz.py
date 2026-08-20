# -*- coding: utf-8 -*-
"""ESTAGIO 8 — perfil do magistrado dentro de um assunto.

A ficha responde "o que decide este assunto". Aqui a pergunta e' outra: dado
que o caso ja caiu com um juizo, o que MUDA. Tres cuidados que a comparacao
ingenua nao tem:

1. Teste de hipotese. Diferenca de taxa entre dois juizes pode ser acaso
   quando o n e' pequeno. Cada linha traz o p-valor de um teste z de duas
   proporcoes contra o restante da coorte — sem isso, ruido vira "perfil".

2. Controle do laudo. O maior confundidor e' a distribuicao dos casos: um
   juizo pode receber mais laudos negativos. A taxa tambem sai condicionada
   a cada conclusao pericial, que e' onde a comparacao fica honesta.

3. Perfil de objecao. Nao basta saber que um juizo nega mais; interessa por
   qual fundamento ele nega — e' o que muda a instrucao do proximo caso.

Le: coorte (+ fatores e texto da origem), respostas/<origem>.json
Escreve: O:/entregas/previa/juizes/*.md

  python juiz.py --ficha jef_es__bpc-deficiente
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from importlib import import_module
from pathlib import Path

import db
import texto as T
from config import ENTREGAS

RAIZ = Path(__file__).resolve().parent
SAIDA = ENTREGAS.parent / "juizes"

MIN_CASOS = 60      # abaixo disso nao se fala em perfil
MIN_CELULA = 20     # para a taxa condicionada ao laudo


def teste_z(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float]:
    """Duas proporcoes independentes. Devolve (z, p bicaudal)."""
    if n1 == 0 or n2 == 0:
        return 0.0, 1.0
    p1, p2 = x1 / n1, x2 / n2
    p = (x1 + x2) / (n1 + n2)
    denom = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if denom == 0:
        return 0.0, 1.0
    z = (p1 - p2) / denom
    return z, math.erfc(abs(z) / math.sqrt(2))


def rotulo_p(p: float) -> str:
    if p < 0.001:
        return "p < 0,001"
    if p < 0.01:
        return "p < 0,01"
    if p < 0.05:
        return "p < 0,05"
    return f"p = {p:.2f} (dentro do acaso)"


def executar(ficha_id: str) -> None:
    con = db.conectar()
    meta = con.execute(
        "select origem, assunto, taxa_base from ficha where ficha_id = ?",
        (ficha_id,)).fetchone()
    if not meta:
        raise SystemExit(f"ficha inexistente: {ficha_id}")
    origem_id, assunto, taxa_base = meta
    origem = import_module(f"origens.{origem_id}")

    linhas = con.execute(
        "select nr_processo, rotulo, magistrado from coorte where ficha_id = ?",
        (ficha_id,)).fetchall()
    rotulos = {nr: rot for nr, rot, _ in linhas}
    juiz_de = {nr: (mag or "(não informado)") for nr, _, mag in linhas}

    # totais por juiz
    total = defaultdict(int)
    ganhos = defaultdict(int)
    for nr, rot, mag in linhas:
        m = mag or "(não informado)"
        total[m] += 1
        ganhos[m] += int(rot == "ganha")

    juizes = sorted([m for m in total if total[m] >= MIN_CASOS],
                    key=lambda m: -ganhos[m] / total[m])
    if not juizes:
        print(f"[juiz] {ficha_id}: nenhum magistrado com {MIN_CASOS}+ casos")
        return

    # taxa condicionada a conclusao do laudo
    cond = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for reg in origem.registros(origem.conectar(), list(rotulos)):
        nr = reg["nr_processo"]
        if nr not in rotulos:
            continue
        laudo = origem.valor_fator(reg, "conclusao_sent") or "(sem laudo)"
        celula = cond[juiz_de[nr]][laudo]
        celula[0] += 1
        celula[1] += int(rotulos[nr] == "ganha")

    # perfil de objecao: quais eixos cada juiz usa nas SUAS derrotas
    eixos = json.loads(
        (RAIZ / "respostas" / f"{origem_id}.json").read_text(encoding="utf-8"))["eixos"]
    for e in eixos:
        e["_padroes"] = [T.normalizar(p) for p in e["padroes"]]
    uso = defaultdict(lambda: defaultdict(int))
    derrotas = defaultdict(int)
    for nr, teor in origem.textos(origem.conectar(), list(rotulos)):
        if rotulos.get(nr) != "perde":
            continue
        m = juiz_de[nr]
        derrotas[m] += 1
        fund = T.normalizar(T.partes(teor)[0])
        for e in eixos:
            if any(p in fund for p in e["_padroes"]):
                uso[m][e["id"]] += 1

    db.limpar(con, "eixo_juiz", ficha_id)
    for m in juizes:
        for e in eixos:
            d = derrotas[m]
            if not d:
                continue
            n_uso = uso[m].get(e["id"], 0)
            con.execute(
                "insert or replace into eixo_juiz (ficha_id, magistrado, eixo, "
                "n_derrotas, n_uso, pct) values (?,?,?,?,?,?)",
                (ficha_id, m, e["id"], d, n_uso, round(100.0 * n_uso / d, 1)))
    con.commit()

    n_total = sum(total.values())
    g_total = sum(ganhos.values())

    out: list[str] = []
    out.append(f"# Perfil por magistrado — {assunto}\n")
    out.append(f"Coorte de {n_total} sentenças · taxa-base do assunto "
               f"**{taxa_base:.1f}%** · magistrados com {MIN_CASOS}+ casos.\n")
    out.append("Serve para calibrar expectativa, decidir se vale recorrer e "
               "saber por qual fundamento cada juízo costuma negar. **Não é "
               "escolha de juízo** — não se escolhe — e parte da diferença "
               "pode vir da distribuição dos casos, e não de quem julga. É "
               "para isso que existe a tabela condicionada ao laudo.\n")

    out.append("## 1. Taxa de êxito\n")
    out.append("| Magistrado | Casos | Êxito | Lift | Contra os demais |")
    out.append("|---|---:|---:|---:|---|")
    for m in juizes:
        n, x = total[m], ganhos[m]
        _z, p = teste_z(x, n, g_total - x, n_total - n)
        lift = (100.0 * x / n) / taxa_base if taxa_base else 0
        out.append(f"| {m} | {n} | {100.0*x/n:.1f}% | {lift:.2f}x | {rotulo_p(p)} |")
    out.append("")

    out.append("## 2. Mesmo laudo, juízos diferentes\n")
    out.append("A comparação honesta: dentro de cada conclusão pericial, a "
               "distribuição dos casos deixa de explicar a diferença.\n")
    laudos = sorted({l for m in juizes for l in cond[m]
                     if sum(cond[m][l][0] for m in juizes if l in cond[m]) >= MIN_CELULA})
    if laudos:
        out.append("| Magistrado | " + " | ".join(laudos) + " |")
        out.append("|---|" + "---:|" * len(laudos))
        for m in juizes:
            celulas = []
            for l in laudos:
                n, x = cond[m][l]
                celulas.append(f"{100.0*x/n:.0f}% ({n})" if n >= MIN_CELULA else "—")
            out.append(f"| {m} | " + " | ".join(celulas) + " |")
        out.append("")
        out.append(f"Células com menos de {MIN_CELULA} casos ficam em branco. "
                   "Entre parênteses, o número de sentenças.\n")

    out.append("## 3. Por qual fundamento cada um nega\n")
    out.append("Percentual das **derrotas de cada magistrado** que trazem o eixo.\n")
    ids = [e["id"] for e in eixos
           if any(uso[m].get(e["id"], 0) for m in juizes)]
    if ids:
        titulos = {e["id"]: e["titulo"] for e in eixos}
        # cabecalho usa o id do eixo: titulo cortado em 38 caracteres vira
        # coluna ambigua ("O laudo particular nao vence o pericia").
        out.append("| Magistrado | Derrotas | " + " | ".join(ids) + " |")
        out.append("|---|---:|" + "---:|" * len(ids))
        for m in juizes:
            d = derrotas[m]
            if not d:
                continue
            celulas = [f"{100.0*uso[m].get(i,0)/d:.0f}%" for i in ids]
            out.append(f"| {m} | {d} | " + " | ".join(celulas) + " |")
        out.append("")
        for i in ids:
            out.append(f"- `{i}` — {titulos[i]}")
        out.append("")

    out.append("---\n")
    out.append("Amostra observacional. Diferença estatisticamente significativa "
               "não é prova de causa, e nada aqui promete resultado a cliente.\n")

    SAIDA.mkdir(parents=True, exist_ok=True)
    destino = SAIDA / f"{ficha_id}.md"
    destino.write_text("\n".join(out), encoding="utf-8")
    print(f"[juiz] {destino}  ({len(juizes)} magistrados)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    executar(p.parse_args().ficha)
