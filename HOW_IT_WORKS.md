# Aura — How Everything Actually Works

> For every feature: what it does, how it works internally, and the exact steps to use it with UI URLs and API calls.

---

## Quick Start

```bash
# Terminal 1: Backend
cd apps/api && source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Frontend
cd apps/web && npm run dev

# Terminal 3: Local LLM (for Copilot)
ollama serve
```

| Service | URL |
|---------|-----|
| App (UI) | http://localhost:3000 |
| API (Swagger) | http://localhost:8000/docs |
| Ollama | http://localhost:11434 |

---

## System 1: Authentication & Projects

**What it does:** JWT auth with refresh token rotation. Every API call is authenticated. Projects are the top-level workspace container.

**How it works internally:**
- Sign up → JWT issued (15min) + refresh token (7d)
- Refresh tokens rotate on every use (sliding window — each token usable once)
- `useActiveProject()` hook auto-selects the first project across all pages

**How to use it:**

**Step 1 — Sign up**
- UI: http://localhost:3000/signup
- API: `POST http://localhost:8000/api/v1/auth/register`
```json
{ "email": "you@example.com", "password": "yourpass", "first_name": "Jane", "last_name": "Doe" }
```

**Step 2 — Log in**
- UI: http://localhost:3000/login
- API: `POST http://localhost:8000/api/v1/auth/login`
```json
{ "email": "you@example.com", "password": "yourpass" }
```
Returns: `{ "access_token": "...", "refresh_token": "..." }`

**Step 3 — Create a project**
- UI: http://localhost:3000/projects → "New Project"
- API: `POST http://localhost:8000/api/v1/projects`
```json
{ "name": "My First Project", "description": "Testing Aura" }
```

All subsequent API calls need the header: `Authorization: Bearer <access_token>`

---

## System 2: Repository Intelligence Engine

**What it does:** Clones GitHub repos, parses code, builds a knowledge graph, generates embeddings.

**How it works internally:**
- AST parser extracts: functions, classes, imports, routes, models
- Framework detector uses multi-signal scoring (packages + imports + code patterns)
- Knowledge graph (NetworkX) builds node/edge structure: module → class → function

**How to use it:**

**Step 1 — Connect a repo**
- UI: http://localhost:3000/projects → select project → "Add Repository"
- API: `POST http://localhost:8000/api/v1/repositories`
```json
{ "project_id": "<your-project-id>", "github_url": "https://github.com/owner/repo", "branch": "main" }
```

**Step 2 — Trigger analysis**
- UI: Repository detail page → "Analyze"
- API: `POST http://localhost:8000/api/v1/analysis/run`
```json
{ "repository_id": "<repo-id>", "analysis_type": "full" }
```

**Step 3 — View results**
- UI: http://localhost:3000/graph (knowledge graph visualization)
- API: `GET http://localhost:8000/api/v1/analysis/{run_id}/results`

---

## System 3: Capability Extraction Engine

**What it does:** Extracts what an agent *can do* from static code analysis — zero LLM calls, fully deterministic.

**How it works internally:**
- 7 signal types: tool_import, library_import, class_name, function_name, keyword, prompt_template, directory_structure
- 36 capabilities across 9 domains (research, coding, trading, communication, etc.)
- Each capability scored 0–1 with evidence count

**How to use it:**

**Step 1 — Extract capabilities from a repo**
- UI: http://localhost:3000/graph → select repository
- API: `POST http://localhost:8000/api/v1/capabilities/extract`
```json
{ "repository_id": "<repo-id>" }
```

**Step 2 — Browse the capability taxonomy**
- API: `GET http://localhost:8000/api/v1/capabilities/taxonomy`

**Step 3 — Search by capability**
- API: `GET http://localhost:8000/api/v1/capabilities/search?q=web_search`

---

## System 4: Universal Agent Importer

**What it does:** Takes any public GitHub URL and converts the repo into an Aura-native agent package via 15 pipeline stages.

**How it works internally:**
1. Clone → Parse → Detect framework → Extract capabilities → Discover tools → Discover models → Detect secrets (names only, never values) → Validate → Compute compatibility → Build package → Generate adapter → Register

**How to use it:**

**Step 1 — Start an import**
- UI: http://localhost:3000/importer → paste GitHub URL → "Import"
- API: `POST http://localhost:8000/api/v1/imports/start`
```json
{ "github_url": "https://github.com/owner/repo", "branch": "main" }
```
Returns: `{ "job_id": "abc123" }`

**Step 2 — Watch live progress (SSE)**
- UI: Progress automatically streams on the `/importer` page
- API: `GET http://localhost:8000/api/v1/imports/{job_id}/stream` (Server-Sent Events)
```bash
curl -N http://localhost:8000/api/v1/imports/abc123/stream \
  -H "Authorization: Bearer <token>"
```
Each event: `data: {"stage": "detect_framework", "progress_pct": 40, "message": "LangGraph detected"}`

**Step 3 — Get the report**
- UI: Auto-shown when import completes
- API: `GET http://localhost:8000/api/v1/imports/{job_id}/report`

**Step 4 — Download the package**
- API: `GET http://localhost:8000/api/v1/imports/{job_id}/package` → returns `aura_package.yaml`

---

## System 5: Agent Composer & Factory

**What it does:** Merges 2–10 existing agents into one composite agent with synergy detection and revenue attribution.

**How it works internally:**
- Capability merger detects synergies (`web_search + data_analysis` → `research_and_analysis`)
- Deduplicates shared tools (2 agents using Tavily → 1 shared instance)
- Calculates revenue splits by capability contribution (80% creator, 20% platform)

**How to use it:**

**Step 1 — Open the Composer**
- UI: http://localhost:3000/composer

