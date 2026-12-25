# Submitting PEPLO AI Assistant to WordPress.org

Target: https://wordpress.org/plugins/developers/add/
Upload file: `wordpress-plugin/peplo-ai-assistant-1.0.0.zip` (gitignored; rebuilt from `wordpress-plugin/peplo-ai-assistant/`, contains only `peplo-ai-assistant/{peplo-ai-assistant.php, readme.txt, uninstall.php, languages/}`).

If you change anything in the source, rebuild from `wordpress-plugin/`:
`rm peplo-ai-assistant-1.0.0.zip && zip -qrD -X peplo-ai-assistant-1.0.0.zip peplo-ai-assistant`

## 0. Before you start: decisions and TODOs

1. **Contributor username (blocker if wrong).** `readme.txt` says `Contributors: zero2one`. This must be an existing wordpress.org username (profile at `https://profiles.wordpress.org/<username>`), and the submitting account should be that account or a listed contributor. Pick one:
   - Create/use the wp.org account named `zero2one` and submit from it (no rebuild), or
   - Edit the `Contributors:` line in `wordpress-plugin/peplo-ai-assistant/readme.txt` to your real wp.org username(s) (comma separated, lowercase), then rebuild the zip.
   - TODO(owner): confirm the wp.org username. It is not recorded anywhere in the repo.
2. **Tested up to.** readme says `7.2`. TODO(owner): confirm on https://wordpress.org/download/ what the current WordPress release is and that this value is not higher than it (a "tested up to" above the released version is flagged by Plugin Check). Also confirm you really tested on that version; the earlier end-to-end test was on a real WooCommerce store, but the WordPress version used is not recorded here.
3. **Author / plugin header.** Author is "Zero2One", URI https://peplo-ai.com. TODO(owner): confirm this is the legal publishing entity and that the email on the wp.org account is on the `peplo-ai.com` domain (or another domain you can show you control). The review team emails the account address and checks domain ownership.
4. **Uninstall data claim.** readme FAQ says deleting the plugin "removes the synced catalog from PEPLO". The plugin only sends a disconnect request (`uninstall.php`). TODO(owner): confirm the server endpoint `/woocommerce/connect/disconnect/` really deletes the synced catalog; otherwise soften the sentence and rebuild.
5. **Privacy policy and terms pages.** TODO(owner): confirm https://peplo-ai.com/privacy/ and https://peplo-ai.com/terms/ are live in production and mention the WooCommerce data listed in the readme (store URL, products, orders, chat messages, try-on photos). Not verified here (no network).
6. **Screenshots.** Three PNGs exist in `assets-wporg/` and are described in the readme. They are NOT part of the zip; they are uploaded to SVN after approval (see section 4).

## 1. Steps for the form (about 10 minutes)

1. Log in at https://login.wordpress.org/ with the account from step 0.1 (2FA must be enabled, see checklist).
2. Open https://wordpress.org/plugins/developers/add/.
3. Read and tick the guideline/agreement checkboxes presented on the form (owner only).
4. Choose the file `peplo-ai-assistant-1.0.0.zip` and press Upload.
5. In the "Notes for reviewers" box (if shown, or in the reply to the automated email) paste the text from section 2.
6. Submit. The plugin enters the review queue; the review team replies by email (can take days to weeks). Reply from the same address, to the same thread.
7. The proposed slug is derived from the plugin name (`peplo-ai-assistant`). Slugs cannot be changed after approval; check that it is what you want.

## 2. Text to paste for the review team

