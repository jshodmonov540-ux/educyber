#!/usr/bin/env bash
set -euo pipefail

# Automated PostgreSQL Backup Script with Retention Policy
BACKUP_DIR="${BACKUP_DIR:-/var/backups/cyberacademy/postgres}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
CONTAINER_NAME="${POSTGRES_CONTAINER:-pca_postgres_prod}"
PG_USER="${POSTGRES_USER:-cyberadmin}"
PG_DB="${POSTGRES_DB:-cyberacademy}"
TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
BACKUP_FILE="${BACKUP_DIR}/pca_${PG_DB}_${TIMESTAMP}.sql.gz"

mkdir -p "${BACKUP_DIR}"
echo "[$(date -u +%FT%TZ)] Starting PostgreSQL backup for ${PG_DB}..."

docker exec "${CONTAINER_NAME}" pg_dump -U "${PG_USER}" -d "${PG_DB}" --no-owner --no-privileges | gzip > "${BACKUP_FILE}"

if [ ! -s "${BACKUP_FILE}" ]; then
  echo "ERROR: Backup file is empty: ${BACKUP_FILE}" >&2
  exit 1
fi

echo "[$(date -u +%FT%TZ)] Backup completed: ${BACKUP_FILE}"
find "${BACKUP_DIR}" -type f -name "pca_${PG_DB}_*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete
echo "[$(date -u +%FT%TZ)] Retention cleanup (> ${RETENTION_DAYS} days) completed."
