# Aura Platform — Complete Operations Guide

**Platform:** AI Agent Engineering Platform  
**Backend:** FastAPI at `http://localhost:8000`  
**Frontend:** Next.js at `http://localhost:3000`  
**Database:** Supabase (cloud PostgreSQL)  
**Cache/Queue:** Upstash Redis  
**Local LLM:** Ollama (`gemma3:4b` installed)

---

## 1. Starting the Platform

### Option A — Direct (Recommended for Development)

Open **two terminals**:

**Terminal 1 — Backend API:**
```bash
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 — Frontend:**
```bash
cd /Users/pravinbhattarai/Desktop/AURA/apps/web
npm run dev
```

**Terminal 3 (Optional) — Background Workers:**
```bash
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
celery -A src.workers.celery_app worker --loglevel=info \
  --queues=default,emails,analysis,evaluation,optimization,deployments,repository_processing,embeddings,learning,reasoning,copilot,observability,cloud
```

**Terminal 4 (Optional) — Local LLM:**
```bash
ollama serve   # starts Ollama
# In another tab: ollama pull gemma3:4b  (already done)
```

### Option B — Docker Compose
```bash
cd /Users/pravinbhattarai/Desktop/AURA
docker compose -f docker-compose.dev.yml up
```
*(Requires Docker Desktop running)*

### Kill running processes
```bash
lsof -ti:8000,3000 | xargs kill -9 2>/dev/null
```

---

## 2. First-Time Setup

### Step 1: Open the app
Go to `http://localhost:3000`

### Step 2: Register or Log In
- Click **Sign Up** → fill in name, email, password  
- Or **Sign In** with existing credentials  
- Email: `doctar.cloud@gmail.com` (your account)

### Step 3: Create a Project
- Click **Projects** in the left sidebar  
- Click **New Project**  
- Give it a name (e.g., "My AI Agents")  
- The project ID will auto-populate everywhere

### Step 4: Configure Local LLM (Optional)
- Go to **Settings → AI Models**  
- Enter Ollama URL: `http://localhost:11434`  
- Click **Test** — should show `gemma3:4b` as available

---

## 3. Platform Pages — What Each Does

### Dashboard (`/dashboard`)
**Purpose:** Overview of your projects and activity  
**Shows:** Recent projects, quick stats  
**Use it for:** Starting point when you open Aura

---

### Projects (`/projects`)
**Purpose:** Create and manage AI agent projects  
**What works:**
- Create project (name, description, GitHub URL)
- View project members
- Archive/delete projects
- Each project is the container for all agents, repos, deployments

---

### Copilot (`/copilot`) ⭐ Key Feature
**Purpose:** Chat with an AI that has full context of your repositories  
**What works:**
- Select a repository → get grounded answers about your agent code
- Ask: "What is the architecture?", "What tools does this agent use?", "What are the performance bottlenecks?"
- Uses `gemma3:4b` locally via Ollama (no API key needed)
- Session history persisted across reloads
- Evidence panel shows what data the answer came from

**How to use:**
1. Go to `/copilot`
2. Click the **repository selector** at the top → select a repo you've added
3. Type your question and press Enter
4. The model dropdown (top right of input) shows `gemma3:4b` — this is your local model

**Common questions to try:**
- "What agents are in this repository?"
- "What tools does this agent use?"
- "How can I reduce the cost of this agent?"
- "What is the architecture pattern?"

---

### Graph (`/graph`) — Knowledge Graph Explorer
**Purpose:** Visualize repository architecture as an interactive graph  
**What works:**
- Select a repository → see file/class/function relationships
- Switch modes: Repository, Agents, Tools, Models, Prompts, Deployments
- Click a node → see findings, metrics, connections
- Search nodes (floating search box, top-right)
- Overlays: Risk, Complexity, Cost, Latency, Errors

**How to use:**
1. Go to `/graph`
2. Select a repository from the dropdown
3. The graph loads — drag to pan, scroll to zoom
4. Click a node → Properties panel opens on the right
5. Change mode in the toolbar (top) to explore different views

---

### Studio (`/studio`) ⭐ Key Feature — Visual Workflow Builder
**Purpose:** Build multi-agent workflows visually  
**What works:**
- Drag agents, tools, memory nodes onto canvas
- Connect nodes by dragging handles
- Click Simulate → see estimated cost and execution path
- Auto-save every 500ms
- Undo/Redo (toolbar buttons)
- Deploy button → creates an execution record

**How to use:**
1. Go to `/studio`
2. Click **New Workflow** → name it
3. The canvas opens
4. **Left sidebar** — drag nodes onto canvas:
   - **Agents**: AI agent nodes (shows registered agents from Mesh)
   - **Tools**: Tavily Search, GitHub, Browser, Email, etc.
   - **Memory**: Workspace Memory, Knowledge Base, etc.
   - **Flow Control**: Condition, Loop, Parallel, Human Approval, etc.
