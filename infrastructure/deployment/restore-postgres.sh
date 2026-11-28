#!/usr/bin/env bash
set -euo pipefail

# Safe PostgreSQL Restore Script (Target database must be explicitly specified)
if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <backup_file.sql.gz> <target_database>" >&2
  exit 1
fi

BACKUP_FILE="$1"
TARGET_DB="$2"
CONTAINER_NAME="${POSTGRES_CONTAINER:-pca_postgres_prod}"
PG_USER="${POSTGRES_USER:-cyberadmin}"

if [ ! -f "${BACKUP_FILE}" ]; then
  echo "ERROR: Backup file not found: ${BACKUP_FILE}" >&2
  exit 1
fi

echo "[$(date -u +%FT%TZ)] Restoring ${BACKUP_FILE} into database '${TARGET_DB}'..."
gunzip -c "${BACKUP_FILE}" | docker exec -i "${CONTAINER_NAME}" psql -v ON_ERROR_STOP=1 -U "${PG_USER}" -d "${TARGET_DB}"
echo "[$(date -u +%FT%TZ)] Restore into '${TARGET_DB}' completed successfully."
