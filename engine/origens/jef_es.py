# -*- coding: utf-8 -*-
"""Adaptador da origem jef_es (Juizado Especial Federal / ES).

O engine e' agnostico de origem: cada adaptador diz onde estao os processos,
como rotular o resultado, onde esta o inteiro teor e quais fatores existem
ANTES da sentenca. Para plugar outra base (trf2, 1grau...), basta um modulo
irmao com as mesmas funcoes.
"""
from __future__ import annotations

import sqlite3

from config import SQLITE

ID = "jef_es"
DB = SQLITE / "jef_es.db"

# Rotulagem: 'parcial' conta como vitoria — no JEF a procedencia parcial
# costuma ser concessao com DIB/periodo diferente do pedido, nao derrota.
GANHA = ("procedente", "parcial")
PERDE = ("improcedente",)

# Fatores conhecidos ANTES da decisao. Nada que so exista depois de decidido
# (dib, rmi, honorarios, prazo de implantacao) pode entrar aqui — seria
# vazamento e inflaria a previsao.
FATORES = {
    "conclusao_laudo": "conclusao_sent",
    "houve_pericia": "tem_pericia_sent",
    "magistrado": "magistrado",
    "especialidade_perito": "especialidade",
    "perito": "perito",
    "sexo": "sexo_autor",
    "faixa_etaria": "__faixa_idade",   # derivado, ver `valor_fator`
}


def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def assuntos(con: sqlite3.Connection, minimo: int = 100) -> list[tuple[str, int]]:
    q = """
      select assunto_nome, count(*) n
        from analise
       where resultado in ('procedente','parcial','improcedente')
         and trim(coalesce(assunto_nome,'')) <> ''
       group by 1 having count(*) >= ? order by n desc
    """
    return [(r[0], r[1]) for r in con.execute(q, (minimo,))]


def coorte(con: sqlite3.Connection, assunto: str,
           periodo_ini: str | None = None, periodo_fim: str | None = None):
    """Processos rotulados + inteiro teor. Um dict por processo."""
    marcas = ",".join("?" * (len(GANHA) + len(PERDE)))
    q = f"""
      select a.nr_processo, a.resultado, a.magistrado, a.data,
             a.conclusao_sent, a.tem_pericia_sent, a.especialidade, a.perito,
             a.sexo_autor, a.idade_autor,
             j.inteiro_teor
        from analise a
        join jurisprudencia j on j.nr_processo = a.nr_processo
       where a.assunto_nome = ?
         and a.resultado in ({marcas})
         and length(coalesce(j.inteiro_teor,'')) > 800
    """
    params: list = [assunto, *GANHA, *PERDE]
    if periodo_ini:
        q += " and a.data >= ?"
        params.append(periodo_ini)
    if periodo_fim:
        q += " and a.data <= ?"
        params.append(periodo_fim)
    for r in con.execute(q, params):
        d = dict(r)
        d["rotulo"] = "ganha" if d["resultado"] in GANHA else "perde"
        yield d


def valor_fator(registro: dict, coluna: str) -> str | None:
    """Normaliza o valor de um fator para virar celula da tabela de taxas."""
    if coluna == "__faixa_idade":
        idade = registro.get("idade_autor")
        if not idade:
            return None
        for teto, rot in ((30, "ate 30"), (40, "31-40"), (50, "41-50"),
                          (60, "51-60")):
            if idade <= teto:
                return rot
        return "60+"
    if coluna == "tem_pericia_sent":
        v = registro.get(coluna)
        if v is None:
            return None
        return "com pericia" if v else "sem pericia"
    v = registro.get(coluna)
    if v is None:
        return None
    v = str(v).strip()
    return v or None


def textos(con: sqlite3.Connection, processos: list[str]):
    """(nr_processo, inteiro_teor) para os processos ja rotulados na coorte."""
    LOTE = 400
    for i in range(0, len(processos), LOTE):
        bloco = processos[i:i + LOTE]
        marcas = ",".join("?" * len(bloco))
        q = (f"select nr_processo, inteiro_teor from jurisprudencia "
             f"where nr_processo in ({marcas})")
        for r in con.execute(q, bloco):
            yield r[0], r[1]


def registros(con: sqlite3.Connection, processos: list[str]):
    """Linhas de `analise` (fatores) para os processos da coorte."""
    LOTE = 400
    for i in range(0, len(processos), LOTE):
        bloco = processos[i:i + LOTE]
        marcas = ",".join("?" * len(bloco))
        q = (f"select * from analise where nr_processo in ({marcas})")
        for r in con.execute(q, bloco):
            yield dict(r)
