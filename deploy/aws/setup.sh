#!/usr/bin/env bash
# One-time server setup for the API on Ubuntu 24.04 (EC2). Run on the server, from the unpacked
# repository, as a user with sudo:   sudo bash deploy/aws/setup.sh <public-hostname>
#
# Installs Python, Postgres 16 and Caddy (HTTPS), creates the `hiring` service user and database,
# writes /opt/hiring-review/.env (without the AI key), and starts the API behind Caddy.
# Safe to run again: existing data, .env and swap are kept.
set -euo pipefail

DOMAIN="${1:?usage: setup.sh <public-hostname, e.g. 1-2-3-4.sslip.io>}"
APP_DIR=/opt/hiring-review
APP_USER=hiring
SRC_DIR="$(cd "$(dirname "$0")/../.." && pwd)"

# 1 GB of swap: the server has 1 GB of memory, and reading PDFs plus installing packages can peak above it.
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q python3.12-venv postgresql caddy rsync

# Service user and code.
id "$APP_USER" >/dev/null 2>&1 || useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
mkdir -p "$APP_DIR"
if [ "$SRC_DIR" != "$APP_DIR" ]; then
  rsync -a --delete --exclude .venv --exclude .env --exclude .cache "$SRC_DIR"/ "$APP_DIR"/
fi
chown -R "$APP_USER:$APP_USER" "$APP_DIR"

# Python environment.
sudo -u "$APP_USER" python3.12 -m venv "$APP_DIR/.venv"
sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install -q --upgrade pip
sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/backend/requirements.txt"

# Postgres: a role and database named after the service user. It connects over the local socket
# with peer authentication, so there is no database password to store.
sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='$APP_USER'" | grep -q 1 \
  || sudo -u postgres createuser "$APP_USER"
sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='$APP_USER'" | grep -q 1 \
  || sudo -u postgres createdb -O "$APP_USER" "$APP_USER"

# Settings. The AI key is added by the owner afterwards (see README, "Deploy").
if [ ! -f "$APP_DIR/.env" ]; then
  cat > "$APP_DIR/.env" <<EOF
LLM_PROVIDER=gemini
LLM_MODEL=
GEMINI_API_KEY=
OPENAI_API_KEY=
DATABASE_URL=postgresql://$APP_USER@/$APP_USER?host=/var/run/postgresql
MAX_CONCURRENCY=2
CORS_ORIGINS=http://localhost:3000
PROMPT_VERSION=v1
EOF
fi
chown "$APP_USER:$APP_USER" "$APP_DIR/.env"
chmod 600 "$APP_DIR/.env"

# API service: one process (the batch runner and the AI rate limit live inside it), local only.
cat > /etc/systemd/system/hiring-review-api.service <<EOF
[Unit]
Description=Resume review API (FastAPI)
After=network-online.target postgresql.service
Wants=network-online.target
Requires=postgresql.service

[Service]
User=$APP_USER
WorkingDirectory=$APP_DIR/backend
ExecStart=$APP_DIR/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

# HTTPS: Caddy gets and renews a Let's Encrypt certificate for the hostname by itself.
cat > /etc/caddy/Caddyfile <<EOF
$DOMAIN {
	encode gzip
	reverse_proxy 127.0.0.1:8000
}
EOF

systemctl daemon-reload
systemctl enable --now hiring-review-api
systemctl restart hiring-review-api
systemctl reload caddy || systemctl restart caddy

echo "Setup done. API: https://$DOMAIN/api/health"
