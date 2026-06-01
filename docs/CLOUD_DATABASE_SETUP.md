# Aura — Cloud Database Setup

Run Aura without installing anything locally. Use free cloud services for PostgreSQL and Redis.

**Recommended stack (all free tier):**
- **PostgreSQL** → [Supabase](https://supabase.com) — 500 MB free, no credit card
- **Redis** → [Upstash](https://upstash.com) — 10,000 requests/day free

---

## Step 1 — PostgreSQL on Supabase

### 1. Create account
Go to [supabase.com](https://supabase.com) → Sign up (GitHub login works)

### 2. Create a project
- Click **New project**
- Name: `aura`
- Database password: create a strong password and **save it**
- Region: pick the closest to you
- Click **Create new project** (takes ~2 minutes)

### 3. Get your connection string
- Go to your project → **Settings** (gear icon) → **Database**
- Scroll to **Connection string** section
- Select **URI** tab
- Copy the connection string — it looks like:
  ```
  postgresql://postgres:[YOUR-PASSWORD]@db.xxxxxxxxxxxx.supabase.co:5432/postgres
  ```
- Replace `[YOUR-PASSWORD]` with the password you set

### 4. Enable required extensions
- Go to **SQL Editor** in the left sidebar
- Run this SQL:
  ```sql
  CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
  CREATE EXTENSION IF NOT EXISTS "pgcrypto";
  ```

---

## Step 2 — Redis on Upstash

### 1. Create account
Go to [upstash.com](https://upstash.com) → Sign up

### 2. Create a Redis database
- Click **Create Database**
- Name: `aura-cache`
- Type: **Regional** (free tier)
- Region: pick the closest
- Click **Create**

### 3. Get your Redis URL
- Click on your database
- Go to **Details** tab
- Copy the **UPSTASH_REDIS_URL** — it looks like:
  ```
  rediss://default:xxxxxxxxxxxxxxxx@global-xx-xxxxx-xxxxx.upstash.io:6379
  ```

---

## Step 3 — Update apps/api/.env

Open `/Users/pravinbhattarai/Desktop/AURA/apps/api/.env` and replace the database/redis lines:

```bash
# ── Replace these lines ──────────────────────────────────────────────────────

# OLD (local):
# POSTGRESQL_URL=postgresql://aura@localhost:5432/aura_db
# ASYNC_DATABASE_URL=postgresql+asyncpg://aura@localhost:5432/aura_db
# REDIS_URL=redis://localhost:6379/0
# CELERY_BROKER_URL=redis://localhost:6379/1
# CELERY_RESULT_BACKEND=redis://localhost:6379/2

# NEW (cloud) — paste your actual URLs:
POSTGRESQL_URL=postgresql://postgres:[PASSWORD]@db.xxxx.supabase.co:5432/postgres
ASYNC_DATABASE_URL=postgresql+asyncpg://postgres:[PASSWORD]@db.xxxx.supabase.co:5432/postgres

REDIS_URL=rediss://default:[TOKEN]@global-xx-xxxxx.upstash.io:6379
CELERY_BROKER_URL=rediss://default:[TOKEN]@global-xx-xxxxx.upstash.io:6379
CELERY_RESULT_BACKEND=rediss://default:[TOKEN]@global-xx-xxxxx.upstash.io:6379
```

> **Note:** Supabase uses `postgresql+asyncpg://` for async. Upstash uses `rediss://` (with double s = TLS).

---

## Step 4 — Run database migrations

With cloud databases, you still need to run the migrations once to create all the tables.

```bash
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
alembic upgrade head
```

You should see:
```
Running upgrade  -> 001, Initial schema
Running upgrade 001 -> 002, Repository Intelligence
Running upgrade 002 -> 003, Analysis Engine
Running upgrade 003 -> 004, Evaluation Engine
Running upgrade 004 -> 005, Optimization Engine
Running upgrade 005 -> 006, Deployment Platform
```

---

## Step 5 — Start (no local databases needed)

```bash
cd /Users/pravinbhattarai/Desktop/AURA
./start-cloud.sh
```

The `start-cloud.sh` script starts only the API and frontend — no PostgreSQL or Redis locally.

---

## start-cloud.sh

Create this file at the project root (already done if you pulled latest):

```bash
#!/bin/bash
# Start Aura with cloud databases (no local postgres/redis needed)

ROOT="$(cd "$(dirname "$0")" && pwd)"
CYAN='\033[0;36m'; GREEN='\033[0;32m'; NC='\033[0m'

echo -e "${CYAN}[aura]${NC} Starting API (cloud databases)..."
cd "$ROOT/apps/api" && source .venv/bin/activate
pkill -f "uvicorn main" 2>/dev/null; sleep 1
nohup uvicorn main:app --host 0.0.0.0 --port 8000 > /tmp/aura-api.log 2>&1 &

for i in {1..15}; do
  sleep 1
  curl -s http://localhost:8000/health/live > /dev/null 2>&1 && break
done
echo -e "${GREEN}[ok]${NC}   API → http://localhost:8000"

echo -e "${CYAN}[aura]${NC} Starting Frontend..."
cd "$ROOT"
pkill -f "next dev" 2>/dev/null; sleep 1
NEXT_PUBLIC_API_URL=http://localhost:8000 nohup npm run dev --workspace=apps/web > /tmp/aura-web.log 2>&1 &

for i in {1..20}; do
  sleep 2
  curl -s -o /dev/null -w "%{http_code}" http://localhost:3000 | grep -q "200" && break
done
echo -e "${GREEN}[ok]${NC}   Frontend → http://localhost:3000"
echo -e "${GREEN}Done.${NC} Open http://localhost:3000"
```

---

## Verify it works

Check the health endpoint shows database connected:
```bash
curl http://localhost:8000/health
```

Expected:
```json
{
  "status": "healthy",
  "services": {
    "database": { "status": "healthy", "connected": true },
    "redis":    { "status": "healthy", "connected": true }
  }
}
```

---

## Troubleshooting

### "connection refused" on database
- Make sure you copied the full Supabase connection string including password
- Check that the password has no special characters that need URL-encoding
- In Supabase: Settings → Database → check **Connection pooling** is disabled for direct connection

### "SSL required" error
Supabase requires SSL. Add `?sslmode=require` to the connection string:
```
postgresql+asyncpg://postgres:pass@db.xxx.supabase.co:5432/postgres?ssl=true
```

### Redis connection fails
Upstash uses TLS — make sure the URL starts with `rediss://` (double s), not `redis://`.

### Migration fails
If alembic can't connect, test the connection first:
```bash
cd apps/api && source .venv/bin/activate
python3.12 -c "
import asyncio, asyncpg
async def test():
    conn = await asyncpg.connect('postgresql://postgres:PASS@db.xxx.supabase.co:5432/postgres?ssl=require')
    print('Connected:', await conn.fetchval('SELECT version()'))
    await conn.close()
asyncio.run(test())
"
```

---

## Cost summary

| Service | Free tier | Paid starts at |
|---|---|---|
| Supabase (PostgreSQL) | 500 MB, 2 projects | $25/month |
| Upstash (Redis) | 10K req/day, 256 MB | $0.20 per 100K req |

For development and testing, the free tiers are more than enough.
