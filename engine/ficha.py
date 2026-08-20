# -*- coding: utf-8 -*-
"""ESTAGIO 5 — renderizacao da ficha.

Le tudo que os estagios anteriores gravaram e monta o documento que o advogado
le antes de peticionar. Nao calcula nada: se um numero esta errado aqui, o erro
esta no estagio que o produziu.

Le: ficha, taxa, padrao, termo, alerta.  Escreve: O:/entregas/previa/fichas/*.md
"""
from __future__ import annotations

import argparse
import sqlite3

import db
from config import ENTREGAS, MIN_N_CELULA

# Fatores sobre quem e' a parte (nao sobre o que ela provou) saem em bloco
# separado e com ressalva: sao descritivos, confundidos por tipo de doenca e
# ocupacao, e nao viram conduta processual.
FATORES_PERFIL = {"sexo", "faixa_etaria"}

ROTULO_FATOR = {
    "conclusao_laudo": "Conclusão do laudo pericial",
    "houve_pericia": "Houve perícia",
    "magistrado": "Magistrado",
    "especialidade_perito": "Especialidade do perito",
    "perito": "Perito",
    "sexo": "Sexo da parte autora",
    "faixa_etaria": "Faixa etária",
}


def _tabela(linhas: list[str]) -> str:
    return "\n".join(linhas) + "\n"


def montar(con: sqlite3.Connection, ficha_id: str) -> str:
    f = con.execute(
        "select assunto, origem, periodo_ini, periodo_fim, n_ganha, n_perde, "
        "taxa_base, gerado_em from ficha where ficha_id = ?", (ficha_id,)).fetchone()
    if not f:
        raise SystemExit(f"ficha inexistente: {ficha_id}")
    assunto, origem, ini, fim, n_g, n_p, base, gerado = f
    total = n_g + n_p
    out: list[str] = []

    out.append(f"# Ficha de assunto — {assunto}\n")
    out.append(f"**Origem** {origem} · **Período** {ini or '?'} a {fim or '?'} · "
               f"**Amostra** {total} sentenças ({n_g} favoráveis, {n_p} contrárias)\n")
    out.append(f"**Taxa-base de êxito: {base:.1f}%** — é contra este número que "
               "todo o resto se compara.\n")

    alertas = con.execute(
        "select nivel, estagio, mensagem from alerta where ficha_id = ? "
        "order by nivel", (ficha_id,)).fetchall()
    if alertas:
        out.append("## ⚠ Leia antes de usar\n")
        for nivel, estagio, msg in alertas:
            out.append(f"- **[{nivel}/{estagio}]** {msg}")
        out.append("")

    out.append("## 1. O que decide (fatores anteriores à sentença)\n")
    out.append("`lift` = taxa da linha ÷ taxa-base. Acima de 1,00 favorece; "
               "abaixo, prejudica. Linhas com amostra pequena são informativas, "
               "não conclusivas.\n")
    fatores = [r[0] for r in con.execute(
        "select distinct fator from taxa where ficha_id = ? order by fator", (ficha_id,))]
    for fator in fatores:
        linhas = con.execute(
            "select valor, n, pct_exito, lift from taxa where ficha_id = ? and "
            "fator = ? order by n desc", (ficha_id, fator)).fetchall()
        uteis = [l for l in linhas if l[0] != "(nao informado)"]
        if not uteis:
            continue
        out.append(f"### {ROTULO_FATOR.get(fator, fator)}\n")
        tab = ["| valor | n | êxito | lift |", "|---|---:|---:|---:|"]
        for valor, n, pct, lift in uteis:
            marca = "" if n >= MIN_N_CELULA else " ⚑"
            tab.append(f"| {valor}{marca} | {n} | {pct:.1f}% | {lift:.2f} |")
        out.append(_tabela(tab))
    out.append("⚑ = menos de "
               f"{MIN_N_CELULA} casos.\n")

    out.append("## 2. Objeções que derrubam o pedido\n")
    out.append("Parágrafos que se repetem nas sentenças contrárias e quase não "
               "aparecem nas favoráveis. É o texto pronto que o juízo usa para "
               "negar — a petição deveria respondê-lo antes de ele ser escrito.\n")
    objecoes = con.execute(
        "select texto, pct_lado, pct_outro, n_lado from padrao where ficha_id = ? "
        "and lado = 'perde' and coalesce(vazamento,0) = 0 "
        "order by pct_lado - pct_outro desc", (ficha_id,)).fetchall()
    for i, (texto, pl, po, n) in enumerate(objecoes, 1):
        out.append(f"**{i}.** _{texto.strip()}_")
        out.append(f"   → aparece em **{pl:.0f}%** das derrotas ({n} sentenças) "
                   f"contra {po:.0f}% das vitórias.\n")

    out.append("## 3. Fundamentos presentes nas vitórias\n")
    ganhos = con.execute(
        "select texto, pct_lado, pct_outro, n_lado from padrao where ficha_id = ? "
        "and lado = 'ganha' and coalesce(vazamento,0) = 0 "
        "order by pct_lado - pct_outro desc", (ficha_id,)).fetchall()
    if ganhos:
        for i, (texto, pl, po, n) in enumerate(ganhos, 1):
            out.append(f"**{i}.** _{texto.strip()}_")
            out.append(f"   → {pl:.0f}% das vitórias contra {po:.0f}% das derrotas.\n")
    else:
        out.append("_Nenhum parágrafo de acolhimento sobreviveu ao filtro de "
                   "vazamento: neste assunto o lado vencedor só repete o "
                   "dispositivo (implantação, juros, prazo), que não é argumento._\n")

    out.append("## 4. Anexo — termos discriminantes\n")
    out.append("| termo | lado | z | % vitórias | % derrotas | |")
    out.append("|---|---|---:|---:|---:|---|")
    for termo, lado, z, pg, pp, vaz in con.execute(
            "select termo, lado, z, pct_ganha, pct_perde, coalesce(vazamento,0) "
            "from termo where ficha_id = ? order by abs(z) desc limit 40", (ficha_id,)):
        nota = "vazamento" if vaz else ""
        out.append(f"| {termo} | {lado} | {z:+.1f} | {pg:.1f}% | {pp:.1f}% | {nota} |")
    out.append("")
    out.append("_Termos marcados como vazamento só existem depois de decidido "
               "(DCB, implantação, juros). Não servem para redigir petição._\n")

    out.append("---\n")
    out.append("### Metodologia\n")
    out.append("Termos: log-odds-ratio com prior Dirichlet informativo (Monroe, "
               "Colaresi & Quinn, 2008), n-gramas de 1 a 3, mínimo de 12 "
               "ocorrências, calculado apenas sobre a fundamentação. "
               "Parágrafos: frequência documental de frases normalizadas "
               "(números e acentos removidos). Taxas: apenas fatores "
               "conhecidos antes da sentença.\n")
    out.append(f"Gerado em {gerado} · ficha `{ficha_id}`\n")
    out.append("**Isto descreve o que o tribunal decidiu, não o que ele deve "
               "decidir.** Correlação em amostra observacional não é causa: "
               "diferenças entre magistrados ou perfis de parte podem refletir "
               "a distribuição dos casos, não o julgador.\n")
    return "\n".join(out)


def executar(ficha_id: str) -> None:
    con = db.conectar()
    texto = montar(con, ficha_id)
    ENTREGAS.mkdir(parents=True, exist_ok=True)
    destino = ENTREGAS / f"{ficha_id}.md"
    destino.write_text(texto, encoding="utf-8")
    print(f"[ficha] {destino}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ficha", required=True)
    executar(p.parse_args().ficha)
