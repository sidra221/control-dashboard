# PEPLO - Shopify App Store readiness gap report

Date: 2026-12-24. Read-only audit of the working tree on `feature/landing-page` (no code changed, nothing deployed or submitted).
Scope: `apitokens/shopify_views.py`, `apitokens/shopify_webhooks.py`, `apitokens/services/shopify.py`, `config/urls.py`, `config/settings.py`, `shopify-app/`, `docs/SHOPIFY_*.md`, tests `test_shopify_oauth.py`, `test_shopify_webhooks_app.py`, `test_widget_shopify_key.py`.
Nothing was run against a real Shopify store. All findings come from reading code and Shopify docs.

Shopify docs consulted (fetched 2026-12-24):
- App Store requirements: https://shopify.dev/docs/apps/launch/shopify-app-store/app-store-requirements
- Protected customer data: https://shopify.dev/docs/apps/launch/protected-customer-data
- Managed app pricing: https://shopify.dev/docs/apps/launch/billing/managed-pricing
- API versioning: https://shopify.dev/docs/api/usage/versioning
- Privacy law compliance webhooks (cited by repo docs; not re-fetched): https://shopify.dev/docs/apps/build/privacy-law-compliance
- Session tokens / embedded assessment already summarised in `docs/SHOPIFY_EMBEDDED_ASSESSMENT.md`.

## 1. What exists (verified in code)

| Area | State | Where |
| --- | --- | --- |
| Install / launch | App URL `/shopify/app/` (alias `/shopify/install/`) verifies shop domain regex (`*.myshopify.com`) and the query HMAC (hex SHA-256, sorted params, constant-time compare, timestamp max age 1 h). Installed shop goes to portal; otherwise redirected to Shopify authorize URL with random `state` kept in the session. | `shopify_views.launch`, `services/shopify.verify_query_hmac`, `is_valid_shop_domain` |
| OAuth callback | Re-verifies HMAC, checks `state` (compare_digest) and shop match, exchanges code with `expiring=1`, fetches shop info, creates/updates merchant and connection, starts background initial sync (webhook registration + catalog). Reinstall re-activates the connection. | `shopify_views.callback`, `services/shopify.complete_installation` |
| Expiring tokens | Access token (1 h) and refresh token stored; refresh is done under `select_for_update` so concurrent refreshes do not clobber the rotating refresh token. | `services/shopify._get_public_app_token` |
| App-level webhook | Single endpoint `/webhooks/shopify/app/`, dispatching on `X-Shopify-Topic`. | `shopify_webhooks.app_webhook` |
| HMAC on webhooks | base64 HMAC-SHA256 of raw body with `SHOPIFY_API_SECRET`, constant-time compare, empty secret or empty header = reject, non-ASCII header does not raise. Wrong HMAC returns 401. Missing secret returns 503. | `services/shopify.verify_webhook_hmac` |
| Status codes | 401 bad HMAC; 400 invalid JSON, non-object JSON, or invalid shop domain; 200 on success and on duplicate delivery (dedup on `X-Shopify-Webhook-Id`, 24 h, key removed again if handling raises so Shopify retry is reprocessed); unhandled exception gives a 500 (Shopify retries). Unknown topics are logged and return 200. | same |
| `customers/data_request` | Counts conversations linked to `orders_requested` and logs a WARNING; returns 200. No delivery to the merchant is automated (manual by support). | `handle_data_request` |
| `customers/redact` | Clears messages, recommended/acted SKUs, discount code and cart id of conversations linked to `orders_to_redact`, and clears `shopper_id` and `ip_hash` on try-on events of the same sessions. Order id/total kept (anonymous stats). | `handle_customer_redact` |
| `shop/redact` | Deletes subscription row and the merchant (cascade) unless merchant has another platform connection (then only deletes the Shopify connection). Skips if the shop has reinstalled (active connection). | `handle_shop_redact` |
| `app/uninstalled` | Marks connection inactive, wipes tokens, sets `uninstalled_at`, deactivates merchant (widget key endpoint then returns 404). | `deactivate` |
| `app_subscriptions/update` | Stores status/plan name, maps plan name to image and chat quota (Free 10/100, Starter 100/1000, Growth 300/3000, Pro 1000/10000); ended subscription falls back to Free quota; ignores late cancel of an old subscription after upgrade. | `record_subscription_event`, `apply_subscription`, `settings.SHOPIFY_PLAN_*` |
| Product/order webhooks | Per-shop webhooks (products create/update/delete, orders/create) registered at runtime by GraphQL, URL contains the merchant token, HMAC-checked. | `shopify_webhooks.product_webhook`, `register_webhooks` |
| GraphQL Admin API | All Admin calls use GraphQL (meets 2.2.4). Code `API_VERSION = "2026-07"`. | `services/shopify.py` |
| Scopes | `read_products,read_orders,read_legal_policies` (env `SHOPIFY_SCOPES`, mirrored in toml). | `settings.py`, `shopify-app/shopify.app.toml` |
| Theme app extension | App embed block `PEPLO AI Assistant` (target `body`) fetching `/widget/shopify-key/?shop=` then injecting `embed.js`. Not ScriptTag. Scaffold only, never run through the CLI. | `shopify-app/extensions/peplo-widget/` |
| CLI config | `shopify.app.toml` with `embedded = false`, redirect URL, `compliance_topics` for the 3 privacy topics, `app/uninstalled`, `app_subscriptions/update` to one URI. `client_id` is still the placeholder. | `shopify-app/shopify.app.toml` |
| Policies | `/privacy/` and `/terms/` exist and mention Shopify, store-data deletion, 30-day completion. | `templates/apitokens/privacy.html` |
| Tests | Unit tests exist for OAuth and app webhooks. Not re-run in this audit. | `test_shopify_oauth.py`, `test_shopify_webhooks_app.py` |

