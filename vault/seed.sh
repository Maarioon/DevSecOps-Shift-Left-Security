#!/usr/bin/env bash
set -euo pipefail
export VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=dev-only-token
docker compose -f "$(dirname "$0")/compose.yml" exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=dev-only-token vault \
  vault kv put secret/app/db username=app_user password="$(openssl rand -base64 18)"
