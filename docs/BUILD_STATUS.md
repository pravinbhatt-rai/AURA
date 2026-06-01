# Aura Platform — What's Built vs What's Left

**Last updated:** 2026-05-31
**Migration:** 011 | **Tables:** 116 | **Endpoints:** 142 | **Files:** ~63,000

---

## ✅ FULLY BUILT (Works right now)

### Auth & Projects
- Register, login, JWT tokens, refresh, password reset
- Projects: create/edit/delete/archive + member roles
- API key management

### Repository Intelligence
- Import any GitHub repo → auto-parse Python/TypeScript
- Detect: LangGraph, CrewAI, OpenAI Agents, PydanticAI frameworks
- Extract: agents, tools, prompts, models, class/function graphs
- Build knowledge graph (NetworkX)
- Semantic search: ask anything about the repo

### Analysis Engine  
- Find: prompt injection risks, overpowered models, missing retries
- Detect: security issues, reliability gaps, cost waste
- Score: 0-100 per dimension (security/cost/reliability/prompt/model)
- Generate: prioritized recommendations with evidence

### Evaluation Engine
- Auto-generate 20-50 test cases per repo
- Run simulated tests (safe — no actual code execution)
- Score hallucination, security, reliability
- Issue: Bronze/Silver/Gold/Platinum/Elite certification

### Optimization Engine
- Model downgrades: e.g. GPT-4o → GPT-4o-mini for classification (~93% savings)
- Prompt compression, deduplication
- Code patch suggestions (NOT auto-applied)
- Before/after simulation with projected savings

### Deployment Platform ⚠️
- Generate agent.yaml manifest from repo knowledge
- Generate optimized Dockerfile (framework-specific)
- Track deployment lifecycle with logs
- Rollback to previous versions
- ⚠️ SIMULATED: Real container execution needs Phase B + Docker running

### Observability Platform
- OTel-compatible trace ingestion (/obs/ingest/*)
- Track: spans, tool calls, model calls, hallucination events, errors
- Dashboard data APIs: cost, tokens, models, tools
- Aura Tracer SDK for instrumenting agents
- ⚠️ NO FRONTEND CHARTS YET — data exists, UI not built

### Learning Engine
- Agent DNA: structural fingerprint per repo (zero LLM)
- Pattern mining: accumulates intelligence across all repos
- Model routing rules: task→best model recommendations
- Skill extraction: RAG, research, coding, etc.
- Intelligence API: /learn/ask answers from real accumulated data

### Repository Reasoning Engine
- Repository Tree Index (hierarchical structure)
- PageIndex: pre-computed summaries per node
- Repository Memory: layered persistent memory
- Reasoning: /reason/query — structure-first Q&A (no RAG)
- Architecture metrics: smells, bottlenecks, complexity
- Knowledge graph API: returns nodes/edges for visualization

### Aura Copilot
- Intent classification (13 types, instant, no LLM)
- Context orchestrator: reads ALL engines simultaneously
- Evidence engine: extracts citations from real data
- Local LLM via Ollama (gemma3:4b, qwen2.5:3b, etc.)
- Session + conversation history
- Executive reports
- ⚠️ Needs Ollama: `ollama pull gemma3:4b`

### Agent Package Registry
- Publish agents as versioned packages
- Search/install from registry
- Certification pipeline (verified/certified/optimized/secure)
- Workspace agent assignment
- Audit trail + permission grants
- Marketplace models (reviews/ratings in DB)

### Agent OS Contracts
- Abstract interfaces for future implementation:
  MemoryContract, CommunicationContract, AgentRuntimeContract

---

## ⚠️ PARTIALLY BUILT (Backend ✅, Frontend ❌)

| Feature | Status |
|---|---|
| Observability dashboards | API works, no UI charts |
| Copilot chat interface | API works, no chat UI |
| Knowledge Graph visualizer | API returns data, no UI |
| Registry/Marketplace browser | API works, no browse UI |
| Deployment live monitoring | Metrics in DB, no dashboard |
| Executive Report viewer | API generates, no PDF/UI |
| Learning Engine trends | API works, no charts |
| Repository Tree visualizer | API works, no tree UI |

---

## ❌ NOT BUILT YET

### Must Build Next (High Priority)
1. **Copilot Frontend** — chat sidebar (like GitHub Copilot)
2. **Observability Charts** — live metrics, trace timeline, cost graphs
3. **Real Docker Execution** — actual container runtime (Phase B)
4. **GitHub OAuth** — connect GitHub account for repo auto-import
5. **GitHub Auto-Deploy** — push-to-deploy webhooks

### Should Build Soon (Medium Priority)
6. Registry/Marketplace UI — browse, search, install agents
7. Knowledge Graph UI — interactive Obsidian-style graph
8. Qdrant Integration — real vector embeddings (currently keyword fallback)
9. Celery Monitoring — Flower dashboard for background jobs
10. Executive Report PDF — formatted downloadable reports

### Future (Phase C)
11. Real agent container runtime (Docker/K8s)
12. Billing/Stripe integration
13. Agent Marketplace (monetization)
14. Swarm Intelligence / Multi-agent coordination
15. Full Agent Operating System

---

## Frontend Pages That Work Right Now

Go to http://localhost:3000:

| Page | Status |
|---|---|
| /login, /register | ✅ Works |
| /dashboard | ✅ Works |
| /projects | ✅ Works |
| /projects/[id] | ✅ Works |
| /projects/[id]/repositories | ✅ Works |
| /projects/[id]/repositories/[id] | ✅ Works (Analysis, Ask Aura) |
| /projects/[id]/repositories/[id]/analysis | ✅ Works |
| /projects/[id]/repositories/[id]/evaluation | ✅ Works |
| /projects/[id]/repositories/[id]/optimization | ✅ Works |
| /projects/[id]/deployments | ✅ Works (simulated) |
| /settings, /profile | ✅ Works |

---

## How to Start

```bash
# Terminal 1 — Databases
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
pg_ctl start -D /tmp/aura-pgdata -l /tmp/aura-pg.log -o "-p 5432"
redis-server --daemonize yes

# Terminal 2 — API
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 3 — Frontend
cd /Users/pravinbhattarai/Desktop/AURA
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev --workspace=apps/web

# Optional — Ollama for Copilot
ollama serve
ollama pull gemma3:4b
```

URLs:
- Frontend: http://localhost:3000
- API Docs: http://localhost:8000/docs
