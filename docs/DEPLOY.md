# Deploy do PrevIA (landing)

A landing é estática (`site/index.html`). O `vercel.json` na raiz já aponta o
`outputDirectory` para `site/`. O deploy exige login na sua conta — por isso o
comando final é você quem roda.

## Vercel (recomendado — mesma stack do Vigente)

Na raiz do repo (`C:\PrevIA`):

```bash
npx vercel login      # abre o navegador / e-mail; faça o login uma vez
npx vercel --prod     # publica; confirme o nome do projeto (ex.: previa)
```

Isso devolve a URL de produção (ex.: `previa.vercel.app`). Para domínio próprio
(ex.: `previa.iglezias.adv.br`), adicione em Project → Settings → Domains.

## Alternativa — tunnel Cloudflare (infra que você já usa no Orbis)

Servir `site/` localmente e expor por um hostname novo do named tunnel:

```bash
python -m http.server 8790 --directory C:\PrevIA\site
# + adicionar um ingress 'previa' -> http://localhost:8790 no ~/.cloudflared/config.yml
```

## Backend do formulário

Ver `docs/FORM_BACKEND.md`. Sem endpoint configurado, o formulário valida e
mostra a confirmação, mas **não envia** o lead a lugar nenhum.
