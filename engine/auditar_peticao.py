# -*- coding: utf-8 -*-
"""ESTAGIO 9 — auditor de peticao.

Recebe a minuta e devolve quais objecoes tipicas daquele assunto — e daquele
juizo, quando informado — a peca ainda nao enfrenta. Fecha o ciclo: a ficha
mede, o checklist orienta, o auditor confere caso a caso.

COMO ELE DECIDE (e o que isso nao e'):

E' busca textual por SINAIS de resposta, curados em respostas/<origem>.json —
"assistente tecnico", "quesitos complementares", "CadUnico". Nao le' a peca
nem julga a qualidade do argumento. Logo:

  achou sinal  -> a peca TOCA no assunto. Nao garante que o enfrentou bem.
  nao achou    -> vale conferir. Nao e' erro; pode estar dito com outras
                  palavras, e a saida diz exatamente o que procurou.

Deliberadamente sem LLM: o advogado precisa poder auditar por que o relatorio
disse o que disse, e uma lista de termos e' verificavel — um modelo, nao.

Le: ficha, checklist_item, eixo_juiz, respostas/<origem>.json + o arquivo da peca
Escreve: relatorio em tela (ou --saida arquivo.md)

  python auditar_peticao.py --ficha jef_es__bpc-deficiente --peca minuta.docx
  python auditar_peticao.py --ficha jef_es__beneficio-por-incapacidade \
                            --peca minuta.pdf --magistrado "SAVIO SOARES KLEIN"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

import db
import texto as T

RAIZ = Path(__file__).resolve().parent


# ── leitura da peca ──────────────────────────────────────────────────────────

def ler_peca(caminho: Path) -> str:
    ext = caminho.suffix.lower()
    if ext in (".txt", ".md"):
        return caminho.read_text(encoding="utf-8", errors="replace")
    if ext == ".docx":
        # docx e' um zip de XML: da' para ler sem dependencia externa.
        with zipfile.ZipFile(caminho) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise SystemExit("PDF exige pypdf: pip install pypdf")
        return "\n".join(p.extract_text() or "" for p in PdfReader(caminho).pages)
    raise SystemExit(f"formato nao suportado: {ext} (use .txt, .md, .docx ou .pdf)")


def contem(peca: str, sinal: str) -> bool:
    """Fronteira de palavra, nao substring: `art 20` nao pode casar com
    `art 203 da constituicao` e declarar coberto um eixo que a peca ignora."""
    return re.search(rf"(?<!\w){re.escape(sinal)}(?!\w)", peca) is not None


def trecho(normalizado: str, sinal: str, largura: int = 90) -> str:
    m = re.search(rf"(?<!\w){re.escape(sinal)}(?!\w)", normalizado)
    i = m.start() if m else -1
    if i < 0:
        return ""
    ini = max(0, i - largura // 2)
    return "..." + normalizado[ini:ini + largura].strip() + "..."


# ── auditoria ────────────────────────────────────────────────────────────────

def executar(ficha_id: str, caminho: Path, magistrado: str | None,
             saida: Path | None) -> int:
    con = db.conectar()
    meta = con.execute(
        "select origem, assunto, taxa_base from ficha where ficha_id = ?",
        (ficha_id,)).fetchone()
    if not meta:
        raise SystemExit(f"ficha inexistente: {ficha_id} (rode o pipeline antes)")
    origem_id, assunto, taxa_base = meta

    eixos = {e["id"]: e for e in json.loads(
        (RAIZ / "respostas" / f"{origem_id}.json").read_text(encoding="utf-8"))["eixos"]}

    itens = con.execute(
        "select eixo, titulo, tipo, pct_perde, n_perde from checklist_item "
        "where ficha_id = ? order by pct_perde desc", (ficha_id,)).fetchall()
    if not itens:
        raise SystemExit(f"{ficha_id} nao tem itens de checklist — "
                         "assunto sem objecao dominante, nada a auditar")

    perfil = {}
    if magistrado:
        perfil = {e: (p, n_d) for e, p, n_d in con.execute(
            "select eixo, pct, n_derrotas from eixo_juiz where ficha_id = ? "
            "and magistrado = ?", (ficha_id, magistrado))}
        if not perfil:
            print(f"aviso: sem perfil de {magistrado} nesta ficha; "
                  "seguindo só com a média do assunto\n", file=sys.stderr)

    peca = T.normalizar(ler_peca(caminho))
    if len(peca) < 200:
        raise SystemExit("a peça tem menos de 200 caracteres úteis — "
                         "conferir se o arquivo foi lido corretamente")

    faltando, cobertos, alertas = [], [], []
    for eixo, titulo, tipo, pct_assunto, n_perde in itens:
        e = eixos.get(eixo, {})
        sinais = [T.normalizar(s) for s in e.get("sinais", [])]
        achados = [s for s in sinais if contem(peca, s)]
        pct = perfil.get(eixo, (pct_assunto, None))[0] if perfil else pct_assunto
        registro = {
            "eixo": eixo, "titulo": titulo, "tipo": tipo, "pct": pct,
            "pct_assunto": pct_assunto, "n_perde": n_perde,
            "achados": achados, "sinais": e.get("sinais", []),
            "providencias": e.get("providencias", []),
            "momento": e.get("momento", ""),
        }
        if e.get("inverso"):
            (alertas if achados else cobertos).append(registro)
        elif achados:
            cobertos.append(registro)
        else:
            faltando.append(registro)

    faltando.sort(key=lambda r: -r["pct"])

    L: list[str] = []
    L.append(f"# Auditoria da peça — {assunto}\n")
    L.append(f"Arquivo: `{caminho.name}` · {len(peca):,} caracteres · "
             f"taxa-base do assunto **{taxa_base:.1f}%**"
             + (f" · juízo: **{magistrado}**" if perfil else "") + "\n")
    if perfil:
        L.append("Os percentuais abaixo são das derrotas **deste magistrado**; "
                 "entre parênteses, a média do assunto.\n")

    if alertas:
        L.append("## Alerta de tese\n")
        for r in alertas:
            L.append(f"**{r['titulo']}** — encontrado na peça "
                     f"(`{r['achados'][0]}`).")
            L.append(f"Aparece em {r['pct']:.0f}% das derrotas. "
                     f"{r['providencias'][0] if r['providencias'] else ''}\n")

    L.append("## Objeções sem sinal de resposta na peça\n")
    if not faltando:
        # Sem esta distincao, um assunto de eixo unico (RMI) exibiria "toca em
        # todos os eixos" logo abaixo de um alerta de tese prejudicada.
        L.append("_Fora o alerta acima, não há outro eixo medido para este "
                 "assunto._\n" if alertas else
                 "_Nenhuma: a peça toca em todos os eixos medidos para este "
                 "assunto._\n")
    for i, r in enumerate(faltando, 1):
        extra = (f" (média do assunto {r['pct_assunto']:.0f}%)"
                 if perfil and abs(r["pct"] - r["pct_assunto"]) >= 5 else "")
        L.append(f"### {i}. {r['titulo']}\n")
        if perfil and r["pct"] == 0:
            # cobrar prova contra fundamento que este juizo nunca usa e' ruido;
            # continua valendo para recurso e em caso de redistribuicao.
            L.append(f"Risco baixo neste juízo: **não usa este fundamento** em "
                     f"nenhuma das suas derrotas{extra}.\n")
        else:
            L.append(f"Risco: aparece em **{r['pct']:.0f}% das derrotas**{extra}.\n")
        if r["momento"]:
            L.append(f"**Quando:** {r['momento']}\n")
        for prov in r["providencias"]:
            L.append(f"- [ ] {prov}")
        L.append(f"\n_Procurei por: {', '.join(r['sinais'][:8])}._\n")

    if cobertos:
        L.append("## Eixos com sinal encontrado\n")
        L.append("A peça toca no ponto. O auditor não julga se o enfrentou "
                 "bem — isso é leitura humana.\n")
        for r in cobertos:
            marcas = ", ".join(f"`{a}`" for a in r["achados"][:4])
            L.append(f"- **{r['titulo']}** — {marcas}")
            ctx = trecho(peca, r["achados"][0])
            if ctx:
                L.append(f"  - {ctx}")
        L.append("")

    L.append("---\n")
    L.append("Busca textual por sinais curados, sem modelo de linguagem: "
             "ausência de sinal não é erro, e presença não é garantia de bom "
             "enfrentamento. Serve para não deixar passar o que a estatística "
             "diz que derruba.\n")

    relatorio = "\n".join(L)
    if saida:
        saida.parent.mkdir(parents=True, exist_ok=True)
        saida.write_text(relatorio, encoding="utf-8")
        print(f"[auditor] {saida}  ({len(faltando)} sem sinal, "
              f"{len(cobertos)} cobertos, {len(alertas)} alertas)")
    else:
        print(relatorio)
    return len(faltando)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    p.add_argument("--peca", required=True, type=Path)
    p.add_argument("--magistrado")
    p.add_argument("--saida", type=Path)
    a = p.parse_args()
    executar(a.ficha, a.peca, a.magistrado, a.saida)