**Step 2 — Select agents to merge**
- UI: Click "Select Agents" → pick 2–10 agents from the list
- API: `POST http://localhost:8000/api/v1/composer/create`
```json
{
  "name": "Research + SEO Composite",
  "agents": [
    { "name": "Research Agent", "framework": "langchain", "capabilities": ["web_search", "data_analysis"], "tools": ["tavily"] },
    { "name": "SEO Agent", "framework": "custom", "capabilities": ["seo_optimization", "content_writing"], "tools": ["tavily"] }
  ]
}
```

**Step 3 — Review the result**
- Response shows: merged capabilities, synergies detected, deduplicated tools, revenue split, quality score
- UI: The result panel shows tabs for Capabilities, Tools, Revenue, Workflow

**Step 4 — Publish the composite agent**
- UI: "Publish to Marketplace" button on the result
- API: `POST http://localhost:8000/api/v1/composer/{composite_id}/publish`

---

## System 6: Agent Marketplace

**What it does:** App Store for AI agents — publish, discover, install, monetize.

**How it works internally:**
- Publishing: validate → certify (Bronze→Elite) → security scan → publish
- Certification score determines tier (Bronze/Silver/Gold/Platinum/Elite)
- PostgreSQL FTS auto-indexes listings for full-text search

**How to use it:**

**Step 1 — Browse the marketplace**
- UI: http://localhost:3000/marketplace
- API: `GET http://localhost:8000/api/v1/marketplace/listings?q=seo&category=productivity`

**Step 2 — Publish an agent**
- UI: http://localhost:3000/marketplace → "Publish Agent"
- API: `POST http://localhost:8000/api/v1/marketplace/listings`
```json
{
  "name": "SEO Optimizer Agent",
  "description": "Analyzes and optimizes content for search engines",
  "category": "productivity",
  "price_monthly": 19.00,
  "capabilities": ["seo_optimization", "content_analysis"],
  "tools_required": ["tavily", "browser"]
}
```
Response includes: certification tier, security scan results, public listing URL

**Step 3 — Install an agent from the marketplace**
- UI: Click any listing → "Install" button
- API: `POST http://localhost:8000/api/v1/marketplace/install`
```json
{ "listing_id": "<listing-uuid>", "workspace_id": "my-workspace" }
```

**Step 4 — Leave a review**
- API: `POST http://localhost:8000/api/v1/marketplace/listings/{id}/reviews`
```json
{ "rating": 5, "review": "Works great for content optimization" }
```

---

## System 7: Swarm Intelligence Engine

**What it does:** Multiple agents observe, debate, vote, and reach consensus before taking action.

**How it works internally:**
- Full pipeline: Observe → Validate → Debate → Vote → Consensus → Leadership election
- 5 voting strategies: majority, weighted, capability-based, reputation, expert
- Reputation uses Brier scoring (prediction accuracy × 0.35 + decision quality × 0.25 + ...)

**How to use it:**

**Step 1 — Form a swarm**
- UI: http://localhost:3000/swarm → "New Swarm"
- API: `POST http://localhost:8000/api/v1/swarms/form`
```json
{
  "name": "Trading Intelligence Swarm",
  "goal": "Analyze and trade BTC/USD",
  "agent_roles": [
    { "name": "Market Analyst", "type": "researcher", "capabilities": ["data_analysis"] },
    { "name": "Risk Manager", "type": "reviewer", "capabilities": ["risk_assessment"] },
    { "name": "Trade Executor", "type": "executor", "capabilities": ["trading"] }
  ],
  "voting_strategy": "weighted",
  "consensus_threshold": 0.67
}
```

**Step 2 — Submit observations**
- API: `POST http://localhost:8000/api/v1/swarms/{swarm_id}/observe`
```json
{
  "agent_name": "Market Analyst",
  "obs_type": "signal",
  "content": "BTC showing bullish divergence on 4h chart",
  "confidence": 0.82
}
```

**Step 3 — Start a vote**
- API: `POST http://localhost:8000/api/v1/swarms/{swarm_id}/vote`
```json
{
  "proposal": "Buy 0.5 BTC at market price",
  "votes": [
    { "agent_name": "Market Analyst", "decision": "approve", "confidence": 0.82 },
    { "agent_name": "Risk Manager", "decision": "approve", "confidence": 0.65 },
    { "agent_name": "Trade Executor", "decision": "approve", "confidence": 0.90 }
  ]
}
```
Response: `{ "consensus": "approved", "weighted_confidence": 0.79, "requires_human_approval": true }`

**Step 4 — View swarm analytics**
- UI: http://localhost:3000/swarm → select swarm → Analytics tab
- API: `GET http://localhost:8000/api/v1/swarms/{swarm_id}/analytics`

---

## System 8: Enterprise Organizations & Governance

**What it does:** Multi-tenant org hierarchy with RBAC + ABAC + policies + budget controls + audit logs.

**How it works internally:**
- Org → Department → Team → Membership hierarchy
- 7 system roles seeded per org (Owner, Admin, Manager, Developer, Analyst, Operator, Viewer)
- Global governance gate runs: TenantIsolation → RBAC → ABAC → Budget → Audit in sequence

**How to use it:**

**Step 1 — Create an organization**
- UI: http://localhost:3000/enterprise → "New Organization"
- API: `POST http://localhost:8000/api/v1/organizations`
```json
{ "name": "Acme Corp", "plan": "enterprise", "max_members": 50 }
```

**Step 2 — Invite a member**
- UI: Enterprise page → Members tab → "Invite"
- API: `POST http://localhost:8000/api/v1/organizations/{org_id}/members`
```json
{ "user_id": "<user-uuid>", "role_name": "developer" }
```

