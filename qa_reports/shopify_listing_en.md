# PEPLO - Shopify App Store listing content (English)

Draft prepared 2026-12-24 from repo facts only. Items marked TODO are unknown or need an owner decision. Shopify listing rules checked: https://shopify.dev/docs/apps/launch/shopify-app-store/app-store-requirements (no unsubstantiated claims 4.3.3; subtitle is a concise phrase without keywords 4.4.1; details must explain features 4.4.2; no pricing in images 4.2.2; state whether the Online Store channel is required 4.3.1). Character limits below follow the repo's `docs/SHOPIFY_LAUNCH_PLAN.md` (intro 100, details 500, feature 80); confirm against the live form.

## App name
PEPLO

## Tagline / subtitle (max 62 characters)
`AI shopping assistant with virtual try-on for your store`
(56 characters)

## App introduction (max 100 characters)
`AI assistant that recommends your products and lets shoppers try clothes on virtually.`
(86 characters)

## Feature bullets (max 80 characters each)
1. `Recommends products from your own catalogue only` (49)
2. `Virtual try-on: shoppers see an item on their own photo` (55)
3. `Offers only the discount codes you create` (41)

## App details / description (max 500 characters)
`PEPLO chats with your shoppers in Arabic or English, asks about occasion, colour, size and budget, and recommends real products from your catalogue. Shoppers can upload a photo to see a clothing item on themselves before buying. The assistant offers only discount codes you create. A merchant dashboard shows conversations, recommended products, try-on usage and your plan credits. Requires the Online Store channel.`

(about 410 characters; recount in the form)

### Extended description (for the website / help page; not for the 500-character field)
PEPLO adds an AI shopping assistant to your Online Store through a theme app embed. It reads your product catalogue (titles, descriptions, images, prices, availability, variants) and your store policies so its answers match your shop. Product changes sync automatically through webhooks.

What shoppers get:
- A chat launcher on the storefront. They describe what they want and receive product cards that link to your product pages.
- A virtual try-on for clothing: the shopper uploads a photo and sees the product on themselves.

What you control:
- Discount codes: the assistant can only offer codes that you created in PEPLO. It does not invent offers.
- Credits: each plan includes monthly try-on images and chat conversations.
- Reports: the PEPLO dashboard lists conversations and the products recommended, and links conversations to orders placed after a chat when the order carries the assistant's cart attribute.

Languages: Arabic and English (TODO: confirm full storefront widget language list before publishing).
Online Store channel: required (the widget is added as an app embed in the theme editor).

Note: do not publish claims about sales uplift or conversion; none are measured in the repo.

## Pricing description (enter only in the Pricing section, not in the description or images)
Plans are billed monthly in USD through Shopify (managed app pricing; Shopify only accepts USD). Plan names must match exactly: Free, Starter, Growth, Pro.

| Plan | Price / month (USD, approved Dec 2026) | Try-on images / month | Chat conversations / month |
| --- | --- | --- | --- |
| Free | $0 | 10 | 100 |
| Starter | $14.99 | 100 | 1,000 |
| Growth | $24.99 | 300 | 3,000 |
| Pro | $64.99 | 1,000 | 10,000 |

Limits confirmed in `config/settings.py` (`SHOPIFY_PLAN_QUOTAS`, `SHOPIFY_PLAN_CHAT_QUOTAS`) and `docs/PRICING.md`. A chat conversation is one widget session and is counted when it starts; the monthly window rolls from the period start.

The Saudi riyal prices (Starter 55 SAR, Growth 95 SAR, Pro 245 SAR per month) are the proposed prices for Zid/Salla (`docs/MANAGEMENT_DECISIONS.md` item 5, still a proposal). They cannot be used in Shopify managed pricing, which accepts USD only. TODO owner: confirm the USD prices above are final for Shopify.
Do not mention paid extra images: the extra-image purchase (priced in `docs/PRICING.md`) is not built; at the limit the quota is a hard cap.
Free trial: none configured (TODO owner: decide).

## Support and legal
- Support email: support@peplo-ai.com
- Privacy policy URL: https://peplo-ai.com/privacy/
- Terms of service URL: https://peplo-ai.com/terms/
- Emergency developer contact (Partner Dashboard, not public): TODO owner (name, email, phone)
- Support/FAQ page URL: TODO (no help page found in the repo)
- Demo store URL: TODO (development store to be created after the Partner account exists)
- Category: TODO (check the current Shopify category names in the form; repo suggests AI / customer support)
- Company legal name: TODO (`TERMS_COMPANY_NAME_EN` is an env var, value not in repo)