5. **Connect nodes**: Hover a node → drag from bottom handle to next node's top handle
6. **Click any node** → Properties Panel opens on the right to configure it
7. Click **Simulate** (toolbar) → see estimated cost/latency
8. Click **Save** → saves canvas state

**Templates:** Go to `/studio/templates` to start from pre-built workflows

---

### Platform (`/platform`) — Cloud Deployment Dashboard
**Purpose:** Deploy, monitor, and manage running agents  
**What works:**
- Deploy any Python agent from a local directory
- View deployment status (pending → building → running)
- Live build log streaming in the deploy dialog
- Stop / Restart deployments
- View logs, metrics, events per deployment
- Scale replicas up/down

**How to deploy an agent:**
1. Go to `/platform`
2. Click **Deploy Agent**
3. Fill in:
   - **Agent Name**: e.g., `research-agent`
   - **Repository Path**: e.g., `/Users/you/my-agent-repo` (local path)
   - **Framework**: Auto-detect or choose LangGraph/CrewAI/etc.
4. Click **Deploy** — watch build logs stream in real-time
5. When deployed, click the endpoint URL: `http://localhost:810X`

**Note:** Requires Docker to be running for real container builds. Without Docker, runs in **simulation mode** (no actual container, but all records created).

**Secrets Manager** (`/platform/secrets`):
- Store API keys securely (encrypted with AES-128)
- Keys are injected as env vars into containers
- Values never shown after creation (only last 4 chars)

---

### Memory (`/memory`) — Workspace Knowledge Base
**Purpose:** Shared brain for agent teams  
**What works:**
- Create workspaces (e.g., "Doctor Clinic", "Trading Team")
- Store knowledge, tasks, decisions, goals, documents
- Search across all memory objects
- View relationships between memory objects

**How to use:**
1. Go to `/memory`
2. Click **Create Workspace** if none exists (top dropdown)
3. Use tabs to navigate: All | Knowledge | Tasks | Goals | Decisions | Documents
4. Click **Add Memory** to create a knowledge object
5. Search box (top) searches across all memory objects in real-time

---

### Observability (`/observability`) — Monitoring Dashboard
**Purpose:** Monitor agent performance, cost, latency, errors  
**What works (once agents are running):**
- **Overview**: Total requests, cost, latency, error rate
- **Cost**: Daily/weekly cost charts by model, tool, agent
- **Tokens**: Token usage by model, agent, projected monthly cost
- **Traces**: Step-by-step execution trace viewer (Request→Model→Tool→Response)
- **Models**: Per-model metrics (latency, cost, error rate)
- **Tools**: Tool execution stats (success rate, timeouts)
- **Hallucinations**: Detected hallucinations with evidence
- **Reliability**: Error trends, failure analysis
- **Agents**: Per-agent performance
- **Deployments**: Deployment health scores

**Note:** Charts show empty until agent traces are collected. Run an agent through the Platform to generate data.

---

## 4. Repository Intelligence — Full Workflow

### Add a Repository
1. Go to **Projects** → click your project
2. Click **Repositories** tab → **Add Repository**
3. Paste a GitHub URL: `https://github.com/user/my-agent-repo`
4. Aura clones and analyzes it automatically

### What happens automatically:
1. Repository is cloned
2. **Framework Detection** — detects LangGraph/CrewAI/etc.
3. **Capability Extraction** — finds what the agent can do (web search, scheduling, etc.)
4. **Knowledge Graph** built from code structure
5. **Analysis** runs (security, complexity, architecture)
6. **Repository Tree Index** built for Copilot context

### View Repository Intelligence
- Go to repository detail page
- Tabs: **Overview** | **Analysis** | **Evaluation** | **Optimization**
- **Graph** (`/graph`) — visual architecture explorer
- **Copilot** — ask questions about the repo

---

## 5. Agent Mesh — Agent Communication

**Purpose:** Register agents so they can communicate  
**API base:** `POST /api/v1/agents/register`

**Register an agent:**
```bash
curl -X POST http://localhost:8000/api/v1/agents/register \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "YOUR_PROJECT_ID",
    "workspace_slug": "my-clinic",
    "agent_name": "scheduler",
    "capabilities": ["scheduling", "calendar_management"],
    "skills": ["appointment_booking"]
  }'
```

**Send a message to an agent:**
```bash
curl -X POST http://localhost:8000/api/v1/agents/message \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "YOUR_PROJECT_ID",
    "sender": "agent://my-clinic/coordinator",
    "receiver": "capability://my-clinic/scheduling",
    "payload": {"action": "book", "patient": "John Doe", "time": "2pm"},
    "message_type": "task"
  }'
```

**Address types:**
- `agent://workspace/name` — direct to specific agent
- `capability://workspace/cap_name` — routed to best capable agent
- `broadcast://workspace/*` — all agents in workspace

---

## 6. API Reference — Key Endpoints

All endpoints require: `Authorization: Bearer {token}`  
Get token by calling: `POST /api/v1/auth/login`

