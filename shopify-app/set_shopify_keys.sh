#!/usr/bin/env bash
# Adds SHOPIFY_CLIENT_ID and SHOPIFY_API_SECRET to the server .env.
# Input is hidden and never printed (only lengths). Usage:
#   SERVER=root@<server-ip> bash shopify-app/set_shopify_keys.sh
# The server IP is not stored in the repo on purpose (docs/OPERATIONS.md).
set -u
: "${SERVER:?set SERVER=root@<server-ip>}"
read_hidden() {  # $1 label, $2 min length, result in $REPLY_VAL
  while true; do
    read -r -s -p "$1: " REPLY_VAL; echo
    if [ "${#REPLY_VAL}" -ge "$2" ] && [[ "$REPLY_VAL" =~ ^[A-Za-z0-9_-]+$ ]]; then
      echo "  ok (${#REPLY_VAL} chars)"; return
    fi
    echo "  invalid (got ${#REPLY_VAL} chars, need >= $2, letters/digits/_/- only). Try again."
  done
}
read_hidden "SHOPIFY_CLIENT_ID" 20; CID="$REPLY_VAL"
read_hidden "SHOPIFY_API_SECRET (client secret)" 20; SEC="$REPLY_VAL"
printf 'SHOPIFY_CLIENT_ID=%s\nSHOPIFY_API_SECRET=%s\n' "$CID" "$SEC" | ssh -o BatchMode=yes "$SERVER" '
  set -e; cd /opt/control-dashboard
  cp .env ".env.bak-$(date +%Y%m%d-%H%M%S)"
  grep -v "^SHOPIFY_CLIENT_ID=\|^SHOPIFY_API_SECRET=" .env > .env.new || true
  cat >> .env.new
  # keep the owner of the old file: the service runs as a non-root user
  chown --reference=".env" .env.new; chmod 600 .env.new
  mv .env.new .env
  systemctl restart control-dashboard; sleep 2
  systemctl is-active control-dashboard
'
echo "done. Check: curl -s -o /dev/null -w '%{http_code}\n' https://peplo-ai.com/shopify/app/"