> Hello, and thanks for reviewing PEPLO AI Assistant.
>
> The plugin connects a WooCommerce store to PEPLO (https://peplo-ai.com), a hosted AI shopping-assistant service operated by Zero2One. The plugin itself is a small connector (GPL-2.0-or-later, no obfuscated or minified code, no bundled third-party libraries): an admin page under WooCommerce that starts WooCommerce's standard `/wc-auth/v1/authorize` flow, a disconnect action, and an uninstall routine.
>
> Remote script: once the store is connected, the plugin enqueues the chat widget with `wp_enqueue_script`, loaded from `https://peplo-ai.com/static/apitokens/embed.js`. This script is the front end of the hosted service (the chat UI talks to the service's API), in the same way that other SaaS plugins load their widget from the vendor. It is not a way to install or update plugin code, and it is not loaded at all until the merchant explicitly connects the store; after disconnecting or uninstalling nothing is loaded. The script and what is sent to PEPLO are disclosed in the "External services" section of readme.txt, with links to the privacy policy (https://peplo-ai.com/privacy/) and terms (https://peplo-ai.com/terms/).
>
> The service has a free plan, so the plugin is usable without payment; paid plans only raise limits. There is no locked or trial-only functionality in the plugin code, and no license-key check.
>
> Security: admin actions require the `manage_woocommerce` capability and nonces (`check_admin_referer`); output is escaped; there are no tracking scripts, no admin nags or ads, and no data is sent before the merchant presses "Connect your store" and approves the WooCommerce authorization screen. The only deliberate `wp_redirect` is the one-click link to the merchant's PEPLO dashboard, annotated in the code.
>
> The plugin passes Plugin Check with no errors or warnings, and was tested end to end on a real WooCommerce store.
>
> PEPLO is our own product and brand name (peplo-ai.com); we are not using anyone else's trademark.

TODO(owner): do not paste the last two sentences about Plugin Check and the trademark unless you have re-run Plugin Check on the final zip and the PEPLO name is indeed owned/registered or cleared by you (see section 3).

## 3. Trademark note

- The plugin name "PEPLO AI Assistant", the slug `peplo-ai-assistant` and the contributor/author name do not use another company's name or logo in the name; "WooCommerce" appears only descriptively in tags/description (allowed; it is not used as the first word of the name).
- The wp.org team requires that the submitter owns or has permission for the brand in the plugin name, and verifies this against the domain (peplo-ai.com) and the email domain of the account.
- TODO(owner): state whether "PEPLO" is a registered trademark, or only used as an unregistered brand. Nothing in the repo records this; do not claim registration in the note unless true. If asked, say it is the owner's own brand with the matching domain.
- Do not add wording like "official WooCommerce" or "for WordPress by Automattic" to the readme, banners or screenshots.

## 4. After approval (SVN, owner only)

You get an SVN URL `https://plugins.svn.wordpress.org/peplo-ai-assistant/`.

- `trunk/`: contents of `wordpress-plugin/peplo-ai-assistant/` (files directly in trunk, not nested).
- `assets/`: contents of `wordpress-plugin/assets-wporg/` (banner-772x250.png, banner-1544x500.png, icon-128x128.png, icon-256x256.png, screenshot-1..3.png; sizes verified). Screenshots are 1280x520.
- `tags/1.0.0/`: copy of trunk (`svn cp trunk tags/1.0.0`).
- readme `Stable tag: 1.0.0` must equal the plugin header `Version: 1.0.0` and the tag name. Currently all three are 1.0.0.

## 5. Verification done (2026-12-25)

- The zip was extracted into a fresh directory and compared with the source: identical after the readme change below. Previously (before this edit) it was also identical to source.
- Changed: `readme.txt` "External services" now has an explicit bullet that `embed.js` is loaded from `https://peplo-ai.com/static/apitokens/embed.js` on every storefront page once connected, that it is hosted (not bundled), and what the widget sends. The zip was rebuilt with the same name and file layout (no directory entries, as before).
- readme checks: header fields present (Contributors, Tags (5, limit is 5), Requires at least 6.0, Tested up to 7.2 (see TODO), Requires PHP 7.4, Stable tag 1.0.0 = plugin Version 1.0.0, License GPLv2 or later, License URI); short description is 142 characters (limit 150); sections Description, External services, Screenshots, Installation, FAQ, Changelog present; privacy link present.
- Code checks (manual read of the 3 PHP files): GPL-2.0-or-later header; no eval/base64/minified code; no analytics; all three `admin_post_*` handlers check capability and nonce; settings page escapes output and gates on capability; `$_GET` reads are sanitized (`sanitize_key`, `wp_unslash`) and annotated; `uninstall.php` guards `WP_UNINSTALL_PLUGIN`; script versioned with plugin version; only notices are inline on the plugin's own page (no global admin nags). WooCommerce is declared via `Requires Plugins: woocommerce` and HPOS compatibility is declared.

### Risks the reviewers may raise

- Remote JavaScript loaded from the vendor's domain: addressed by disclosure; this is the most likely review question. Expect them to ask that it is disclosed and that the service is real and usable (free plan).
- The plugin requests a `read_write` WooCommerce REST key. The settings page describes it, but reviewers may ask why write is needed. TODO(owner): prepare the justification (what PEPLO writes, if anything) or reduce the scope to `read` and rebuild; the code and README currently say "read/write".
- The `languages/` folder ships a hand-made Arabic translation but the plugin does not call `load_plugin_textdomain` (WordPress 4.6+ loads wp.org translations automatically). Harmless; reviewers may suggest removing the bundled files.
- Plugin Check was verified clean on an earlier build; re-run it once on the final zip after any change (TODO(owner)).

## 6. Owner-only checklist

- [ ] Create a wordpress.org account (https://login.wordpress.org/register) with an email on a domain you control; username matches readme `Contributors` (or edit readme and rebuild).
- [ ] Enable two-factor authentication on that account (required for plugin committers); keep recovery codes.
- [ ] Confirm the TODOs in section 0 (username, Tested up to, legal entity, uninstall claim, privacy/terms pages live, read_write justification).
- [ ] Re-run Plugin Check on the final zip if anything changed.
- [ ] Upload the zip on the "Add your plugin" page and paste the section 2 note.
- [ ] Watch the inbox of the account email (and spam) for review-team replies; reply in the same thread.
- [ ] After approval: SVN upload of trunk, assets and tag (section 4).