**Step 3 — Create a policy**
- API: `POST http://localhost:8000/api/v1/organizations/{org_id}/policies`
```json
{
  "name": "Block prod deploys by developers",
  "effect": "deny",
  "actions": ["deploy"],
  "conditions": [
    { "field": "resource.environment", "operator": "eq", "value": "production" },
    { "field": "subject.role", "operator": "eq", "value": "developer" }
  ],
  "priority": 100
}
```

**Step 4 — Run a governance check**
- API: `POST http://localhost:8000/api/v1/governance/check`
```json
{
  "user_id": "<user-uuid>", "org_id": "<org-uuid>",
  "action": "deploy", "resource_type": "deployment",
  "resource_metadata": { "environment": "production" }
}
```
Response: `{ "allowed": false, "reason": "Policy: Block prod deploys by developers" }`

**Step 5 — View audit log**
- UI: Enterprise page → Audit tab
- API: `GET http://localhost:8000/api/v1/organizations/{org_id}/audit`

---

## System 9: Aura OS (Agent Operating System)

**What it does:** Linux-style kernel — every agent, workflow, and deployment is a Resource managed by an OS.

**How it works internally:**
- Resources have: kind, name, namespace, version, labels, status, resource_version (ETag)
- Agents run as OS processes (PID like `aura-research-agent-0001`)
- Scheduler modes: fifo, priority, cost_optimized, latency_optimized, capability_optimized

**How to use it:**

**Step 1 — Orchestrate a goal (fastest path)**
- UI: http://localhost:3000/os → type your goal in the shell
- API: `POST http://localhost:8000/api/v1/os/orchestrate`
```json
{
  "goal": "Build me a crypto trading swarm",
  "execute": true,
  "scheduler_mode": "capability_optimized"
}
```
Response: 10 resources created + swarm formed + workflow started + k8s manifest in ~7ms

**Step 2 — Run a shell command (natural language)**
- UI: http://localhost:3000/os → OS Shell tab
- API: `POST http://localhost:8000/api/v1/os/shell`
```json
{ "command": "deploy research-agent to production", "execute": false }
```
`execute: false` = dry-run (shows what would happen). Set to `true` to run it.

**Step 3 — List running processes**
- UI: http://localhost:3000/os → Processes tab
- API: `GET http://localhost:8000/api/v1/os/processes`

**Step 4 — Send a signal to a process**
- API: `POST http://localhost:8000/api/v1/os/processes/{pid}/signal`
```json
{ "signal": "PAUSE" }
```
Options: `KILL`, `PAUSE`, `RESUME`

**Step 5 — Browse the virtual filesystem**
- API: `GET http://localhost:8000/api/v1/os/vfs?path=/agents`

---

## System 10: Evolution Engine

**What it does:** Platform intelligence layer — learns from everything but changes nothing automatically.

**Core rule:** `auto_changes_made` is always 0. Every recommendation requires human approval before it applies.

**How it works internally:**
- Ingests signals → mines patterns (Wilson confidence intervals) → updates agent reputation → generates model recommendations → records failures
- Privacy: Org A's signals never used for Org B

**How to use it:**

**Step 1 — Send execution signals**
- UI: http://localhost:3000/evolution → "Analyze" tab
- API: `POST http://localhost:8000/api/v1/evolution/analyze`
```json
{
  "agent_id": "research-agent-01",
  "agent_name": "Research Agent",
  "task_type": "research",
  "model_used": "gpt-4o",
  "success": true,
  "latency_ms": 1200,
  "tokens_used": 3400,
  "cost_usd": 0.034,
  "org_id": "<org-uuid>"
}
```

**Step 2 — View detected patterns**
- UI: http://localhost:3000/evolution → Patterns tab
- API: `GET http://localhost:8000/api/v1/evolution/patterns`

**Step 3 — View recommendations**
- UI: http://localhost:3000/evolution → Recommendations tab
- API: `GET http://localhost:8000/api/v1/evolution/recommendations?status=pending`

**Step 4 — Simulate a recommendation**
- API: `POST http://localhost:8000/api/v1/evolution/simulate`
```json
{ "recommendation_id": "<rec-uuid>" }
```
Response: `{ "safe_to_apply": true, "projected_savings_pct": 96, "risk_score": 0.12 }`

**Step 5 — Approve a recommendation**
- UI: Click "Approve" on the recommendation card
- API: `POST http://localhost:8000/api/v1/evolution/recommendations/{id}/approve`

---

## System 11: Global Runtime Fabric

**What it does:** Kubernetes-native agent deployment across 8 global regions with intelligent scheduling.

**How it works internally:**
- 8 regions with different latency, cost, GPU, and compliance profiles
- Generates k8s YAML (Deployment + Service + NetworkPolicy + Istio VirtualService) — not applied automatically

**How to use it:**

**Step 1 — Seed the regions**
- UI: http://localhost:3000/fabric → "Seed Regions" button
- API: `POST http://localhost:8000/api/v1/fabric/regions/seed`

**Step 2 — View all regions**
- UI: http://localhost:3000/fabric → Regions tab
- API: `GET http://localhost:8000/api/v1/fabric/regions`

**Step 3 — Deploy an agent to the fabric**
- API: `POST http://localhost:8000/api/v1/fabric/deploy`
```json
{
  "agent_name": "seo-agent",
  "image": "aura/seo-agent:latest",
  "replicas": 2,
  "scheduling_policy": "latency",
  "compliance_requirements": ["gdpr"],
  "resources": { "cpu": "500m", "memory": "512Mi" }
}
```
Response: `{ "region": "eu-west-1", "reason": "Only GDPR-compliant region available", "manifest_yaml": "..." }`

**Step 4 — View cluster health**
- UI: http://localhost:3000/fabric → Clusters tab
- API: `GET http://localhost:8000/api/v1/fabric/clusters`

