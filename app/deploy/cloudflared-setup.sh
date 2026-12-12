#!/usr/bin/env bash
# Cloudflare Tunnel für den Lernbereich – v02
#
# Fall A (n-1): Es läuft schon ein Tunnel (z. B. "wfl-services"), über das
#   Cloudflare-Dashboard verwaltet. Dann NICHTS installieren, sondern im
#   Dashboard eine Route ergänzen:
#     Zero Trust → Networks → Tunnels → <Tunnel> → Published application routes
#     Hostname s3-music-app.wir-fuer-lukas.com  →  HTTP  127.0.0.1:8090
#   Dieses Skript erkennt den Fall und bricht ab, ohne etwas zu ändern.
#
# Fall B: Noch kein Tunnel auf dem Rechner. Dann legt das Skript einen
#   lokal verwalteten Tunnel an.
#
# Die Admin-Oberfläche sperrt PocketBase selbst für Anfragen über den Tunnel
# (pb_hooks/admin_guard.pb.js) – dafür braucht es keine Tunnel-Regeln.
#
# v01 (Commit 5972eff) hat /etc/cloudflared/config.yml ohne Prüfung
# überschrieben. Das ist hier behoben: Bei vorhandenem Tunnel wird nichts geändert.
set -euo pipefail

APP_HOST="${APP_HOST:-s3-music-app.wir-fuer-lukas.com}"
TUNNEL="${TUNNEL:-s3-music}"
PORT="${PORT:-8090}"
CONF_DIR=/etc/cloudflared

# --- Fall A: vorhandener Tunnel? -------------------------------------------
if systemctl is-active --quiet cloudflared 2>/dev/null || [ -e "$CONF_DIR/config.yml" ]; then
  cat <<EOF
Auf diesem Rechner läuft bzw. existiert bereits ein Cloudflare Tunnel.
Ich ändere nichts. Bitte im Cloudflare-Dashboard eine Route ergänzen:

  Zero Trust → Networks → Tunnels → <dein Tunnel> → Published application routes → Add
    Hostname:  ${APP_HOST}
    Service:   HTTP   127.0.0.1:${PORT}

Der laufende Tunnel übernimmt die Route sofort, ohne Neustart.
EOF
  exit 0
fi

# --- Fall B: neuen Tunnel anlegen -----------------------------------------
if ! command -v cloudflared >/dev/null; then
  mkdir -p --mode=0755 /usr/share/keyrings
  curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o /usr/share/keyrings/cloudflare-main.gpg
  echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" \
    > /etc/apt/sources.list.d/cloudflared.list
  apt-get update -q && apt-get install -y -q cloudflared
fi

if [ ! -f /root/.cloudflared/cert.pem ]; then
  echo ">>> Gleich erscheint eine URL. Im Browser öffnen, bei Cloudflare anmelden, die Domain wählen."
  cloudflared tunnel login
fi

tunnel_id() {
  cloudflared tunnel list --name "$TUNNEL" -o json 2>/dev/null \
    | grep -oE '"id": *"[0-9a-f-]{36}"' | head -1 | grep -oE '[0-9a-f-]{36}'
}
TUNNEL_ID=$(tunnel_id || true)
if [ -z "$TUNNEL_ID" ]; then
  cloudflared tunnel create "$TUNNEL"
  TUNNEL_ID=$(tunnel_id)
fi
cloudflared tunnel route dns "$TUNNEL" "$APP_HOST"

mkdir -p "$CONF_DIR"
cp "/root/.cloudflared/${TUNNEL_ID}.json" "$CONF_DIR/${TUNNEL_ID}.json"
chmod 600 "$CONF_DIR/${TUNNEL_ID}.json"
cat > "$CONF_DIR/config.yml" <<EOF
tunnel: ${TUNNEL_ID}
credentials-file: ${CONF_DIR}/${TUNNEL_ID}.json
ingress:
  - hostname: ${APP_HOST}
    service: http://127.0.0.1:${PORT}
  - service: http_status:404
EOF

cloudflared service install
systemctl enable --now cloudflared
sleep 3
systemctl --no-pager --lines=5 status cloudflared || true
echo
echo "Fertig: https://${APP_HOST}"
