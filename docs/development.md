# Aura — Developer Guide

## Prerequisites

| Tool | Minimum Version | Install |
|------|----------------|---------|
| Docker | 24.0 | [docs.docker.com](https://docs.docker.com/get-docker/) |
| Docker Compose | v2 (plugin) | Bundled with Docker Desktop |
| Node.js | 20.0 | [nodejs.org](https://nodejs.org) or `nvm` |
| Python | 3.12 | [python.org](https://python.org) or `pyenv` |
| Make | any | Pre-installed on macOS/Linux |
| Git | 2.x | Pre-installed or [git-scm.com](https://git-scm.com) |

---

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/your-org/aura.git
cd aura
```

### 2. Run the setup script (recommended)

```bash
./infrastructure/scripts/setup-dev.sh
```

This single command:
- Checks prerequisites
- Creates `.env` from `.env.example`
- Installs Node.js dependencies
- Creates Python virtual environment
- Installs Python dependencies
- Builds Docker images
- Starts PostgreSQL and Redis
- Runs database migrations
- Starts all services

### 3. Manual setup (alternative)

```bash
# Copy environment files
cp .env.example .env
cp apps/web/.env.local.example apps/web/.env.local

# Edit .env with your values
$EDITOR .env

# Install dependencies
npm install
cd apps/api && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
cd ../..

# Start services
make dev
```

---

## Project Structure

```
aura/
├── apps/
│   ├── api/               FastAPI backend
│   │   ├── src/
│   │   │   ├── core/      Config, DB, security, middleware
│   │   │   ├── modules/   Feature modules (auth, users, projects)
│   │   │   ├── repositories/  Data access layer
│   │   │   ├── services/  Business logic layer
│   │   │   └── workers/   Celery background tasks
│   │   ├── alembic/       Database migrations
│   │   ├── tests/         pytest tests
│   │   └── main.py        App factory
│   │
│   └── web/               Next.js 15 frontend
│       └── src/
│           ├── app/       Next.js App Router pages
│           ├── components/ Reusable UI components
│           ├── features/  Feature-specific components
│           ├── hooks/     Custom React hooks
│           ├── lib/       Utilities, API client
│           ├── services/  API call functions
│           ├── store/     Zustand state stores
│           └── types/     TypeScript types
│
├── packages/
│   └── shared/            Shared TypeScript types + utilities
│
├── infrastructure/
│   ├── docker/            Docker config files
│   └── scripts/           Dev and ops shell scripts
│
└── docs/                  Project documentation
```

---

## Environment Variables

### Root `.env` (affects all services via Docker Compose)

| Variable | Description | Default |
|----------|-------------|---------|
| `ENVIRONMENT` | `development\|staging\|production` | `development` |
| `POSTGRES_USER` | Database username | `aura` |
| `POSTGRES_PASSWORD` | Database password | `aura_dev_password` |
| `POSTGRES_DB` | Database name | `aura_db` |
| `JWT_SECRET_KEY` | JWT signing key (min 32 chars) | auto-generated |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT access token lifetime | `15` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | JWT refresh token lifetime | `7` |
| `SMTP_HOST` | Email SMTP host | `smtp.gmail.com` |
| `SMTP_USER` | Email username | empty |
| `NEXT_PUBLIC_API_URL` | Backend URL (browser-accessible) | `http://localhost:8000` |

See `.env.example` for the complete list.

---

## Running the Application

```bash
make dev          # Start all services (hot reload enabled)
make stop         # Stop all services
make restart      # Restart all services
make logs         # Tail all logs
make logs-api     # Tail API logs only
make logs-web     # Tail web logs only
```

After starting:

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

Optional tools (requires `--profile tools`):
```bash
make dev-tools    # Start pgAdmin + Redis Commander
```

| Tool | URL |
|------|-----|
| pgAdmin | http://localhost:5050 |
| Redis Commander | http://localhost:8081 |

---

## Database Migrations

```bash
# Apply all pending migrations
make migrate

# Create a new migration (auto-detect from model changes)
make migrate-create MSG="add user oauth providers table"

# Rollback one migration
make migrate-down

# View migration history
make migrate-history
```

### Direct Alembic usage (from apps/api/):

```bash
cd apps/api
source .venv/bin/activate

alembic upgrade head          # Apply all
alembic upgrade +1            # Apply one
alembic downgrade -1          # Rollback one
alembic current               # Show current revision
alembic history               # Show history
alembic revision -m "msg"     # Create empty migration
alembic revision --autogenerate -m "msg"  # Auto-generate from models
```

**Important**: Always review auto-generated migrations before applying. Alembic may miss certain changes (column type changes, check constraints, etc.).

---

## Running Tests

```bash
make test         # Run all tests
make test-api     # Backend tests only (in Docker)
make test-api-local  # Backend tests (local venv, needs local DB)
make test-web     # Frontend tests only
```

### Backend tests (pytest)

```bash
cd apps/api
source .venv/bin/activate
pytest tests/ -v                          # All tests, verbose
pytest tests/unit/ -v                     # Unit tests only
pytest tests/integration/ -v              # Integration tests
pytest tests/ --cov=src -v               # With coverage report
pytest tests/ -k "test_auth" -v          # Filter by name
pytest tests/ -x                         # Stop on first failure
```

### Frontend tests (Vitest)

```bash
cd apps/web
npm test           # Watch mode
npm test -- --run  # Run once
npm test -- --coverage  # With coverage
```

---

## Code Style

### Python (Backend)

Style is enforced by pre-commit hooks. To run manually:

```bash
cd apps/api
source .venv/bin/activate
black .           # Format
isort .           # Sort imports
flake8 src/       # Lint
mypy src/         # Type check
```

Configuration in `apps/api/pyproject.toml`.

Key rules:
- Line length: 100
- Docstrings: Google style (but keep them minimal)
- Type annotations: required on all public functions
- No wildcard imports
- No `print()` statements — use `structlog`

### TypeScript (Frontend)

```bash
cd apps/web
npm run lint       # ESLint
npm run format     # Prettier
npx tsc --noEmit   # Type check
```

Key rules:
- No `any` types
- Explicit return types on exported functions
- `'use client'` only where absolutely needed — prefer server components
- Import order: React → Next.js → third-party → internal (@/)

---

## Git Workflow

### Branch Naming

```
feature/short-description    # New features
fix/short-description        # Bug fixes
refactor/short-description   # Refactors
docs/short-description       # Documentation
chore/short-description      # Build/tooling
```

### Commit Convention (Conventional Commits)

```
feat: add project archiving endpoint
fix: handle refresh token rotation race condition
refactor: extract email service from auth service
docs: add API authentication section
test: add integration tests for project members
chore: update Python dependencies
```

### PR Process

1. Create branch from `develop`
2. Make changes with focused commits
3. Run `make lint` and `make test` — both must pass
4. Open PR against `develop`
5. At least one review required
6. Squash merge preferred for feature branches

### Branch Protection

- `main`: production branch, requires PR + review + CI pass
- `develop`: integration branch, requires CI pass

---

## Development Workflow

### Adding a New Module

1. Create the module directory:
   ```bash
   mkdir -p apps/api/src/modules/your_module
   touch apps/api/src/modules/your_module/{__init__,models,schemas,router}.py
   ```

2. Define the SQLAlchemy model in `models.py`

3. Create Alembic migration:
   ```bash
   make migrate-create MSG="add your_module tables"
   ```

4. Define Pydantic schemas in `schemas.py`

5. Create repository in `src/repositories/your_module_repository.py`

6. Create service in `src/services/your_module_service.py`

7. Create router in `modules/your_module/router.py`

8. Register router in `src/api/v1/router.py`

9. Write tests in `tests/integration/test_your_module.py`

### Adding a New Frontend Page

1. Create the page file in the appropriate route group:
   ```bash
   mkdir -p apps/web/src/app/(dashboard)/your-page
   touch apps/web/src/app/(dashboard)/your-page/page.tsx
   ```

2. Add navigation link in `src/components/common/layout/app-sidebar.tsx`

3. Add the service calls in `src/services/`

4. Add React Query hooks in `src/hooks/`

5. Create feature components in `src/features/your-feature/`

---

## Debugging

### API Logs

```bash
make logs-api
# or
docker compose exec api cat /tmp/aura-api.log
```

### Database Shell

```bash
make shell-db
# Then: SELECT * FROM users LIMIT 5;
```

### Redis Shell

```bash
make shell-redis
# Then: KEYS * and GET aura:*
```

### API Interactive Shell

```bash
make shell-api
# Then: python -c "from src.core.config import get_settings; print(get_settings())"
```

### Celery Worker Logs

```bash
docker compose logs celery-worker -f
```
