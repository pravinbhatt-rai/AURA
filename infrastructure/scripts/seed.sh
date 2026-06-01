#!/usr/bin/env bash
# =============================================================================
# Aura - Database Seed Script
# Seeds development data: admin user, sample projects, etc.
#
# Usage:
#   ./seed.sh              Seed all development data
#   ./seed.sh --reset      Reset + reseed (drops existing data)
#   ./seed.sh --check      Check if already seeded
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

RESET_MODE=false
CHECK_MODE=false

# Parse args
for arg in "$@"; do
    case "$arg" in
        --reset) RESET_MODE=true ;;
        --check) CHECK_MODE=true ;;
        --help|-h)
            echo "Usage: ./seed.sh [--reset] [--check]"
            echo "  --reset   Drop existing seed data before seeding"
            echo "  --check   Only check if seeded, don't actually seed"
            exit 0
            ;;
    esac
done

# ---------------------------------------------------------------------------
# Load environment
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# Determine execution context
# ---------------------------------------------------------------------------
run_in_api() {
    if docker compose ps api 2>/dev/null | grep -q "running"; then
        docker compose exec -T api "$@"
    elif [[ -f "${API_DIR}/.venv/bin/python" ]]; then
        cd "${API_DIR}"
        "${API_DIR}/.venv/bin/python" "$@"
    else
        error "Cannot find API container or local virtualenv"
        exit 1
    fi
}

run_psql() {
    PGPASSWORD="$DB_PASS" psql \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        "$@"
}