## Review instructions for Shopify reviewers (paste into "Testing instructions")

```
PEPLO is a standalone app (embedded = false). Installing it does not render UI inside the Shopify admin iframe; the App URL validates Shopify's HMAC-signed launch parameters, then opens the merchant's PEPLO dashboard at peplo-ai.com in the full browser window. The shopper-facing assistant lives in the storefront through a theme app embed (no ScriptTag). Mandatory privacy webhooks, app/uninstalled and app_subscriptions/update all go to https://peplo-ai.com/webhooks/shopify/app/ (HMAC verified, 401 on a bad signature).

Test store: <TODO dev store URL>. Storefront password if any: <TODO>.

1. Install PEPLO from the listing (or the test link) on the test store and approve the permissions (read products, read orders, read legal policies). OAuth runs first on install and on reinstall.
2. You are redirected to the PEPLO dashboard. Sign in with the review account:
   Dashboard login: <TODO phone/username>  Password: <TODO> (a pre-verified account; no one-time code is needed).
   [TODO owner: this account must be created and verified by staff, see shopify_readiness.md G-3. Do not use the normal sign-up, it sends a WhatsApp code.]
3. Wait about a minute for the first catalogue sync (products appear in the dashboard Catalog).
4. Enable the widget: Online Store > Themes > Customize > App embeds > turn on "PEPLO AI Assistant" > Save.
5. Open the storefront. Click the assistant launcher in the corner and ask, for example, "Show me a red dress under 500". Product cards from the store catalogue are shown.
6. Virtual try-on: open a clothing product page, use the try-on action, upload any portrait photo (use a non-sensitive sample image) and view the result. (TODO: confirm the exact try-on button label and that the test store catalogue contains clothing.)
7. Plans: choose or change a plan from the Shopify plan selection page (managed pricing; use the development store, no real charge). The dashboard shows the credits of the active plan. (TODO: confirm once managed pricing is configured.)
8. Uninstall the app from Apps in the admin; the widget stops working. Reinstall: OAuth runs again. Store data is deleted when Shopify sends shop/redact.

Privacy: shoppers are not identified by name, email or phone; chats are tied to an anonymous session id. Try-on photos are sent to a third-party image-generation provider as described in https://peplo-ai.com/privacy/.
Review questions: support@peplo-ai.com
```

## Screenshots needed (1600 x 900 px, 3 to 6 images, unique, real UI only, no pricing text, no browser chrome or desktop background, no Shopify trademarks)

Existing files in `landing_plan/assets/listing/` (`shot-shopify-1..5.png`) are MOCKUPS built from HTML re-creations, so they should be replaced by real captures from the development store. Alt text is needed for each.

| # | What it should show | Alt text (draft) | Notes |
| --- | --- | --- | --- |
| 1 | Product page with the virtual try-on result: shopper photo next to the product worn | Virtual try-on showing a clothing item on a shopper's photo | Use a stock or team-member photo with permission |
| 2 | Storefront with the chat open: the assistant recommends two product cards for a request with a budget | AI assistant recommending products from the store catalogue | Real widget, real theme |
| 3 | Merchant dashboard overview with conversation and try-on statistics (use test data, not zeros if possible) | Merchant dashboard with conversations and try-on statistics | Mockup shows empty state; seed demo data on the dev store |
| 4 | Dashboard catalogue or conversations list showing which products were recommended | Conversations list with recommended products | TODO: confirm the page name in the portal |
| 5 | Theme editor App embeds panel with "PEPLO AI Assistant" toggled on | Enabling the PEPLO app embed in the theme editor | Real Shopify admin UI; avoid showing the Shopify logo prominently |
| 6 (optional) | Discount code settings page (codes the assistant may offer) | Managing the discount codes the assistant can offer | Only if shown without prices in the image |

Do not include the plans/pricing screenshot in the listing images (`shot-shopify-4.png` shows prices; rule 4.2.2 forbids pricing in images).

Other assets:
- App icon 1200 x 1200 px: `landing_plan/assets/listing/icon-1200.png` (exists; check it carries no text about pricing and no Shopify trademark).
- Screencast (English or English subtitles): install with permission screen, dashboard, enabling the embed, chat and try-on on the storefront, plan change, uninstall and reinstall (script in `docs/SHOPIFY_PUBLISH_SHEET.md`, section 4).
