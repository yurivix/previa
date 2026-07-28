# Brief de Design — Landing Page do PrevIA

> Handoff para o design. Objetivo: uma landing page de vendas que converta
> advogados previdenciaristas em leads (agendar demonstração). Depois do design,
> a codificação (HTML/CSS ou React) é feita separadamente.

## 1. O produto, em uma frase

**PrevIA** — inteligência previdenciária que diz, com dados reais da Justiça
Federal, a chance de êxito de uma ação antes de ajuizar ou recorrer.

## 2. Público-alvo

Advogado(a) previdenciarista (autônomo ou escritório pequeno/médio) que atua em
ações contra o INSS nos Juizados Especiais Federais. Dor: decide "no escuro",
sem base consolidada de como o juízo local vem decidindo. Sofisticado o bastante
para valorizar dado, cético a promessas vazias — precisa ver prova.

## 3. Proposta de valor (mensagens-chave)

- **Saiba o resultado antes do juiz.** Chance de êxito por benefício, por juízo e por perito.
- **A perícia decide — conheça o perito antes da audiência.** 2 em cada 3 negativas de
  auxílio-acidente vêm do laudo (sem sequela / sem redução de capacidade).
- **Precedentes locais na hora certa.** Sentenças do próprio juizado, na exata matéria,
  por busca em linguagem natural.
- **Dado de fonte oficial.** Coletado por via autorizada (MNI/CNJ), com conformidade LGPD.

## 4. Prova (usar números reais, dão credibilidade)

- **12.769** sentenças com inteiro teor · **12.321** contra o INSS · **2** juizados previdenciários.
- Recortes que impressionam:
  - Auxílio-acidente: **330 negativas** — 67% por perícia (sem sequela ou sequela sem redução).
  - Motivo nº 1 das improcedências no geral: **perícia sem incapacidade**.

## 5. Estrutura da página (seções, em ordem)

1. **Hero** — headline forte + subhead + CTA primário ("Agendar demonstração").
   Fundo sóbrio; se possível, um visual sutil de "dados/decisão" (não clip-art jurídico batido).
2. **O problema** — 3 bullets curtos: você decide sem saber como o juízo decide; a perícia
   define e você não conhece o perito; precedentes de 1º grau não existem em base pública.
3. **A solução / o que o PrevIA faz** — 3–4 cards: Busca semântica de sentenças · Jurimetria
   por benefício/juízo/perito · Análise da perícia (CID, conclusão, sequela) · Motivo das negativas.
4. **Prova / números** — faixa com os números acima em destaque (contadores).
5. **Casos de uso** — 4 itens com ícone: viabilidade pré-ajuizamento · estratégia pericial ·
   precedentes para a petição · base para recurso (quando o juiz decide contra o laudo).
6. **Como funciona** — 3 passos: (1) você consulta por tema/benefício; (2) PrevIA cruza
   milhares de decisões; (3) você recebe o panorama e os precedentes.
7. **Confiança** — fonte oficial (MNI/CNJ) + LGPD (dado sensível só onde há vínculo) + atualização contínua.
8. **CTA final** — repetir "Agendar demonstração" + campo de e-mail/WhatsApp.
9. **Rodapé** — marca Vix Legal, contato, aviso de que é ferramenta de apoio (não substitui análise jurídica).

## 6. Direção visual

- **Tom:** confiável, técnico, moderno. "Legal-tech" sério — nem escritório antigo (balança,
  martelo), nem startup colorida demais. Transmitir *precisão e dado*.
- **Paleta:** base azul-marinho/petróleo profundo + neutros (branco/cinza) + **um** acento
  (verde-esmeralda ou âmbar) para CTAs e números. Bom contraste, acessível.
- **Tipografia:** sans-serif limpa para texto (Inter/Geist); um display com leve personalidade
  para títulos. Nada de serifa "cartorial".
- **Componentes:** cards com bordas suaves, sombras discretas; números grandes; um gráfico/beeswarm
  simbólico (ex.: distribuição de resultados) como elemento visual — sugestão, não obrigatório.
- **Responsivo** e leve. Dark mode desejável.
- **Logo/nome:** "PrevIA" — destacar o "IA". Marca guarda-chuva: Vix Legal.

## 7. CTA e conversão

- CTA primário único e repetido: **Agendar demonstração** (a demo ao vivo é a arma — a busca
  real sobre as 12,7 mil sentenças). Secundário: "Ver como funciona" (rola para a seção 6).
- Formulário curto: nome, e-mail/WhatsApp, OAB (opcional). Nada de fricção.

## 8. O que NÃO fazer

- Não prometer "ganhe todas as causas" nem números de sucesso irreais.
- Não usar imagens genéricas de martelo/balança/aperto de mão.
- Não expor dado pessoal de partes reais (os números são agregados/anonimizados).

## 9. Entregável esperado do design

Mockup da landing (desktop + mobile), paleta e tipografia definidas, e os textos
finais de cada seção. Em seguida, a codificação (site estático primeiro; app depois).