**Step 5 — Scale a deployment**
- API: `POST http://localhost:8000/api/v1/fabric/scale`
```json
{ "deployment_id": "<dep-id>", "target_replicas": 5 }
```

---

## System 12: Agent Sandbox Engine

**What it does:** Security isolation for every agent — VFS, network policy, and secret broker.

**How it works internally:**
- 5 profiles: read_only, tool_user, builder, network_agent, trusted
- VFS: agent sees only `/agent`, `/workspace`, `/output`, `/tmp`
- Secret broker returns opaque handles — raw values never exposed
- Always blocks: subprocess, eval, SSRF (169.254.169.254), RFC1918 ranges

**How to use it:**

**Step 1 — Seed sandbox profiles**
- UI: http://localhost:3000/sandbox → "Seed Profiles" button
- API: `POST http://localhost:8000/api/v1/sandbox/profiles/seed`

**Step 2 — Scan code before running**
- UI: http://localhost:3000/sandbox → Scanner tab → paste code
- API: `POST http://localhost:8000/api/v1/sandbox/scan`
```json
{
  "code": "import subprocess\nsubprocess.run(['rm', '-rf', '/'])",
  "agent_name": "test-agent"
}
```
Response: `{ "risk_level": "critical", "violations": ["shell_injection"], "recommended_profile": "blocked" }`

**Step 3 — Start a sandbox session**
- API: `POST http://localhost:8000/api/v1/sandbox/sessions`
```json
{ "agent_id": "<agent-id>", "profile_name": "tool_user", "deployment_id": "<dep-id>" }
```

**Step 4 — List active sessions**
- UI: http://localhost:3000/sandboxes
- API: `GET http://localhost:8000/api/v1/sandbox/sessions`

**Step 5 — View security events for a session**
- API: `GET http://localhost:8000/api/v1/sandbox/sessions/{session_id}/events`

---

## System 13: Tool Permission System

**What it does:** IAM for agents — controls which tools and capabilities each agent can use.

**How it works internally:**
- Deny-by-default: agent has zero access unless explicitly granted
- Evaluation order: explicit deny → ABAC deny → ABAC require_approval → risk check → RBAC → explicit grants → DENY

**How to use it:**

**Step 1 — Seed tool registry**
- UI: http://localhost:3000/tool-runtime → "Seed Tools" button
- API: `POST http://localhost:8000/api/v1/tools/seed`

**Step 2 — View all tools and capabilities**
- UI: http://localhost:3000/tool-runtime → Tools tab
- API: `GET http://localhost:8000/api/v1/tools/registry`

**Step 3 — Grant a capability to an agent**
- UI: http://localhost:3000/permissions → "Grant Permission"
- API: `POST http://localhost:8000/api/v1/permissions/grant`
```json
{
  "agent_id": "seo-agent-01",
  "tool_name": "github",
  "capability": "repository.read",
  "granted_by": "<user-uuid>"
}
```

**Step 4 — Check a permission (live)**
- UI: http://localhost:3000/permissions → Permission Test form
- API: `POST http://localhost:8000/api/v1/permissions/evaluate`
```json
{
  "agent_id": "seo-agent-01",
  "tool_name": "github",
  "capability": "repository.read",
  "context": { "environment": "production" }
}
```
Response: `{ "decision": "ALLOW", "reason": "RBAC role: developer", "risk_score": 10 }`

**Step 5 — View permission audit trail**
- UI: http://localhost:3000/permissions → Audit tab
- API: `GET http://localhost:8000/api/v1/permissions/audit?agent_id=seo-agent-01`

---

## System 14: Human Approval Engine

**What it does:** Safety gate — any high-risk agent action goes through human review before executing.

**How it works internally:**
- Risk assessed → workflow created (sequential or parallel steps) → evidence attached → simulation run → approvers notified → decision recorded immutably

**How to use it:**

**Step 1 — Seed approval templates**
- API: `POST http://localhost:8000/api/v1/approvals/templates/seed`

**Step 2 — Create an approval request**
- UI: http://localhost:3000/approvals → "New Request"
- API: `POST http://localhost:8000/api/v1/approvals/request`
```json
{
  "action_type": "deploy.production",
  "resource_type": "deployment",
  "resource_name": "seo-agent-v2",
  "requester_id": "<user-uuid>",
  "context": { "environment": "production", "agent": "seo-agent", "version": "2.0" },
  "evidence": { "reason": "Performance improvements in v2", "rollback_plan": "kubectl rollout undo" }
}
```
Response: `{ "request_id": "...", "risk_level": "high", "approvers_needed": ["manager"], "simulation": { "success_probability": 0.97 } }`

**Step 3 — Approve or deny**
- UI: http://localhost:3000/approvals → pending requests → "Approve" / "Deny"
- API: `POST http://localhost:8000/api/v1/approvals/requests/{id}/approve`
```json
{ "approver_id": "<user-uuid>", "comment": "Reviewed and approved" }
```

**Step 4 — View all requests**
- UI: http://localhost:3000/approvals
- API: `GET http://localhost:8000/api/v1/approvals/requests?status=pending`

**Step 5 — View approval metrics**
- API: `GET http://localhost:8000/api/v1/approvals/metrics`

---

## System 15: Aura Copilot

**What it does:** Local LLM chat assistant that knows your agents, repos, and platform data.

**How it works internally:**
- Runs on Ollama (gemma3:4b by default) via OpenAI-compatible API
- Intent classified by keyword matching (no LLM needed for routing)
- Context gathered from all engines based on detected intent
- SSE token streaming

**How to use it:**

**Step 1 — Start Ollama**
```bash
ollama serve
ollama pull gemma3:4b   # first time only
```

**Step 2 — Configure in settings**
- UI: http://localhost:3000/settings → AI Models tab
- Enter URL: `http://localhost:11434` → click "Test" → select model

