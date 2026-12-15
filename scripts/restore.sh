#!/usr/bin/env sh
# Restore a dump into the Compose database.
# Usage: scripts/restore.sh backups/macro_edge-<timestamp>.dump
# WARNING: --clean drops the existing objects first.
set -eu
cd "$(dirname "$0")/.."
dump="${1:?usage: scripts/restore.sh <dump file>}"
docker compose exec -T postgres \
  sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < "$dump"
echo "restored $dump"
