#!/usr/bin/env bash
# =============================================================================
# Aura - Database Migration Script
# Wrapper around Alembic for running migrations
#
# Usage:
#   ./migrate.sh                    Run pending migrations (upgrade head)
#   ./migrate.sh upgrade head       Upgrade to latest
#   ./migrate.sh upgrade +1         Upgrade one revision
#   ./migrate.sh downgrade -1       Downgrade one revision
#   ./migrate.sh downgrade base     Downgrade all (reset)
#   ./migrate.sh revision "msg"     Create new migration
#   ./migrate.sh history            Show migration history
#   ./migrate.sh current            Show current revision
#   ./migrate.sh check              Check for pending migrations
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
# Config
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
API_DIR="${PROJECT_ROOT}/apps/api"

COMMAND="${1:-upgrade}"
ARG="${2:-head}"

# ---------------------------------------------------------------------------
# Determine execution context: Docker or local
# ---------------------------------------------------------------------------
use_docker() {
    docker compose ps api 2>/dev/null | grep -q "running" 2>/dev/null
}

run_alembic() {
    local alembic_args=("$@")

    if use_docker; then
        info "Running Alembic in Docker container..."
        docker compose exec -T api alembic "${alembic_args[@]}"
    elif [[ -f "${API_DIR}/.venv/bin/alembic" ]]; then
        info "Running Alembic in local virtualenv..."
        cd "${API_DIR}"

        # Load environment
        if [[ -f "${PROJECT_ROOT}/.env" ]]; then
            set -a
            # shellcheck disable=SC1091
            source "${PROJECT_ROOT}/.env"
            set +a
        fi
        if [[ -f "${API_DIR}/.env" ]]; then
            set -a
            # shellcheck disable=SC1091
            source "${API_DIR}/.env"
            set +a
        fi

        "${API_DIR}/.venv/bin/alembic" "${alembic_args[@]}"
    elif command -v alembic &>/dev/null; then
        info "Running system Alembic..."
        cd "${API_DIR}"
        alembic "${alembic_args[@]}"
    else
        error "No Alembic found. Install it in a virtualenv or start Docker."
        exit 1
    fi
}

# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
case "$COMMAND" in
    upgrade)
        info "Running migration: alembic upgrade ${ARG}"
        run_alembic upgrade "$ARG"
        success "Migration complete: upgraded to '${ARG}'"
        ;;

    downgrade)
        if [[ "$ARG" == "base" ]]; then
            warn "Downgrading ALL migrations — this will destroy all data!"
            read -r -p "Are you sure? Type 'yes' to confirm: " confirm
            if [[ "$confirm" != "yes" ]]; then
                error "Aborted."
                exit 1
            fi
        fi
        info "Running migration: alembic downgrade ${ARG}"
        run_alembic downgrade "$ARG"
        success "Migration complete: downgraded to '${ARG}'"
        ;;

    revision | new | create)
        MESSAGE="${2:-}"
        if [[ -z "$MESSAGE" ]]; then
            error "Migration message required: ./migrate.sh revision \"your message\""
            exit 1
        fi
        info "Creating new migration: '${MESSAGE}'"
        run_alembic revision --autogenerate --message "$MESSAGE"
        success "Migration file created in apps/api/alembic/versions/"
        warn "Review the generated migration before running it!"
        ;;

    history | log)
        run_alembic history --verbose
        ;;

    current | status)
        info "Current database revision:"
        run_alembic current
        ;;

    heads)
        run_alembic heads
        ;;

    check)
        info "Checking for pending migrations..."
        CURRENT=$(run_alembic current 2>&1 | tail -1)
        HEAD=$(run_alembic heads 2>&1 | tail -1)
        if [[ "$CURRENT" == *"(head)"* ]]; then
            success "Database is up to date — no pending migrations"
        else
            warn "Pending migrations detected!"
            info "  Current: ${CURRENT}"
            info "  Head:    ${HEAD}"
            info "  Run: ./migrate.sh upgrade head"
            exit 1
        fi
        ;;

    stamp)
        info "Stamping database with revision: ${ARG}"
        run_alembic stamp "$ARG"
        success "Database stamped as '${ARG}'"
        ;;

    help | --help | -h)
        echo ""
        echo -e "${BOLD}Usage:${NC} ./migrate.sh [command] [argument]"
        echo ""
        echo -e "${BOLD}Commands:${NC}"
        echo "  upgrade [head|+N]    Apply migrations (default: head)"
        echo "  downgrade [-N|base]  Rollback migrations"
        echo "  revision \"message\"   Create a new autogenerated migration"
        echo "  history              Show migration history"
        echo "  current              Show current DB revision"
        echo "  heads                Show latest revisions"
        echo "  check                Check for pending migrations"
        echo "  stamp [revision]     Stamp DB without running migrations"
        echo ""
        ;;

    *)
        error "Unknown command: ${COMMAND}"
        error "Run './migrate.sh help' for usage"
        exit 1
        ;;
esac
