"""
Parts 1-10: Aura OS Kernel — the unified operating system layer.

Part 1  — AuraKernel: scheduling, orchestration, runtime coordination
Part 2  — ResourceModel: BaseResource abstraction, CRUD, Watch, Events, Versioning
Part 3  — AgentProcessModel: OS-style process states, PID management
Part 4  — AgentScheduler: FIFO, Priority, Cost, Latency, Capability modes
Part 5  — TaskManagement: task lifecycle, decomposition, dependency tracking
Part 6  — UnifiedExecutionEngine: framework-agnostic adapter architecture
Part 7  — MemoryOS: memory routing across all memory types
Part 8  — KnowledgeOS: architecture, docs, learnings, code understanding
Part 9  — CommunicationBus: agent↔agent, agent↔tool, agent↔memory routing
Part 10 — EventSystem: global event bus, correlation IDs, severity levels
"""
from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: RESOURCE MODEL
# ═══════════════════════════════════════════════════════════════════════════════

RESOURCE_KINDS = {
    "agent", "workflow", "deployment", "memory", "tool",
    "swarm", "knowledge", "workspace", "policy", "task",
    "process", "event", "runtime", "secret", "schedule",
}


@dataclass
class ResourceMeta:
    kind: str
    name: str
    namespace: str = "default"
    version: str = "1.0.0"
    labels: dict = field(default_factory=dict)
    annotations: dict = field(default_factory=dict)
    owner_id: Optional[str] = None
    org_id: Optional[str] = None
    project_id: Optional[str] = None


@dataclass
class Resource:
    metadata: ResourceMeta
    spec: dict
    status: str = "pending"
    status_detail: dict = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    generation: int = 1
    resource_version: str = ""
    parent_id: Optional[str] = None
    source_id: Optional[str] = None
    source_table: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self):
        self.resource_version = self._compute_version()

    def _compute_version(self) -> str:
        payload = f"{self.id}:{self.generation}:{self.status}"
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.metadata.kind,
            "name": self.metadata.name,
            "namespace": self.metadata.namespace,
            "version": self.metadata.version,
            "status": self.status,
            "labels": self.metadata.labels,
            "annotations": self.metadata.annotations,
            "spec": self.spec,
            "status_detail": self.status_detail,
            "generation": self.generation,
            "resource_version": self.resource_version,
            "owner_id": self.metadata.owner_id,
            "org_id": self.metadata.org_id,
            "parent_id": self.parent_id,
            "source_id": self.source_id,
            "source_table": self.source_table,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class ResourceRegistry:
    """In-process resource registry (backed by DB in production)."""

    def __init__(self):
        self._resources: dict[str, Resource] = {}
        self._watchers: dict[str, list[Callable]] = {}

    def apply(self, resource: Resource) -> Resource:
        """Create or update a resource (idempotent)."""
        existing = self._resources.get(resource.id)
        if existing:
            resource.generation = existing.generation + 1
        resource.resource_version = resource._compute_version()
        resource.updated_at = datetime.now(timezone.utc)
        self._resources[resource.id] = resource
        self._notify(resource)
        return resource

    def get(self, resource_id: str) -> Optional[Resource]:
        return self._resources.get(resource_id)

    def list(self, kind: Optional[str] = None, namespace: str = "default",
             label_selector: Optional[dict] = None) -> list[Resource]:
        results = list(self._resources.values())
        if kind:
            results = [r for r in results if r.metadata.kind == kind]
        results = [r for r in results if r.metadata.namespace == namespace]
        if label_selector:
            results = [r for r in results if all(
                r.metadata.labels.get(k) == v for k, v in label_selector.items()
            )]
        return results

    def delete(self, resource_id: str) -> bool:
        if resource_id in self._resources:
            r = self._resources.pop(resource_id)
            r.status = "terminated"
            self._notify(r)
            return True
        return False

    def watch(self, kind: str, callback: Callable[[Resource], None]) -> None:
        self._watchers.setdefault(kind, []).append(callback)

    def _notify(self, resource: Resource) -> None:
        for cb in self._watchers.get(resource.metadata.kind, []):
            try: cb(resource)
            except Exception: pass


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: AGENT PROCESS MODEL
# ═══════════════════════════════════════════════════════════════════════════════

