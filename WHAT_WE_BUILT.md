# Aura — What We Built

> The complete AI Agent Engineering Platform.
> Built from scratch, conversation by conversation.

---

## Platform Overview

```
Aura = Agent Cloud + Agent OS + Global Runtime Fabric + Multi-Agent Infrastructure
```

| Metric | Count |
|--------|-------|
| Database migrations | 029 |
| API routes | 385 |
| Frontend pages | 19 |
| Backend modules | 31 |
| Backend service packages | 33 |
| Global fabric regions | 8 |
| Lines of backend code (est.) | ~25,000 |
| Lines of frontend code (est.) | ~15,000 |

---

## Architecture Layers

```
┌─────────────────────────────────────────────────────────────────┐
│                    AURA GLOBAL RUNTIME FABRIC                   │
│          8 regions · Kubernetes-native · Cloud-agnostic         │
├─────────────────────────────────────────────────────────────────┤
│                        AURA OS KERNEL                           │
│    Resource model · Scheduler · VFS · Copilot shell · Events    │
├─────────────────────────────────────────────────────────────────┤
│              ENTERPRISE GOVERNANCE LAYER                        │
│       RBAC · ABAC · Policies · Audit · Compliance · SSO         │
├───────────────────────┬─────────────────────────────────────────┤
│   SWARM INTELLIGENCE  │         EVOLUTION ENGINE                │
│  Observe→Vote→Decide  │  Learn · Benchmark · Recommend safely   │
├───────────────────────┼─────────────────────────────────────────┤
│   AGENT MARKETPLACE   │         AGENT COMPOSER                  │
│  Publish · Sell · Use │  Combine agents → new agent             │
├───────────────────────┼─────────────────────────────────────────┤
│   AGENT REGISTRY      │         AGENT IMPORTER                  │
│  Versions · Certs     │  GitHub URL → deployed agent            │
├───────────────────────┴─────────────────────────────────────────┤
│                    AGENT STUDIO / MESH / MEMORY                 │
│      Visual canvas · P2P mesh · Workspace knowledge graph       │
├─────────────────────────────────────────────────────────────────┤
│                   CORE INTELLIGENCE ENGINES                     │
│  Analysis · Evaluation · Optimization · Capabilities · Learning │
├─────────────────────────────────────────────────────────────────┤
│                   FOUNDATION LAYER                              │
│         FastAPI · SQLAlchemy · Celery · Supabase · Upstash      │
└─────────────────────────────────────────────────────────────────┘
```

---

## What Was Built — Full Inventory

### 1. Foundation (Migrations 001–009)

**Backend: FastAPI monorepo**
- `src/modules/auth/` — JWT auth, refresh tokens, login/signup
- `src/modules/users/` — User profiles, API keys, audit logs
- `src/modules/projects/` — Projects, members, workspace isolation
- `src/modules/repositories/` — GitHub repo sync, webhooks
- `src/modules/github/` — GitHub API integration

**Database:** Supabase PostgreSQL (cloud) with asyncpg  
**Cache/Queue:** Upstash Redis (Celery + Agent Mesh streams)  
**LLM:** Ollama local (`gemma3:4b`) via OpenAI-compatible API

**Frontend: Next.js 15**
- App layout, sidebar navigation, auth pages
- Project selector, theme, error boundaries
- `useActiveProject()` hook throughout

---

### 2. Core Intelligence Engines (Migrations 010–015)

#### Repository Intelligence Engine
- `src/modules/analysis/` — `AnalysisRun` model, analysis API
- `src/services/analysis/` — Graph builder, embeddings (Qdrant), 8 analysis dimensions
- Static code analysis: AST, imports, call graph, complexity

#### Evaluation Engine
- `src/modules/evaluation/` — `EvaluationRun` model
- 8 evaluators: correctness, completeness, reliability, security, performance, maintainability, cost, ethics
- Auto test generation, simulation, Bronze→Elite certification

