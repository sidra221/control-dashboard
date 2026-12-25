#!/usr/bin/env bash
# Publishes the PEPLO app config (webhooks, scopes, URLs) and the theme app
# extension to Shopify as a new app version. It does NOT submit for review.
# Run from anywhere:  bash shopify-app/deploy_shopify.sh
# Steps that need you: the browser login (shopify auth) and choosing the app.
set -eu
cd "$(dirname "$0")"

if ! command -v shopify >/dev/null 2>&1; then
  echo "Installing Shopify CLI (npm global)..."
  npm install -g @shopify/cli@latest
fi
shopify version

echo
echo "1) Link to the existing app. Choose the organization and the app 'PEPLO'."
echo "   (this fills client_id in shopify.app.toml; the file is edited locally)"
shopify app config link

echo
echo "2) Deploy config + extension as a new version (asks you to confirm)."
shopify app deploy

echo
echo "Done. Next: install on a development store and test /shopify/setup/."
