#!/usr/bin/env bash
# Ship the committed code to the EC2 server and restart the API. Run from the repository root:
#   deploy/aws/deploy.sh <ssh-host> [ssh-key]      e.g. deploy/aws/deploy.sh ubuntu@1.2.3.4 ~/.ssh/hiring-review.pem
#
# Only committed files are sent (git archive), so ignored files such as .env, databases and
# docs/Sample Resumes/ never leave this machine. The server's .env and database are kept.
set -euo pipefail

HOST="${1:?usage: deploy.sh <ssh-host> [ssh-key]}"
KEY="${2:-}"
SSH=(ssh -o StrictHostKeyChecking=accept-new)
[ -n "$KEY" ] && SSH+=(-i "$KEY")

git archive --format=tar HEAD | "${SSH[@]}" "$HOST" '
  set -e
  rm -rf ~/hiring-review-src && mkdir ~/hiring-review-src && tar -x -C ~/hiring-review-src
  if ! id hiring >/dev/null 2>&1; then
    echo "New server: code copied to ~/hiring-review-src. Now run:"
    echo "  sudo bash ~/hiring-review-src/deploy/aws/setup.sh <public-hostname>"
    exit 0
  fi
  sudo rsync -a --delete --exclude .venv --exclude .env --exclude .cache ~/hiring-review-src/ /opt/hiring-review/
  sudo chown -R hiring:hiring /opt/hiring-review
  sudo -u hiring /opt/hiring-review/.venv/bin/pip install -q -r /opt/hiring-review/backend/requirements.txt
  sudo systemctl restart hiring-review-api
  sleep 3
  curl -fsS http://127.0.0.1:8000/api/health && echo
'