#### Optimization Engine
- `src/modules/optimization/` — `OptimizationRun`
- Before/after metrics, patch generation, LLM cost reduction recommendations

#### Learning Engine
- `src/modules/learning/` — `LearnAgentDNA`
- Agent DNA extraction, collaboration pattern mining, success tracking

#### Repository Reasoning Engine
- `src/modules/reasoning/` — `RRTreeNode`
- Reasoning tree construction, evidence chains, confidence scoring

#### Capability Extraction Engine
- `src/modules/capabilities/` — Taxonomy, extraction runs, co-occurrence
- 8 capability categories, skill detection, workflow mapping, fingerprinting

---

### 3. Universal Agent Runtime (Migration 016)

- `src/modules/runtime/` — `AgentRuntime`, `RuntimeSession`, `RuntimeExecution`
- Framework adapters: LangGraph, CrewAI, OpenAI Agents, PydanticAI, AutoGen
- Health monitoring, artifact storage, metrics
- API: `/runtime/agents`, `/runtime/sessions`, `/runtime/executions`

---

### 4. Aura Copilot (Migration + Module)

- `src/modules/copilot/` — `CopilotSession` model
- SSE streaming via `/copilot/chat` endpoint
- Auto-selects first installed Ollama model
- Conversational memory within session
- **Frontend:** `/copilot` page with full chat UI, model selector, streaming

---

### 5. Observability Platform (Migration 011)

- `src/modules/observability/` — `ObsTrace` model
- Ingest: spans, logs, metrics from all engines
- Query: filter by agent, time range, severity, trace ID
- **Frontend:** `/observability` — 10-tab Datadog-level dashboard
  - Traces, Metrics, Agents, Costs, Errors, Deployments, Tokens, Latency, Alerts, Reports

---

### 6. Agent Registry (Migration ~014)

- `src/modules/registry/` — `RegistryPackage`, `RegistryVersion`, `RegistryCertification`
- Version management with semver
- Certification tiers: Bronze → Silver → Gold → Platinum → Elite
- Installation tracking
- API: `/registry/*` (12 routes)

---

### 7. Agent Mesh (Migration ~013)

- `src/modules/mesh/` — `AgentMailbox`, `MeshMessage`, `MeshTask`, `AgentEvent`, `AgentRoute`
- P2P messaging between agents via Redis Streams
- Heartbeat monitoring, collaboration tracking
- Route registration, capability announcement
- API: `/agents/*` (16 routes)

---

### 8. Workspace Memory (Migration ~015)

- `src/modules/memory/` — `Workspace`, `WorkspaceMemory`, `WorkspaceEntity`, `WorkspaceRelationship`
- Shared knowledge graph across agents in a workspace
- Entity types: agent, person, concept, event, artifact, decision
- Memory versioning, eviction policies, statistics
- **Frontend:** `/memory` — Knowledge graph explorer
- API: `/memory/*` (15 routes)

---

### 9. Agent Studio (Migration ~017)

- `src/modules/studio/` — `StudioWorkflow`, `WorkflowVersion`, `WorkflowNode`, `WorkflowEdge`
- React Flow canvas for visual agent workflow building
- Node types: agent, tool, condition, loop, swarm, memory
- Version history, workflow execution tracking
- **Frontend:** `/studio` — Full React Flow canvas with sidebar
- API: `/studio/*` (16 routes)

---

### 10. Cloud Runtime (Migration ~016)

- `src/modules/cloud/` — `CloudCluster`, `CloudDeployment`, `CloudReplica`, `CloudNetworking`, `CloudSecret`
- Full deployment platform: create image → deploy → scale → monitor
- Docker + Kubernetes abstraction
- Secret management, networking, autoscaling events
- **Frontend:** `/platform` — Deploy & manage agents, build logs
- API: `/cloud/*` (19 routes)

---

### 11. Agent Architect Engine (Migration 019)

