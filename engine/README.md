# PrevIA — engine das fichas de assunto

Gera, a partir das sentenças já coletadas, a **ficha de assunto**: taxa-base de
êxito, o que de fato decide o caso e os parágrafos prontos que o juízo usa para
negar — para que a petição responda a objeção antes de ela ser escrita.

## Por que estágios autônomos (e não microserviços)

A análise é batch: roda uma vez por semana sobre uma base local, sem tráfego.
Cinco processos HTTP com porta, túnel e monitoramento custariam operação sem
entregar nada. O que se quer — rodar, refazer e depurar cada parte isolada — se
obtém com **estágios independentes**: cada um é uma CLI, lê e escreve num
contrato em banco e não importa nenhum outro estágio. Trocar o algoritmo de
termos não toca em taxas; recalcular padrões não recoleta a coorte.

| estágio | arquivo | lê | escreve |
|---|---|---|---|
| 1. coorte | `coorte.py` | origem | `ficha`, `coorte` |
| 2. termos | `termos.py` | `coorte` + texto | `termo` |
| 3. parágrafos-padrão | `padroes.py` | `coorte` + texto | `padrao` |
| 4. taxas | `taxas.py` | `coorte` + fatores | `taxa`, `alerta` |
| 4b. auditoria | `auditoria.py` | `coorte` + texto | — (saída para humano) |
| 5. ficha | `ficha.py` | tudo acima | `.md` em `O:\entregas\previa\fichas` |

`pipeline.py` só encadeia os seis primeiros; `excel.py` roda à parte (ou junto, com `--excel`).

## Onde ficam os dados

Nada mora dentro do projeto (regra Vix: dados ≠ código).

- entrada: `%ORBIS_BASES_DIR%\sqlite\<origem>.db` (hoje `jef_es`)
- derivados: `%ORBIS_BASES_DIR%\sqlite\previa_analytics.db` — **não** é origem de
  jurisprudência, não entra em `ORIGENS_DISPONIVEIS` do Orbis
- fichas: `O:\entregas\previa\fichas\*.md`

## Uso

```
python coorte.py --listar
python pipeline.py --assunto "BPC Deficiente"
python pipeline.py --todos --minimo 300
python auditoria.py --ficha jef_es__bpc-deficiente --fator conclusao_laudo \
                    --valor "sem incapacidade" --rotulo ganha -n 5
```

Só stdlib: não precisa de venv nem de instalação.

## Outra origem

Copiar `origens/jef_es.py` e implementar `conectar`, `assuntos`, `coorte`,
`textos`, `registros`, `valor_fator` + as constantes `GANHA`, `PERDE`,
`FATORES`. Nenhum estágio muda.

## Duas armadilhas que o engine trata explicitamente

**Vazamento.** DCB, implantação, juros e multa aparecem em ~50% das sentenças
procedentes e ~0% das improcedentes — não porque ganham a causa, mas porque só
existem depois de concedido o benefício. Os estágios cortam o dispositivo e
marcam o que sobra (`termo.vazamento`, `padrao.vazamento`). Encher a petição
desses termos não move nada; é o erro que a leitura ingênua de "palavras-chave
vencedoras" produz.

**Célula degenerada.** Valor de campo com 100% ou 0% de êxito e amostra grande
quase nunca é achado jurídico: é campo mal extraído correlacionado com o
resultado. `taxas.py` levanta alerta e `ficha.py` remove da tabela. Foi assim
que apareceu `sexo_autor='D'` (381 linhas em `analise`, sem idade, quase todas
procedentes) — defeito do coletor de perfil, não efeito.

## O auditor de peça não usa LLM — de propósito

Ele procura **sinais de resposta** curados por eixo ("assistente técnico",
"estudo social", "CadÚnico") e diz exatamente o que procurou. Achar um sinal
significa que a peça *toca* no ponto, não que o enfrentou bem; não achar é
convite a conferir, não acusação de erro. A escolha é deliberada: o advogado
precisa poder auditar por que o relatório disse o que disse, e uma lista de
termos é verificável — um modelo, não.

O casamento é por fronteira de palavra, não substring. No primeiro teste
`art 20` casou com "art. 203 da Constituição" e declarou coberto justamente o
eixo que a peça ignorava — o pior erro possível aqui.

## Limite honesto

A ficha descreve o que foi decidido, não o que deve ser. É amostra
observacional: diferença entre magistrados pode refletir a distribuição dos
casos que lhes cabem. Serve para preparar prova e antecipar objeção — não para
prometer resultado a cliente.
