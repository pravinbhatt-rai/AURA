#!/bin/bash
# ─── Aura Platform — Start Script ────────────────────────────────────────────
# Usage: ./start.sh
# Starts: PostgreSQL → Redis → Backend API → Frontend

set -e
CYAN='\033[0;36m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

ROOT="$(cd "$(dirname "$0")" && pwd)"
export PATH="/opt/homebrew/opt/postgresql@16/bin:/opt/homebrew/bin:$PATH"

log()  { echo -e "${CYAN}[aura]${NC} $*"; }
ok()   { echo -e "${GREEN}[ok]${NC}   $*"; }
warn() { echo -e "${YELLOW}[warn]${NC} $*"; }

echo ""
echo -e "${CYAN}╔══════════════════════════════════════╗${NC}"
echo -e "${CYAN}║        Aura Platform — Starting      ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════╝${NC}"
echo ""

# ── 1. PostgreSQL ─────────────────────────────────────────────────────────────
log "Starting PostgreSQL..."
if pg_ctl status -D /tmp/aura-pgdata > /dev/null 2>&1; then
  ok "PostgreSQL already running"
else
  pg_ctl start -D /tmp/aura-pgdata -l /tmp/aura-pg.log -o "-p 5432" -s \
    && ok "PostgreSQL started" \
    || { echo -e "${RED}[error]${NC} PostgreSQL failed to start. Check: /tmp/aura-pg.log"; exit 1; }
fi

# ── 2. Redis ──────────────────────────────────────────────────────────────────
log "Starting Redis..."
if redis-cli ping > /dev/null 2>&1; then
  ok "Redis already running"
else
  redis-server --daemonize yes --logfile /tmp/aura-redis.log \
    && ok "Redis started" \
    || { echo -e "${RED}[error]${NC} Redis failed to start"; exit 1; }
fi

# ── 3. Backend API ────────────────────────────────────────────────────────────
log "Starting Backend API..."
cd "$ROOT/apps/api"

if ! [ -d ".venv" ]; then
  echo -e "${RED}[error]${NC} Python venv not found. Run setup first: docs/SETUP.md"
  exit 1
fi

source .venv/bin/activate

# Kill any existing API process
pkill -f "uvicorn main" 2>/dev/null || true
sleep 1

# Start with .env auto-loaded (pydantic-settings reads apps/api/.env)
nohup uvicorn main:app --host 0.0.0.0 --port 8000 \
  > /tmp/aura-api.log 2>&1 &
API_PID=$!
echo $API_PID > /tmp/aura-api.pid

# Wait for API to be ready
for i in {1..15}; do
  sleep 1
  if curl -s http://localhost:8000/health/live > /dev/null 2>&1; then
    ok "Backend API started (pid $API_PID) → http://localhost:8000"
    ok "API docs → http://localhost:8000/docs"
    break
  fi
  if [ $i -eq 15 ]; then
    echo -e "${RED}[error]${NC} API failed to start. Logs:"
    tail -20 /tmp/aura-api.log
    exit 1
  fi
done

# ── 4. Frontend ───────────────────────────────────────────────────────────────
log "Starting Frontend..."
cd "$ROOT"

# Monorepo: next lives in root node_modules, install from root if missing
if ! [ -f "$ROOT/node_modules/.bin/next" ]; then
  log "Installing Node dependencies (first run)..."
  npm install --quiet || { echo -e "${RED}[error]${NC} npm install failed"; exit 1; }
fi

pkill -f "next dev" 2>/dev/null || true
sleep 1

NEXT_PUBLIC_API_URL=http://localhost:8000 \
NEXT_PUBLIC_APP_URL=http://localhost:3000 \
nohup npm run dev --workspace=apps/web > /tmp/aura-web.log 2>&1 &
WEB_PID=$!
echo $WEB_PID > /tmp/aura-web.pid

# Wait for frontend to be ready
for i in {1..20}; do
  sleep 2
  if curl -s -o /dev/null -w "%{http_code}" http://localhost:3000 2>/dev/null | grep -q "200\|304"; then
    ok "Frontend started (pid $WEB_PID) → http://localhost:3000"
    break
  fi
  if [ $i -eq 20 ]; then
    warn "Frontend is taking longer than usual. It may still be compiling."
    warn "Check: tail -f /tmp/aura-web.log"
  fi
done

# ── Done ──────────────────────────────────────────────────────────────────────
cd "$ROOT"
echo ""
echo -e "${GREEN}╔══════════════════════════════════════╗${NC}"
echo -e "${GREEN}║       Aura is running! 🚀            ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════╝${NC}"
echo ""
echo -e "  Frontend  →  ${CYAN}http://localhost:3000${NC}"
echo -e "  Backend   →  ${CYAN}http://localhost:8000${NC}"
echo -e "  API Docs  →  ${CYAN}http://localhost:8000/docs${NC}"
echo ""
echo -e "  Logs:"
echo -e "    API      →  tail -f /tmp/aura-api.log"
echo -e "    Frontend →  tail -f /tmp/aura-web.log"
echo ""
echo -e "  To stop:   ${YELLOW}./stop.sh${NC}"
echo ""
