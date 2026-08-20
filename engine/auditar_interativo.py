# -*- coding: utf-8 -*-
"""Front interativo do auditor — o que o AUDITAR_PECA.bat chama.

Pensado para quem nao usa terminal: arrasta a peca em cima do .bat, escolhe o
assunto e o juizo num menu numerado, e o relatorio abre sozinho.

Toda a analise mora em auditar_peticao.py. Aqui so tem conversa com o usuario.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import auditar_peticao
import db
from config import ENTREGAS

SAIDA = ENTREGAS.parent / "auditorias"

# Palavras que sugerem o assunto a partir do texto da peca. E' so um chute para
# ja' deixar a opcao certa marcada no menu — quem decide e' o usuario.
PISTAS = {
    "BPC Deficiente": ["bpc", "loas", "prestacao continuada", "amparo social",
                       "pessoa com deficiencia"],
    "BPC Idoso": ["bpc idoso", "amparo ao idoso", "65 anos"],
    "Benefício por Incapacidade": ["auxilio-doenca", "auxilio doenca",
                                   "incapacidade temporaria", "restabelecimento"],
    "Aposent. Invalidez (art.42/44)": ["aposentadoria por invalidez",
                                       "incapacidade permanente"],
    "Auxílio-Acidente (Art. 86)": ["auxilio-acidente", "auxilio acidente",
                                   "sequela"],
    "Pensão por Morte": ["pensao por morte", "obito", "dependente"],
    "RMI equivalência": ["revisao da vida toda", "renda mensal inicial",
                         "rmi", "salarios de contribuicao"],
    "Rural (art.59/63)": ["segurado especial", "rural", "lavoura"],
    "Aposent. Idade Urbana": ["aposentadoria por idade", "carencia"],
}


def perguntar(titulo: str, opcoes: list[str], sugerido: int | None = None) -> int:
    """Menu numerado. Enter aceita o sugerido, quando existe."""
    print(f"\n{titulo}")
    for i, o in enumerate(opcoes, 1):
        marca = "  <- sugerido" if sugerido == i else ""
        print(f"  [{i}] {o}{marca}")
    while True:
        padrao = f" (Enter = {sugerido})" if sugerido else ""
        resp = input(f"Número{padrao}: ").strip()
        if not resp and sugerido:
            return sugerido
        if resp.isdigit() and 1 <= int(resp) <= len(opcoes):
            return int(resp)
        print("  opção inválida.")


def pedir_arquivo() -> Path:
    if len(sys.argv) > 1:
        return Path(" ".join(sys.argv[1:]).strip('"'))
    print("Arraste o arquivo da peça para esta janela e tecle Enter,")
    print("ou cole o caminho completo.")
    while True:
        bruto = input("> ").strip().strip('"')
        if bruto and Path(bruto).exists():
            return Path(bruto)
        print("  não encontrei esse arquivo.")


def main() -> None:
    print("=" * 68)
    print(" PrevIA — auditor de peça")
    print(" Aponta as objeções que a peça ainda não enfrenta.")
    print("=" * 68)

    peca = pedir_arquivo()
    if not peca.exists():
        sys.exit(f"arquivo não encontrado: {peca}")
    print(f"\nPeça: {peca.name}")

    con = db.conectar()
    # so' entram assuntos que tem checklist: sem eixo medido nao ha' o que auditar
    fichas = con.execute(
        "select f.ficha_id, f.assunto, f.n_ganha + f.n_perde, f.taxa_base "
        "from ficha f where exists (select 1 from checklist_item c "
        "where c.ficha_id = f.ficha_id) order by f.assunto").fetchall()
    if not fichas:
        sys.exit("nenhuma ficha com checklist — rode o pipeline antes.")

    try:
        texto = auditar_peticao.T.normalizar(auditar_peticao.ler_peca(peca))
    except SystemExit as e:
        sys.exit(str(e))

    sugerido = None
    melhor = 0
    for i, (_fid, assunto, _n, _t) in enumerate(fichas, 1):
        pontos = sum(1 for p in PISTAS.get(assunto, [])
                     if auditar_peticao.contem(texto, p))
        if pontos > melhor:
            melhor, sugerido = pontos, i

    escolha = perguntar(
        "Qual o assunto da peça?",
        [f"{a}  ({n} sentenças, êxito {t:.0f}%)" for _f, a, n, t in fichas],
        sugerido)
    ficha_id, assunto = fichas[escolha - 1][0], fichas[escolha - 1][1]

    magistrados = [m for (m,) in con.execute(
        "select distinct magistrado from eixo_juiz where ficha_id = ? "
        "order by magistrado", (ficha_id,))]
    magistrado = None
    if magistrados:
        opcoes = ["(ainda não sei / usar a média do assunto)"] + magistrados
        i = perguntar("Qual o juízo? O perfil muda a ordem dos alertas.",
                      opcoes, sugerido=1)
        magistrado = None if i == 1 else magistrados[i - 2]

    SAIDA.mkdir(parents=True, exist_ok=True)
    destino = SAIDA / f"{peca.stem}__{ficha_id}.md"
    print()
    faltando = auditar_peticao.executar(ficha_id, peca, magistrado, destino)

    print()
    if faltando:
        print(f"{faltando} objeção(ões) sem sinal de resposta na peça.")
    else:
        print("A peça toca em todos os eixos medidos para este assunto.")
    print(f"Relatório: {destino}")
    try:
        os.startfile(destino)     # so' existe no Windows; ignorar em outro SO
    except (AttributeError, OSError):
        pass


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\ncancelado.")