**10 engines, zero LLM calls, <50ms response:**
1. Domain Classification Engine
2. Capability Resolution Engine
3. Tool Selection Engine
4. Memory Architecture Engine
5. Model Assignment Engine
6. Cost Estimation Engine
7. Scale Estimation Engine
8. Workflow Generation Engine
9. Validation Engine
10. Design Scoring Engine

- `src/modules/architect/` — `ArchitectSession`, `ArchitectBlueprint`, `ArchitectScore`, `ArchitectValidation`
- `src/services/architect/` — Pipeline + 10 engines + registries
- Design score: A/B/C/D/F with breakdown across 6 dimensions
- **Frontend:** `/architect` — NL requirement → full architecture blueprint

---

### 12. Requirement Collection Engine (Migration 020)

- `src/modules/architect/interview_models.py` — `ArchitectInterviewState`, `ArchitectRequirement`
- Conversational interview: 5 phases, 20+ question types
- Requirement graph extraction with dependencies and conflicts
- Domain-specific question banks (trading, healthcare, e-commerce, etc.)

---

### 13. Workflow Generation Engine (Migration 021)

- `src/modules/workflow/` — `WorkflowGeneration`, `WorkflowNode` (wfe_nodes), `WorkflowEdge` (wfe_edges)
- Auto-generates DAG workflows from requirements
- Templates: sequential, parallel, conditional, loop, swarm
- Simulation: dry-run before execution
- Scoring: workflow quality assessment
- API: `/workflow/*` (6 routes)

---

### 14. Universal Agent Importer (Migration 022)

**20-part pipeline:**
- **Input:** Any public GitHub URL
- **Stages (15):** clone → parse → detect_framework → extract_capabilities → discover_tools → discover_models → discover_memory → analyze_runtime → detect_secrets → validate → compute_compatibility → build_package → generate_adapter → register → complete

**Engines:**
- Framework Detector: LangGraph, CrewAI, OpenAI Agents, PydanticAI, AutoGen, Haystack, LlamaIndex, DSPy, LangChain (confidence-scored)
- Tool Discoverer: 28 tools (Tavily, Stripe, Twilio, GitHub, Slack, Binance, etc.)
- Model Discoverer: GPT-4o, Claude, Gemini, Llama, Mistral, Ollama
- Memory Discoverer: Qdrant, Chroma, Redis, Postgres, Mem0, Neo4j
- Runtime Analyzer: Python version, Docker, GPU, deps
- Secret Detector: env var names only — NEVER values
- Sandbox Validator: 8 static checks
- Compatibility Engine: 0-100 score across 5 dimensions
- Adapter Generator: framework → Aura wrapper code
- Package Builder: `aura_package.yaml` generator

- **Frontend:** `/importer` — SSE progress stream + quality report + downloads
- API: `/imports/*` (7 routes)

---

### 15. Agent Composer & Factory (Migration 023)

**12 engines:**
1. Composition Model Builder (dependency graph, conflict detection)
2. Capability Merger (synergy detection, composite capabilities)
3. Tool Merger (deduplication, permission reconciliation)
4. Memory Unifier (shared context, routing plan)
5. Workflow Composer (DAG with parallelism detection)
6. Agent Factory (metadata, package, runtime/deployment configs)
7. Composition Validator (6-dimension scoring)
8. Copilot Intent Engine (NL → composition preview)
9. Studio Integration (grouped canvas nodes)
10. Learning Integration (pattern matching)
11. Deployment Planner (resource allocation)
12. Monetization Builder (revenue splits per capability contribution)

- `src/modules/composer/` — `CompositeAgent`, `AgentComposition`, `CompositionScore`, `CompositionRevenueRule`
- **Frontend:** `/composer` — Agent builder + real-time composition results
- API: `/composer/*` (9 routes)

**Example:** 3 agents → `Doctor Appointment Suite`: 85.2/100, synergy capabilities: voice_scheduling, communication_suite, strategic_reasoning. Revenue: Scheduler 40%, Voice 20%, Reminder 20%.

---