Overall: the three mandatory compliance webhooks exist, are HMAC-verified and return Shopify-expected codes. The backend for install/uninstall/token handling is largely complete. The remaining gaps are mostly billing correctness, review-account access, protected customer data, embedded-experience risk and listing/human tasks.

## 2. Gaps, in priority order

### P0 - likely to cause rejection or break paying merchants

**G-1. Billing: plan state depends only on the webhook; no plan selection redirect.**
Managed App Pricing (the repo's chosen model) docs say: plans are defined in the Partner Dashboard, the app must NOT create charges in code, the canonical check is the Partner API `activeSubscription(appId, shopId)`, and the app should NOT gate on the `APP_SUBSCRIPTIONS_UPDATE` webhook (treat it only as a signal to re-query), re-querying on app open and after `currentBillingCycle.endTime`. Merchants without an active subscription should be redirected to `https://admin.shopify.com/store/<handle>/charges/<app_handle>/pricing_plans`. Requirements 1.2.2/1.2.3 also demand correct accept/decline handling, re-approval after reinstall, and upgrade/downgrade without contacting support.
Today: `record_subscription_event` trusts the webhook payload; there is no Partner API client, no re-query, and no link to the pricing page anywhere in the portal.
Suggested changes:
- `services/shopify.py`: add `fetch_active_subscription(shop_domain)` using the Partner API (needs a Partner API token in env, e.g. `SHOPIFY_PARTNER_API_TOKEN`, `SHOPIFY_PARTNER_ORG_ID`, `SHOPIFY_APP_ID`); call it from `launch`/`callback`/`portal_entry` and from `record_subscription_event` (webhook becomes a trigger, not the source of truth). Verify the API surface on shopify.dev first; the report only confirms the docs page, not a tested call.
- `shopify_views.portal_entry` (or portal home): show a "Change plan" link to the managed pricing URL; on reinstall with no active paid plan keep Free quotas (already the behaviour of `apply_subscription`).
- Add a periodic management command (e.g. `refresh_shopify_subscriptions`) to re-query after billing cycle end.
- Decision needed from owner: confirm Managed App Pricing vs Billing API (see section 4).

**G-2. Currency: Shopify plans are USD only.**
Managed pricing allows USD prices only (converted for merchants). Approved Shopify prices in the repo are USD (Free 0, Starter 14.99, Growth 24.99, Pro 64.99). The SAR amounts (55/95/245) are only a proposal for Zid/Salla (`docs/MANAGEMENT_DECISIONS.md` item 5). Do not put SAR on the Shopify listing. Plan names in the Partner Dashboard must match exactly: `Free`, `Starter`, `Growth`, `Pro` (code maps by name; any rename silently falls back to default 10/100 quota).

**G-3. Reviewers cannot log in to the merchant portal without a WhatsApp OTP.**
Requirements 4.5.4 and 4.5.5 require working test credentials that do not need external authentication (no OTP/2FA/SSO) and keep working after publication. The portal flow (`portal_auth.enter` / `register` / `login` / `portal_otp`) creates an unverified account and sends a WhatsApp OTP; all portal pages redirect to `portal:verify` until verified.
Suggested changes:
- Preferred: create a dedicated review merchant account on production with `phone_verified=True` set by staff (admin) and a static password, tied to a review dev store; give credentials only in the Partner Dashboard test-instructions field (not in the repo).
- Optional hardening: a documented staff action or management command `create_review_account`, so that the account can be recreated; do not add a global OTP bypass.
- Also consider whether the first-time install can proceed to the dashboard without a phone/OTP step (see G-6).

> Update 2026-12-25: `create_review_account` management command added (staff usage).
> - Run on the server by staff only: `python manage.py create_review_account --confirm --shop <review-dev>.myshopify.com` (optional `--phone +9665...`, default `+966500000042`; that number never receives an OTP).
> - Without `--confirm` it refuses. `--shop` must match an existing `ShopifyConnection` (the dev store must be installed first); without it a pending account with no store is created.
> - It creates or resets ONE account: `phone_verified=True`, active, unlocked, random 24-char password printed once to stdout (only the hash is stored). Re-running rotates the password. Copy it straight into the Partner Dashboard test-instructions field; never into the repo, tickets or logs.
> - It refuses if the store already has a different portal account. No global OTP bypass: all other accounts still require WhatsApp verification. The reviewer still has to accept the terms page on first login.
> - Re-run after publication if the password is lost; remember that rotating it invalidates the credentials given to Shopify (requirement 4.5.5), so update the listing instructions at the same time.

**G-4. Protected customer data access is not declared.**
The app subscribes to `orders/create` and requests `read_orders`. Per the protected customer data page, public apps need to request access in the Dev Dashboard and, for level 1 or 2 fields, meet the listed requirements (minimum data, merchant-facing privacy agreement, retention, encryption at rest and in transit; level 2 adds backups encryption, test/prod separation, staff access limits, access log, incident response). Unapproved fields are redacted in responses and webhooks. The code only reads `id`, `total_price`, `currency`, `note_attributes` from orders (level 0/1 style), so it should work with the minimal request.
Suggested: in the Dev Dashboard, complete the Protected customer data request (declare reason: order attribution; do NOT request name/email/phone/address) and answer the data protection questions truthfully. Check that the privacy page covers the required statements (retention periods, encryption). Review whether `read_orders` is really needed (the code treats it as optional, see `register_webhooks`); dropping it (and `orders/create`) would remove this whole review area but loses order attribution. Owner decision.

### P1 - high risk of review friction

**G-5. Embedded/App Bridge experience (`embedded = false`).**
Requirement 2.2 / 2.2.2 reads as "embedded-first"; no official text allows or forbids non-embedded apps in the store (see `docs/SHOPIFY_EMBEDDED_ASSESSMENT.md`). Current choice is `embedded = false`, with the portal opened full page. Risk: reviewer feedback and an extra review round. Mitigations: explain in the review instructions (done in `shopify_listing_en.md`), ask Partner Support before submitting, keep a plan B (small embedded shell: App Bridge as first script, ID-token verification, token exchange; roughly 3-5 days estimated by the repo docs). Do not flip the flag alone.

**G-6. Merchant identity after install is a separate PEPLO login.**
After OAuth the merchant is sent to `portal:enter` (create a phone+password account, then OTP verify on WhatsApp) or `portal:login`. Requirement 2.3.3 only needs a redirect to the app UI after permission approval, so this is allowed, but a store without a phone that can receive WhatsApp (non-Gulf merchants) is blocked from the dashboard. Consider an email-based verification fallback, or an install path that works without the portal (the widget itself works right after install through the embed). Document that the widget works without the portal; add a minimal "setup complete, enable the app embed" landing page after callback (see G-7).

**G-7. Widget activation is a manual step and unverified.**
> Update 2026-12-25: a post-install setup page now exists (`/shopify/setup/`, shown after a fresh install) with the theme-editor activation link, App embeds steps and the Online Store requirement. Activation detection and the deep link itself are still unverified on a dev store.
The embed block is not active after install. Scaffold has never been deployed with the CLI. The README/launch plan list unverified items: `t:` translation keys in the block schema (the block name is literal on purpose), deep link with `/current` unreliable, locale file names inferred. Suggested: `shopify app deploy` to a dev store, verify the block appears under App embeds, then add a post-install page (in `portal_entry` or the setup page) with the activate deep link `https://<shop>/admin/themes/current/editor?context=apps&activateAppId=<client_id>/peplo_embed` and a screenshot, and detect activation if possible (no check exists today). Also note the listing requirement 4.3.1: state that the Online Store channel is required.

**G-8. API version mismatch.**
> Update 2026-12-25: resolved by setting the webhook `api_version` in `shopify.app.toml` to `2026-07` (the version the code is built on).
Code calls `API_VERSION = "2026-07"`; `shopify.app.toml` webhooks use `2026-10`. As of the Shopify versioning page, 2026-10 is the latest stable, 2026-07 is still supported until 2027-07-16, 2027-01 is the release candidate. Not a blocker, but align them (`services/shopify.py` constant) and re-test; payload shape of webhooks follows the toml version.

### P2 - needs verification on a development store (never tested live)

- Refresh-token request shape (`grant_type=refresh_token`) and the `expiring=1` code exchange: built from docs, untested (also stated in `docs/SHOPIFY_LAUNCH_PLAN.md`).
- `app_subscriptions/update` payload shape and whether the toml accepts that topic under `[[webhooks.subscriptions]]` next to compliance topics.
- Uninstall, reinstall (OAuth must run first again, requirement 2.3.4: `launch` skips OAuth only when an active connection with a refresh token exists, which is correct, but test that after uninstall tokens are wiped so a reinstall goes through OAuth).
- Trigger the three privacy topics with `shopify app webhook trigger`, plus `app/uninstalled`.
- Run the Django tests in an environment with the project's settings (`python manage.py test apitokens.test_shopify_oauth apitokens.test_shopify_webhooks_app apitokens.test_widget_shopify_key`).
- Automated check from Shopify: submit-time checks hit the compliance webhook with wrong HMAC (expect 401) and with a valid HMAC (expect 200). Verified by reading code: yes, but run it live.

### P3 - hardening and polish

- `customers/data_request`: only logs and relies on a human to answer the merchant. Add an automated email to the merchant (or a queue in admin) with the conversations found, to satisfy requirement 5.1.5 ("return collected customer data to the merchant") in a documented way. Suggested: in `handle_data_request`, send an email to `SUPPORT_EMAIL` (and the merchant contact if available) with the conversations found; today it only logs a WARNING.
- `app_webhook`: a missing/invalid `X-Shopify-Shop-Domain` returns 400, which Shopify treats as a failure and retries for 48 h. Acceptable (HMAC passes first), but note it.
- `shop/redact` deletes the merchant only if no other platform connection exists: confirm legal text matches ("deletion within 30 days").
- `shopify.app.toml` still has the placeholder `client_id`, and the file comments mention a `peplo.example.com` URL in `shopify-app/README.md` while the toml already uses peplo-ai.com. Fix the README.
- `SUPPORT_EMAIL` env var must be set in production so `/privacy/` shows `support@peplo-ai.com` (launch plan G10).
- `launch()` redirects with a session cookie; the callback depends on the cookie set at launch. This is fine for non-embedded, but test with Safari/incognito (third-party cookie rules do not apply because the flow is top-level).
- Install must start from a Shopify surface (2.3.1): `/shopify/install/` is an alias of the launch view and rejects requests without a valid Shopify HMAC, which is compliant; there is no "enter your shop domain" form (good).
- Make sure TLS is valid on `peplo-ai.com` (3.1.1), and that the scopes in `settings.SHOPIFY_SCOPES` equal the toml scopes (3.2: least privilege).
- Verify `read_legal_policies` is used (store policies are fetched for the assistant); keep it only if it stays in use.

## 3. App Store listing/submission to-do (human tasks)

- Create the public app in the Partner/Dev Dashboard; set App URL `https://peplo-ai.com/shopify/app/`, redirect `https://peplo-ai.com/shopify/callback/`; put client id/secret in the production `.env` (never in chat or repo; `shopify-app/set_shopify_keys.sh` exists for this).
- `shopify app config link`, `shopify app deploy`; define the 4 plans in Managed Pricing.
- Development store, full install/uninstall/reinstall test, screencast (English or subtitles, req 4.5.3).
- Emergency developer contact in the Partner Dashboard (req 4.5.6), owner decision 9 in `docs/MANAGEMENT_DECISIONS.md`.
- Real screenshots (existing `shot-shopify-*.png` are mockups; 4.4.4 requires the actual UI and no pricing in images, 4.2.2; the plan screenshot shows prices, so replace or drop it).
- Legal review of `/privacy/` and `/terms/` (owner decision 4).
- Fill the listing form with `qa_reports/shopify_listing_en.md`.

## 4. Decisions needed from the owner

1. Billing model: Managed App Pricing (recommended in the repo) or Billing API. This decides G-1 effort.
2. USD plan prices on Shopify (14.99/24.99/64.99) vs the SAR proposal (55/95/245): Shopify only accepts USD. Confirm USD figures are final for Shopify.
3. Keep `read_orders` / `orders/create` (needs protected customer data request) or drop to reduce review scope.
4. Review account: approve creating a pre-verified review merchant account in production and the contact details for the Partner Dashboard.
5. Embedded plan: submit as `embedded = false` and ask Partner Support first, or build the embedded shell before submitting.
6. Emergency developer contact (name, email, phone) and partner account on the company email.
7. Whether to launch with the extra-image purchase (not built; must not be mentioned in the listing).

## 5. Suggested order of work

1. Owner decisions above; create the Partner account and the app.
2. G-3 review account, G-4 protected customer data request, G-1 billing re-query.
3. Deploy toml and extension to a dev store; run the P2 verification list; fix whatever breaks (G-7, G-8).
4. Real screenshots and screencast; legal review of the policy pages.
5. Ask Partner Support about the non-embedded app; then submit.
