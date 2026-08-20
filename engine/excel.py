# -*- coding: utf-8 -*-
"""ESTAGIO 7 — a ficha em planilha.

Mesmo conteudo dos estagios anteriores, no formato em que o escritorio
trabalha: uma pasta por assunto, com Resumo, O que decide, Objecoes,
Checklist (com coluna para marcar) e o anexo de termos.

Percentuais e lift sao FORMULAS, nao numeros colados: mudou o `n` de uma
linha, a planilha recalcula. E' o que permite ao escritorio corrigir um dado
a mao sem que o resto minta.

Le: ficha, taxa, padrao, termo, alerta, checklist_item, respostas/<origem>.json
Escreve: O:/entregas/previa/excel/*.xlsx

  python excel.py --ficha jef_es__bpc-deficiente
  python excel.py --panorama
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import db
from config import ENTREGAS

RAIZ = Path(__file__).resolve().parent
SAIDA = ENTREGAS.parent / "excel"

FONTE = "Arial"
NAVY = "1F3864"
CINZA_BANDA = "F2F2F2"
AMBAR = "FFF2CC"
AMBAR_TXT = "7F6000"

F_TITULO = Font(name=FONTE, size=16, bold=True, color=NAVY)
F_SUB = Font(name=FONTE, size=10, italic=True, color="595959")
F_CAB = Font(name=FONTE, size=10, bold=True, color="FFFFFF")
F_NORM = Font(name=FONTE, size=10)
F_BOLD = Font(name=FONTE, size=10, bold=True)
F_ALERTA = Font(name=FONTE, size=10, color=AMBAR_TXT)

P_CAB = PatternFill("solid", fgColor=NAVY)
P_BANDA = PatternFill("solid", fgColor=CINZA_BANDA)
P_ALERTA = PatternFill("solid", fgColor=AMBAR)

FINA = Side(style="thin", color="BFBFBF")
BORDA = Border(bottom=FINA)

PCT = "0.0%"
LIFT = '0.00"x"'
INT = "#,##0"

ROTULO_FATOR = {
    "conclusao_laudo": "Conclusão do laudo pericial",
    "houve_pericia": "Houve perícia",
    "magistrado": "Magistrado",
    "especialidade_perito": "Especialidade do perito",
    "perito": "Perito",
    "sexo": "Sexo da parte autora",
    "faixa_etaria": "Faixa etária",
}
ROTULO_TIPO = {
    "prova": "Prova a produzir",
    "pedido": "Pedido a formular",
    "triagem": "Triagem — não instruir",
    "reforco": "Reforço — não é o que derruba",
}
FATORES_PERFIL = {"sexo", "faixa_etaria"}


# ── helpers de formatacao ────────────────────────────────────────────────────

def _titulo(ws, texto: str, subtitulo: str = "", largura: int = 6) -> int:
    ws["A1"] = texto
    ws["A1"].font = F_TITULO
    linha = 2
    if subtitulo:
        ws["A2"] = subtitulo
        ws["A2"].font = F_SUB
        linha = 3
    ws.sheet_view.showGridLines = False
    return linha + 1


def _cabecalho(ws, linha: int, colunas: list[str]) -> None:
    for i, nome in enumerate(colunas, 1):
        c = ws.cell(row=linha, column=i, value=nome)
        c.font, c.fill = F_CAB, P_CAB
        c.alignment = Alignment(horizontal="center", vertical="center",
                                wrap_text=True)
    ws.freeze_panes = ws.cell(row=linha + 1, column=1)


def _filtro(ws, primeira: int, ultima: int, n_cols: int) -> None:
    """Autofiltro sobre cabecalho + dados. Aplicado so no fim, quando se sabe
    onde a tabela termina."""
    if ultima >= primeira:
        ws.auto_filter.ref = f"A{primeira}:{get_column_letter(n_cols)}{ultima}"


def _banda(ws, linha: int, n_cols: int) -> None:
    if linha % 2 == 0:
        for i in range(1, n_cols + 1):
            ws.cell(row=linha, column=i).fill = P_BANDA


def _larguras(ws, larguras: list[int]) -> None:
    for i, w in enumerate(larguras, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


# ── abas ─────────────────────────────────────────────────────────────────────

def aba_resumo(wb: Workbook, con: sqlite3.Connection, ficha_id: str, meta) -> None:
    assunto, origem, ini, fim, n_g, n_p, taxa_base, gerado = meta
    ws = wb.create_sheet("Resumo")
    _larguras(ws, [34, 26, 60])
    ln = _titulo(ws, f"Ficha de assunto — {assunto}",
                 f"Origem {origem} · período {ini or '?'} a {fim or '?'} · gerado em {gerado}")

    l_total, l_g, l_p, l_taxa = ln, ln + 1, ln + 2, ln + 3
    campos = [
        (l_total, "Sentenças analisadas", f"=B{l_g}+B{l_p}", INT),
        (l_g, "Favoráveis (procedente/parcial)", n_g, INT),
        (l_p, "Contrárias (improcedente)", n_p, INT),
        (l_taxa, "Taxa-base de êxito", f"=IFERROR(B{l_g}/B{l_total},0)", PCT),
    ]
    for r, rot, val, fmt in campos:
        ws.cell(row=r, column=1, value=rot).font = F_BOLD
        c = ws.cell(row=r, column=2, value=val)
        c.font, c.number_format = F_NORM, fmt
    ws.cell(row=l_taxa, column=2).font = F_BOLD
    # `aba_decide` referencia esta celula como divisor do lift.
    assert l_taxa == 7, f"lift aponta para Resumo!B7, taxa-base esta em B{l_taxa}"

    ln = l_total + 5
    ws.cell(row=ln, column=1, value="A taxa-base é a referência: todo lift das "
            "demais abas se mede contra ela.").font = F_SUB
    ln += 2

    alertas = con.execute(
        "select nivel, estagio, mensagem from alerta where ficha_id = ? "
        "order by nivel", (ficha_id,)).fetchall()
    if alertas:
        ws.cell(row=ln, column=1, value="Leia antes de usar").font = F_BOLD
        ln += 1
        for nivel, estagio, msg in alertas:
            ws.cell(row=ln, column=1, value=f"[{nivel}] {estagio}").font = F_ALERTA
            ws.cell(row=ln, column=1).fill = P_ALERTA
            c = ws.cell(row=ln, column=2, value=msg)
            c.font, c.fill = F_ALERTA, P_ALERTA
            c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.merge_cells(start_row=ln, start_column=2, end_row=ln, end_column=3)
            ws.row_dimensions[ln].height = 30
            ln += 1
        ln += 1

    ws.cell(row=ln, column=1, value="Descreve o que foi decidido, não o que deve "
            "ser decidido. Amostra observacional: não promete resultado.").font = F_SUB


def aba_decide(wb: Workbook, con: sqlite3.Connection, ficha_id: str) -> None:
    ws = wb.create_sheet("O que decide")
    _larguras(ws, [30, 40, 10, 12, 11, 10, 16])
    ln = _titulo(ws, "O que decide o caso",
                 "Somente fatores conhecidos ANTES da sentença. "
                 "% êxito e lift são fórmulas — recalculam se o n mudar.")
    _cabecalho(ws, ln, ["Fator", "Valor", "Casos", "Favoráveis", "% êxito",
                        "Lift", "Amostra"])
    linha = ln + 1
    primeira = linha
    for fator, valor, n, n_ganha, pct in con.execute(
            "select fator, valor, n, n_ganha, pct_exito from taxa "
            "where ficha_id = ? order by fator, n desc", (ficha_id,)):
        if valor == "(nao informado)":
            continue
        if n >= 30 and pct in (0.0, 100.0):     # celula degenerada: ver Resumo
            continue
        rotulo = ROTULO_FATOR.get(fator, fator)
        if fator in FATORES_PERFIL:
            rotulo += " (descritivo)"
        ws.cell(row=linha, column=1, value=rotulo).font = F_NORM
        ws.cell(row=linha, column=2, value=valor).font = F_NORM
        ws.cell(row=linha, column=3, value=n).number_format = INT
        ws.cell(row=linha, column=4, value=n_ganha).number_format = INT
        c = ws.cell(row=linha, column=5, value=f"=IFERROR(D{linha}/C{linha},0)")
        c.number_format = PCT
        c = ws.cell(row=linha, column=6, value=f"=IFERROR(E{linha}/Resumo!$B$7,0)")
        c.number_format = LIFT
        ws.cell(row=linha, column=7,
                value="suficiente" if n >= 30 else "pequena").font = F_NORM
        for i in range(1, 8):
            ws.cell(row=linha, column=i).font = F_NORM
        _banda(ws, linha, 7)
        linha += 1

    _filtro(ws, ln, linha - 1, 7)
    if linha > primeira:
        ws.conditional_formatting.add(
            f"F{primeira}:F{linha - 1}",
            ColorScaleRule(start_type="num", start_value=0.6, start_color="F4B183",
                           mid_type="num", mid_value=1.0, mid_color="FFFFFF",
                           end_type="num", end_value=1.6, end_color="A9D08E"))
        ws.cell(row=linha + 1, column=1,
                value="Lift = % êxito da linha ÷ taxa-base. 1,00x é indiferente. "
                      "Perfil da parte é descritivo: não vira conduta processual."
                ).font = F_SUB


def aba_objecoes(wb: Workbook, con: sqlite3.Connection, ficha_id: str) -> None:
    ws = wb.create_sheet("Objeções")
    _larguras(ws, [5, 95, 13, 13, 13])
    ln = _titulo(ws, "Objeções que derrubam o pedido",
                 "Parágrafos que se repetem nas derrotas e quase não aparecem "
                 "nas vitórias — o texto pronto que o juízo usa para negar.")
    _cabecalho(ws, ln, ["Nº", "Parágrafo", "% derrotas", "% vitórias",
                        "Diferença (pp)"])
    linha = ln + 1
    for i, (texto, pl, po) in enumerate(con.execute(
            "select texto, pct_lado, pct_outro from padrao where ficha_id = ? "
            "and lado = 'perde' and coalesce(vazamento,0) = 0 "
            "order by pct_lado - pct_outro desc", (ficha_id,)), 1):
        ws.cell(row=linha, column=1, value=i).font = F_NORM
        c = ws.cell(row=linha, column=2, value=texto.strip())
        c.font, c.alignment = F_NORM, Alignment(wrap_text=True, vertical="top")
        ws.cell(row=linha, column=3, value=pl / 100).number_format = PCT
        ws.cell(row=linha, column=4, value=po / 100).number_format = PCT
        c = ws.cell(row=linha, column=5, value=f"=(C{linha}-D{linha})*100")
        c.number_format = "0.0"
        for j in (3, 4, 5):
            ws.cell(row=linha, column=j).font = F_NORM
        ws.row_dimensions[linha].height = 42
        _banda(ws, linha, 5)
        linha += 1
    _filtro(ws, ln, linha - 1, 5)


def aba_checklist(wb: Workbook, con: sqlite3.Connection, ficha_id: str,
                  origem_id: str) -> None:
    caminho = RAIZ / "respostas" / f"{origem_id}.json"
    eixos = {e["id"]: e for e in
             json.loads(caminho.read_text(encoding="utf-8"))["eixos"]}
    itens = con.execute(
        "select eixo, titulo, tipo, status, pct_perde, pct_ganha, n_perde "
        "from checklist_item where ficha_id = ? order by pct_perde - pct_ganha "
        "desc", (ficha_id,)).fetchall()
    if not itens:
        return
    ws = wb.create_sheet("Checklist")
    _larguras(ws, [5, 46, 22, 62, 34, 12, 11, 14])
    ln = _titulo(ws, "Checklist de instrução",
                 "Uma linha por providência. A coluna Feito é para o "
                 "responsável marcar; ⚠ = redação ainda não revisada.")
    _cabecalho(ws, ln, ["Nº", "Item", "Tipo", "Providência", "Quando",
                        "% derrotas", "Sentenças", "Feito"])
    linha = ln + 1
    dv = DataValidation(type="list", formula1='"Sim,Não,N/A"', allow_blank=True)
    ws.add_data_validation(dv)
    for i, (eixo, titulo, tipo, status, pct_p, _pct_g, n_p) in enumerate(itens, 1):
        e = eixos.get(eixo, {})
        marca = "" if status == "validado" else "⚠ "
        for prov in e.get("providencias", []):
            ws.cell(row=linha, column=1, value=i).font = F_NORM
            ws.cell(row=linha, column=2, value=f"{marca}{titulo}").font = F_NORM
            ws.cell(row=linha, column=3,
                    value=ROTULO_TIPO.get(tipo, tipo)).font = F_NORM
            c = ws.cell(row=linha, column=4, value=prov)
            c.font, c.alignment = F_NORM, Alignment(wrap_text=True, vertical="top")
            c = ws.cell(row=linha, column=5, value=e.get("momento", ""))
            c.font, c.alignment = F_NORM, Alignment(wrap_text=True, vertical="top")
            c = ws.cell(row=linha, column=6, value=pct_p / 100)
            c.number_format, c.font = PCT, F_NORM
            ws.cell(row=linha, column=7, value=n_p).number_format = INT
            ws.cell(row=linha, column=7).font = F_NORM
            alvo = ws.cell(row=linha, column=8)
            alvo.font = F_NORM
            alvo.alignment = Alignment(horizontal="center")
            dv.add(alvo)
            ws.row_dimensions[linha].height = 34
            _banda(ws, linha, 8)
            linha += 1
    _filtro(ws, ln, linha - 1, 8)
    ws.cell(row=linha + 1, column=2,
            value="Percentuais medidos nas sentenças; providências são juízo "
                  "jurídico, revisáveis em engine/respostas/"
                  f"{origem_id}.json.").font = F_SUB


def aba_termos(wb: Workbook, con: sqlite3.Connection, ficha_id: str) -> None:
    ws = wb.create_sheet("Termos (anexo)")
    _larguras(ws, [40, 12, 10, 13, 13, 16])
    ln = _titulo(ws, "Termos discriminantes",
                 "Log-odds com prior Dirichlet informativo, só sobre a "
                 "fundamentação. Termo marcado como vazamento só existe depois "
                 "de decidido — não serve para redigir petição.")
    _cabecalho(ws, ln, ["Termo", "Lado", "z", "% vitórias", "% derrotas",
                        "Observação"])
    linha = ln + 1
    for termo, lado, z, pg, pp, vaz in con.execute(
            "select termo, lado, z, pct_ganha, pct_perde, coalesce(vazamento,0) "
            "from termo where ficha_id = ? order by abs(z) desc limit 60",
            (ficha_id,)):
        ws.cell(row=linha, column=1, value=termo).font = F_NORM
        ws.cell(row=linha, column=2,
                value="vitória" if lado == "ganha" else "derrota").font = F_NORM
        ws.cell(row=linha, column=3, value=z).number_format = "+0.0;-0.0"
        ws.cell(row=linha, column=3).font = F_NORM
        ws.cell(row=linha, column=4, value=pg / 100).number_format = PCT
        ws.cell(row=linha, column=5, value=pp / 100).number_format = PCT
        for j in (4, 5):
            ws.cell(row=linha, column=j).font = F_NORM
        c = ws.cell(row=linha, column=6, value="vazamento" if vaz else "")
        c.font = F_ALERTA if vaz else F_NORM
        if vaz:
            c.fill = P_ALERTA
        _banda(ws, linha, 6)
        linha += 1
    _filtro(ws, ln, linha - 1, 6)


# ── orquestracao ─────────────────────────────────────────────────────────────

def executar(ficha_id: str) -> Path:
    con = db.conectar()
    meta = con.execute(
        "select assunto, origem, periodo_ini, periodo_fim, n_ganha, n_perde, "
        "taxa_base, gerado_em from ficha where ficha_id = ?", (ficha_id,)).fetchone()
    if not meta:
        raise SystemExit(f"ficha inexistente: {ficha_id}")
    origem_id = meta[1]

    wb = Workbook()
    wb.remove(wb.active)
    aba_resumo(wb, con, ficha_id, meta)
    aba_decide(wb, con, ficha_id)
    aba_objecoes(wb, con, ficha_id)
    aba_checklist(wb, con, ficha_id, origem_id)
    aba_termos(wb, con, ficha_id)

    SAIDA.mkdir(parents=True, exist_ok=True)
    destino = SAIDA / f"{ficha_id}.xlsx"
    wb.save(destino)
    print(f"[excel] {destino}")
    return destino


def panorama() -> Path:
    """Uma linha por assunto: onde o escritorio ganha, onde perde, e quanto do
    prejuizo o checklist ja explica."""
    con = db.conectar()
    wb = Workbook()
    ws = wb.active
    ws.title = "Panorama"
    _larguras(ws, [38, 13, 13, 13, 12, 14, 40])
    ln = _titulo(ws, "Panorama por assunto",
                 "Taxa-base de êxito e cobertura do checklist. "
                 "% êxito é fórmula sobre as colunas de contagem.")
    _cabecalho(ws, ln, ["Assunto", "Sentenças", "Favoráveis", "Contrárias",
                        "% êxito", "Itens no checklist", "Item de maior impacto"])
    linha = ln + 1
    for assunto, ficha_id, n_g, n_p in con.execute(
            "select assunto, ficha_id, n_ganha, n_perde from ficha "
            "order by n_ganha + n_perde desc"):
        itens = con.execute(
            "select titulo, pct_perde from checklist_item where ficha_id = ? "
            "order by pct_perde - pct_ganha desc", (ficha_id,)).fetchall()
        ws.cell(row=linha, column=1, value=assunto).font = F_NORM
        ws.cell(row=linha, column=2, value=f"=C{linha}+D{linha}").number_format = INT
        ws.cell(row=linha, column=3, value=n_g).number_format = INT
        ws.cell(row=linha, column=4, value=n_p).number_format = INT
        c = ws.cell(row=linha, column=5, value=f"=IFERROR(C{linha}/B{linha},0)")
        c.number_format = PCT
        ws.cell(row=linha, column=6, value=len(itens)).number_format = INT
        maior = f"{itens[0][0]} ({itens[0][1]:.0f}% das derrotas)" if itens else "—"
        c = ws.cell(row=linha, column=7, value=maior)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        for i in range(1, 8):
            ws.cell(row=linha, column=i).font = F_NORM
        ws.row_dimensions[linha].height = 30
        _banda(ws, linha, 7)
        linha += 1

    _filtro(ws, ln, linha - 1, 7)
    ws.conditional_formatting.add(
        f"E{ln + 1}:E{linha - 1}",
        ColorScaleRule(start_type="min", start_color="F4B183",
                       mid_type="percentile", mid_value=50, mid_color="FFFFFF",
                       end_type="max", end_color="A9D08E"))
    SAIDA.mkdir(parents=True, exist_ok=True)
    destino = SAIDA / "panorama.xlsx"
    wb.save(destino)
    print(f"[excel] {destino}")
    return destino


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha")
    p.add_argument("--panorama", action="store_true")
    a = p.parse_args()
    if a.panorama:
        panorama()
    elif a.ficha:
        executar(a.ficha)
    else:
        p.error("informe --ficha ou --panorama")
