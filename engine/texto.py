# -*- coding: utf-8 -*-
"""Preparo de texto compartilhado pelos estagios de linguagem.

Uma sentenca tem duas partes com naturezas diferentes:
  fundamentacao -> por que; e' onde a peticao pode interferir.
  dispositivo   -> o que foi decidido; so existe DEPOIS. Analisar termo daqui
                   produz "vazamento" (DCB, implantacao, juros aparecem em 60%
                   das procedentes e 0% das improcedentes por definicao).
"""
from __future__ import annotations

import html
import re
import unicodedata

RODAPE = re.compile(r"documento eletr[oô]nico assinado por.*", re.I | re.S)
CABECALHO = re.compile(r"^.*?SENTEN[CÇ]A\s", re.I | re.S)

# Onde acaba o "por que" e comeca o "o que foi decidido". No JEF/ES o template
# mais comum nem usa "ante o exposto": abre um titulo "Dispositivo" e emenda
# "Julgo PARCIALMENTE PROCEDENTE". Sem cobrir essa forma, todo o dispositivo
# vazava para dentro da fundamentacao.
CORTE_DISPOSITIVO = re.compile(
    r"(por tais raz[oõ]es|ante o exposto|isso posto|isto posto|"
    r"diante do exposto|pelo exposto|em face do exposto|"
    r"dispositivo\s*[:.\-]*\s*(?=julgo|condeno|acolho|rejeito|extingo|"
    r"defiro|indefiro)|"
    r"julgo\s+(parcial(mente)?\s+)?(im)?proced|"
    r"julgo\s+extint|julgo\s+parcialmente|condeno\s+o\s+inss|homologo)", re.I)

# Termos que so podem existir depois de decidido. Marcados como vazamento
# no relatorio em vez de apagados — o advogado precisa saber que existem
# e que sao inuteis para a peticao.
VAZAMENTO = {
    "dcb", "dib", "implantacao", "implantação", "juros", "multa", "ceab",
    "honorarios", "honorários", "rmi", "atrasados", "prazo", "cumprimento",
    "arbitro", "deverá", "devera", "condeno", "custas", "sucumbencia",
    "sucumbência", "correção", "correcao", "expeça", "expeca", "rpv",
    "precatorio", "precatório", "tutela antecipada", "intime-se",
}

STOP = set("""a o e de da do das dos em no na nos nas um uma uns umas por para com sem sob sobre
que se ao aos as à às pelo pela pelos pelas ou nem mas como quando onde qual quais cujo cuja
ser sao são é foi era sera será seja sendo ter tem tinha havia ha há entre apos após ainda
tambem também assim porem porém portanto pois logo entao então mesmo mesma outro outra outros outras
todo toda todos todas cada qualquer nao não sim ja já so só apenas mais menos muito pouco
seu sua seus suas dele dela deles delas este esta estes estas esse essa esses essas aquele aquela
isso isto aquilo lhe lhes me te nos vos eu ele ela eles elas voce você
art artigo lei n nº inciso paragrafo parágrafo caput cf stj stf trf turma recursal
parte autora autor re reu réu processo acao ação juizo juízo juiz federal sentenca sentença
fls fl id evento seq pag pagina página vol
inss instituto nacional seguro social sr sra dr dra""".split())

TOKEN = re.compile(r"[a-záàâãéêíóôõúüç]{3,}", re.I)
NUMERO = re.compile(r"\d[\d./,-]*")
ESPACO = re.compile(r"\s+")


# Frase que so faz sentido depois de concedido o beneficio: parametros de
# implantacao, correcao, multa. Aparecem antes do "julgo procedente" no
# template do JEF, entao o corte do dispositivo sozinho nao as elimina.
FRASE_VAZAMENTO = re.compile(
    r"(implantar|implanta[çc][ãa]o|ceab|multa|juros de mora|corre[çc][ãa]o "
    r"monet[áa]ria|manual de c[áa]lculos|dcb|prorroga[çc][ãa]o do benef[íi]cio|"
    r"efeito devolutivo|atrasados|rpv|honor[áa]rios)", re.I)


def frase_eh_vazamento(frase: str) -> bool:
    return bool(FRASE_VAZAMENTO.search(frase))


def cobertura_corte(textos) -> float:
    """% de documentos em que o dispositivo foi localizado. Abaixo de ~90% os
    termos do lado vencedor ficam contaminados por vazamento."""
    total = achados = 0
    for t in textos:
        total += 1
        achados += bool(partes(t)[1])
    return 100.0 * achados / max(total, 1)


def partes(texto: str) -> tuple[str, str]:
    """(fundamentacao, dispositivo)."""
    t = html.unescape(texto or "")
    t = RODAPE.sub("", t)
    t = CABECALHO.sub("", t, count=1)
    m = CORTE_DISPOSITIVO.search(t)
    return (t[: m.start()], t[m.start():]) if m else (t, "")


def ngramas(texto: str, n_max: int = 3) -> list[str]:
    toks = [w.lower() for w in TOKEN.findall(texto)]
    saida: list[str] = []
    for i, w in enumerate(toks):
        if w not in STOP:
            saida.append(w)
        for n in (2, 3):
            if n > n_max or i + n > len(toks):
                continue
            gram = toks[i:i + n]
            if gram[0] in STOP or gram[-1] in STOP:
                continue
            saida.append(" ".join(gram))
    return saida


def eh_vazamento(termo: str) -> bool:
    return any(p in VAZAMENTO for p in termo.split())


def frases(texto: str, min_chars: int = 60, max_chars: int = 400) -> list[str]:
    """Quebra em frases utilizaveis como 'paragrafo-padrao'."""
    bruto = re.split(r"(?<=[.;:!?])\s+", ESPACO.sub(" ", texto or "").strip())
    return [f.strip() for f in bruto if min_chars <= len(f.strip()) <= max_chars]


def normalizar(s: str) -> str:
    """Minusculas, sem acento, pontuacao virando espaco. Casa o texto da
    sentenca com os padroes da base de respostas."""
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return ESPACO.sub(" ", s).strip()


def assinatura(frase: str) -> str:
    """Forma canonica de uma frase, para contar repeticao de boilerplate.

    Remove numeros, acentos e caixa: 'com 33 anos' e 'com 47 anos' viram a
    mesma assinatura, senao cada sentenca pareceria unica.
    """
    s = unicodedata.normalize("NFKD", frase.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = NUMERO.sub("#", s)
    s = re.sub(r"[^a-z#\s]", " ", s)
    return ESPACO.sub(" ", s).strip()