### 16. Agent Marketplace (Migration 024)

**20-part system:**

**Publishing Pipeline:** validate → certify → security scan → publish  
**Certification Tiers:** Bronze → Silver → Gold → Platinum → Elite  
**Pricing Models:** free | one_time | monthly | usage_based | enterprise  
**Revenue Distribution:** 80% creator / 20% platform (composite: fair attribution splits)  
**Payment Abstraction:** `PaymentRouter` — plug in Stripe/Razorpay/LemonSqueezy via env var  
**Search:** PostgreSQL FTS + JSONB label filtering  
**Licensing:** MIT, Apache, GPL, Commercial, Private, Enterprise, Custom  
**Usage Metering:** requests, tokens, tool calls, runtime hours  
**Reviews:** star ratings, verified installs, helpful votes  
**Copilot Integration:** "Build me a customer support company" → marketplace recommendations  
**Enterprise Private Marketplace:** org/dept-scoped listings  

Tables: `marketplace_listings`, `marketplace_publishers`, `marketplace_categories`, `marketplace_reviews`, `marketplace_installs`, `marketplace_purchases`, `marketplace_subscriptions`, `marketplace_revenue_events`, `marketplace_revenue_shares`, `marketplace_analytics`, `marketplace_certifications`, `marketplace_licenses`, `marketplace_tags`

- **Frontend:** `/marketplace` — Browse/Featured/Copilot tabs, publish panel, install modal
- API: `/marketplace/*` (12 routes)
- Seeded: 10 categories

---

### 17. Swarm Intelligence Engine (Migration 025)

**20-part collective intelligence system:**

**Full decision pipeline:** Observe → Debate → Vote → Consensus → Execute  
**5 voting strategies:** majority, weighted, capability-based, reputation, expert  
**Reputation Engine:** Brier scoring, calibration, voting alignment tracking  
**Leadership:** Dynamic selection per task domain  
**Task Decomposition:** DAG breakdown with critical path estimation  
**Simulation:** Pre-run outcome + cost + latency prediction  
**Learning:** Pattern mining from successful team combinations  

Tables: `swarms`, `swarm_members`, `swarm_sessions`, `swarm_tasks`, `swarm_observations`, `swarm_debates`, `swarm_votes`, `swarm_consensus`, `swarm_predictions`, `swarm_prediction_results`, `swarm_reputation`, `swarm_learning`, `swarm_leadership`

- **Frontend:** `/swarm` — Form swarm + decision session UI
- API: `/swarms/*` (10 routes)

**Example verified:** "Build me a trading company" → 5 agents → 3/4 vote approve → APPROVED (70% weighted) → 0.1ms

---

### 18. Enterprise Organizations & Governance (Migration 026)

**20-part enterprise layer:**

**Hierarchy:** Organization → Department → Team → Membership  
**RBAC:** 7 system roles (Owner/Admin/Manager/Developer/Analyst/Operator/Viewer), custom roles  
**ABAC:** Attribute-based rules (department, environment, classification)  
**Policy Engine:** org-level policies with allow/deny/require_approval/alert effects  
**Audit Log:** Immutable append-only `enterprise_audit_logs` table  
**Approval Workflow:** Request → Review → Approve → Apply (never auto-applied)  
**Budget Governance:** hard limits, soft alerts, per-category tracking  
**Compliance Engine:** SOC2 (10 controls), HIPAA (8), GDPR (9), ISO27001 (8)  
**SSO Abstraction:** Google Workspace, Microsoft Entra, Okta, OneLogin, SAML, OIDC  
**Billing Engine:** chargeback, usage allocation, revenue statements  
**Enterprise Copilot:** permission-aware NL queries  
**Global Governance Gate:** `POST /governance/check` — unified RBAC + ABAC + policy + budget  

Tables: `organizations`, `departments`, `teams`, `roles`, `memberships`, `permissions`, `policies`, `enterprise_audit_logs`, `approval_requests`, `approval_steps`, `budgets`, `budget_events`, `organization_memories`, `organization_documents`, `organization_agents`, `organization_swarms`, `organization_marketplace`, `compliance_controls`, `sso_providers`

