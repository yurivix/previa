# Backend do formulário (captura de lead)

O formulário da landing já envia os campos (`nome`, `contato`, `oab`, `origem`)
por `fetch` POST em JSON. Falta só apontar para um endpoint. Editar a constante
`LEAD_ENDPOINT` no `<script>` de `site/index.html`.

Enquanto `LEAD_ENDPOINT` estiver vazio, o formulário valida e confirma, mas
**não envia** o lead — nenhum contato é perdido silenciosamente, mas nada chega.

## Opção A — Formspree (mais simples, sem servidor)

1. Crie conta em https://formspree.io e um formulário; copie a URL
   `https://formspree.io/f/XXXXXXX`.
2. Cole em `LEAD_ENDPOINT`. Os leads chegam no seu e-mail e no painel.

## Opção B — Web3Forms (sem conta, só uma access key)

1. Pegue uma access key em https://web3forms.com (grátis, por e-mail).
2. `LEAD_ENDPOINT = "https://api.web3forms.com/submit"` e adicione no corpo do
   POST o campo `access_key` (ajustar o `body` no `fetch`).

## Opção C — Serverless própria (Vercel Function)

Criar `api/lead.js` no repo (Vercel detecta a pasta `api/`), que recebe o POST e
encaminha para e-mail (Resend/SMTP) ou grava numa planilha/CRM. Dá mais controle
e evita terceiros, mas exige uma credencial de envio (chave do provedor de
e-mail) — que fica em variável de ambiente do projeto Vercel, nunca no código.

## LGPD

O honeypot (`website`) já filtra bots. Ao integrar, registre data/hora e origem
do lead e mantenha uma base legal de contato (o aviso do formulário já cobre o
consentimento para o retorno da demonstração).