**Step 3 — Open Copilot**
- UI: http://localhost:3000/copilot
- Type any question about your platform, agents, or repos

**Step 4 — Chat via API (SSE)**
```bash
curl -N http://localhost:8000/api/v1/copilot/chat \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"message": "What capabilities does my SEO agent have?", "session_id": null}'
```
Streams: `data: {"type":"token","content":"Your SEO agent..."}` then `data: {"type":"done"}`

---

## System 16: Observability Platform

**What it does:** Monitoring dashboard for all agents, costs, latency, tokens, and tool calls.

**How to use it:**

**Step 1 — Open the dashboard**
- UI: http://localhost:3000/observability

**Step 2 — Ingest a trace (populate with real data)**
- API: `POST http://localhost:8000/api/v1/obs/ingest`
```json
{
  "trace_id": "trace-abc-001",
  "agent_id": "seo-agent-01",
  "span_type": "llm_call",
  "model": "gpt-4o",
  "tokens_used": 1200,
  "latency_ms": 850,
  "cost_usd": 0.024,
  "status": "success",
  "environment": "production"
}
```

**Step 3 — Query metrics**
- API: `GET http://localhost:8000/api/v1/obs/metrics?agent_id=seo-agent-01&hours=24`

---

## System 17: Agent Mesh (Communication Layer)

**What it does:** P2P messaging between agents via Redis Streams.

**How to use it:**

**Step 1 — Send a message between agents**
- API: `POST http://localhost:8000/api/v1/agents/messages/send`
```json
{
  "from_address": "agent://my-workspace/research-agent",
  "to_address": "agent://my-workspace/writer-agent",
  "message_type": "task_result",
  "payload": { "topic": "quantum computing", "summary": "Key findings..." }
}
```

**Step 2 — Discover agents by capability**
- API: `GET http://localhost:8000/api/v1/agents/discover?capability=web_search&workspace_id=my-workspace`

**Step 3 — Check an agent's mailbox**
- API: `GET http://localhost:8000/api/v1/agents/mailbox/{address}`

---

## System 18: Workspace Memory

**What it does:** Shared knowledge store for agent teams — persistent across runs with FTS search.

**How to use it:**

**Step 1 — Create a memory entry**
- UI: http://localhost:3000/memory
- API: `POST http://localhost:8000/api/v1/memory/entities`
```json
{
  "workspace_id": "my-workspace",
  "title": "BTC Trading Strategy",
  "content": "RSI divergence + volume confirmation signals bullish reversal",
  "memory_type": "knowledge",
  "tags": ["btc", "trading", "rsi"]
}
```

**Step 2 — Search memories**
- API: `POST http://localhost:8000/api/v1/memory/search`
```json
{ "workspace_id": "my-workspace", "query": "bitcoin signals", "max_results": 10 }
```

**Step 3 — Link two memories**
- API: `POST http://localhost:8000/api/v1/memory/relationships`
```json
{ "source_id": "<mem-1>", "target_id": "<mem-2>", "relationship_type": "supports" }
```

---

## System 19: Agent Studio

**What it does:** Visual drag-and-drop canvas for building agent workflows.

**How to use it:**

**Step 1 — Open the canvas**
- UI: http://localhost:3000/studio

**Step 2 — Add nodes**
- Drag from the left panel: Agent, Tool, Memory, Condition, Loop, Parallel, Merge, HumanApproval, Scheduler, Input, Output
- Connect nodes by dragging from output handle to input handle

**Step 3 — Configure a node**
- Click any node → right panel shows config (agent name, tool selection, condition logic, etc.)

**Step 4 — Simulate before deploying**
- Click "Simulate" → shows estimated cost, latency, and step count (no LLM call, instant)

**Step 5 — Save and deploy**
- UI: "Save" (auto-saves every 500ms) → "Deploy" button
- API: `POST http://localhost:8000/api/v1/studio/workflows/{workflow_id}/execute`

---

## System 20: Cloud Runtime (Docker)

**What it does:** Build Docker images and run agent containers with real streaming build logs.

**How to use it:**

**Step 1 — Create a cluster**
- UI: http://localhost:3000/platform → "New Cluster"
- API: `POST http://localhost:8000/api/v1/cloud/clusters`
```json
{ "name": "prod-cluster", "provider": "docker", "region": "us-east-1" }
```

**Step 2 — Build an image**
- API: `POST http://localhost:8000/api/v1/cloud/images/build`
```json
{ "cluster_id": "<cluster-id>", "name": "seo-agent", "tag": "v1.0", "dockerfile": "FROM python:3.11\n..." }
```

**Step 3 — Stream build logs**
```bash
curl -N http://localhost:8000/api/v1/cloud/builds/{build_id}/logs \
  -H "Authorization: Bearer <token>"
```

**Step 4 — Deploy the image**
- API: `POST http://localhost:8000/api/v1/cloud/deployments`
```json
{ "cluster_id": "<cluster-id>", "image_id": "<image-id>", "replicas": 2, "env": { "OPENAI_API_KEY": "sk-..." } }
```

---

## System 21: Deployment Engine

**What it does:** 10-step pipeline that takes an agent spec and produces a running, publicly reachable agent.

**How it works internally:**
- validate_spec → allocate_sandbox → load_permissions → resolve_secrets → create_network_node → provision_storage → start_runtime → register_endpoint → configure_gateway → activate
- Completes in ~7ms

**How to use it:**