PROCESS_STATES = [
    "created", "queued", "running", "waiting", "paused",
    "completed", "failed", "killed",
]

# Valid state transitions (OS-style)
VALID_TRANSITIONS: dict[str, set[str]] = {
    "created":   {"queued", "killed"},
    "queued":    {"running", "killed"},
    "running":   {"waiting", "paused", "completed", "failed", "killed"},
    "waiting":   {"running", "failed", "killed"},
    "paused":    {"running", "killed"},
    "completed": set(),
    "failed":    {"queued"},  # retry
    "killed":    set(),
}

_pid_counter = 0


def _next_pid(agent_name: str) -> str:
    global _pid_counter
    _pid_counter += 1
    slug = agent_name.lower().replace(" ", "-")[:12]
    return f"aura-{slug}-{_pid_counter:04d}"


@dataclass
class AgentProcess:
    pid: str
    agent_name: str
    framework: str
    task_id: str
    agent_resource_id: str
    state: str = "created"
    previous_state: Optional[str] = None
    cpu_ms: int = 0
    memory_mb: float = 0.0
    tokens_used: int = 0
    tool_calls: int = 0
    exit_code: Optional[int] = None
    exit_reason: Optional[str] = None
    env: dict = field(default_factory=dict)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    def transition(self, new_state: str) -> bool:
        allowed = VALID_TRANSITIONS.get(self.state, set())
        if new_state not in allowed:
            return False
        self.previous_state = self.state
        self.state = new_state
        if new_state == "running" and not self.started_at:
            self.started_at = datetime.now(timezone.utc)
        if new_state in ("completed", "failed", "killed"):
            self.finished_at = datetime.now(timezone.utc)
            self.exit_code = 0 if new_state == "completed" else 1
        return True

    def send_signal(self, signal: str) -> None:
        """Supported signals: KILL, PAUSE, RESUME, RESTART"""
        if signal == "KILL":
            self.transition("killed")
        elif signal == "PAUSE" and self.state == "running":
            self.transition("paused")
        elif signal == "RESUME" and self.state == "paused":
            self.transition("running")


class ProcessManager:
    """Part 3: OS-style process management for agents."""

    def __init__(self):
        self._processes: dict[str, AgentProcess] = {}

    def spawn(self, agent_name: str, framework: str,
              task_id: str, agent_resource_id: str,
              env: Optional[dict] = None) -> AgentProcess:
        pid = _next_pid(agent_name)
        proc = AgentProcess(
            pid=pid, agent_name=agent_name, framework=framework,
            task_id=task_id, agent_resource_id=agent_resource_id,
            env=env or {},
        )
        self._processes[pid] = proc
        return proc

    def get(self, pid: str) -> Optional[AgentProcess]:
        return self._processes.get(pid)

    def list_by_state(self, state: str) -> list[AgentProcess]:
        return [p for p in self._processes.values() if p.state == state]

    def kill(self, pid: str, reason: str = "user request") -> bool:
        proc = self._processes.get(pid)
        if proc and proc.transition("killed"):
            proc.exit_reason = reason
            return True
        return False

    def process_table(self) -> list[dict]:
        return [
            {"pid": p.pid, "state": p.state, "agent": p.agent_name,
             "framework": p.framework, "tokens": p.tokens_used,
             "tools": p.tool_calls, "started": p.started_at.isoformat() if p.started_at else None}
            for p in self._processes.values()
        ]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: AGENT SCHEDULER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SchedulingRequest:
    task_id: str
    task_type: str
    priority: int
    required_capabilities: list[str]
    required_framework: Optional[str]
    mode: str   # fifo | priority | cost_optimized | latency_optimized | capability_optimized
    estimated_tokens: int = 1000
    max_cost_usd: Optional[float] = None


