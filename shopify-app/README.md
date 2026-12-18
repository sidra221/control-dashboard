# PEPLO Shopify app (CLI project)

Config and theme app extension for the PEPLO public app. The Django backend
lives in the repo root; this folder only holds what `shopify app deploy` ships.

Status: scaffold only. It has NOT been run through Shopify CLI or tested on
a real store. Validate it on a development store before submitting.

## Layout

- `shopify.app.toml`: template. Replace `client_id` and the
  `peplo.example.com` URLs. Webhooks (3 privacy topics, `app/uninstalled`,
  `app_subscriptions/update`) all go to `/webhooks/shopify/app/`.
- `extensions/peplo-widget/`: theme app extension with one app embed block
  (`blocks/peplo_embed.liquid`, target `body`). It calls
  `GET /widget/shopify-key/?shop=<shop>.myshopify.com`, then injects
  `/static/apitokens/embed.js` with `data-store-key`. No secrets in the block.

## Commands

```bash
# one-time: install CLI and log in
npm install -g @shopify/cli@latest
shopify auth login

# from this folder: link to the real app (fills client_id)
cd shopify-app
shopify app config link

# preview on a development store (hot reload)
shopify app dev

# publish config (webhooks, scopes, URLs) + extension as a new version
shopify app deploy
```

## Activation

Embeds are off after install. The merchant turns on "PEPLO AI Assistant" in
Online Store > Themes > Customize > App embeds, or use this deep link
(`handle` = block file name `peplo_embed`, `api_key` = the client_id):

`https://<shop>.myshopify.com/admin/themes/current/editor?context=apps&activateAppId=<client_id>/peplo_embed`

Community reports say `/current` sometimes opens an unpublished theme; use
the numeric theme ID if that happens.

## Not verified

See "Not verified" in docs/SHOPIFY_LAUNCH_PLAN.md section 5.
