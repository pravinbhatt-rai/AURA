#!/usr/bin/env bash
# =============================================================================
# Aura - Services Health Check Script
# Checks all services and prints a status report
#
# Usage:
#   ./healthcheck.sh           Full health check
#   ./healthcheck.sh --quiet   Exit 0 if healthy, 1 otherwise (no output)
#   ./healthcheck.sh --json    Output JSON status report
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

# ---------------------------------------------------------------------------
# Config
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

API_HOST="${API_HOST:-localhost}"
API_PORT="${API_PORT:-8000}"
WEB_HOST="${WEB_HOST:-localhost}"
WEB_PORT="${WEB_PORT:-3000}"
DB_HOST="${POSTGRES_HOST:-localhost}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_USER="${POSTGRES_USER:-aura}"
DB_PASS="${POSTGRES_PASSWORD:-aura_dev_password}"
DB_NAME="${POSTGRES_DB:-aura_db}"
REDIS_HOST="${REDIS_HOST:-localhost}"
REDIS_PORT="${REDIS_PORT:-6379}"

QUIET_MODE=false
JSON_MODE=false
TIMEOUT=5

# Parse args
for arg in "$@"; do
    case "$arg" in
        --quiet|-q) QUIET_MODE=true ;;
        --json|-j)  JSON_MODE=true ;;
    esac
done

# ---------------------------------------------------------------------------
# Status tracking
# ---------------------------------------------------------------------------
declare -A SERVICE_STATUS
declare -A SERVICE_DETAILS
OVERALL_HEALTHY=true

mark_healthy() {
    local service="$1"
    local detail="${2:-}"
    SERVICE_STATUS["$service"]="healthy"
    SERVICE_DETAILS["$service"]="$detail"
}

mark_unhealthy() {
    local service="$1"
    local detail="${2:-}"
    SERVICE_STATUS["$service"]="unhealthy"
    SERVICE_DETAILS["$service"]="$detail"
    OVERALL_HEALTHY=false
}

mark_warning() {
    local service="$1"
    local detail="${2:-}"
    SERVICE_STATUS["$service"]="degraded"
    SERVICE_DETAILS["$service"]="$detail"
}

