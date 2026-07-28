# Notas de Design — Landing Page PrevIA

> Mockup HTML self-contained em `C:\PrevIA\site\index.html`. Zero dependências
> externas (sem CDN, sem fontes remotas). Responsivo + dark mode por
> `prefers-color-scheme`. Todas as 9 seções do brief implementadas.

## Paleta (hex)

**Base — azul-marinho / petróleo profundo**
- `#071120` navy-950 (fundos mais escuros, rodapé, base do hero)
- `#0a1a2f` navy-900 (hero, faixa de prova)
- `#0f2740` navy-800 (superfície dark, topo do CTA)
- `#0e3a44` / `#125061` petróleo (gradiente da faixa de números)

**Neutros**
- Light: `#0c1826` texto · `#5a6b7d` texto secundário · `#ffffff` superfície · `#f7f9fc` fundo · `#e3e9ef` linhas
- Dark: `#eaf1f8` texto · `#0f2036` superfície · `#081422` fundo · `#1c3048` linhas

**Acento (único) — esmeralda**
- `#12b981` esmeralda (CTAs, números, destaques, "IA" do logo)
- `#0e9f6e` / `#0a7d57` tons de hover/texto sobre claro
- `#7fe9c2` / `#3fd9a3` variações claras (pontos do gráfico, badges sobre navy)

**Acento secundário — âmbar** (usado com parcimônia, só onde há tensão/alerta)
- `#f0a500` âmbar — borda-topo dos cards de "problema", recorte "330 negativas",
  pontos "improcedente" no beeswarm. Reforça o contraste procedente↔improcedente.

Contraste: texto esmeralda-600/700 sobre branco e esmeralda sobre navy passam AA;
CTA usa texto escuro (`#04231a`) sobre esmeralda para leitura forte.

## Tipografia

- **Stack de sistema/websafe** (exigência self-contained, sem fontes remotas):
  corpo em `-apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`.
- **Display** para títulos: `"Segoe UI Semibold", "SF Pro Display"` caindo para o
  mesmo stack, com `letter-spacing:-.02em` e peso 700/800 para dar personalidade
  sem serifa "cartorial".
- Títulos de seção com `clamp()` para escalar fluido entre mobile e desktop.
- Numerais grandes (contadores) no display, tamanho `clamp(2.4rem→3.4rem)`.

## Decisões de design

1. **Hero sempre escuro** (navy com glows radiais esmeralda/petróleo), em light e
   dark mode. Transmite "precisão e dado" e cria contraste imediato com o corpo
   claro. O restante da página alterna claro/escuro conforme o SO.
2. **Elemento gráfico abstrato = beeswarm SVG inline** — "distribuição de
   resultados por perito": pontos verdes (procedente) acima do eixo, pontos âmbar
   (improcedente) mais densos à direita. Materializa a mensagem-chave "a perícia
   decide" sem clip-art jurídico (nada de martelo/balança/aperto de mão).
3. **Âmbar como sinal, não decoração**: reservado para o polo "improcedente" e para
   a dor (cards de problema, recorte 330). Mantém a regra do brief de UM acento
   principal (esmeralda) e usa o segundo só para semântica de risco.
4. **Números reais em destaque** em três lugares: trust-row do hero (12.769 · 2 ·
   MNI/CNJ), source strip logo abaixo (12.769 · 12.321 · MNI/CNJ · LGPD) e a faixa
   de prova (cards 12.769 / 12.321 / 2 + recortes 330 e "2 em 3 / 67%").
5. **CTA primário repetido 4×**: nav, hero, e o bloco final "Agendar demonstração"
   com o formulário. Secundário "Ver como funciona" rola para a seção 6 (âncora).
6. **Formulário curto e sem fricção**: nome, e-mail/WhatsApp (campo único), OAB
   opcional. Só HTML (`onsubmit="return false"`) — sem backend, como pedido.
7. **Logo "PrevIA"** com "IA" em esmeralda + marca SVG (nós conectados = grafo de
   dados/decisão). Repetido no rodapé sob a marca guarda-chuva **Vix Legal**.
8. **Honestidade**: nenhuma promessa de "ganhe todas". Copy enfatiza "ferramenta de
   apoio", "não constitui garantia", disclaimer dedicado no rodapé + selo LGPD.
9. **Acessibilidade/robustez**: `aria-label`/`aria-hidden` nos SVGs decorativos,
   âncoras de navegação, foco visível nos inputs (ring esmeralda), `scroll-behavior:
   smooth`, e media queries em 960px e 640px (grids colapsam para 1 coluna, nav
   simplifica no mobile).

## Sugestões para a versão codada em produção

- **Fontes reais self-hosted**: Inter (corpo) + um display leve (ex.: Geist ou
  Space Grotesk) servidos localmente/`woff2` — o brief pede Inter/Geist; aqui usei
  system stack pela restrição de "sem fontes remotas". Ganho de personalidade nos títulos.
- **Contadores animados** (count-up ao entrar na viewport via IntersectionObserver)
  para os números da faixa de prova — reforça o "dado vivo".
- **Beeswarm alimentado por dados reais** (D3/Plot ou SVG gerado no build) a partir
  do recorte de auxílio-acidente, com tooltip por ponto (juízo/perito anonimizados).
- **Backend do formulário**: POST para CRM/planilha + honeypot anti-spam + validação
  de e-mail/telefone; evento de conversão (analytics) no submit.
- **Prova social quando existir**: depoimento de escritório piloto ou logotipo de
  parceiro; hoje omitido para não inventar.
- **SEO/meta**: Open Graph + imagem social, `lang`, dados estruturados de produto.
- **Seção de FAQ** curta (fontes, atualização, cobertura de juizados) para o público
  cético — reduz objeções antes da demo.
- **Versão app**: reaproveitar tokens CSS como design system (variáveis já nomeadas
  por papel: navy-*, emerald-*, surface-*) para transição direta ao produto.
