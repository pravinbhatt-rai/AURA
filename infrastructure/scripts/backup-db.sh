#!/usr/bin/env bash
# =============================================================================
# Aura - Database Backup Script
# Performs pg_dump, compresses with gzip, and rotates old backups
#
# Usage:
#   ./backup-db.sh                  Run a full database backup
#   ./backup-db.sh --list           List existing backups
#   ./backup-db.sh --restore FILE   Restore from a backup file
#   ./backup-db.sh --rotate-only    Only run rotation (no new backup)
# =============================================================================
set -euo pipefail

# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m'

info()    { echo -e "${BLUE}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*" >&2; }

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

# Load environment
if [[ -f "${PROJECT_ROOT}/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "${PROJECT_ROOT}/.env"
    set +a
fi

DB_HOST="${POSTGRES_HOST:-localhost}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_USER="${POSTGRES_USER:-aura}"
DB_PASS="${POSTGRES_PASSWORD:-aura_dev_password}"
DB_NAME="${POSTGRES_DB:-aura_db}"

BACKUP_DIR="${BACKUP_DIR:-${PROJECT_ROOT}/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-7}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILENAME="${DB_NAME}_${TIMESTAMP}.sql.gz"
BACKUP_FILEPATH="${BACKUP_DIR}/${BACKUP_FILENAME}"

# Parse args
COMMAND="${1:-backup}"
RESTORE_FILE="${2:-}"

# ---------------------------------------------------------------------------
# List backups
# ---------------------------------------------------------------------------
list_backups() {
    info "Existing backups in ${BACKUP_DIR}:"
    echo ""
    if [[ -d "$BACKUP_DIR" ]] && ls "${BACKUP_DIR}"/*.sql.gz &>/dev/null; then
        ls -lh "${BACKUP_DIR}"/*.sql.gz | \
            awk '{printf "  %s  %s  %s\n", $6, $7, $9}' | \
            sort -r
        echo ""
        TOTAL=$(du -sh "${BACKUP_DIR}" | cut -f1)
        info "Total backup size: ${TOTAL}"
    else
        warn "No backups found in ${BACKUP_DIR}"
    fi
}

# ---------------------------------------------------------------------------
# Rotate old backups
# ---------------------------------------------------------------------------
rotate_backups() {
    info "Rotating backups older than ${RETENTION_DAYS} days..."

    if [[ ! -d "$BACKUP_DIR" ]]; then
        return
    fi

    DELETED=0
    while IFS= read -r -d '' file; do
        warn "  Deleting old backup: $(basename "$file")"
        rm -f "$file"
        DELETED=$((DELETED + 1))
    done < <(find "$BACKUP_DIR" -name "*.sql.gz" -mtime "+${RETENTION_DAYS}" -print0 2>/dev/null)

    if [[ $DELETED -eq 0 ]]; then
        info "No backups older than ${RETENTION_DAYS} days found"
    else
        success "Deleted ${DELETED} old backup(s)"
    fi
}

# ---------------------------------------------------------------------------
# Main backup
# ---------------------------------------------------------------------------
run_backup() {
    echo ""
    echo -e "${BOLD}${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BOLD}${BLUE}  Aura Database Backup${NC}"
    echo -e "${BOLD}${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    info "Database: ${DB_NAME} @ ${DB_HOST}:${DB_PORT}"
    info "Output:   ${BACKUP_FILEPATH}"
    info "Retention: ${RETENTION_DAYS} days"

    # Create backup directory
    mkdir -p "$BACKUP_DIR"

    # Check if pg_dump is available (local or Docker)
    if command -v pg_dump &>/dev/null; then
        info "Using local pg_dump..."
        PGPASSWORD="$DB_PASS" pg_dump \
            --host="$DB_HOST" \
            --port="$DB_PORT" \
            --username="$DB_USER" \
            --dbname="$DB_NAME" \
            --format=plain \
            --no-owner \
            --no-acl \
            --verbose \
            2>/dev/null | gzip > "$BACKUP_FILEPATH"
    elif docker compose ps postgres 2>/dev/null | grep -q "running"; then
        info "Using Docker pg_dump..."
        docker compose exec -T postgres pg_dump \
            --username="$DB_USER" \
            --dbname="$DB_NAME" \
            --format=plain \
            --no-owner \
            --no-acl \
            2>/dev/null | gzip > "$BACKUP_FILEPATH"
    else
        error "Cannot find pg_dump or running postgres container"
        exit 1
    fi

    # Verify backup
    if [[ -f "$BACKUP_FILEPATH" ]]; then
        BACKUP_SIZE=$(du -sh "$BACKUP_FILEPATH" | cut -f1)
        # Quick integrity check
        if gzip -t "$BACKUP_FILEPATH" 2>/dev/null; then
            success "Backup created successfully!"
            success "  File: $(basename "$BACKUP_FILEPATH")"
            success "  Size: ${BACKUP_SIZE}"
            success "  Path: ${BACKUP_FILEPATH}"
        else
            error "Backup file is corrupt!"
            rm -f "$BACKUP_FILEPATH"
            exit 1
        fi
    else
        error "Backup file was not created"
        exit 1
    fi

    # Create a symlink to latest backup
    ln -sf "$BACKUP_FILEPATH" "${BACKUP_DIR}/latest.sql.gz"
    info "Symlink updated: ${BACKUP_DIR}/latest.sql.gz → ${BACKUP_FILENAME}"

    # Rotate old backups
    rotate_backups

    echo ""
    list_backups
}

# ---------------------------------------------------------------------------
# Restore from backup
# ---------------------------------------------------------------------------
run_restore() {
    local restore_file="$1"

    if [[ ! -f "$restore_file" ]]; then
        # Try relative to backup dir
        if [[ -f "${BACKUP_DIR}/${restore_file}" ]]; then
            restore_file="${BACKUP_DIR}/${restore_file}"
        else
            error "Backup file not found: ${restore_file}"
            exit 1
        fi
    fi

    warn "WARNING: This will overwrite the database '${DB_NAME}'"
    warn "File: ${restore_file}"
    echo ""
    read -r -p "Type the database name to confirm restore (${DB_NAME}): " confirm
    if [[ "$confirm" != "$DB_NAME" ]]; then
        error "Aborted — input did not match database name"
        exit 1
    fi

    info "Restoring backup from ${restore_file}..."

    if command -v psql &>/dev/null; then
        PGPASSWORD="$DB_PASS" gunzip -c "$restore_file" | \
            psql \
            --host="$DB_HOST" \
            --port="$DB_PORT" \
            --username="$DB_USER" \
            --dbname="$DB_NAME" \
            --single-transaction
    elif docker compose ps postgres 2>/dev/null | grep -q "running"; then
        gunzip -c "$restore_file" | \
            docker compose exec -T postgres psql \
            --username="$DB_USER" \
            --dbname="$DB_NAME"
    else
        error "Cannot find psql or running postgres container"
        exit 1
    fi

    success "Database restored successfully from $(basename "$restore_file")"
}

# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------
case "$COMMAND" in
    backup | "")
        run_backup
        ;;
    --list | list)
        list_backups
        ;;
    --restore | restore)
        if [[ -z "$RESTORE_FILE" ]]; then
            error "Restore file required: ./backup-db.sh --restore <filename>"
            exit 1
        fi
        run_restore "$RESTORE_FILE"
        ;;
    --rotate-only | rotate)
        rotate_backups
        ;;
    --help | help | -h)
        echo "Usage: ./backup-db.sh [command] [args]"
        echo ""
        echo "Commands:"
        echo "  (none)              Run a full database backup"
        echo "  --list              List existing backups"
        echo "  --restore FILE      Restore from a backup file"
        echo "  --rotate-only       Only rotate old backups"
        echo ""
        echo "Environment variables:"
        echo "  BACKUP_DIR                 Backup directory (default: ./backups)"
        echo "  BACKUP_RETENTION_DAYS      Days to keep backups (default: 7)"
        ;;
    *)
        error "Unknown command: ${COMMAND}"
        exit 1
        ;;
esac
