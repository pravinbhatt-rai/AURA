#!/usr/bin/env bash
# =============================================================================
# Aura - Development Environment Setup Script
# =============================================================================
set -euo pipefail

# ---------------------------------------------------------------------------
# Colors & formatting
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m' # No Color

AURA_BANNER="
${CYAN}${BOLD}
    ╔═══════════════════════════════════════╗
    ║   AURA - AI Agent Engineering         ║
    ║   Development Environment Setup       ║
    ╚═══════════════════════════════════════╝
${NC}"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
info()    { echo -e "${BLUE}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*" >&2; }
step()    { echo -e "\n${BOLD}${CYAN}▶ $*${NC}"; }

# ---------------------------------------------------------------------------
# Determine script and project root
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

echo -e "$AURA_BANNER"
info "Project root: ${PROJECT_ROOT}"

# ---------------------------------------------------------------------------
# Prerequisites check
# ---------------------------------------------------------------------------
step "Checking prerequisites..."

check_command() {
    local cmd="$1"
    local min_version="${2:-}"
    local install_hint="${3:-}"

    if ! command -v "$cmd" &>/dev/null; then
        error "Required command '${cmd}' not found."
        if [[ -n "$install_hint" ]]; then
            error "  Install: ${install_hint}"
        fi
        exit 1
    fi

    local version
    version="$("$cmd" --version 2>&1 | head -1)"
    success "${cmd} found: ${version}"
}

check_command "docker"      "" "https://docs.docker.com/get-docker/"
check_command "node"        "" "https://nodejs.org/"
check_command "python3"     "" "https://www.python.org/downloads/"
check_command "git"         "" "https://git-scm.com/"

# Check Docker daemon is running
if ! docker info &>/dev/null; then
    error "Docker daemon is not running. Please start Docker and try again."
    exit 1
fi
success "Docker daemon is running"

# Check Docker Compose
if docker compose version &>/dev/null; then
    success "Docker Compose (plugin): $(docker compose version --short)"
elif command -v docker-compose &>/dev/null; then
    warn "Using legacy docker-compose. Consider upgrading to Docker Compose plugin."
else
    error "Docker Compose not found. Install Docker Compose and try again."
    exit 1
fi

# Check Node version (>= 20)
NODE_VERSION=$(node --version | sed 's/v//')
NODE_MAJOR=$(echo "$NODE_VERSION" | cut -d. -f1)
if [[ "$NODE_MAJOR" -lt 20 ]]; then
    error "Node.js >= 20 required. Found: v${NODE_VERSION}"
    error "  Install: https://nodejs.org/ or use nvm"
    exit 1
fi
success "Node.js v${NODE_VERSION} (>= 20 required)"

# Check Python version (>= 3.12)
PYTHON_VERSION=$(python3 --version | awk '{print $2}')
PYTHON_MAJOR=$(echo "$PYTHON_VERSION" | cut -d. -f1)
PYTHON_MINOR=$(echo "$PYTHON_VERSION" | cut -d. -f2)
if [[ "$PYTHON_MAJOR" -lt 3 ]] || ([[ "$PYTHON_MAJOR" -eq 3 ]] && [[ "$PYTHON_MINOR" -lt 12 ]]); then
    error "Python >= 3.12 required. Found: ${PYTHON_VERSION}"
    error "  Install: https://www.python.org/ or use pyenv"
    exit 1
fi
success "Python ${PYTHON_VERSION} (>= 3.12 required)"

# ---------------------------------------------------------------------------
# Environment file setup
# ---------------------------------------------------------------------------
step "Setting up environment files..."

ENV_FILE="${PROJECT_ROOT}/.env"
ENV_EXAMPLE="${PROJECT_ROOT}/.env.example"

if [[ -f "$ENV_FILE" ]]; then
    warn ".env already exists — skipping copy from .env.example"
    warn "  To reset: rm ${ENV_FILE} && re-run this script"
else
    if [[ -f "$ENV_EXAMPLE" ]]; then
        cp "$ENV_EXAMPLE" "$ENV_FILE"
        success "Created .env from .env.example"
        warn "IMPORTANT: Review and update .env with your actual values before proceeding!"
    else
        error ".env.example not found at ${ENV_EXAMPLE}"
        exit 1
    fi
fi

# Also set up the API-level .env if it doesn't exist
API_ENV="${PROJECT_ROOT}/apps/api/.env"
API_ENV_EXAMPLE="${PROJECT_ROOT}/apps/api/.env.example"
if [[ ! -f "$API_ENV" ]] && [[ -f "$API_ENV_EXAMPLE" ]]; then
    cp "$API_ENV_EXAMPLE" "$API_ENV"
    success "Created apps/api/.env from apps/api/.env.example"
fi

# ---------------------------------------------------------------------------
# Install Node dependencies
# ---------------------------------------------------------------------------
step "Installing Node.js dependencies..."

cd "${PROJECT_ROOT}"
if [[ -f "package.json" ]]; then
    npm install
    success "Root Node.js dependencies installed"
fi

cd "${PROJECT_ROOT}/apps/web"
if [[ -f "package.json" ]]; then
    npm install
    success "Frontend (apps/web) dependencies installed"
fi

# ---------------------------------------------------------------------------
# Set up Python virtual environment
# ---------------------------------------------------------------------------
step "Setting up Python virtual environment..."

cd "${PROJECT_ROOT}/apps/api"
if [[ ! -d ".venv" ]]; then
    python3 -m venv .venv
    success "Python virtual environment created at apps/api/.venv"
fi