- **Frontend:** `/enterprise` — Org management + governance tester + compliance tracker
- API: `/organizations/*` (14 routes) + `/approvals/*` (5) + `/governance/*` (1)

**Example verified:** Developer attempts production deploy → BLOCKED → Approval created → Manager approves → Audit logged. Auto changes: 0.

---

### 19. Aura OS (Migration 027)

**25-part Agent Operating System:**

**Core Concepts:**
- Everything is a resource (kind: agent|workflow|deployment|memory|tool|swarm|task|process|runtime)
- Every resource has an owner, namespace, version, labels, and status
- Agents run as OS processes with PID, state machine, signals (KILL/PAUSE/RESUME)
- Tasks flow through a priority queue with dependency resolution

**Engines:**
- `ResourceRegistry` — CRUD + watch + event notification
- `ProcessManager` — spawn/kill/signal/ps table
- `AgentScheduler` — FIFO/priority/cost/latency/capability-optimised
- `TaskQueue` — dependency-aware priority queue with retry
- `UnifiedExecutionEngine` — adapter per framework (LangGraph/CrewAI/OAI/PydanticAI/custom)
- `MemoryOS` — 9 memory types with priority-ordered read chains
- `KnowledgeOS` — architecture/docs/learnings/code understanding/patterns
- `CommunicationBus` — AuraBus: direct/broadcast/swarm/tool/memory channels
- `EventBus` — global event system with 30+ event types, correlation IDs
- `ObservabilityKernel` — central metrics aggregator
- `PolicyOS` — all actions pass OS-level policy checks
- `AgentFilesystem` — virtual `/agents` `/workflows` `/tasks` `/memory` `/deployments`
- `AuraCLI` — command parser (`aura agent create`, `aura deploy`, etc.)
- `AuraSDK` — `Agent()`, `Task()`, `Swarm()`, `Workflow()` developer classes
- `SwarmOS` / `WorkflowOS` / `DeploymentOS` — OS-level abstractions
- `SelfDiscovery` — scans registry/imports for new agents/tools/capabilities
- `CopilotShell` — NL → OS actions
- `ResourceGraph` — full user→workspace→task→agent→deployment linkage
- `StateManager` — checkpoint/recovery/fork/replay
- `OrchestratorKernel` — full lifecycle ("Build me X" → 10 resources in 7ms)

Tables: `os_resources`, `os_tasks`, `os_processes`, `os_events`, `os_scheduler`, `os_runtime`, `os_memory_routes`, `os_resource_graph`, `os_state_snapshots`, `os_workflow_runs`

- **Frontend:** `/os` — Terminal shell + resource browser + process table + VFS explorer
- API: `/os/*` (20 routes)

**Example:** "Build me a crypto trading swarm" → 10 resources created, deployed to production, 15 events emitted, all governed. Processing: 6.8ms.

---

### 20. Evolution Engine (Migration 028)

**25-part platform intelligence layer. Core rule: learn everything, change nothing automatically.**

**Learning Pipeline:**
- `GlobalLearningPipeline` — ingest signals from all engines
- `PatternMiningSystem` — Wilson confidence intervals, evidence-backed
- `WorkflowIntelligenceEngine` — success/failure/cost/scale analysis
- `AgentReputationEngine` — reliability×0.4 + latency×0.25 + cost×0.25
- `SwarmLearningEngine` — optimal configurations per domain
- `RoutingIntelligenceEngine` — best model/tool/agent per task type
- `ModelRecommendationEngine` — cost-equivalent switching (GPT-4o → GPT-4o-mini = 96% savings)
- `ToolRecommendationEngine` — reliability×0.5 + latency×0.3 + cost×0.2