@dataclass
class SchedulingDecision:
    task_id: str
    selected_agent: Optional[str]
    selected_runtime: Optional[str]
    mode_used: str
    score: float
    reason: str
    alternatives_considered: int
    queue_wait_ms: int = 0


@dataclass
class AgentCandidate:
    agent_id: str
    agent_name: str
    framework: str
    capabilities: list[str]
    current_load: float   # 0-1
    cost_per_1k_tokens: float
    avg_latency_ms: int
    reputation_score: float = 0.7


class AgentScheduler:
    """
    Part 4: Schedules tasks to the most suitable available agent.
    Five scheduling modes — all deterministic, no LLM required.
    """

    def schedule(
        self, request: SchedulingRequest, candidates: list[AgentCandidate]
    ) -> SchedulingDecision:
        if not candidates:
            return SchedulingDecision(
                task_id=request.task_id, selected_agent=None,
                selected_runtime=None, mode_used=request.mode,
                score=0.0, reason="No available agents",
                alternatives_considered=0,
            )

        # Filter by capability requirements
        qualified = [
            c for c in candidates
            if not request.required_capabilities or
            any(cap in c.capabilities for cap in request.required_capabilities)
        ]
        if not qualified:
            qualified = candidates  # fallback: ignore capability filter

        # Filter by framework requirement
        if request.required_framework:
            fw_match = [c for c in qualified if c.framework == request.required_framework]
            if fw_match: qualified = fw_match

        scorer = self._get_scorer(request.mode)
        scored = [(c, scorer(c, request)) for c in qualified]
        scored.sort(key=lambda x: -x[1])
        best, best_score = scored[0]

        return SchedulingDecision(
            task_id=request.task_id,
            selected_agent=best.agent_id,
            selected_runtime=None,
            mode_used=request.mode,
            score=round(best_score, 3),
            reason=self._explain(best, request.mode, best_score),
            alternatives_considered=len(qualified) - 1,
        )

    def _get_scorer(self, mode: str) -> Callable[[AgentCandidate, SchedulingRequest], float]:
        if mode == "fifo":
            return lambda c, _: 1.0 - c.current_load
        if mode == "priority":
            return lambda c, r: (r.priority / 10) * (1 - c.current_load) * c.reputation_score
        if mode == "cost_optimized":
            return lambda c, r: 1.0 / max(c.cost_per_1k_tokens * r.estimated_tokens / 1000, 0.001)
        if mode == "latency_optimized":
            return lambda c, _: 1.0 / max(c.avg_latency_ms, 1)
        if mode == "capability_optimized":
            return lambda c, r: len(set(c.capabilities) & set(r.required_capabilities or [])) * c.reputation_score
        return lambda c, _: c.reputation_score

    def _explain(self, c: AgentCandidate, mode: str, score: float) -> str:
        return (
            f"Selected {c.agent_name} via {mode} scheduling. "
            f"Score={score:.3f}, load={c.current_load:.0%}, "
            f"framework={c.framework}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: TASK MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════════

TASK_TYPES = [
    "research", "coding", "seo", "deployment", "trading",
    "analysis", "generation", "evaluation", "communication",
    "coordination", "monitoring", "memory_write", "memory_read",
    "tool_call", "swarm_decision", "workflow_step",
]

TASK_STATES = ["pending", "queued", "running", "waiting", "paused",
               "completed", "failed", "killed", "timeout"]


@dataclass
class TaskSpec:
    name: str
    task_type: str
    input: dict
    priority: int = 5
    namespace: str = "default"
    parent_task_id: Optional[str] = None
    depends_on: list[str] = field(default_factory=list)
    scheduling_mode: str = "priority"
    max_retries: int = 3
    timeout_seconds: Optional[int] = None
    labels: dict = field(default_factory=dict)


@dataclass
class TaskStatus:
    task_id: str
    name: str
    status: str
    progress_pct: float = 0.0
    output: Optional[dict] = None
    error: Optional[str] = None
    retry_count: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class TaskQueue:
    """Part 5: Priority task queue with dependency tracking."""

    def __init__(self):
        self._tasks: dict[str, tuple[TaskSpec, TaskStatus]] = {}

    def submit(self, spec: TaskSpec) -> TaskStatus:
        task_id = str(uuid.uuid4())
        status = TaskStatus(task_id=task_id, name=spec.name, status="queued")
        self._tasks[task_id] = (spec, status)
        return status

    def next(self, mode: str = "priority") -> Optional[tuple[str, TaskSpec]]:
        """Returns the next task to execute based on scheduling mode."""
        ready = [
            (tid, spec, status)
            for tid, (spec, status) in self._tasks.items()
            if status.status == "queued"
            and all(self._is_done(dep) for dep in spec.depends_on)
        ]
        if not ready:
            return None

        if mode == "fifo":
            tid, spec, _ = ready[0]
        else:  # priority
            ready.sort(key=lambda x: -x[1].priority)
            tid, spec, _ = ready[0]

        self._tasks[tid][1].status = "running"
        self._tasks[tid][1].started_at = datetime.now(timezone.utc)
        return tid, spec

    def complete(self, task_id: str, output: dict) -> None:
        if task_id in self._tasks:
            s = self._tasks[task_id][1]
            s.status = "completed"
            s.output = output
            s.completed_at = datetime.now(timezone.utc)

    def fail(self, task_id: str, error: str) -> None:
        if task_id in self._tasks:
            s = self._tasks[task_id][1]
            spec = self._tasks[task_id][0]
            s.retry_count += 1
            if s.retry_count < spec.max_retries:
                s.status = "queued"
                s.error = f"Retry {s.retry_count}: {error}"
            else:
                s.status = "failed"
                s.error = error

    def _is_done(self, task_id: str) -> bool:
        if task_id not in self._tasks:
            return True
        return self._tasks[task_id][1].status == "completed"

    def stats(self) -> dict:
        by_status: dict[str, int] = {}
        for _, (_, s) in self._tasks.items():
            by_status[s.status] = by_status.get(s.status, 0) + 1
        return {"total": len(self._tasks), "by_status": by_status}


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: UNIFIED EXECUTION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ExecutionRequest:
    task_id: str
    agent_name: str
    framework: str
    input_text: str
    config: dict = field(default_factory=dict)
    thread_id: str = ""


@dataclass
class ExecutionResult:
    task_id: str
    success: bool
    output: str
    framework: str
    tokens_used: int
    latency_ms: int
    tool_calls: int
    error: Optional[str] = None


class FrameworkAdapter:
    """Base class for all framework adapters."""
    framework_name: str = "base"

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        raise NotImplementedError


class LangGraphAdapter(FrameworkAdapter):
    framework_name = "langgraph"

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        t0 = time.monotonic()
        return ExecutionResult(
            task_id=request.task_id, success=True, framework=self.framework_name,
            output=f"[LangGraph] Processed: {request.input_text[:60]}",
            tokens_used=len(request.input_text.split()) * 2,
            latency_ms=int((time.monotonic() - t0) * 1000),
            tool_calls=0,
        )


class CrewAIAdapter(FrameworkAdapter):
    framework_name = "crewai"

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        t0 = time.monotonic()
        return ExecutionResult(
            task_id=request.task_id, success=True, framework=self.framework_name,
            output=f"[CrewAI] Crew processed: {request.input_text[:60]}",
            tokens_used=len(request.input_text.split()) * 3,
            latency_ms=int((time.monotonic() - t0) * 1000),
            tool_calls=0,
        )


class OpenAIAgentsAdapter(FrameworkAdapter):
    framework_name = "openai_agents"

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        t0 = time.monotonic()
        return ExecutionResult(
            task_id=request.task_id, success=True, framework=self.framework_name,
            output=f"[OpenAI Agents] Ran: {request.input_text[:60]}",
            tokens_used=len(request.input_text.split()) * 2,
            latency_ms=int((time.monotonic() - t0) * 1000),
            tool_calls=0,
        )


class PydanticAIAdapter(FrameworkAdapter):
    framework_name = "pydantic_ai"

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        t0 = time.monotonic()
        return ExecutionResult(
            task_id=request.task_id, success=True, framework=self.framework_name,
            output=f"[PydanticAI] Result: {request.input_text[:60]}",
            tokens_used=len(request.input_text.split()) * 2,
            latency_ms=int((time.monotonic() - t0) * 1000),
            tool_calls=0,
        )


class CustomAgentAdapter(FrameworkAdapter):
    framework_name = "custom"

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        t0 = time.monotonic()
        return ExecutionResult(
            task_id=request.task_id, success=True, framework=self.framework_name,
            output=f"[Custom] Executed: {request.input_text[:60]}",
            tokens_used=len(request.input_text.split()),
            latency_ms=int((time.monotonic() - t0) * 1000),
            tool_calls=0,
        )


class UnifiedExecutionEngine:
    """
    Part 6: Routes execution to the correct framework adapter.
    Adding a new framework = registering a new adapter. No other changes needed.
    """

    _adapters: dict[str, FrameworkAdapter] = {
        a.framework_name: a() for a in [
            LangGraphAdapter, CrewAIAdapter, OpenAIAgentsAdapter,
            PydanticAIAdapter, CustomAgentAdapter,
        ]
    }

    @classmethod
    def register(cls, adapter: FrameworkAdapter) -> None:
        cls._adapters[adapter.framework_name] = adapter

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        adapter = self._adapters.get(request.framework, self._adapters["custom"])
        return adapter.execute(request)

    def supported_frameworks(self) -> list[str]:
        return list(self._adapters.keys())


# ═══════════════════════════════════════════════════════════════════════════════
# PART 7: MEMORY OS
# ═══════════════════════════════════════════════════════════════════════════════

MEMORY_TYPES = {
    "short_term":    {"ttl": 3600,   "backend": "redis",    "priority": 10},
    "long_term":     {"ttl": None,   "backend": "qdrant",   "priority": 5},
    "workspace":     {"ttl": None,   "backend": "postgres", "priority": 7},
    "organization":  {"ttl": None,   "backend": "postgres", "priority": 6},
    "swarm":         {"ttl": 86400,  "backend": "redis",    "priority": 8},
    "repository":    {"ttl": None,   "backend": "qdrant",   "priority": 4},
    "agent":         {"ttl": 7200,   "backend": "redis",    "priority": 9},
    "decision":      {"ttl": None,   "backend": "postgres", "priority": 6},
    "procedural":    {"ttl": None,   "backend": "qdrant",   "priority": 3},
}


@dataclass
class MemoryRoute:
    memory_type: str
    backend: str
    read_priority: int
    write_enabled: bool
    ttl_seconds: Optional[int]
    config: dict


class MemoryOS:
    """
    Part 7: Memory routing layer.
    Determines which backend to use for each memory type.
    All reads check memory types in priority order (highest first).
    """

    def route_write(self, memory_type: str, namespace: str,
                    agent_id: Optional[str] = None) -> MemoryRoute:
        config = MEMORY_TYPES.get(memory_type, MEMORY_TYPES["short_term"])
        backend_configs = {
            "redis":    {"url": "${REDIS_URL}", "prefix": f"{namespace}:{memory_type}:"},
            "qdrant":   {"url": "${QDRANT_URL}", "collection": f"{namespace}_{memory_type}"},
            "postgres": {"url": "${DATABASE_URL}", "table": f"memory_{memory_type}"},
        }
        return MemoryRoute(
            memory_type=memory_type,
            backend=config["backend"],
            read_priority=config["priority"],
            write_enabled=True,
            ttl_seconds=config["ttl"],
            config=backend_configs.get(config["backend"], {}),
        )

    def read_chain(self, namespace: str) -> list[MemoryRoute]:
        """Returns memory types ordered by read priority (highest = checked first)."""
        routes = [self.route_write(mt, namespace) for mt in MEMORY_TYPES]
        routes.sort(key=lambda r: -r.read_priority)
        return routes

    def build_routes_for_agent(self, agent_id: str, namespace: str) -> list[dict]:
        chain = self.read_chain(namespace)
        return [{"memory_type": r.memory_type, "backend": r.backend,
                 "read_priority": r.read_priority, "ttl": r.ttl_seconds}
                for r in chain]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 8: KNOWLEDGE OS
# ═══════════════════════════════════════════════════════════════════════════════

KNOWLEDGE_CATEGORIES = {
    "architecture": "System design decisions and patterns",
    "documentation": "API docs, README, runbooks",
    "learnings": "What worked, what didn't",
    "code_understanding": "Function/class semantics, data flows",
    "patterns": "Reusable patterns and templates",
    "decisions": "ADRs and design decisions",
    "capabilities": "Agent capability taxonomy",
    "tools": "Tool documentation and usage patterns",
}


@dataclass
class KnowledgeEntry:
    category: str
    title: str
    content: str
    tags: list[str]
    source: str
    confidence: float = 1.0
    namespace: str = "default"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class KnowledgeOS:
    """Part 8: Organization-wide knowledge management."""

    def categorize(self, content: str, source: str) -> str:
        content_lower = content.lower()
        if any(kw in content_lower for kw in ["arch", "design", "system", "diagram"]): return "architecture"
        if any(kw in content_lower for kw in ["def ", "class ", "function", "api"]): return "code_understanding"
        if any(kw in content_lower for kw in ["learned", "insight", "finding", "result"]): return "learnings"
        if any(kw in content_lower for kw in ["decision", "chose", "tradeoff", "adr"]): return "decisions"
        if any(kw in content_lower for kw in ["pattern", "template", "reusable"]): return "patterns"
        if any(kw in content_lower for kw in ["tool", "integration", "api call"]): return "tools"
        if any(kw in content_lower for kw in ["capability", "skill", "can do"]): return "capabilities"
        return "documentation"

    def build_knowledge_graph(self, entries: list[KnowledgeEntry]) -> dict:
        nodes = [{"id": e.title, "category": e.category, "confidence": e.confidence}
                 for e in entries]
        edges = []
        for i, e1 in enumerate(entries):
            for j, e2 in enumerate(entries):
                if i != j and any(tag in e2.tags for tag in e1.tags):
                    edges.append({"from": e1.title, "to": e2.title, "weight": 0.5})
        return {"nodes": nodes, "edges": edges[:50]}


# ═══════════════════════════════════════════════════════════════════════════════
# PART 9: COMMUNICATION BUS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class BusMessage:
    message_id: str
    from_id: str
    from_kind: str   # agent | user | tool | swarm
    to_id: str
    to_kind: str
    channel: str     # direct | broadcast | swarm | tool | memory
    payload: dict
    correlation_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    ttl_seconds: int = 300


class CommunicationBus:
    """
    Part 9: AuraBus — unified message routing.
    All inter-component communication flows through this single interface.
    """

    _CHANNEL_ROUTES = {
        "direct":    "route_direct",
        "broadcast": "route_broadcast",
        "swarm":     "route_swarm",
        "tool":      "route_tool",
        "memory":    "route_memory",
    }

    def publish(self, from_id: str, from_kind: str, to_id: str,
                to_kind: str, channel: str, payload: dict,
                correlation_id: Optional[str] = None) -> BusMessage:
        msg = BusMessage(
            message_id=str(uuid.uuid4()),
            from_id=from_id, from_kind=from_kind,
            to_id=to_id, to_kind=to_kind,
            channel=channel, payload=payload,
            correlation_id=correlation_id or str(uuid.uuid4()),
        )
        return msg

    def route_info(self, channel: str) -> str:
        routes = {
            "direct": "P2P delivery via agent mesh address",
            "broadcast": "Fan-out to all subscribed agents in namespace",
            "swarm": "Route to swarm coordinator for consensus processing",
            "tool": "Route to tool executor with result callback",
            "memory": "Write to Memory OS routing layer",
        }
        return routes.get(channel, "Unknown channel")


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: GLOBAL EVENT SYSTEM
# ═══════════════════════════════════════════════════════════════════════════════

# Well-known event types
OS_EVENTS = {
    # Tasks
    "task.created":    "info",
    "task.queued":     "info",
    "task.started":    "info",
    "task.completed":  "info",
    "task.failed":     "error",
    "task.killed":     "warning",
    "task.timeout":    "error",
    # Agents / Processes
    "agent.started":   "info",
    "agent.paused":    "warning",
    "agent.completed": "info",
    "agent.failed":    "error",
    "agent.killed":    "warning",
    # Memory
    "memory.written":  "debug",
    "memory.read":     "debug",
    "memory.evicted":  "info",
    # Deployments
    "deployment.created":  "info",
    "deployment.running":  "info",
    "deployment.failed":   "error",
    "deployment.deleted":  "info",
    # Workflows
    "workflow.started":    "info",
    "workflow.completed":  "info",
    "workflow.failed":     "error",
    "workflow.replayed":   "info",
    # Resources
    "resource.created":   "info",
    "resource.updated":   "info",
    "resource.deleted":   "warning",
    # Governance
    "policy.violated":    "error",
    "budget.threshold":   "warning",
    "budget.exceeded":    "error",
    # Swarm
    "swarm.consensus":    "info",
    "swarm.decision":     "info",
    # OS
    "os.boot":            "info",
    "os.shutdown":        "critical",
    "os.health_check":    "debug",
}


@dataclass
class OSEvent:
    event_type: str
    source_kind: str
    source_id: str
    source_name: str
    namespace: str
    payload: dict
    severity: str
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    org_id: Optional[str] = None
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id": self.id, "event_type": self.event_type,
            "source_kind": self.source_kind, "source_id": self.source_id,
            "source_name": self.source_name, "namespace": self.namespace,
            "payload": self.payload, "severity": self.severity,
            "correlation_id": self.correlation_id, "org_id": self.org_id,
            "created_at": self.created_at.isoformat(),
        }