# Activate and install
source ".venv/bin/activate"
pip install --upgrade pip --quiet
pip install -r requirements-dev.txt --quiet
success "Python dependencies installed"

# Install pre-commit hooks if available
if command -v pre-commit &>/dev/null || [[ -f ".venv/bin/pre-commit" ]]; then
    cd "${PROJECT_ROOT}"
    .venv/bin/pre-commit install 2>/dev/null || pre-commit install 2>/dev/null || warn "Could not install pre-commit hooks"
    success "Pre-commit hooks installed"
fi

# ---------------------------------------------------------------------------
# Build and start Docker services
# ---------------------------------------------------------------------------
step "Building Docker images..."

cd "${PROJECT_ROOT}"
docker compose -f docker-compose.yml -f docker-compose.dev.yml build \
    --no-cache \
    --parallel \
    2>&1 | grep -E "(Step|STEP|Successfully|ERROR|error)" || true
success "Docker images built"

step "Starting Docker services..."
docker compose -f docker-compose.yml -f docker-compose.dev.yml up \
    --detach \
    --remove-orphans \
    postgres redis
success "Core services started (postgres, redis)"

# ---------------------------------------------------------------------------
# Wait for PostgreSQL to be healthy
# ---------------------------------------------------------------------------
step "Waiting for PostgreSQL to be healthy..."

MAX_RETRIES=30
RETRY_INTERVAL=2
retries=0

while [[ $retries -lt $MAX_RETRIES ]]; do
    if docker compose exec -T postgres pg_isready \
        -U "${POSTGRES_USER:-aura}" \
        -d "${POSTGRES_DB:-aura_db}" &>/dev/null; then
        success "PostgreSQL is ready!"
        break
    fi
    retries=$((retries + 1))
    info "  Attempt ${retries}/${MAX_RETRIES} — waiting ${RETRY_INTERVAL}s..."
    sleep "$RETRY_INTERVAL"
done

if [[ $retries -eq $MAX_RETRIES ]]; then
    error "PostgreSQL did not become healthy after $((MAX_RETRIES * RETRY_INTERVAL)) seconds"
    docker compose logs postgres
    exit 1
fi

# ---------------------------------------------------------------------------
# Wait for Redis to be healthy
# ---------------------------------------------------------------------------
step "Waiting for Redis to be healthy..."

retries=0
while [[ $retries -lt $MAX_RETRIES ]]; do
    if docker compose exec -T redis redis-cli ping 2>/dev/null | grep -q "PONG"; then
        success "Redis is ready!"
        break
    fi
    retries=$((retries + 1))
    info "  Attempt ${retries}/${MAX_RETRIES} — waiting ${RETRY_INTERVAL}s..."
    sleep "$RETRY_INTERVAL"
done

if [[ $retries -eq $MAX_RETRIES ]]; then
    error "Redis did not become healthy after $((MAX_RETRIES * RETRY_INTERVAL)) seconds"
    docker compose logs redis
    exit 1
fi

# ---------------------------------------------------------------------------
# Run database migrations
# ---------------------------------------------------------------------------
step "Running Alembic database migrations..."

cd "${PROJECT_ROOT}/apps/api"
PGPASSWORD="${POSTGRES_PASSWORD:-aura_dev_password}" \
ASYNC_DATABASE_URL="postgresql+asyncpg://${POSTGRES_USER:-aura}:${POSTGRES_PASSWORD:-aura_dev_password}@localhost:${POSTGRES_PORT:-5432}/${POSTGRES_DB:-aura_db}" \
POSTGRESQL_URL="postgresql://${POSTGRES_USER:-aura}:${POSTGRES_PASSWORD:-aura_dev_password}@localhost:${POSTGRES_PORT:-5432}/${POSTGRES_DB:-aura_db}" \
    .venv/bin/alembic upgrade head 2>&1

success "Database migrations applied"

# ---------------------------------------------------------------------------
# Start remaining services
# ---------------------------------------------------------------------------
step "Starting all remaining services..."

cd "${PROJECT_ROOT}"
docker compose -f docker-compose.yml -f docker-compose.dev.yml up \
    --detach \
    --remove-orphans
success "All services started"

# ---------------------------------------------------------------------------
# Final status report
# ---------------------------------------------------------------------------
echo ""
echo -e "${GREEN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}${BOLD}  Aura Development Environment is Ready!           ${NC}"
echo -e "${GREEN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "  ${CYAN}Frontend:${NC}   http://localhost:3000"
echo -e "  ${CYAN}API:${NC}        http://localhost:8000"
echo -e "  ${CYAN}API Docs:${NC}   http://localhost:8000/api/v1/docs"
echo -e "  ${CYAN}API Redoc:${NC}  http://localhost:8000/api/v1/redoc"
echo -e "  ${CYAN}Nginx:${NC}      http://localhost:80"
echo ""
echo -e "  ${YELLOW}Optional tools (run with --profile tools):${NC}"
echo -e "  ${CYAN}pgAdmin:${NC}    http://localhost:5050"
echo -e "  ${CYAN}Redis Cmd:${NC}  http://localhost:8081"
echo ""
echo -e "  ${BOLD}Useful commands:${NC}"
echo -e "  ${CYAN}make logs${NC}       Tail all service logs"
echo -e "  ${CYAN}make shell-api${NC}  Open shell in API container"
echo -e "  ${CYAN}make shell-db${NC}   Open psql shell"
echo -e "  ${CYAN}make test${NC}       Run all tests"
echo -e "  ${CYAN}make migrate${NC}    Run DB migrations"
echo ""