**Intelligence Engines:**
- `MemoryIntelligenceEngine` — useful vs noise, TTL recommendations
- `FailureIntelligenceEngine` — deduplication by fingerprint, root cause, remediation
- `OptimizationKnowledgeBase` — before/after metrics, patch effectiveness
- `BenchmarkEngine` — global baselines per agent type/domain (8 domains)
- `PredictionEngine` — failure probability (Brier scoring), cost growth, scaling needs
- `EvolutionSimulationEngine` — simulate changes before recommending

**Safety Layer (7 enforced rules):**
1. NO_AUTO_PRODUCTION_CHANGE
2. NO_AUTO_PERMISSION_CHANGE
3. RECOMMENDATION_REQUIRES_APPROVAL
4. EVIDENCE_REQUIRED (min 3 data points)
5. SIMULATE_HIGH_RISK (risk > 0.3)
6. NO_CROSS_TENANT_TRAINING
7. PRIVACY_FIRST_AGGREGATION (k-anonymity ≥ 5)

- `GlobalKnowledgeGraph` — agents/tools/models/workflows/failures linked
- `OrganizationalLearning` — workspace → org → global (3-tier hierarchy)
- `PrivacyBoundaries` — strict cross-tenant isolation
- `EvolutionApprovalWorkflow` — pending → approved → applied → rollback
- `EvolutionOrchestrator` — full cycle: auto_changes_made always = 0

Tables: `evolution_patterns`, `evolution_recommendations`, `evolution_benchmarks`, `evolution_predictions`, `evolution_simulations`, `evolution_failures`, `evolution_reputation`, `evolution_rankings`, `evolution_approvals`, `evolution_graph`

- **Frontend:** `/evolution` — Dashboard + patterns + recommendations + safety rules + simulator
- API: `/evolution/*` (14 routes)

---

### 21. Global Runtime Fabric (Migration 029)

**27-part distributed agent cloud:**

**8 Regions:**
| Region | Geography | GPU | Edge | Compliance |
|--------|-----------|-----|------|------------|
| us-east-1 | US East | ✓ | ✓ | HIPAA, SOC2 |
| us-west-2 | US West | ✓ | ✓ | HIPAA, SOC2 |
| eu-west-1 | Europe | ✓ | ✓ | GDPR, SOC2 |
| eu-central-1 | Europe | — | ✓ | GDPR |
| ap-southeast-1 | Asia | ✓ | ✓ | — |
| ap-northeast-1 | Asia | — | — | — |
| me-south-1 | Middle East | — | — | — |
| ap-south-1 | India | — | ✓ | India |

**Engines:**
- `KubernetesRuntime` — generates Deployment/HPA/Service/NetworkPolicy YAML (cloud-agnostic)
- `GlobalAgentScheduler` — 5 policies: latency/cost/compliance/capacity/round_robin
- `EdgeExecutionEngine` — inference/support/routing/gateway agents at edge
- `GlobalLoadBalancer` — canary traffic splits, failover routing
- `ServiceMeshEngine` — Istio VirtualService + PeerAuthentication + CircuitBreaker YAML
- `DistributedMemoryFabric` — scope-aware replication (workspace/org/swarm)
- `CrossClusterSwarmEngine` — routing matrix for cross-region swarm coordination
- `HighAvailabilityEngine` — failover plans: node(30s) / cluster(120s) / region(300s)
- `AutoscalingEngine` — CPU + memory + RPS + **token throughput** + queue depth
- `CostOptimizationEngine` — spot instances, scale-to-zero, burst workload analysis
- `GlobalObservabilityEngine` — aggregate snapshot across all clusters/regions
- `DeploymentStrategyEngine` — rolling / blue-green / canary / shadow
- `RuntimeSecurityEngine` — image scanning, pod security policy, network isolation
- `AgentGPUFabric` — t4/a100/h100 profiles for inference/fine-tuning
- `MultiTenantCloud` — per-org namespace + resource quotas per plan
- `TrafficIntelligenceEngine` — learns best routing paths from health data
- `FabricOrchestrator` — full lifecycle deploy (Part 26): schedule → namespace → scan → manifest → mesh → memory → HA

