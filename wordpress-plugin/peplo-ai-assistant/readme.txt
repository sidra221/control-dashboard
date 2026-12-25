=== PEPLO AI Assistant ===
Contributors: zero2one
Tags: woocommerce, ai, chatbot, shopping assistant, arabic
Requires at least: 6.0
Tested up to: 7.2
Requires PHP: 7.4
Stable tag: 1.0.0
License: GPLv2 or later
License URI: https://www.gnu.org/licenses/gpl-2.0.html

AI shopping assistant for WooCommerce stores: recommends products, answers shopper questions in Arabic and English, and offers virtual try-on.

== Description ==

PEPLO adds a chat assistant to your WooCommerce store. It knows your catalog, recommends products, answers questions about sizes, prices and availability, and lets shoppers try clothes on virtually. It speaks Arabic (including Gulf dialects) and English.

* One-click connection through WooCommerce's standard authorization screen — no keys to copy.
* Catalog stays in sync automatically (products, stock, prices).
* Dashboard with conversations, sales and try-on reports.
* Free plan included; paid plans for higher limits.

= External services =

This plugin connects your store to the PEPLO service at https://peplo-ai.com, operated by Zero2One. It is required for the assistant to work.

* **What is sent:** when you connect, your store address and the WooCommerce REST API key you approve; afterwards your product catalog and order data (via WooCommerce webhooks), and the chat messages and try-on photos that shoppers send to the assistant.
* **Script loaded from PEPLO:** once your store is connected, every page of your storefront loads the chat widget script from `https://peplo-ai.com/static/apitokens/embed.js`. The script is part of the hosted service and is not bundled in this plugin. Before connecting, or after disconnecting, nothing is loaded and no visitor data is sent. When a shopper opens the assistant, the widget sends their messages (and any try-on photo they choose to upload) to peplo-ai.com.
* **When:** on connection, whenever products or orders change, and whenever a shopper uses the assistant.
* [Privacy Policy](https://peplo-ai.com/privacy/) — [Terms of Service](https://peplo-ai.com/terms/)

== Screenshots ==

1. The plugin page before connecting: one button starts the connection through WooCommerce's own authorization screen.
2. Connected store: the catalog is synced and the assistant is live. Open your PEPLO dashboard or disconnect with one click.
3. Clear error messages, for example when the store address does not use HTTPS.

== Installation ==

1. Install and activate WooCommerce, then this plugin.
2. Go to WooCommerce → PEPLO AI Assistant and press "Connect your store".
3. Approve access on the WooCommerce screen. The assistant appears on your store within a minute.

To disconnect, press "Disconnect" on the same page, or delete the plugin.

== Frequently Asked Questions ==

= Does it work without WooCommerce? =
No. WooCommerce is required.

= Where do I manage conversations and plans? =
In your PEPLO dashboard — open it from the plugin page.

= What happens to my data if I uninstall? =
Deleting the plugin disconnects your store, removes the synced catalog from PEPLO and deletes the plugin settings. Remove the "PEPLO AI Assistant" API key under WooCommerce → Settings → Advanced → REST API for good measure.

== Changelog ==

= 1.0.0 =
* First release.
