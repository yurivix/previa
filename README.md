# PrevIA — Inteligência Previdenciária

Sistema de inteligência para advocacia previdenciária, construído sobre o inteiro
teor de milhares de sentenças e laudos da Justiça Federal (Juizados Especiais
Federais). Responde, com dados, o que hoje o advogado só sabe por experiência:

- **Qual a chance de êxito** por benefício, por juízo e por perito.
- **Por que os processos são negados** (o motivo real, extraído da fundamentação).
- **Como a perícia determina o resultado** — o fator que mais decide.

## Fonte de dados (via oficial e autorizada)

- **DJEN** (comunicaapi.pje.jus.br) — lista de publicações e metadados.
- **MNI** (Modelo Nacional de Interoperabilidade do CNJ, eproc/JFES) — inteiro
  teor das sentenças e, nos processos em que o advogado atua, o laudo pericial
  completo. Conformidade LGPD embutida: laudo (dado de saúde) só onde há vínculo.

Pipeline e coletores maduros vivem no projeto Orbis (origem `jef_es`). Este repo
é o **produto PrevIA**: o site de vendas e, depois, a aplicação.

## Prova de conceito (jul/2026)

- **12.769 sentenças** dos 1º e 3º JEF de Vitória (os previdenciários), com inteiro teor.
- **12.321** contra o INSS. Busca semântica + textual funcionando.
- Extração estruturada: assunto (benefício), resultado, e perícia (CID, conclusão,
  sequela/redução — o gatilho do auxílio-acidente).

## Estrutura

- `site/` — landing page de vendas (a construir a partir do design).
- `docs/` — brief de design, proposta comercial, notas de produto.