**Step 1 — Deploy an agent**
- UI: http://localhost:3000/deployments → "Deploy Agent"
- API: `POST http://localhost:8000/api/v1/deployments`
```json
{
  "agent_name": "seo-optimizer",
  "agent_type": "task_agent",
  "workspace_id": "my-workspace",
  "framework": "custom",
  "capabilities": ["seo_optimization", "content_analysis"],
  "tools_required": ["tavily", "browser"],
  "sandbox_profile": "tool_user",
  "environment": "production"
}
```
Response:
```json
{
  "deployment_id": "...",
  "status": "running",
  "slug": "seo-optimizer-8fb1a71c",
  "public_url": "https://agent.aura.ai/seo-optimizer-8fb1a71c",
  "steps_completed": 10,
  "latency_ms": 7.2
}
```

**Step 2 — View all deployments**
- UI: http://localhost:3000/deployments
- API: `GET http://localhost:8000/api/v1/deployments?status=running`

**Step 3 — Stop a deployment**
- UI: Deployments page → "Stop" button
- API: `POST http://localhost:8000/api/v1/deployments/{id}/stop`

**Step 4 — View deployment logs**
- API: `GET http://localhost:8000/api/v1/deployments/{id}/logs`

---

## System 22: Sandboxes (Live Sessions)

**What it does:** Real-time view of all running sandbox sessions — security posture, VFS activity, violations.

**How to use it:**

**Step 1 — View all active sessions**
- UI: http://localhost:3000/sandboxes
- API: `GET http://localhost:8000/api/v1/sandbox/sessions?status=active`

**Step 2 — Inspect a session**
- API: `GET http://localhost:8000/api/v1/sandbox/sessions/{session_id}`
Response shows: profile, VFS paths, secret handles issued, policy violations attempted

**Step 3 — View security events**
- API: `GET http://localhost:8000/api/v1/sandbox/sessions/{session_id}/events`

**Step 4 — Terminate a session**
- API: `DELETE http://localhost:8000/api/v1/sandbox/sessions/{session_id}`

---

## System 23: Network & Endpoints

**What it does:** Internal mesh topology (Network) and public URL management (Endpoints).

**How to use it:**

**Network:**

**Step 1 — View the network topology**
- UI: http://localhost:3000/network
- API: `GET http://localhost:8000/api/v1/network/nodes`

**Step 2 — Send a message between nodes**
- API: `POST http://localhost:8000/api/v1/network/messages`
```json
{
  "from_node_id": "<node-uuid>",
  "to_address": "agent://my-workspace/writer-agent",
  "message_type": "task",
  "payload": { "task": "summarize this content" }
}
```

**Endpoints:**

**Step 3 — View all public endpoints**
- UI: http://localhost:3000/endpoints
- API: `GET http://localhost:8000/api/v1/network/endpoints?status=active`

**Step 4 — Create an endpoint manually**
- API: `POST http://localhost:8000/api/v1/network/endpoints`
```json
{
  "deployment_id": "<dep-uuid>",
  "agent_name": "seo-agent",
  "workspace_id": "my-workspace",
  "endpoint_type": "chat",
  "auth_mode": "api_key",
  "rate_limit_per_hour": 1000
}
```

**Step 5 — Disable an endpoint (without stopping the deployment)**
- API: `POST http://localhost:8000/api/v1/network/endpoints/{id}/disable`

---

## System 24: Multi-Agent Runtime

**What it does:** Routes tasks through pipelines of agents — researcher → writer → reviewer.

**How to use it:**

**Step 1 — Register agents as runtime workers**
- UI: http://localhost:3000/runtime → "Register Agent"
- API: `POST http://localhost:8000/api/v1/runtime/agents`
```json
{
  "deployment_id": "<dep-uuid>",
  "agent_name": "research-agent",
  "agent_type": "researcher",
  "capabilities": ["web_search", "data_analysis"]
}
```

**Step 2 — Submit a task**
- UI: http://localhost:3000/runtime → Submit Task tab
- API: `POST http://localhost:8000/api/v1/runtime/tasks`
```json
{
  "task_name": "Research quantum computing trends",
  "description": "Find recent breakthroughs and summarize them",
  "task_type": "pipeline",
  "required_capabilities": ["web_search", "content_writing"],
  "priority": 8
}
```
Response: full pipeline trace with per-agent output, tokens, and latency

**Step 3 — View task results**
- UI: http://localhost:3000/runtime → Tasks tab
- API: `GET http://localhost:8000/api/v1/runtime/tasks/{task_id}`

**Step 4 — View runtime metrics**
- UI: http://localhost:3000/runtime → Metrics tab
- API: `GET http://localhost:8000/api/v1/runtime/metrics`

---

## System 25: Persistent Memory Runtime

**What it does:** Per-agent memory that survives restarts — 6 types, FTS search, version history.

**How to use it:**

**Step 1 — Store a memory**
- UI: http://localhost:3000/agent-memory → "Store Memory"
- API: `POST http://localhost:8000/api/v1/memory/store`
```json
{
  "agent_id": "research-agent-01",
  "memory_type": "long_term",
  "memory_scope": "private",
  "title": "Quantum computing key papers",
  "content": "IBM published qubit error correction breakthrough in Nature 2024...",
  "importance_score": 0.85
}
```
Response: `{ "memory_id": "...", "keywords": ["ibm", "qubit", "2024"], "entities": ["IBM"] }`

**Step 2 — Search memories**
- API: `POST http://localhost:8000/api/v1/memory/search`
```json
{ "agent_id": "research-agent-01", "query": "ibm quantum", "max_results": 5 }
```

**Step 3 — Get all memories for an agent**
- UI: http://localhost:3000/agent-memory → select agent
- API: `GET http://localhost:8000/api/v1/memory/agent/{agent_id}`

**Step 4 — Restore context on restart**
- API: `POST http://localhost:8000/api/v1/memory/restore/{agent_id}?deployment_id=<dep-id>`
Loads top memories by importance + recency back into working context

**Step 5 — Share a memory with another agent**
- API: `POST http://localhost:8000/api/v1/memory/share`
```json
{ "memory_id": "<mem-uuid>", "from_agent": "research-agent-01", "to_agent": "writer-agent-01", "scope": "workspace" }
```