# ---------------------------------------------------------------------------
# Check: API health endpoint
# ---------------------------------------------------------------------------
check_api() {
    local url="http://${API_HOST}:${API_PORT}/api/v1/health"

    if response=$(curl -sf --max-time "$TIMEOUT" "$url" 2>/dev/null); then
        local status
        status=$(echo "$response" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','unknown'))" 2>/dev/null || echo "ok")
        mark_healthy "api" "HTTP 200 — status: ${status} — ${url}"
    else
        local http_code
        http_code=$(curl -so /dev/null -w "%{http_code}" --max-time "$TIMEOUT" "$url" 2>/dev/null || echo "000")
        if [[ "$http_code" == "000" ]]; then
            mark_unhealthy "api" "Connection refused — is the API running? (${url})"
        else
            mark_warning "api" "HTTP ${http_code} — ${url}"
        fi
    fi
}

# ---------------------------------------------------------------------------
# Check: Frontend
# ---------------------------------------------------------------------------
check_web() {
    local url="http://${WEB_HOST}:${WEB_PORT}"

    local http_code
    http_code=$(curl -so /dev/null -w "%{http_code}" --max-time "$TIMEOUT" "$url" 2>/dev/null || echo "000")

    if [[ "$http_code" =~ ^[23] ]]; then
        mark_healthy "web" "HTTP ${http_code} — ${url}"
    elif [[ "$http_code" == "000" ]]; then
        mark_unhealthy "web" "Connection refused — is the frontend running? (${url})"
    else
        mark_warning "web" "HTTP ${http_code} — ${url}"
    fi
}

# ---------------------------------------------------------------------------
# Check: PostgreSQL
# ---------------------------------------------------------------------------
check_postgres() {
    if command -v pg_isready &>/dev/null; then
        if PGPASSWORD="$DB_PASS" pg_isready \
            -h "$DB_HOST" -p "$DB_PORT" \
            -U "$DB_USER" -d "$DB_NAME" \
            --timeout="$TIMEOUT" &>/dev/null; then
            # Also run a simple query
            local row_count
            row_count=$(PGPASSWORD="$DB_PASS" psql \
                -h "$DB_HOST" -p "$DB_PORT" \
                -U "$DB_USER" -d "$DB_NAME" \
                -t -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';" \
                2>/dev/null | tr -d '[:space:]' || echo "?")
            mark_healthy "postgres" "${DB_HOST}:${DB_PORT}/${DB_NAME} — ${row_count} public tables"
        else
            mark_unhealthy "postgres" "pg_isready failed — ${DB_HOST}:${DB_PORT}/${DB_NAME}"
        fi
    elif docker compose ps postgres 2>/dev/null | grep -q "running"; then
        if docker compose exec -T postgres \
            pg_isready -U "$DB_USER" -d "$DB_NAME" &>/dev/null; then
            mark_healthy "postgres" "Healthy via Docker"
        else
            mark_unhealthy "postgres" "pg_isready failed in Docker container"
        fi
    else
        mark_warning "postgres" "Cannot check — pg_isready not found and no Docker container"
    fi
}

# ---------------------------------------------------------------------------
# Check: Redis
# ---------------------------------------------------------------------------
check_redis() {
    if command -v redis-cli &>/dev/null; then
        if response=$(redis-cli \
            -h "$REDIS_HOST" \
            -p "$REDIS_PORT" \
            --no-auth-warning \
            --pipe-timeout "$TIMEOUT" \
            ping 2>/dev/null); then
            if [[ "$response" == "PONG" ]]; then
                # Get memory info
                local mem_used
                mem_used=$(redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" \
                    info memory 2>/dev/null | \
                    grep "used_memory_human" | \
                    cut -d: -f2 | tr -d '[:space:]' || echo "?")
                mark_healthy "redis" "${REDIS_HOST}:${REDIS_PORT} — memory: ${mem_used}"
            else
                mark_unhealthy "redis" "Unexpected ping response: ${response}"
            fi
        else
            mark_unhealthy "redis" "Connection failed — ${REDIS_HOST}:${REDIS_PORT}"
        fi
    elif docker compose ps redis 2>/dev/null | grep -q "running"; then
        if docker compose exec -T redis redis-cli ping 2>/dev/null | grep -q "PONG"; then
            mark_healthy "redis" "Healthy via Docker"
        else
            mark_unhealthy "redis" "Ping failed in Docker container"
        fi
    else
        mark_warning "redis" "Cannot check — redis-cli not found and no Docker container"
    fi
}

# ---------------------------------------------------------------------------
# Check: Celery Workers
# ---------------------------------------------------------------------------
check_celery() {
    if docker compose ps celery-worker 2>/dev/null | grep -q "running"; then
        if docker compose exec -T celery-worker \
            celery -A src.workers.celery_app inspect ping \
            --timeout 5 &>/dev/null; then
            local worker_count
            worker_count=$(docker compose exec -T celery-worker \
                celery -A src.workers.celery_app inspect active_queues \
                --timeout 5 2>/dev/null | \
                grep -c "transport:" || echo "?")
            mark_healthy "celery" "Worker responding — ${worker_count} worker(s)"
        else
            mark_warning "celery" "Worker not responding to ping"
        fi
    else
        mark_warning "celery" "Container not running or not using Docker"
    fi
}

# ---------------------------------------------------------------------------
# Check: Nginx
# ---------------------------------------------------------------------------
check_nginx() {
    if docker compose ps nginx 2>/dev/null | grep -q "running"; then
        if docker compose exec -T nginx nginx -t &>/dev/null; then
            local http_code
            http_code=$(curl -so /dev/null -w "%{http_code}" \
                --max-time "$TIMEOUT" \
                "http://localhost:80/nginx-health" 2>/dev/null || echo "000")
            if [[ "$http_code" == "200" ]]; then
                mark_healthy "nginx" "Config valid — HTTP 200 on health endpoint"
            else
                mark_warning "nginx" "Config valid — health endpoint returned HTTP ${http_code}"
            fi
        else
            mark_unhealthy "nginx" "Nginx config test failed"
        fi
    else
        mark_warning "nginx" "Container not running (may be intentional in direct-mode)"
    fi
}

# ---------------------------------------------------------------------------
# Run all checks
# ---------------------------------------------------------------------------
check_api
check_web
check_postgres
check_redis
check_celery
check_nginx

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
if [[ "$QUIET_MODE" == "true" ]]; then
    if [[ "$OVERALL_HEALTHY" == "true" ]]; then
        exit 0
    else
        exit 1
    fi
fi

if [[ "$JSON_MODE" == "true" ]]; then
    TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    echo "{"
    echo "  \"timestamp\": \"${TIMESTAMP}\","
    echo "  \"overall\": \"$([ "$OVERALL_HEALTHY" == "true" ] && echo healthy || echo unhealthy)\","
    echo "  \"services\": {"
    FIRST=true
    for svc in api web postgres redis celery nginx; do
        if [[ "$FIRST" == "false" ]]; then echo ","; fi
        echo -n "    \"${svc}\": {"
        echo -n "\"status\": \"${SERVICE_STATUS[$svc]:-unknown}\","
        echo -n "\"detail\": \"${SERVICE_DETAILS[$svc]:-}\""
        echo -n "}"
        FIRST=false
    done
    echo ""
    echo "  }"
    echo "}"
    exit 0
fi

# ---------------------------------------------------------------------------
# Human-readable output
# ---------------------------------------------------------------------------
echo ""
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BOLD}  Aura Services Health Report${NC}"
echo -e "${BOLD}  $(date -u +"%Y-%m-%d %H:%M:%S UTC")${NC}"
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

for svc in api web postgres redis celery nginx; do
    status="${SERVICE_STATUS[$svc]:-unknown}"
    detail="${SERVICE_DETAILS[$svc]:-}"

    case "$status" in
        healthy)
            icon="${GREEN}●${NC}"
            label="${GREEN}HEALTHY${NC} "
            ;;
        degraded)
            icon="${YELLOW}◐${NC}"
            label="${YELLOW}DEGRADED${NC}"
            ;;
        unhealthy)
            icon="${RED}○${NC}"
            label="${RED}UNHEALTHY${NC}"
            ;;
        *)
            icon="${BLUE}?${NC}"
            label="${BLUE}UNKNOWN${NC} "
            ;;
    esac

    printf "  %b  %-12s %b  %s\n" "$icon" "$(echo "$svc" | tr '[:lower:]' '[:upper:]')" "$label" "$detail"
done

echo ""
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

if [[ "$OVERALL_HEALTHY" == "true" ]]; then
    echo -e "${GREEN}${BOLD}  Overall: ALL SERVICES HEALTHY${NC}"
    echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    exit 0
else
    echo -e "${RED}${BOLD}  Overall: ONE OR MORE SERVICES UNHEALTHY${NC}"
    echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    exit 1
fi
