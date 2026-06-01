#!/bin/bash
# ─── Aura Platform — Stop Script ─────────────────────────────────────────────
CYAN='\033[0;36m'; GREEN='\033[0;32m'; NC='\033[0m'

export PATH="/opt/homebrew/opt/postgresql@16/bin:/opt/homebrew/bin:$PATH"

echo ""
echo -e "${CYAN}[aura]${NC} Stopping all services..."

pkill -f "uvicorn main" 2>/dev/null && echo -e "${GREEN}[ok]${NC}   Backend API stopped"   || echo "       API was not running"
pkill -f "next dev"     2>/dev/null && echo -e "${GREEN}[ok]${NC}   Frontend stopped"      || echo "       Frontend was not running"
pkill -f "next-server"  2>/dev/null || true

pg_ctl stop -D /tmp/aura-pgdata -s 2>/dev/null && echo -e "${GREEN}[ok]${NC}   PostgreSQL stopped" || echo "       PostgreSQL was not running"
redis-cli shutdown       2>/dev/null && echo -e "${GREEN}[ok]${NC}   Redis stopped"         || echo "       Redis was not running"

rm -f /tmp/aura-api.pid /tmp/aura-web.pid
echo ""
echo -e "${GREEN}All stopped.${NC}"
echo ""