---

## System 26: Tool Runtime Engine

**What it does:** 12 tools, 52 capabilities, permission check before every execution.

**How to use it:**

**Step 1 — Seed the tool registry**
- UI: http://localhost:3000/tool-runtime → "Seed Tools"
- API: `POST http://localhost:8000/api/v1/tools/seed`

**Step 2 — Browse tools and capabilities**
- UI: http://localhost:3000/tool-runtime → Tools tab
- API: `GET http://localhost:8000/api/v1/tools/registry`

**Step 3 — Test a permission decision live**
- UI: http://localhost:3000/tool-runtime → Permission Test form
- API: `POST http://localhost:8000/api/v1/permissions/evaluate`
```json
{ "agent_id": "seo-agent-01", "tool_name": "github", "capability": "repository.read" }
```
Response: `{ "decision": "ALLOW", "reason": "RBAC role: developer", "risk_score": 10 }`

**Step 4 — View execution history**
- UI: http://localhost:3000/tool-runtime → History tab
- API: `GET http://localhost:8000/api/v1/tools/executions?agent_id=seo-agent-01`

---

## System 27: Global Agent Gateway

**What it does:** Single public entry point — auth + rate limiting + load balancing + caching + failover.

**How to use it:**

**Step 1 — Create a gateway route**
- UI: http://localhost:3000/gateway → "New Route"
- API: `POST http://localhost:8000/api/v1/gateway/routes`
```json
{
  "deployment_id": "<dep-uuid>",
  "hostname": "agent.aura.ai",
  "slug": "seo-agent",
  "endpoint_type": "chat",
  "auth_mode": "api_key",
  "lb_policy": "latency",
  "rate_limit_rpm": 60,
  "cache_enabled": true,
  "cache_ttl_seconds": 300
}
```
Response: `{ "route_id": "...", "public_url": "https://agent.aura.ai/seo-agent" }`

**Step 2 — Send a request through the gateway**
- API: `POST http://localhost:8000/api/v1/gateway/request`
```json
{
  "hostname": "agent.aura.ai",
  "path": "/seo-agent",
  "method": "POST",
  "body": { "message": "Analyze this URL for SEO" }
}
```
Header: `X-Aura-Key: <api-key>`

**Step 3 — View traffic analytics**
- UI: http://localhost:3000/gateway → Traffic tab
- API: `GET http://localhost:8000/api/v1/gateway/traffic?hours=24`

**Step 4 — View all active routes**
- UI: http://localhost:3000/gateway → Routes tab
- API: `GET http://localhost:8000/api/v1/gateway/routes`

**Step 5 — Disable a route**
- API: `POST http://localhost:8000/api/v1/gateway/routes/{route_id}/disable`

---

## System 28: Marketplace Deployment System

**What it does:** One-click install from Marketplace → live running agent with public URL in ~20ms.

**How to use it:**

**Step 1 — Install from the marketplace**
- UI: http://localhost:3000/marketplace → any listing → "Install"
- API: `POST http://localhost:8000/api/v1/marketplace/install`
```json
{
  "listing_id": "<listing-uuid>",
  "workspace_id": "my-workspace",
  "config_overrides": { "MAX_TOKENS": "2000" }
}
```
Response:
```json
{
  "installation_id": "...",
  "deployment_id": "...",
  "status": "running",
  "public_url": "https://agent.aura.ai/seo-agent-8fb1a71c",
  "steps_completed": 6,
  "latency_ms": 20
}
```

**Step 2 — View all installed agents**
- UI: http://localhost:3000/marketplace → Installed tab
- API: `GET http://localhost:8000/api/v1/marketplace/installations`

**Step 3 — Upgrade to latest version**
- API: `POST http://localhost:8000/api/v1/marketplace/deployments/{id}/upgrade`

**Step 4 — Rollback to previous version**
- API: `POST http://localhost:8000/api/v1/marketplace/deployments/{id}/rollback`

**Step 5 — View deployment detail**
- API: `GET http://localhost:8000/api/v1/marketplace/deployments/{id}`

---

## System 29: Launch Validation

**What it does:** Pre-launch readiness check — 14 health checks, 0–100 score, 5 E2E test scenarios.

**How to use it:**

**Step 1 — Run health checks**
- UI: http://localhost:3000/launch → Overview tab (auto-loads)
- API: `GET http://localhost:8000/api/v1/launch/health`
Response: score, grade (A–F), per-category checks with pass/warn/fail status

**Step 2 — Get readiness score**
- UI: http://localhost:3000/launch → Overview tab (score ring)
- API: `GET http://localhost:8000/api/v1/launch/readiness`
Response: `{ "score": 78, "grade": "C", "launch_ready": false, "category_scores": {...}, "recommendations": [...] }`

**Step 3 — Run E2E test scenarios**
- UI: http://localhost:3000/launch → E2E Tests tab → "Run All Tests"
- API: `POST http://localhost:8000/api/v1/launch/run-tests`
Response: 5 scenario results (pass/fail, steps, latency)

**Step 4 — View full launch report**
- UI: http://localhost:3000/launch → Report tab
- API: `GET http://localhost:8000/api/v1/launch/report`
Response: readiness, health summary, platform status, dead features, recommendations, verdict

**How to get to 80+ (launch-ready):**
1. `POST /api/v1/sandbox/profiles/seed` — seed sandbox profiles
2. `POST /api/v1/tools/seed` — seed tool registry
3. `POST /api/v1/fabric/regions/seed` — seed fabric regions
4. `POST /api/v1/approvals/templates/seed` — seed approval templates
5. Deploy one agent via `POST /api/v1/deployments`
6. Re-run `GET /api/v1/launch/readiness` — score should reach 80+