| Endpoint | Method | Description |
|---|---|---|
| `/auth/register` | POST | Create account |
| `/auth/login` | POST | Get JWT token |
| `/projects` | GET | List projects |
| `/projects/{id}/repositories` | GET | List repos |
| `/copilot/stream` | POST | Chat (SSE streaming) |
| `/copilot/models` | GET | Available LLM models |
| `/studio/workflows` | GET/POST | Workflows |
| `/studio/simulate` | POST | Estimate cost/latency |
| `/studio/deploy` | POST | Deploy workflow |
| `/cloud/deploy` | POST | Deploy agent (SSE) |
| `/cloud/deployments` | GET | List deployments |
| `/cloud/deployments/{id}/logs` | GET | Container logs |
| `/cloud/secrets` | GET/POST | Manage secrets |
| `/agents/register` | POST | Register in mesh |
| `/agents/message` | POST | Send message |
| `/memory/workspaces` | GET/POST | Workspaces |
| `/memory/write` | POST | Create memory object |
| `/memory/query` | POST | Search memory |
| `/capabilities/extract/sync` | POST | Extract capabilities |
| `/obs/dashboard/overview` | GET | Observability metrics |
| `/registry/search` | GET | Search agent registry |

**Full API docs:** `http://localhost:8000/docs`

---

## 7. Common Errors & Fixes

| Error | Cause | Fix |
|---|---|---|
| `Cannot connect to Ollama` | Ollama not running | Run `ollama serve` in a terminal |
| `Model gemma3:4b not found` | Model not pulled | Run `ollama pull gemma3:4b` |
| `Address already in use port 8000` | Old process running | Run `lsof -ti:8000 | xargs kill -9` |
| `Address already in use port 3000` | Old process running | Run `lsof -ti:3000 | xargs kill -9` |
| `Login failed 401` | Wrong credentials | Check email/password; use `/auth/register` to create account |
| `Empty observability charts` | No agent traces yet | Deploy and run an agent first |
| `Empty graph` | No repository selected | Select a repository from the dropdown on `/graph` |
| `Build failed - Docker not running` | Docker daemon stopped | Open Docker Desktop or run `open -a Docker` |

---

## 8. Architecture Overview

```
User Browser (localhost:3000)
        │
        │ HTTP/WebSocket
        ▼
Next.js Frontend (apps/web)
  - React Flow (Studio canvas, Graph explorer)
  - TanStack Query (data fetching)
  - Zustand (state management)
        │
        │ REST API calls
        ▼
FastAPI Backend (localhost:8000)
  - 17 modules (auth, projects, copilot, studio, cloud, mesh, memory, ...)
  - 180+ API endpoints
  - JWT authentication
        │
        ├──────────────────────┐
        │                      │
        ▼                      ▼
Supabase PostgreSQL      Upstash Redis
(116 tables,             (Celery broker,
 17 migrations)          Agent Mesh streams)
        │
        ▼
Celery Workers (background jobs)
  - Analysis, Evaluation, Optimization
  - Repository processing
  - Observability metrics collection
  - Cloud autoscaling
        │
        ▼
Ollama (localhost:11434)
  - gemma3:4b (local LLM for Copilot)
  - No API key required
```

---

## 9. Environment Variables

Located at `/Users/pravinbhattarai/Desktop/AURA/apps/api/.env`

| Variable | What it does |
|---|---|
| `ASYNC_DATABASE_URL` | Supabase PostgreSQL connection |
| `REDIS_URL` | Upstash Redis URL |
| `OPENAI_BASE_URL` | Ollama URL (`http://localhost:11434/v1`) |
| `OPENAI_API_KEY` | Set to `ollama` for local LLM |
| `OLLAMA_DEFAULT_MODEL` | Default model (`gemma3:4b`) |
| `SECRET_KEY` | JWT signing key |
| `AURA_SECRET_ENCRYPTION_KEY` | Encrypts stored secrets (set in prod!) |

Frontend env: `/Users/pravinbhattarai/Desktop/AURA/apps/web/.env.local`
```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## 10. What's Working vs What's Simulated

| Feature | Status | Notes |
|---|---|---|
| Authentication | ✅ Full | JWT, refresh tokens |
| Project management | ✅ Full | CRUD, members |
| Repository analysis | ✅ Full | AST, knowledge graph, capabilities |
| Copilot chat | ✅ Full | Local LLM via Ollama |
| Agent Studio canvas | ✅ Full | React Flow, drag-drop, simulate |
| Platform deployment | ⚠️ Simulated without Docker | With Docker: real containers |
| Observability charts | ⚠️ Needs data | Run agents to populate |
| Agent Mesh messaging | ✅ Full | Redis Streams |
| Workspace Memory | ✅ Full | CRUD, graph, FTS |
| Knowledge Graph UI | ✅ Full | 7 graph modes |
| Agent Registry | ✅ Full | Publish/search packages |
| Secrets manager | ✅ Full | AES-128 encryption |
| Autoscaling | ⚠️ Policy-only | Evaluation runs but no real scaling yet |
