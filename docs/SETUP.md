# Aura Platform — Complete Setup Guide

Everything you need to get Aura running from scratch.

> **Note on Docker Desktop**: Docker Desktop requires manual installation via DMG (the `brew install --cask docker-desktop` download requires sudo in a terminal). If Docker Desktop is not available, you can use Homebrew to install PostgreSQL 16 and Redis directly and run the stack locally (see [Run Services Individually](#run-services-individually-without-docker)).

---

## Prerequisites

Install these before doing anything else.

### Required

| Tool | Version | Install |
|---|---|---|
| **Node.js** | 20+ | [nodejs.org](https://nodejs.org) or `brew install node` |
| **Python** | 3.12+ | `brew install python@3.12` |
| **Git** | 2.x | Pre-installed or `brew install git` |

### For Docker-based setup

| Tool | Version | Install |
|---|---|---|
| **Docker Desktop** | 24.0+ | [docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/) — **must be installed via DMG, requires sudo** |
| **Docker Compose** | v2 (plugin) | Bundled with Docker Desktop |

### Alternative: Homebrew (no Docker needed)

```bash
brew install python@3.12 postgresql@16 redis
brew services start postgresql@16
brew services start redis
```

### Verify everything is installed

```bash
docker --version        # Docker version 24.x.x
docker compose version  # Docker Compose version v2.x.x
node --version          # v20.x.x
python3 --version       # Python 3.12.x
git --version           # git version 2.x.x
```

---

## Step 1 — Clone the Repository

```bash
git clone https://github.com/your-org/aura.git
cd aura
```

Or if you already have the folder:

```bash
cd /Users/pravinbhattarai/Desktop/AURA
```

---

## Step 2 — Environment Configuration

### Create your .env file

```bash
cp .env.example .env
```

### Required changes in `.env`

Open `.env` and set at minimum:

```bash
# Generate a strong secret key (run this command):
# openssl rand -hex 32

JWT_SECRET_KEY=<paste-output-of-openssl-command-here>
```

All other values have working defaults for local development.

### Optional — set up external services

For embeddings + semantic search (optional in dev):
```bash
OPENAI_API_KEY=sk-...          # Get from platform.openai.com
```

For GitHub repository import:
```bash
GITHUB_CLIENT_ID=...           # Create at github.com/settings/apps
GITHUB_CLIENT_SECRET=...
```

### Frontend environment

```bash
cp apps/web/.env.local.example apps/web/.env.local
# The defaults work for local development - no changes needed
```

---

## Step 3 — Start the Platform

### Option A — One-command setup (recommended for first time)

```bash
./infrastructure/scripts/setup-dev.sh
```

This script:
1. Checks all prerequisites
2. Creates `.env` if missing
3. Installs Node.js dependencies
4. Creates Python virtual environment
5. Installs Python dependencies
6. Builds Docker images
7. Starts PostgreSQL and Redis
8. Runs all database migrations
9. Starts all services

### Option B — Manual setup

```bash
# Install Node dependencies
npm install

# Install Python dependencies (creates .venv in apps/api/)
cd apps/api
python3 -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cd ../..

# Build Docker images
docker compose build

# Start database + cache
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis

# Wait ~10 seconds for postgres to be ready, then run migrations
cd apps/api && source .venv/bin/activate && alembic upgrade head && cd ../..

# Start everything
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

---

## Step 4 — Access the Platform

Once running, open:

| Service | URL | Notes |
|---|---|---|
| **Frontend** | http://localhost:3000 | Main Aura UI |
| **API** | http://localhost:8000 | FastAPI backend |
| **API Docs** | http://localhost:8000/docs | Swagger UI |
| **ReDoc** | http://localhost:8000/redoc | Alternative API docs |
| **pgAdmin** | http://localhost:5050 | Database UI (optional) |
| **Redis Commander** | http://localhost:8081 | Cache UI (optional) |

Start optional tools:
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile tools up -d
```

---

## Step 5 — Create Your First Account

1. Open http://localhost:3000
2. Click **Get Started** or go to http://localhost:3000/register
3. Enter your name, email, and password
4. You're in — create your first project from the dashboard

---

## Daily Development Commands

All commands run from the project root `/Users/pravinbhattarai/Desktop/AURA`.

### Start / Stop

```bash
make dev          # Start all services (hot reload enabled)
make stop         # Stop all services
make restart      # Restart all services
make logs         # Tail all service logs
make logs-api     # Tail API logs only
make logs-web     # Tail web logs only
```

### Database

```bash
make migrate                              # Apply pending migrations
make migrate-create MSG="add my table"    # Create new migration
make migrate-down                         # Rollback one migration
make shell-db                            # Open psql shell
```

### Testing

```bash
make test         # Run all tests (backend + frontend)
make test-api     # Backend tests only (pytest)
make test-web     # Frontend tests only (vitest)
```

### Code Quality

```bash
make lint         # Run all linters (flake8, mypy, eslint, tsc)
make format       # Auto-format all code (black, isort, prettier)
```

### Utilities

```bash
make shell-api    # Open shell inside API container
make shell-redis  # Open redis-cli
make health       # Check all services are running
make clean        # DANGEROUS: stop + delete all Docker volumes
make seed         # Seed development data (sample users + projects)
```

---

## Run Services Individually (without Docker)

If you prefer running services directly on your machine:

### Backend API

```bash
cd apps/api
source .venv/bin/activate

# Make sure postgres + redis are running (via Docker):
docker compose up -d postgres redis

# Run migrations
alembic upgrade head

# Start API server (hot reload)
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

```bash
cd apps/web
npm install
npm run dev
```

Open http://localhost:3000

### Celery Worker (background jobs)

```bash
cd apps/api
source .venv/bin/activate
celery -A src.workers.celery_app worker \
  --loglevel=debug \
  --concurrency=2 \
  --queues=default,emails,repository_processing,embeddings,analysis,evaluation,optimization,deployments
```

---

## Database Migrations (Detailed)

```bash
# Apply all pending migrations
cd apps/api && alembic upgrade head

# Check current migration
alembic current

# View history
alembic history --verbose

# Roll back one
alembic downgrade -1

# Roll back to specific revision
alembic downgrade 003

# Create a new migration from model changes
alembic revision --autogenerate -m "add xyz table"

# Create an empty migration
alembic revision -m "manual change"
```

---

## Environment Variables Reference

All variables are in `.env` (copy from `.env.example`).

### Critical (must change in production)

| Variable | Default | Description |
|---|---|---|
| `JWT_SECRET_KEY` | auto-generated | JWT signing key — use `openssl rand -hex 32` |
| `POSTGRES_PASSWORD` | `aura_dev_password` | Database password |

### Database

| Variable | Default | Description |
|---|---|---|
| `POSTGRES_USER` | `aura` | Database username |
| `POSTGRES_DB` | `aura_db` | Database name |
| `POSTGRES_HOST` | `localhost` | Database host |
| `POSTGRES_PORT` | `5432` | Database port |
| `DATABASE_URL` | (auto) | Full async database URL |

### Redis

| Variable | Default | Description |
|---|---|---|
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `CELERY_BROKER_URL` | `redis://localhost:6379/1` | Celery broker |

### JWT

| Variable | Default | Description |
|---|---|---|
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |

### Email (optional in dev — logs to console)

| Variable | Default | Description |
|---|---|---|
| `SMTP_HOST` | `smtp.gmail.com` | SMTP server |
| `SMTP_PORT` | `587` | SMTP port |
| `SMTP_USER` | empty | Email username |
| `SMTP_PASSWORD` | empty | Email password |
| `EMAIL_FROM` | `noreply@aura.dev` | Sender address |

### AI / External APIs (optional)

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | For embeddings + semantic search |
| `GITHUB_CLIENT_ID` | For GitHub OAuth |
| `GITHUB_CLIENT_SECRET` | For GitHub OAuth |
| `QDRANT_HOST` | Qdrant vector DB host (default: localhost) |

### Frontend

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend URL (browser-accessible) |
| `NEXT_PUBLIC_APP_URL` | `http://localhost:3000` | Frontend URL |

---

## Troubleshooting

### Port already in use

```bash
# Find what's using the port
lsof -i :3000
lsof -i :8000
lsof -i :5432

# Kill the process
kill -9 <PID>
```

### Database connection refused

```bash
# Check postgres is running
docker compose ps postgres

# Check postgres logs
docker compose logs postgres

# Restart postgres
docker compose restart postgres
```

### Migration fails

```bash
# Check current state
cd apps/api && alembic current

# If stuck, reset migrations (DEV ONLY — destroys all data)
docker compose exec postgres psql -U aura aura_db -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
alembic upgrade head
```

### Python package issues

```bash
cd apps/api
source .venv/bin/activate
pip install -r requirements-dev.txt --upgrade
```

### Node module issues

```bash
cd apps/web
rm -rf node_modules .next
npm install
```

### Docker image build fails

```bash
# Full rebuild without cache
docker compose build --no-cache api
docker compose build --no-cache web
```

### Reset everything (nuclear option)

```bash
make clean    # Stops containers and deletes volumes
make setup    # Rebuilds from scratch
```

---

## Project Structure

```
aura/
├── apps/
│   ├── api/                    FastAPI backend
│   │   ├── src/
│   │   │   ├── core/           Config, DB, security, middleware
│   │   │   ├── modules/        Feature modules (auth, users, projects, ...)
│   │   │   ├── repositories/   Data access layer (one per module)
│   │   │   ├── services/       Business logic (analysis, evaluation, ...)
│   │   │   └── workers/        Celery background tasks
│   │   ├── alembic/            Database migrations
│   │   └── tests/              pytest test suite
│   │
│   └── web/                    Next.js 15 frontend
│       └── src/
│           ├── app/            Pages (App Router)
│           ├── components/     Reusable UI components
│           ├── features/       Feature-specific components
│           ├── hooks/          React Query + Zustand hooks
│           ├── services/       API call functions
│           ├── store/          Zustand stores
│           └── types/          TypeScript types
│
├── packages/
│   └── shared/                 Shared TypeScript types + utilities
│
├── infrastructure/
│   ├── docker/                 PostgreSQL, Redis, Nginx configs
│   └── scripts/                Dev + ops shell scripts
│
├── docs/                       This documentation
├── .github/workflows/          CI/CD pipelines
├── docker-compose.yml          Production compose
├── docker-compose.dev.yml      Development overrides
└── Makefile                    All dev commands
```

---

## Tech Stack Summary

| Layer | Technology | Version |
|---|---|---|
| Frontend | Next.js | 15 |
| UI | TailwindCSS + shadcn/ui | 3.x |
| Server State | TanStack Query | v5 |
| Client State | Zustand | v5 |
| Forms | React Hook Form + Zod | v7 / v3 |
| Backend | FastAPI | 0.115 |
| Language | Python | 3.12 |
| ORM | SQLAlchemy | 2.0 |
| Migrations | Alembic | 1.14 |
| Database | PostgreSQL | 16 |
| Cache | Redis | 7 |
| Jobs | Celery | 5.4 |
| Auth | JWT + Argon2id | - |
| Embeddings | OpenAI text-embedding-3-small | - |
| Vector DB | Qdrant | v1.12 |
| Containers | Docker | 24+ |

---

## Getting Help

- **API documentation**: http://localhost:8000/docs
- **Build status**: `docs/BUILD_STATUS.md`
- **Architecture decisions**: `docs/architecture.md`
- **API reference**: `docs/api.md`
- **Deployment guide**: `docs/deployment.md`
