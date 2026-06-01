#!/bin/bash
# ─── Aura Platform — Cloud Mode ───────────────────────────────────────────────
# Uses cloud databases (Supabase + Upstash) — no local postgres/redis needed
# See: docs/CLOUD_DATABASE_SETUP.md

ROOT="$(cd "$(dirname "$0")" && pwd)"
CYAN='\033[0;36m'; GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'

echo ""
echo -e "${CYAN}╔══════════════════════════════════════╗${NC}"
echo -e "${CYAN}║    Aura — Cloud Mode Starting        ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════╝${NC}"
echo ""

# ── Backend API ────────────────────────────────────────────────────────────────
echo -e "${CYAN}[aura]${NC} Starting Backend API..."
cd "$ROOT/apps/api"

if ! [ -d ".venv" ]; then
  echo -e "${RED}[error]${NC} Python venv not found. See docs/SETUP.md"
  exit 1
fi

source .venv/bin/activate
pkill -f "uvicorn main" 2>/dev/null || true
sleep 1

nohup uvicorn main:app --host 0.0.0.0 --port 8000 > /tmp/aura-api.log 2>&1 &
API_PID=$!

for i in {1..15}; do
  sleep 1
  if curl -s http://localhost:8000/health/live > /dev/null 2>&1; then
    echo -e "${GREEN}[ok]${NC}   Backend API (pid $API_PID) → http://localhost:8000"
    break
  fi
  if [ $i -eq 15 ]; then
    echo -e "${RED}[error]${NC} API failed. Logs:"; tail -15 /tmp/aura-api.log; exit 1
  fi
done

# ── Frontend ───────────────────────────────────────────────────────────────────
echo -e "${CYAN}[aura]${NC} Starting Frontend..."
cd "$ROOT"

if ! [ -f "node_modules/.bin/next" ]; then
  echo -e "${CYAN}[aura]${NC} Installing Node dependencies..."
  npm install --quiet
fi

pkill -f "next dev" 2>/dev/null || true
sleep 1

NEXT_PUBLIC_API_URL=http://localhost:8000 \
NEXT_PUBLIC_APP_URL=http://localhost:3000 \
nohup npm run dev --workspace=apps/web > /tmp/aura-web.log 2>&1 &
WEB_PID=$!

for i in {1..20}; do
  sleep 2
  if curl -s -o /dev/null -w "%{http_code}" http://localhost:3000 | grep -q "200\|304"; then
    echo -e "${GREEN}[ok]${NC}   Frontend (pid $WEB_PID) → http://localhost:3000"
    break
  fi
  [ $i -eq 20 ] && echo -e "${CYAN}[aura]${NC} Frontend still compiling (tail -f /tmp/aura-web.log)"
done

echo ""
echo -e "${GREEN}╔══════════════════════════════════════╗${NC}"
echo -e "${GREEN}║       Aura is running! 🚀            ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════╝${NC}"
echo ""
echo -e "  Frontend  →  ${CYAN}http://localhost:3000${NC}"
echo -e "  Backend   →  ${CYAN}http://localhost:8000${NC}"
echo -e "  API Docs  →  ${CYAN}http://localhost:8000/docs${NC}"
echo ""
echo -e "  Stop:  ${CYAN}./stop.sh${NC}"
echo ""