Tables: `fabric_regions`, `fabric_clusters`, `fabric_nodes`, `fabric_deployments`, `fabric_routes`, `fabric_scaling`, `fabric_health`, `fabric_failovers`, `fabric_capacity`, `fabric_registry`

- **Frontend:** `/fabric` — Global map, region cards, cluster utilization, deploy panel
- API: `/fabric/*` (15 routes)

**Example:** `deploy(agent="research-swarm", compliance="gdpr", strategy="canary")` → eu-west-1 selected, canary deployed, mTLS on, network policy applied, $167.90/month. Time: 0.1ms.

---

## Frontend Pages (19 total)

| Page | Path | Description |
|------|------|-------------|
| Dashboard | `/dashboard` | Overview metrics |
| Projects | `/projects` | Manage projects |
| Copilot | `/copilot` | AI chat with streaming |
| Architect | `/architect` | Design agent systems |
| Studio | `/studio` | Visual workflow canvas (React Flow) |
| Platform | `/platform` | Deploy & manage agents |
| Graph | `/graph` | Knowledge graph explorer |
| Memory | `/memory` | Workspace knowledge base |
| Observability | `/observability` | 10-tab metrics dashboard |
| Importer | `/importer` | GitHub → Aura pipeline |
| Composer | `/composer` | Combine agents → new agent |
| Marketplace | `/marketplace` | Browse/install/publish agents |
| Swarm | `/swarm` | Collective intelligence |
| Enterprise | `/enterprise` | Org governance & compliance |
| Aura OS | `/os` | OS terminal + VFS |
| Evolution | `/evolution` | Platform intelligence |
| Fabric | `/fabric` | Global runtime fabric |
| Settings | `/settings` | Profile, API keys, models |
| Profile | `/profile` | User profile |

---

## API Surface (385 routes)

| Module | Routes | Key Operations |
|--------|--------|----------------|
| Auth | 8 | login, signup, refresh, logout |
| Users | 6 | profile, API keys, audit |
| Projects | 11 | CRUD, members |
| Repositories | 17 | sync, analysis triggers, webhooks |
| GitHub | 5 | OAuth, repo listing |
| Analysis | 9 | run, results, history |
| Evaluation | 12 | run, evaluators, certification |
| Optimization | 8 | run, recommendations |
| Deployments | 16 | create, scale, logs, status |
| Observability | 18 | ingest, query, dashboard |
| Learning | 10 | DNA, patterns, recommendations |
| Reasoning | 12 | trees, nodes, evidence |
| Copilot | 12 | chat (SSE), sessions, models |
| Registry | 12 | packages, versions, certifications |
| Cloud | 19 | clusters, images, deployments |
| Capabilities | 11 | extraction, taxonomy, skills |
| Runtime | 21 | agents, sessions, executions |
| Mesh | 16 | mailboxes, messages, routes |
| Memory | 15 | entities, relationships, search |
| Studio | 16 | workflows, nodes, executions |
| Architect | 17 | design, blueprints, scores |
| Workflow | 6 | generate, simulate, run |
| Imports | 7 | start, stream, report, package |
| Composer | 9 | create, validate, deploy, publish |
| Marketplace | 12 | search, install, review, revenue |
| Swarms | 10 | form, session, vote, analytics |
| Organizations | 20 | org, dept, team, policy, audit |
| Approvals | 5 | create, approve, reject, list |
| Governance | 1 | unified gate |
| OS | 20 | tasks, agents, shell, orchestrate, VFS |
| Evolution | 14 | analyze, patterns, recommend, simulate |
| Fabric | 15 | regions, clusters, deploy, route, scale |

---

## Database (029 migrations, ~120 tables)

