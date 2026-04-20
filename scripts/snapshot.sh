#!/bin/sh
# Backup the Quoter SQLite database from the host (outside Docker).
# Uses `docker cp` to copy the db out, then `sqlite3 .backup` for a consistent snapshot.
#
# Usage:
#   snapshot.sh                          # defaults: container=quoter, backup dir=./backups
#   snapshot.sh quoter-quoter-1 /backups # custom container name and backup dir
#
# Cron example (weekly, Sunday 3am):
#   0 3 * * 0 /path/to/snapshot.sh quoter /home/user/backups

set -e

CONTAINER="${1:-quoter}"
BACKUP_DIR="${2:-./backups}"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
TMP_FILE="${BACKUP_DIR}/.app-tmp.db"
BACKUP_FILE="${BACKUP_DIR}/quoter-${TIMESTAMP}.db"

mkdir -p "$BACKUP_DIR"

# Copy the live db out of the container
docker cp "${CONTAINER}:/app/data/app.db" "$TMP_FILE"

# Create a consistent backup (handles WAL journal)
sqlite3 "$TMP_FILE" ".backup '${BACKUP_FILE}'"
rm -f "$TMP_FILE"

# Keep only the last 4 backups
ls -t "${BACKUP_DIR}"/quoter-*.db 2>/dev/null | tail -n +5 | xargs rm -f 2>/dev/null || true

echo "Backup created: ${BACKUP_FILE}"
