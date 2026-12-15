#!/usr/bin/env sh
# Back up the Compose database to backups/macro_edge-<timestamp>.dump
# Usage: scripts/backup.sh   (requires docker compose up postgres)
set -eu
cd "$(dirname "$0")/.."
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > "backups/macro_edge-$(date +%Y%m%d-%H%M%S).dump"
ls -1t backups | head -n 1
