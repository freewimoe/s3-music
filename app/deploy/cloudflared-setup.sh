#!/usr/bin/env bash
# Cloudflare Tunnel für den Lernbereich auf dem n-1.
#
# Der Tunnel baut von innen eine Verbindung zu Cloudflare auf. Am Router muss
# kein Port geöffnet werden, die IP von zu Hause bleibt verborgen, HTTPS
# macht Cloudflare.
#
#   sudo bash app/deploy/cloudflared-setup.sh
#
# Voraussetzung: install.sh ist gelaufen (PocketBase auf 127.0.0.1:8090) und
# wir-fuer-lukas.com wird bei Cloudflare verwaltet.
#
# Hostname bewusst nur EINE Ebene unter der Domain: Cloudflares kostenloses
# Zertifikat gilt für *.wir-fuer-lukas.com, aber nicht für *.s3-music.wir-fuer-lukas.com.
set -euo pipefail

APP_HOST="${APP_HOST:-s3-music-app.wir-fuer-lukas.com}"
TUNNEL="${TUNNEL:-s3-music}"
PORT="${PORT:-8090}"
CONF_DIR=/etc/cloudflared

# 1. cloudflared aus Cloudflares Paketquelle installieren (Debian/Ubuntu)
if ! command -v cloudflared >/dev/null; then
  mkdir -p --mode=0755 /usr/share/keyrings
  curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o /usr/share/keyrings/cloudflare-main.gpg
  echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" \
    > /etc/apt/sources.list.d/cloudflared.list
  apt-get update -q && apt-get install -y -q cloudflared
fi
cloudflared --version

# 2. Einmalig bei Cloudflare anmelden: öffnet eine URL – im Browser
#    einloggen und die Zone wir-fuer-lukas.com auswählen.
if [ ! -f /root/.cloudflared/cert.pem ]; then
  echo
  echo ">>> Gleich erscheint eine URL. Im Browser öffnen, bei Cloudflare anmelden, wir-fuer-lukas.com wählen."
  cloudflared tunnel login
fi

# 3. Tunnel anlegen (falls noch nicht vorhanden) und DNS-Eintrag setzen
tunnel_id() {
  cloudflared tunnel list --name "$TUNNEL" -o json 2>/dev/null \
    | grep -oE '"id": *"[0-9a-f-]{36}"' | head -1 | grep -oE '[0-9a-f-]{36}'
}
TUNNEL_ID=$(tunnel_id || true)
if [ -z "$TUNNEL_ID" ]; then
  cloudflared tunnel create "$TUNNEL"
  TUNNEL_ID=$(tunnel_id)
fi
[ -n "$TUNNEL_ID" ] || { echo "Tunnel-ID nicht gefunden"; exit 1; }
cloudflared tunnel route dns --overwrite-dns "$TUNNEL" "$APP_HOST"

# 4. Konfiguration für den Dienst
mkdir -p "$CONF_DIR"
cp "/root/.cloudflared/${TUNNEL_ID}.json" "$CONF_DIR/${TUNNEL_ID}.json"
chmod 600 "$CONF_DIR/${TUNNEL_ID}.json"
cat > "$CONF_DIR/config.yml" <<EOF
tunnel: ${TUNNEL_ID}
credentials-file: ${CONF_DIR}/${TUNNEL_ID}.json

ingress:
  # Admin-Oberfläche nicht ins Internet: nur lokal bzw. über Tailscale/SSH
  - hostname: ${APP_HOST}
    path: ^/_/
    service: http_status:404
  - hostname: ${APP_HOST}
    path: ^/api/collections/_superusers/
    service: http_status:404
  - hostname: ${APP_HOST}
    service: http://127.0.0.1:${PORT}
  - service: http_status:404
EOF

# 5. Als Dienst starten
if ! systemctl list-unit-files | grep -q '^cloudflared.service'; then
  cloudflared service install   # findet /etc/cloudflared/config.yml selbst
fi
systemctl enable --now cloudflared
systemctl restart cloudflared
sleep 3
systemctl --no-pager --lines=5 status cloudflared || true

cat <<EOF

Fertig: https://${APP_HOST}
(DNS kann ein bis zwei Minuten brauchen.)

Admin-Oberfläche bleibt absichtlich intern:
  ssh -L ${PORT}:127.0.0.1:${PORT} n-1   →   http://127.0.0.1:${PORT}/_/
EOF
