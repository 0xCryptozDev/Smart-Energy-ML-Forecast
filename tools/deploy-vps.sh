#!/usr/bin/env bash

set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_KEY="${HOME}/.ssh/solarml_vps_ed25519"

read -r -p "VPS host [119.10.138.148]: " VPS_HOST
VPS_HOST="${VPS_HOST:-119.10.138.148}"

read -r -p "SSH user [root]: " VPS_USER
VPS_USER="${VPS_USER:-root}"

read -r -p "SSH private key [${DEFAULT_KEY}]: " VPS_KEY
VPS_KEY="${VPS_KEY:-$DEFAULT_KEY}"

read -r -p "Remote directory [/opt/solarml]: " REMOTE_DIR
REMOTE_DIR="${REMOTE_DIR:-/opt/solarml}"

if [[ ! -f "$VPS_KEY" ]]; then
  printf 'ไม่พบ SSH key: %s\n' "$VPS_KEY" >&2
  exit 1
fi

if [[ ! "$REMOTE_DIR" =~ ^/[A-Za-z0-9._/-]+$ ]] || [[ "$REMOTE_DIR" == "/" ]]; then
  printf 'Remote directory ไม่ปลอดภัย: %s\n' "$REMOTE_DIR" >&2
  exit 1
fi

SSH_TARGET="${VPS_USER}@${VPS_HOST}"
SSH_ARGS=(-i "$VPS_KEY" -o BatchMode=yes -o StrictHostKeyChecking=accept-new)

ssh "${SSH_ARGS[@]}" "$SSH_TARGET" "install -d -m 0755 '$REMOTE_DIR'"

cd "$PROJECT_ROOT"
tar --no-xattrs -czf - \
  --exclude='frontend/node_modules' \
  --exclude='frontend/dist' \
  --exclude='backend/.venv' \
  --exclude='**/__pycache__' \
  docker-compose.prod.yml frontend backend ml/artifacts \
  | ssh "${SSH_ARGS[@]}" "$SSH_TARGET" "tar -xzf - -C '$REMOTE_DIR'"

ssh "${SSH_ARGS[@]}" "$SSH_TARGET" \
  "test -f '$REMOTE_DIR/.env.production' && cd '$REMOTE_DIR' && docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build --remove-orphans"

printf '\nDeploy สำเร็จ\nเว็บ: https://solarml.jarukit.dev\nAPI: https://api.jarukit.dev/health\n'