# ---------------------------------------------------------------------------
# Check if already seeded
# ---------------------------------------------------------------------------
check_seeded() {
    PGPASSWORD="$DB_PASS" psql \
        -h "$DB_HOST" -p "$DB_PORT" \
        -U "$DB_USER" -d "$DB_NAME" \
        -t -c "SELECT COUNT(*) FROM users WHERE email = 'admin@aura.dev';" \
        2>/dev/null | tr -d '[:space:]' || echo "0"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
echo ""
echo -e "${BOLD}${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BOLD}${BLUE}  Aura Database Seed Script${NC}"
echo -e "${BOLD}${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Check if already seeded
EXISTING_COUNT=$(check_seeded)
if [[ "$CHECK_MODE" == "true" ]]; then
    if [[ "$EXISTING_COUNT" -gt 0 ]]; then
        success "Database is already seeded (found ${EXISTING_COUNT} admin user(s))"
    else
        warn "Database is NOT seeded"
    fi
    exit 0
fi

if [[ "$EXISTING_COUNT" -gt 0 ]] && [[ "$RESET_MODE" == "false" ]]; then
    warn "Database appears to already be seeded (found ${EXISTING_COUNT} admin user(s))"
    warn "Run './seed.sh --reset' to reseed"
    exit 0
fi

# Reset if requested
if [[ "$RESET_MODE" == "true" ]] && [[ "$EXISTING_COUNT" -gt 0 ]]; then
    warn "Resetting seed data..."
    run_psql -c "
        DELETE FROM project_members WHERE project_id IN (
            SELECT id FROM projects WHERE name LIKE '[SEED]%'
        );
        DELETE FROM projects WHERE name LIKE '[SEED]%';
        DELETE FROM users WHERE email IN (
            'admin@aura.dev',
            'alice@aura.dev',
            'bob@aura.dev',
            'demo@aura.dev'
        );
    " 2>/dev/null || warn "Some reset operations failed (tables may not exist yet)"
    success "Seed data reset"
fi

# ---------------------------------------------------------------------------
# Seed: Users
# ---------------------------------------------------------------------------
info "Seeding users..."

# Use the seed script via Python if available, otherwise direct SQL
SEED_SCRIPT="${API_DIR}/scripts/seed_data.py"

if [[ -f "$SEED_SCRIPT" ]]; then
    info "Running Python seed script..."
    run_in_api python scripts/seed_data.py
else
    info "No Python seed script found, using SQL seed..."

    # Generate a bcrypt hash for "Password123!" using Python
    ADMIN_HASH=$(PGPASSWORD="$DB_PASS" python3 -c "
import sys
try:
    from argon2 import PasswordHasher
    ph = PasswordHasher()
    print(ph.hash('Password123!'))
except ImportError:
    try:
        import bcrypt
        print(bcrypt.hashpw(b'Password123!', bcrypt.gensalt(12)).decode())
    except ImportError:
        # Fallback argon2 hash (pre-computed for Password123!)
        print('\$argon2id\$v=19\$m=65536,t=3,p=4\$placeholder-hash-change-me')
" 2>/dev/null || echo '$argon2id$v=19$m=65536,t=3,p=4$notreal')

    run_psql <<-EOSQL
        -- ----------------------------------------------------------------
        -- Users
        -- ----------------------------------------------------------------
        INSERT INTO users (
            id, email, first_name, last_name,
            hashed_password, is_active, is_superuser, is_verified,
            created_at, updated_at
        )
        VALUES
        (
            gen_random_uuid(),
            'admin@aura.dev',
            'Admin',
            'User',
            '${ADMIN_HASH}',
            true, true, true,
            NOW(), NOW()
        ),
        (
            gen_random_uuid(),
            'alice@aura.dev',
            'Alice',
            'Engineer',
            '${ADMIN_HASH}',
            true, false, true,
            NOW(), NOW()
        ),
        (
            gen_random_uuid(),
            'bob@aura.dev',
            'Bob',
            'Designer',
            '${ADMIN_HASH}',
            true, false, true,
            NOW(), NOW()
        ),
        (
            gen_random_uuid(),
            'demo@aura.dev',
            'Demo',
            'Account',
            '${ADMIN_HASH}',
            true, false, true,
            NOW(), NOW()
        )
        ON CONFLICT (email) DO NOTHING;

        -- ----------------------------------------------------------------
        -- Sample Projects
        -- ----------------------------------------------------------------
        INSERT INTO projects (
            id, name, description, slug, status, owner_id,
            created_at, updated_at
        )
        SELECT
            gen_random_uuid(),
            '[SEED] Customer Support Agent',
            'An AI agent that handles customer support inquiries using LLM and knowledge base.',
            'seed-customer-support-agent',
            'active',
            id,
            NOW(), NOW()
        FROM users WHERE email = 'admin@aura.dev'
        ON CONFLICT (slug) DO NOTHING;

        INSERT INTO projects (
            id, name, description, slug, status, owner_id,
            created_at, updated_at
        )
        SELECT
            gen_random_uuid(),
            '[SEED] Code Review Bot',
            'Automated code review agent that analyzes PRs and provides feedback.',
            'seed-code-review-bot',
            'active',
            id,
            NOW(), NOW()
        FROM users WHERE email = 'alice@aura.dev'
        ON CONFLICT (slug) DO NOTHING;

        INSERT INTO projects (
            id, name, description, slug, status, owner_id,
            created_at, updated_at
        )
        SELECT
            gen_random_uuid(),
            '[SEED] Data Pipeline Orchestrator',
            'Multi-agent system for orchestrating complex data pipelines.',
            'seed-data-pipeline-orchestrator',
            'archived',
            id,
            NOW(), NOW()
        FROM users WHERE email = 'bob@aura.dev'
        ON CONFLICT (slug) DO NOTHING;
EOSQL
fi

success "Users and projects seeded"

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo ""
echo -e "${GREEN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}${BOLD}  Seed data created successfully!${NC}"
echo -e "${GREEN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "  ${BOLD}Test accounts (password: Password123!):${NC}"
echo -e "  ${BLUE}Admin:${NC}  admin@aura.dev   (superuser)"
echo -e "  ${BLUE}Alice:${NC}  alice@aura.dev"
echo -e "  ${BLUE}Bob:${NC}    bob@aura.dev"
echo -e "  ${BLUE}Demo:${NC}   demo@aura.dev"
echo ""
echo -e "  ${YELLOW}WARNING: Change passwords before any production use!${NC}"
echo ""