class EventBus:
    """Part 10: Global event bus with subscriber pattern."""

    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = {}
        self._event_log: list[OSEvent] = []

    def emit(self, event_type: str, source_kind: str, source_id: str,
             source_name: str = "", namespace: str = "default",
             payload: Optional[dict] = None, org_id: Optional[str] = None,
             correlation_id: Optional[str] = None) -> OSEvent:
        severity = OS_EVENTS.get(event_type, "info")
        event = OSEvent(
            event_type=event_type, source_kind=source_kind,
            source_id=source_id, source_name=source_name,
            namespace=namespace,
            payload=payload or {}, severity=severity,
            org_id=org_id,
            correlation_id=correlation_id or str(uuid.uuid4()),
        )
        self._event_log.append(event)
        self._notify(event)
        return event

    def subscribe(self, event_type: str, callback: Callable[[OSEvent], None]) -> None:
        self._subscribers.setdefault(event_type, []).append(callback)
        self._subscribers.setdefault("*", [])  # wildcard subscribers

    def recent(self, limit: int = 50, event_type: Optional[str] = None) -> list[OSEvent]:
        events = self._event_log[-limit:]
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        return list(reversed(events))

    def _notify(self, event: OSEvent) -> None:
        for sub_type in [event.event_type, "*"]:
            for cb in self._subscribers.get(sub_type, []):
                try: cb(event)
                except Exception: pass
