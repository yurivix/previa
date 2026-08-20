# -*- coding: utf-8 -*-
"""ESTAGIO 0 da camada recursal — rotular os acordaos da Turma Recursal do ES.

A base trf2.db mistura duas trilhas: apelacoes civeis do proprio TRF2
(sufixo /TRF2 e /RJ) e os acordaos das Turmas Recursais do ES (sufixo /ES,
formula "A Na Turma Recursal do Espirito Santo decidiu"). Sao instancias
diferentes: a Turma Recursal e' quem revisa as sentencas do JEF que a ficha
de 1o grau analisa. So' ela entra aqui.

Nenhum metadado util existe nessa base (assunto, orgao e magistrado sao
nulos), entao tudo sai do texto:

  resultado   verbo do dispositivo (dar / negar / parcial provimento, anular,
              nao conhecer, prejudicado)
  recorrente  quem pediu (INSS ou parte autora) — sem isso "provido" nao diz
              nada: provimento do recurso do INSS e' derrota do segurado
  assunto     inferido por palavras-chave, como no auditor

Um acordao pode julgar dois recursos (autor e INSS) e vira duas linhas.

Escreve: recurso (em previa_analytics.db). Nao toca na base compartilhada.

  python rotular_recurso.py --amostra 15     # conferir antes de rodar tudo
  python rotular_recurso.py
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from collections import Counter

import db
import texto as T
from config import SQLITE

ORIGEM = "tr_es"
FONTE = SQLITE / "trf2.db"

# A formula de abertura identifica a Turma Recursal e separa do resto da base.
TURMA = re.compile(r"(\d)\s*[ªa]\s+turma recursal do espirito santo decidiu", re.I)

# O dispositivo comeca em "decidiu"; o que vem antes e' ementa/relatorio.
INICIO_DECISAO = re.compile(r"decidiu[,\s]", re.I)

# O verbo vale pela POSICAO em que aparece, nunca pela ordem desta lista:
# "negar provimento ao recurso" contem "provimento ao recurso", e escolher por
# ordem de lista rotulava a negativa como provimento — erro que inverte o
# resultado de metade do corpus.
VERBOS = [
    ("parcial", r"(?:dar |em )?parcial (?:provimento|procedencia)|"
                r"parcialmente provido|dar provimento em parte|provimento parcial"),
    ("provido", r"dar provimento|deu provimento|provido o recurso|"
                r"recurso provido|provimento ao recurso"),
    ("desprovido", r"negar provimento|nega-se provimento|negou provimento|"
                   r"improvido|nao provido|desprovido|manter a sentenca|"
                   r"sentenca mantida"),
    ("anulada", r"anular a sentenca|anulo a sentenca|anulacao da sentenca"),
    ("nao_conhecido", r"nao conhecer|nao conhecido|negar seguimento"),
    ("prejudicado", r"prejudicado"),
]
VERBOS = [(nome, re.compile(rx)) for nome, rx in VERBOS]


def verbo_da_clausula(pedaco: str) -> str | None:
    """O verbo que aparece PRIMEIRO no texto — nao o primeiro da lista."""
    melhor, pos_melhor = None, len(pedaco) + 1
    for nome, rx in VERBOS:
        m = rx.search(pedaco)
        if m and m.start() < pos_melhor:
            melhor, pos_melhor = nome, m.start()
    return melhor

# "negar provimento aos recursos interpostos" julga os dois de uma vez.
AMBOS = re.compile(r"aos recursos|ambos os recursos|recursos interpostos|"
                   r"recursos das partes")

# O recorrente tem de estar AMARRADO a palavra "recurso". Aceitar qualquer
# mencao a parte dentro da clausula fazia "dar parcial provimento ao recurso
# da parte autora para condenar o INSS" ser lido como recurso do INSS — e isso
# inflava a taxa de reforma a pedido do autor para 76%, numero implausivel que
# denunciou o erro.
RECORRENTE_JUNTO = re.compile(
    r"recurs\w+(?:\s+inominad\w+)?(?:\s+interpost\w+)?\s*"
    r"(?:pel[oa]s?|d[oa]s?|por)\s+"
    r"(?P<quem>inss|instituto nacional[^,;.]{0,30}|autarquia|"
    r"parte\s+autora|autora|autor|segurad[oa]|reu|requerid[oa])")

MAPA_QUEM = {
    "inss": "inss", "autarquia": "inss", "reu": "inss", "requerido": "inss",
    "requerida": "inss", "parte autora": "autor", "autora": "autor",
    "autor": "autor", "segurado": "autor", "segurada": "autor",
}


def quem_recorreu(pedaco: str) -> str | None:
    m = RECORRENTE_JUNTO.search(pedaco)
    if not m:
        return None
    bruto = re.sub(r"\s+", " ", m.group("quem")).strip()
    if bruto.startswith("instituto nacional"):
        return "inss"
    return MAPA_QUEM.get(bruto)

# Conectores que separam o julgamento de um recurso do julgamento do outro.
CLAUSULAS = re.compile(r"\s(?:e|bem como|ja|porem|contudo|de outro lado)\s|[;.]")

PISTAS_ASSUNTO = {
    "BPC Deficiente": ["loas", "prestacao continuada", "amparo social",
                       "pessoa com deficiencia", "beneficio assistencial"],
    "BPC Idoso": ["amparo ao idoso", "assistencial ao idoso"],
    "Benefício por Incapacidade": ["auxilio doenca", "auxilio-doenca",
                                   "incapacidade temporaria", "restabelecimento do beneficio"],
    "Aposent. Invalidez (art.42/44)": ["aposentadoria por invalidez",
                                       "incapacidade permanente"],
    "Auxílio-Acidente (Art. 86)": ["auxilio acidente", "auxilio-acidente",
                                   "sequela consolidada"],
    "Pensão por Morte": ["pensao por morte", "dependente economico"],
    "RMI equivalência": ["revisao da vida toda", "renda mensal inicial",
                         "salarios de contribuicao"],
    "Rural (art.59/63)": ["segurado especial", "trabalhador rural", "lavoura"],
    "Aposent. Idade Urbana": ["aposentadoria por idade", "carencia"],
    "Tempo especial": ["tempo especial", "atividade especial", "agente nocivo"],
}

SCHEMA = """
create table if not exists recurso (
  origem      text not null,
  nr_processo text not null,
  recorrente  text not null,
  resultado   text not null,
  favoravel   integer,
  turma       text,
  assunto     text,
  ano         text,
  primary key (origem, nr_processo, recorrente)
);
create index if not exists ix_recurso_assunto on recurso(origem, assunto);
"""


def parte_decisoria(texto_normalizado: str) -> str:
    m = INICIO_DECISAO.search(texto_normalizado)
    return texto_normalizado[m.end():] if m else texto_normalizado


def pares(decisao: str) -> dict[str, str]:
    """{recorrente: resultado}. Cada clausula julga um recurso; quando a
    clausula nao nomeia o recorrente, herda o ultimo nomeado — e' assim que o
    texto encadeia ("negar provimento ao recurso do INSS e dar provimento ao
    da parte autora")."""
    achados: dict[str, str] = {}
    ultimo: str | None = None
    for pedaco in CLAUSULAS.split(decisao):
        if not pedaco or len(pedaco) < 8:
            continue
        quem = "ambos" if AMBOS.search(pedaco) else quem_recorreu(pedaco)
        if quem:
            ultimo = quem
        alvo = quem or ultimo
        if not alvo:
            continue
        v = verbo_da_clausula(pedaco)
        if v:
            # primeiro veredicto encontrado para aquele recorrente manda: o
            # resto do acordao costuma repetir em obiter.
            achados.setdefault(alvo, v)
    return achados


def favoravel(recorrente: str, resultado: str) -> int | None:
    """1 = bom para o segurado, 0 = ruim, None = indefinido (anulacao devolve
    o caso a origem; nao conhecido nao julga o merito)."""
    if resultado in ("anulada", "nao_conhecido", "prejudicado"):
        return None
    if recorrente == "autor":
        return 1 if resultado in ("provido", "parcial") else 0
    return 0 if resultado in ("provido", "parcial") else 1


def inferir_assunto(texto_normalizado: str) -> str | None:
    for assunto, pistas in PISTAS_ASSUNTO.items():
        if any(p in texto_normalizado for p in pistas):
            return assunto
    return None


def executar(amostra: int = 0) -> None:
    if not FONTE.exists():
        sys.exit(f"base ausente: {FONTE}")
    src = sqlite3.connect(f"file:{FONTE}?mode=ro", uri=True)
    con = db.conectar()
    con.executescript(SCHEMA)

    q = ("select nr_processo, inteiro_teor from jurisprudencia "
         "where inteiro_teor like '%Turma Recursal do Esp%rito Santo decidiu%' "
         "and inteiro_teor like '%INSS%'")

    stats = Counter()
    gravadas = 0
    if not amostra:
        con.execute("delete from recurso where origem = ?", (ORIGEM,))

    for nr, teor in src.execute(q):
        stats["acordaos"] += 1
        norm = T.normalizar(teor)
        m = TURMA.search(norm)
        turma = f"{m.group(1)}ª Turma Recursal" if m else None
        decisao = parte_decisoria(norm)
        achados = pares(decisao)
        if not achados:
            stats["sem_rotulo"] += 1
            continue
        assunto = inferir_assunto(norm)
        stats["com_assunto" if assunto else "sem_assunto"] += 1
        chave = (nr or "").split("/")[0].strip()
        ano = chave[11:15] if len(chave) > 15 else None

        if amostra:
            if stats["mostrados"] < amostra:
                stats["mostrados"] += 1
                print("=" * 92)
                print(f"{nr}  |  {turma}  |  {assunto or 'assunto ?'}")
                print(f"  -> {achados}")
                print(f"  {decisao[:230]}")
            continue

        if "ambos" in achados:
            r = achados.pop("ambos")
            for lado in ("inss", "autor"):
                achados.setdefault(lado, r)

        for recorrente, resultado in achados.items():
            stats[f"{recorrente}:{resultado}"] += 1
            con.execute(
                "insert or replace into recurso (origem, nr_processo, "
                "recorrente, resultado, favoravel, turma, assunto, ano) "
                "values (?,?,?,?,?,?,?,?)",
                (ORIGEM, chave, recorrente, resultado,
                 favoravel(recorrente, resultado), turma, assunto, ano))
            gravadas += 1
    con.commit()

    print()
    print(f"acórdãos varridos      {stats['acordaos']:>7}")
    print(f"sem dispositivo legível{stats['sem_rotulo']:>7} "
          f"({100*stats['sem_rotulo']/max(stats['acordaos'],1):.1f}%)")
    print(f"assunto inferido       {stats['com_assunto']:>7} "
          f"({100*stats['com_assunto']/max(stats['acordaos'],1):.1f}%)")
    if not amostra:
        print(f"linhas gravadas        {gravadas:>7}")
        print("\ndistribuição (recorrente:resultado):")
        for k, v in sorted(stats.items()):
            if ":" in k:
                print(f"  {k:<26}{v:>6}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--amostra", type=int, default=0,
                   help="mostra N extrações sem gravar, para conferência")
    executar(p.parse_args().amostra)