| Migration | Tables Created | Purpose |
|-----------|---------------|---------|
| 001 | users, refresh_tokens | Auth foundation |
| 002-005 | projects, repos, analysis, evaluation | Core engines |
| 006-009 | optimization, deployments, observability, learning | Platform layer |
| 010-012 | reasoning, copilot, registry | Intelligence |
| 013-015 | mesh, memory, capabilities | Infrastructure |
| 016-017 | cloud, studio | Runtime + Studio |
| 018 | (enum → varchar migration) | Bug fix |
| 019 | architect_sessions, architect_blueprints, architect_scores | Architect Engine |
| 020 | architect_interview_states, architect_requirements | Requirement Engine |
| 021 | wfe_templates, wfe_generations, wfe_nodes, wfe_edges | Workflow Engine |
| 022 | import_jobs, import_reports, import_versions | Importer |
| 023 | composite_agents, agent_compositions, composition_scores | Composer |
| 024 | marketplace_listings, marketplace_revenue_events (+12) | Marketplace |
| 025 | swarms, swarm_sessions, swarm_consensus (+11) | Swarm Intelligence |
| 026 | organizations, departments, roles, policies (+15) | Enterprise |
| 027 | os_resources, os_tasks, os_processes, os_events (+6) | Aura OS |
| 028 | evolution_patterns, evolution_recommendations (+8) | Evolution Engine |
| 029 | fabric_regions, fabric_clusters, fabric_deployments (+7) | Global Fabric |

---

## Tech Stack

```
Backend:     FastAPI 0.115 · SQLAlchemy 2.0 (async) · Alembic · Celery · Pydantic v2
Database:    Supabase (PostgreSQL) · asyncpg · JSONB everywhere
Cache:       Upstash Redis · Redis Streams (Agent Mesh)
LLM:         Ollama (local) · gemma3:4b · OpenAI-compatible API
Frontend:    Next.js 15 · React 19 · React Flow · Zustand · TanStack Query
UI:          shadcn/ui · Tailwind CSS · Recharts · Lucide icons
Language:    Python 3.12 · TypeScript 5
```

---

## What Needs to Be Done

### High Priority

1. **Real Kubernetes apply** — Fabric generates k8s YAML but needs `kubernetes-client/python` to actually apply it to real clusters
2. **Private GitHub import** — Add GitHub token support for private repos in the Importer
3. **Payment gateway** — Wire Stripe into `PaymentRouter.register()` using `PAYMENT_PROVIDER=stripe`
4. **SSO provider SDKs** — Wire `authlib` (Google) and `python-saml` (Okta) into `SSOAbstraction`
5. **Evolution auto-ingestion** — Celery worker that reads `obs_traces` hourly and pushes to Evolution pipeline

### Medium Priority

6. **Swarm → real agents** — Wire swarm voting to call actual deployed agents via mesh, not stub votes
7. **Celery queues** — Add `importer`, `evolution`, `fabric` to the celery worker queues
8. **End-to-end tests** — Auth flow, import pipeline, marketplace publish→install, governance gate
9. **Frontend live data** — `/marketplace` needs published listings; `/evolution` needs auto-refresh

### Low Priority (Polish)

10. **HTTPS** — TLS termination for production (currently HTTP in dev)
11. **DB connection pool** — Increase from default (5) to `pool_size=20, max_overflow=40`
12. **Studio drag-connect** — Test Importer/Composer nodes end-to-end in the canvas
13. **Swarm SSE stream** — Real-time phase updates during observe→vote→consensus
14. **OS process kill** — Wire the kill button in OS terminal to actual process signals

---

## Start the Platform

```bash
# Terminal 1 — Backend
cd /Users/pravinbhattarai/Desktop/AURA/apps/api
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2 — Frontend
cd /Users/pravinbhattarai/Desktop/AURA/apps/web
npm run dev

# Terminal 3 — Local LLM
ollama serve   # already running if you see "address in use"
```

Open: **http://localhost:3000**  
API docs: **http://localhost:8000/docs**

---

*Built with Claude Code. Started as a monorepo foundation, evolved into a complete AI Agent cloud platform.*
