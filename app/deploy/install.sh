#!/usr/bin/env bash
# Installiert das S3-Musik-Backend (PocketBase) auf einem Linux-Server
# (n-1 jetzt, später Hetzner). Als root bzw. mit sudo ausführen:
#
#   sudo bash app/deploy/install.sh
#
# Aufbau danach:
#   /opt/s3-music/repo       dieses Git-Repo (Code: Migrationen, Hooks, Oberfläche)
#   /opt/s3-music/pb_data    Datenbank + Backups   ← NUR das hier sind Schülerdaten
#   /opt/s3-music/pocketbase das Programm
#
# Code und Daten sind getrennt: Update = git pull + Neustart, Umzug = pb_data kopieren.
set -euo pipefail

PB_VERSION="${PB_VERSION:-0.40.6}"
REPO_URL="${REPO_URL:-https://github.com/freewimoe/s3-music.git}"
BASE=/opt/s3-music
PORT="${PORT:-8090}"
# n-1 hinter Cloudflare Tunnel: CF-Connecting-IP · Hetzner hinter Caddy: X-Forwarded-For
PROXY_HEADER="${PROXY_HEADER:-CF-Connecting-IP}"

case "$(uname -m)" in
  x86_64)  ARCH=amd64 ;;
  aarch64) ARCH=arm64 ;;
  armv7l)  ARCH=armv7 ;;
  *) echo "Unbekannte Architektur: $(uname -m)"; exit 1 ;;
esac

id -u s3music >/dev/null 2>&1 || useradd --system --home "$BASE" --shell /usr/sbin/nologin s3music
mkdir -p "$BASE/pb_data"

if [ -d "$BASE/repo/.git" ]; then
  git -C "$BASE/repo" pull --ff-only
else
  git clone --depth 1 "$REPO_URL" "$BASE/repo"
fi

if [ ! -x "$BASE/pocketbase" ] || ! "$BASE/pocketbase" --version | grep -q "$PB_VERSION"; then
  tmp=$(mktemp -d)
  curl -fsSL -o "$tmp/pb.zip" \
    "https://github.com/pocketbase/pocketbase/releases/download/v${PB_VERSION}/pocketbase_${PB_VERSION}_linux_${ARCH}.zip"
  unzip -oq "$tmp/pb.zip" pocketbase -d "$BASE"
  rm -rf "$tmp"
fi

chown -R s3music:s3music "$BASE"
chmod 700 "$BASE/pb_data"

sed -e "s/__PORT__/${PORT}/" -e "s/__PROXY_HEADER__/${PROXY_HEADER}/" "$BASE/repo/app/deploy/s3-music.service" > /etc/systemd/system/s3-music.service
systemctl daemon-reload
systemctl enable --now s3-music
systemctl restart s3-music
sleep 2
systemctl --no-pager --lines=5 status s3-music || true

cat <<EOF

Fertig. Der Server läuft lokal auf http://127.0.0.1:${PORT}
Nächste Schritte:
  1. Admin-Konto anlegen:
       sudo -u s3music $BASE/pocketbase superuser upsert DEINE@MAIL 'langes-passwort' --dir $BASE/pb_data
  2. Von außen erreichbar machen: sudo bash $BASE/repo/app/deploy/cloudflared-setup.sh
  3. Backups einschalten: Admin → Settings → Backups (z. B. täglich 03:00, 14 behalten)
EOF
