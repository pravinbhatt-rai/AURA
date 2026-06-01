# Aura — AI Agent Engineering Platform

> Build, deploy, monitor, and improve AI agents — all in one place.

---

## Quick Start

### Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Python | 3.12+ | [python.org](https://python.org) |
| Node.js | 20+ | [nodejs.org](https://nodejs.org) |
| Ollama | latest | [ollama.com/download](https://ollama.com/download) |
| Git | any | pre-installed on macOS |

---

## Start the Platform

Open **three terminal windows** and run one command in each.

### Terminal 1 — Backend API

```bash
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Expected output:**
```
INFO  Aura API started successfully  environment=development  version=0.1.0
INFO  Application startup complete.
```

### Terminal 2 — Frontend

```bash
cd /Users/pravinbhattarai/Desktop/AURA/apps/web
npm run dev
```

**Expected output:**
```
▲ Next.js 15.0.3
✓ Ready in 1271ms
```

### Terminal 3 — Local LLM (for Copilot)

```bash
ollama serve
```

> **Note:** If you see `address already in use` — Ollama is **already running**. That's fine, ignore the error.
> **Already pulled model:** `gemma3:4b` — no extra setup needed.

---

## Open the App

```
http://localhost:3000
```

Sign in with your account or click **Sign Up** to create one.

---

## Stop Everything

```bash
lsof -ti:8000,3000 | xargs kill -9 2>/dev/null
```

---

## Restart After a Crash

```bash
# Kill anything on ports 8000 and 3000
lsof -ti:8000,3000 | xargs kill -9 2>/dev/null

# Backend (Terminal 1)
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (Terminal 2)
cd /Users/pravinbhattarai/Desktop/AURA/apps/web
npm run dev
```

---

## What's Running

| Service | URL | What it does |
|---------|-----|--------------|
| Frontend | http://localhost:3000 | Main app UI |
| Backend API | http://localhost:8000 | REST API |
| API Docs | http://localhost:8000/docs | Swagger UI |
| Health Check | http://localhost:8000/health | Backend status |
| Ollama | http://localhost:11434 | Local LLM |

---

## Platform Pages

| Page | URL | Description |
|------|-----|-------------|
| Dashboard | `/dashboard` | Overview |
| Projects | `/projects` | Manage projects |
| Copilot | `/copilot` | AI chat about your repos |
| Studio | `/studio` | Visual workflow builder |
| Graph | `/graph` | Knowledge graph explorer |
| Platform | `/platform` | Deploy & monitor agents |
| Memory | `/memory` | Workspace knowledge base |
| Observability | `/observability` | Metrics & traces |
| Settings | `/settings` | Profile, API keys, AI models |

---

## Deploy an Agent from GitHub

1. Go to **http://localhost:3000/platform**
2. Click **Deploy Agent**
3. Select **GitHub** tab
4. Paste any public GitHub repo URL:
   ```
   https://github.com/langchain-ai/langgraph
   ```
5. Click **Deploy** — Aura clones, detects the framework, builds, and deploys automatically

---

## Copilot (Local LLM)

The Copilot uses **Ollama** running on your machine — no API key required.

```bash
# Verify Ollama is running
curl http://localhost:11434/api/tags

# Check available models
ollama list

# Current model: gemma3:4b (already installed)
# Pull a different model if you want:
ollama pull llama3.2:3b
```

To change the model:
1. Go to **Settings → AI Models**
2. Enter `http://localhost:11434`
3. Click **Test** — select your preferred model

---

## Run Background Workers (Optional)

Required for analysis, evaluation, and optimization jobs:

```bash
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
celery -A src.workers.celery_app worker --loglevel=info \
  --queues=default,emails,analysis,evaluation,optimization,deployments,repository_processing,embeddings,learning,reasoning,copilot,observability,cloud
```

---

## Environment Files

| File | Purpose |
|------|---------|
| `apps/api/.env` | Backend config (DB, Redis, Ollama) |
| `apps/web/.env.local` | Frontend config (API URL) |

**Key variables in `apps/api/.env`:**

```bash
ASYNC_DATABASE_URL=postgresql+asyncpg://...   # Supabase
REDIS_URL=rediss://...                         # Upstash Redis
OPENAI_BASE_URL=http://localhost:11434/v1      # Ollama
OPENAI_API_KEY=ollama                          # Set to "ollama" for local
OLLAMA_DEFAULT_MODEL=gemma3:4b                 # Your installed model
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Address already in use :8000` | `lsof -ti:8000 \| xargs kill -9` |
| `Address already in use :3000` | `lsof -ti:3000 \| xargs kill -9` |
| Copilot says "offline mode" | Run `ollama serve` in a terminal |
| Login fails | Check email/password; use Sign Up if new |
| Build fails on deploy | Open Docker Desktop first |
| Empty observability charts | Run an agent through Platform to generate data |
| Graph shows nothing | Select a repository from the dropdown |

---

## Tech Stack

```
Frontend    Next.js 15 · React Flow · Zustand · TanStack Query · Recharts
Backend     FastAPI · SQLAlchemy · Celery · Redis Streams
Database    Supabase (PostgreSQL)
LLM         Ollama (local) · gemma3:4b
```

# AURA