---

## Seed Everything (Run Once After First Boot)

Run these in order to populate all systems with initial data:

```bash
BASE="http://localhost:8000/api/v1"
TOKEN="Bearer <your-access-token>"

# 1. Sandbox profiles
curl -X POST $BASE/sandbox/profiles/seed -H "Authorization: $TOKEN"

# 2. Tool registry (12 tools, 52 capabilities)
curl -X POST $BASE/tools/seed -H "Authorization: $TOKEN"

# 3. Fabric regions (8 global regions)
curl -X POST $BASE/fabric/regions/seed -H "Authorization: $TOKEN"

# 4. Approval templates
curl -X POST $BASE/approvals/templates/seed -H "Authorization: $TOKEN"

# 5. Check launch readiness
curl $BASE/launch/readiness -H "Authorization: $TOKEN"
```

---

## Database Summary

| Migration | Key Tables |
|-----------|-----------|
| 001-009 | users, projects, repositories, auth tokens |
| 010-012 | analysis_runs, evaluation_runs, optimization_runs |
| 013-015 | reasoning trees, copilot sessions, registry packages |
| 016-017 | cloud clusters/deployments, studio workflows |
| 018 | (enum → varchar conversion) |
| 019 | architect_sessions, architect_blueprints |
| 020 | architect_interview_states, requirements |
| 021 | wfe_templates, wfe_generations, wfe_nodes |
| 022 | import_jobs, import_reports, import_versions |
| 023 | composite_agents, agent_compositions |
| 024 | marketplace_listings, revenue_events (+11 more) |
| 025 | swarms, swarm_sessions, swarm_consensus (+11) |
| 026 | organizations, departments, roles, policies (+13) |
| 027 | os_resources, os_tasks, os_processes, os_events (+6) |
| 028 | evolution_patterns, recommendations, failures (+7) |
| 029 | fabric_regions, fabric_clusters, deployments (+7) |
| 030 | sandbox_profiles, sandbox_sessions, events (+9) |
| 031 | tool_definitions, tool_capabilities, agent_identities (+8) |
| 032 | approval_requests, workflows, steps, evidence (+10) |
| 033 | agent_deployments, deployment_steps, deployment_logs (+5) |
| 034 | runtime_agents, runtime_tasks, runtime_assignments (+3) |
| 035 | agent_memories, memory_sessions, memory_access_logs (+3) |
| 036 | tool_execution_logs (+2) |
| 037 | network_nodes, agent_endpoints, network_messages (+4) |
| 038 | gateway_routes, gateway_requests, gateway_rate_limits (+3) |
| 039 | marketplace_deployments, marketplace_installations (+2) |
| 040-045 | (validation only — no new tables) |

**Total: 45 batches, ~155 tables, 491 routes, 25 pages**

---

## All UI Pages

| Page | URL | What you do there |
|------|-----|-------------------|
| Dashboard | /dashboard | Platform overview, live stats |
| Projects | /projects | Create / switch projects |
| Copilot | /copilot | Chat with local LLM |
| Architect | /architect | Design an agent from a goal |
| Importer | /importer | Import any GitHub repo as an agent |
| Composer | /composer | Merge agents into a composite |
| Marketplace | /marketplace | Browse, publish, install agents |
| Swarm | /swarm | Form agent swarms, vote, consensus |
| Enterprise | /enterprise | Org management, policies, audit |
| Aura OS | /os | Shell, processes, VFS, orchestrate |
| Evolution | /evolution | Patterns, recommendations, signals |
| Fabric | /fabric | Regions, clusters, k8s manifests |
| Sandbox | /sandbox | Profiles, code scanner |
| Permissions | /permissions | Grant/revoke, permission test |
| Approvals | /approvals | Pending requests, approve/deny |
| Deployments | /deployments | All running agents, logs, stop |
| Sandboxes | /sandboxes | Live sandbox sessions |
| Network | /network | Internal mesh topology |
| Endpoints | /endpoints | Public agent URLs |
| Runtime | /runtime | Multi-agent task execution |
| Memory | /agent-memory | Per-agent persistent memory |
| Tools | /tool-runtime | Tool registry, permission test |
| Gateway | /gateway | Traffic, routes, analytics |
| Graph | /graph | Knowledge graph visualization |
| Observability | /observability | Traces, costs, latency |
| Platform | /platform | Cloud runtime (Docker) |
| Studio | /studio | Visual workflow builder |
| Launch | /launch | Readiness score, E2E tests |

---

## Common Issues & Fixes

| Issue | Fix |
|-------|-----|
| Copilot says "offline" | `ollama serve` in terminal |
| `Address already in use :8000` | `lsof -ti:8000 \| xargs kill -9` |
| Marketplace shows 0 listings | Publish an agent via `/marketplace` |
| Evolution has no patterns | Send signals via `POST /evolution/analyze` |
| Fabric regions empty | `POST /api/v1/fabric/regions/seed` |
| Sandbox profiles empty | `POST /api/v1/sandbox/profiles/seed` |
| Tool registry empty | `POST /api/v1/tools/seed` |
| Approval templates missing | `POST /api/v1/approvals/templates/seed` |
| Gateway shows 0 routes | Deploy an agent first via `/deployments` |
| Launch score < 80 | Run the 5 seed commands in "Seed Everything" above, then deploy one agent |
| Deployment not showing | `GET /api/v1/deployments` to check API directly |
| Memory search returns nothing | Store memories first via `POST /api/v1/memory/store` |
| SQLAlchemy mapper error on start | Check `EnterpriseApprovalStep.request_id` FK points to `enterprise_approval_requests` |

---

*Last updated: 2026-06-01 — Aura build 045 (45 batches, ~155 tables, 491 routes, 28 pages)*
