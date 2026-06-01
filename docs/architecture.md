# Aura — Architecture Decision Records

## Table of Contents

1. [Overall Architecture: Modular Monolith](#1-overall-architecture-modular-monolith)
2. [Module Boundaries](#2-module-boundaries)
3. [Service Layer Pattern](#3-service-layer-pattern)
4. [Repository Pattern](#4-repository-pattern)
5. [Database Design Decisions](#5-database-design-decisions)
6. [Authentication Architecture](#6-authentication-architecture)
7. [Asynchronous Processing](#7-asynchronous-processing)
8. [State Management (Frontend)](#8-state-management-frontend)
9. [Future Migration Path](#9-future-migration-path)

---

## 1. Overall Architecture: Modular Monolith

### Decision

Aura is built as a **Modular Monolith** — a single deployable unit internally organized as independent modules.

### Rationale

| Factor | Microservices | Modular Monolith (Chosen) |
|--------|--------------|--------------------------|
| Development speed | Slow — network calls, separate deployments | Fast — function calls, one deployment |
| Debugging | Hard — distributed tracing required | Easy — single process, stack traces work |
| Operations overhead | High — Kubernetes, service mesh, etc. | Low — Docker Compose is enough |
| Team size | Large (5+ per service) | Small to medium (whole team per feature) |
| Data consistency | Complex — sagas, eventual consistency | Simple — same database transaction |
| Scaling | Per-service | Horizontal (whole app) or module extraction |

For a startup expected to scale 100 → 100,000 users, the modular monolith is the right choice until **clear service boundaries emerge from usage patterns**, not organizational wishful thinking.

### Module Boundaries

Each module in `src/modules/` is a vertical slice:

```
src/modules/
├── auth/         # Authentication & sessions
├── users/        # User profiles, API keys, audit logs
└── projects/     # Projects, members, roles
```

Future modules:
- `agents/`      — AI agent lifecycle management
- `deployments/` — Agent deployment infrastructure
- `monitoring/`  — Agent performance & observability
- `marketplace/` — Agent sharing & discovery
- `teams/`       — Organization-level management

---

## 2. Module Boundaries

Each module follows the same internal structure:

```
modules/<name>/
├── __init__.py
├── models.py      # SQLAlchemy ORM models
├── schemas.py     # Pydantic request/response schemas
└── router.py      # FastAPI route handlers
```

Cross-module dependencies flow in ONE direction:
- Routes → Services → Repositories → Models
- Services may call other Services (carefully)
- Routes NEVER import from other routes
- Models NEVER import from Services

### Dependency Rules

```
router.py
  └── imports: Service (via DI), Schemas, Deps
services/
  └── imports: Repositories, Core utilities, other Services
repositories/
  └── imports: Models, Base repository
models.py
  └── imports: Base, Mixins only
```

---

## 3. Service Layer Pattern

Services encapsulate all business logic. They:

- Take validated Pydantic schemas as input
- Return domain objects or raise typed exceptions
- Coordinate between multiple repositories
- Emit audit events
- Trigger background tasks

Services are **never called directly by models** and **never construct HTTP responses** — that's the router's job.

```python
# Good: Service takes a schema, returns a domain object
async def register(self, data: RegisterRequest) -> TokenResponse:
    ...

# Bad: Service returns an HTTP response or touches request objects
async def register(self, request: Request) -> JSONResponse:  # NO
    ...
```

---

## 4. Repository Pattern

Repositories are the only layer that touches SQLAlchemy. They:

- Accept and return SQLAlchemy model instances
- Perform queries using the async session
- Never contain business logic
- Are fully testable without HTTP layer

The `BaseRepository[ModelT]` generic provides CRUD operations, and concrete repositories extend it with domain-specific queries.

---

## 5. Database Design Decisions

### UUIDs as Primary Keys

All primary keys are UUID v4. This:
- Prevents enumeration attacks (no sequential IDs)
- Enables future distributed ID generation
- Works across database sharding scenarios
- Allows client-side ID generation

### Soft Deletes

Projects use a `status` enum (`active | archived | deleted`) rather than physical deletion. Users use `is_active = false`. This:
- Preserves audit history
- Allows recovery from accidental deletion
- Keeps foreign key integrity intact
- Enables future "trash" / restore features

### Timestamps

All tables have `created_at` and `updated_at` with `server_default=func.now()` — these are set by PostgreSQL, not the application. This ensures consistency even in direct SQL operations.

### Indexes

Key indexes designed for the access patterns:
- `users.email` — login lookup (unique)
- `users.verification_token` — email verification
- `users.password_reset_token` — password reset
- `refresh_tokens.token_hash` — token lookup (unique)
- `projects.owner_id` — "my projects" query
- `projects.status` — active/archived filtering
- `project_members(project_id, user_id)` — membership check (unique constraint)
- `audit_logs.user_id + created_at` — user activity feed

### JSON Columns

`projects.settings` and `audit_logs.metadata` use JSONB. This allows:
- Future extensibility without schema migrations
- Module-specific metadata storage
- Agent configuration as the platform grows

---

## 6. Authentication Architecture

### JWT + Refresh Token Rotation

- **Access tokens**: 15-minute lifetime, stateless verification
- **Refresh tokens**: 7-day lifetime, stored as hashed values in DB
- **Rotation**: Every refresh issues a new pair and revokes the old one
- **Revocation**: Compromised sessions can be invalidated by revoking the DB record

### Password Security (Argon2)

Argon2id is the current recommendation of OWASP and the Password Hashing Competition. Key parameters:
- Memory: 64MB (prevents GPU-based attacks)
- Iterations: 3 (time cost)
- Parallelism: 4 (thread cost)

### Token Storage (Frontend)

Access and refresh tokens are stored in `localStorage` via Zustand's persist middleware. 

**Trade-off**: `localStorage` is accessible to JavaScript (XSS risk), but:
- HttpOnly cookies require CORS configuration that complicates API-first design
- SPA auth with cookies requires same-domain setup
- The API enforces `Content-Security-Policy` to mitigate XSS

Future improvement: migrate to HttpOnly cookies with CSRF tokens when the platform has a stable domain.

---

## 7. Asynchronous Processing

Celery with Redis broker handles background work:

| Task | Why async? |
|------|------------|
| Email sending | SMTP is slow; don't block auth response |
| Token cleanup | Periodic maintenance, no user impact |
| Agent analysis | CPU-intensive, can take minutes |
| Agent evaluation | Potentially long-running |
| Audit log writes | Fire-and-forget, non-blocking |

Queue structure:
- `default` — general tasks
- `emails` — email sending (separate worker pool)
- `agents` — agent processing (future, GPU-capable workers)

---

## 8. State Management (Frontend)

Two distinct state categories:

| State Type | Tool | Examples |
|-----------|------|---------|
| **Server state** | TanStack Query | Projects list, user profile, members |
| **Client state** | Zustand | Auth tokens, sidebar open, modal state |

**Why this separation?**
- Server state has unique concerns: caching, invalidation, background refetching, loading states
- Client state is purely local UI state with no async concerns
- Mixing them in Redux/Zustand creates unnecessary boilerplate for the server state case

TanStack Query handles the "when to refetch", "how to cache", and "how to show loading" problems. Zustand handles "what is the user doing right now".

---

## 9. Future Migration Path

When individual modules need to scale independently or be developed by separate teams:

### Step 1: Extract the module's repository + service into a separate Python package
Already possible because repositories and services have no FastAPI imports.

### Step 2: Create a dedicated FastAPI app for the module
The router is already isolated; it just needs its own `main.py`.

### Step 3: Move to HTTP API calls between services
Replace internal service calls with `httpx` clients. The service interface contracts (input/output schemas) don't change.

### Step 4: Separate databases (if needed)
Move the module's tables to a dedicated PostgreSQL instance. Only affects the repository layer.

### Roadmap Modules → Future Services

| Module | Scale Signal | Target Service |
|--------|-------------|----------------|
| `agents` | Agent analysis is CPU-bound | Agent Processing Service |
| `deployments` | Deployment infra is complex | Deployment Service |
| `monitoring` | High-volume telemetry data | Observability Service |
| `marketplace` | Read-heavy, cacheable | Marketplace Service |
