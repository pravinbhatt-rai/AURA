"""
Parts 1-5: Core Composition Engines

Part 1 — Agent Composition Model (schemas, graph, dependency validation, conflict detection)
Part 2 — Capability Merging Engine (union, dedup, conflict resolution, scoring)
Part 3 — Tool Merging Engine (dedup, permission reconciliation, dependency validation)
Part 4 — Memory Unification Engine (adapters, read/write routing, conflict handling)
Part 5 — Workflow Composition (DAG, execution ordering, parallelization)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 1: AGENT COMPOSITION MODEL
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AgentSpec:
    """Lightweight representation of a source agent for composition."""
    id: str
    name: str
    framework: str
    capabilities: list[str]
    tools: list[dict]           # [{name, category, requires_api_key}]
    memory_systems: list[dict]  # [{system, type}]
    models: list[dict]          # [{model_id, provider}]
    secrets: list[str]          # env var names
    tags: list[str] = field(default_factory=list)
    description: str = ""


@dataclass
class CompositionNode:
    id: str
    node_type: str   # agent | tool | memory | entry | exit
    name: str
    config: dict = field(default_factory=dict)


@dataclass
class CompositionEdge:
    source: str
    target: str
    label: str = ""
    data_schema: dict = field(default_factory=dict)


@dataclass
class CompositionGraph:
    nodes: list[CompositionNode]
    edges: list[CompositionEdge]
    entry_point: str
    exit_points: list[str]
    execution_order: list[str]    # topological order
    parallel_groups: list[list[str]]  # nodes that can run simultaneously


@dataclass
class DependencyConflict:
    level: str          # error | warning
    code: str
    agents: list[str]
    message: str
    resolution: str


class CompositionModelBuilder:
    """
    Builds a CompositionGraph from a list of AgentSpecs.
    Validates dependencies and detects conflicts.
    """

    def build(self, agents: list[AgentSpec], intent: str = "") -> tuple[CompositionGraph, list[DependencyConflict]]:
        nodes: list[CompositionNode] = []
        edges: list[CompositionEdge] = []
        conflicts: list[DependencyConflict] = []

        # Entry node
        nodes.append(CompositionNode(id="__entry__", node_type="entry", name="Input"))

        # One node per agent
        for agent in agents:
            nodes.append(CompositionNode(
                id=agent.id, node_type="agent", name=agent.name,
                config={"framework": agent.framework, "capabilities": agent.capabilities},
            ))

        # Exit node
        nodes.append(CompositionNode(id="__exit__", name="Output", node_type="exit"))

        # Auto-wire: entry → first agent, last agent → exit, sequential between agents
        if agents:
            edges.append(CompositionEdge("__entry__", agents[0].id, "input"))
            for i in range(len(agents) - 1):
                edges.append(CompositionEdge(
                    agents[i].id, agents[i + 1].id,
                    label=f"output → input",
                ))
            edges.append(CompositionEdge(agents[-1].id, "__exit__", "output"))

        # Conflict detection
        conflicts.extend(self._detect_conflicts(agents))

        # Topological sort (linear for default sequential composition)
        exec_order = [a.id for a in agents]
        parallel_groups = self._detect_parallelism(agents, intent)

        return (
            CompositionGraph(
                nodes=nodes, edges=edges,
                entry_point="__entry__",
                exit_points=["__exit__"],
                execution_order=exec_order,
                parallel_groups=parallel_groups,
            ),
            conflicts,
        )

    def _detect_conflicts(self, agents: list[AgentSpec]) -> list[DependencyConflict]:
        conflicts: list[DependencyConflict] = []

        # Model provider conflicts (e.g., mixing local + paid models)
        providers: dict[str, list[str]] = {}
        for agent in agents:
            for model in agent.models:
                p = model.get("provider", "unknown")
                providers.setdefault(p, []).append(agent.name)

        has_local = "ollama" in providers or "meta" in providers
        has_paid = any(p in providers for p in ("openai", "anthropic", "google"))
        if has_local and has_paid:
            conflicts.append(DependencyConflict(
                level="warning", code="MIXED_MODEL_PROVIDERS",
                agents=[a for names in providers.values() for a in names],
                message="Mix of local and cloud models may cause inconsistent latency",
                resolution="Pin all agents to the same model tier for consistent performance",
            ))

        # Duplicate framework check (not an error, just note)
        frameworks: dict[str, list[str]] = {}
        for agent in agents:
            frameworks.setdefault(agent.framework, []).append(agent.name)
        for fw, names in frameworks.items():
            if len(names) > 1:
                conflicts.append(DependencyConflict(
                    level="warning", code="DUPLICATE_FRAMEWORK",
                    agents=names,
                    message=f"Multiple {fw} agents — ensure they don't share internal state",
                    resolution="Review each agent's state isolation before deployment",
                ))

        return conflicts

    def _detect_parallelism(self, agents: list[AgentSpec], intent: str) -> list[list[str]]:
        """
        Identify agents with no data dependency that can run in parallel.
        Heuristic: agents with disjoint output-to-input capability chains.
        """
        if len(agents) < 3:
            return []

        # Simple heuristic: if no agent has capabilities that feed another's requirements
        # mark middle agents as potentially parallel
        groups: list[list[str]] = []
        cap_sets = [set(a.capabilities) for a in agents]

        for i in range(1, len(agents) - 1):
            can_parallel = True
            for j in range(len(agents)):
                if j != i and cap_sets[i] & cap_sets[j]:
                    can_parallel = False
                    break
            if can_parallel:
                groups.append([agents[i].id])

        return groups


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: CAPABILITY MERGING ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MergedCapability:
    name: str
    display_name: str
    confidence: float
    source_agents: list[str]
    is_composite: bool       # arises from combining 2+ agents
    conflict_resolved: bool
    resolution_strategy: str
    metadata: dict = field(default_factory=dict)


# Known capability synergies — combining these produces a higher-value composite cap
_SYNERGIES: dict[frozenset, str] = {
    frozenset({"web_search", "data_analysis"}): "research_and_analysis",
    frozenset({"web_search", "document_processing"}): "deep_research",
    frozenset({"voice_speech", "calendar"}): "voice_scheduling",
    frozenset({"email", "calendar"}): "communication_suite",
    frozenset({"trading", "data_analysis"}): "algorithmic_trading",
    frozenset({"web_scraping", "data_analysis"}): "market_intelligence",
    frozenset({"multi_agent", "planning"}): "autonomous_orchestration",
    frozenset({"reasoning", "planning"}): "strategic_reasoning",
    frozenset({"document_processing", "data_analysis", "reasoning"}): "document_intelligence",
}


class CapabilityMerger:
    """
    Merges capabilities from N agents.
    Rules:
    - Identical capabilities → single capability with multiple source_agents
    - Near-duplicate capabilities → resolve by highest-confidence source
    - Complementary capabilities → detect synergy, emit composite capability
    - Conflicting capabilities → flag and apply resolution strategy
    """

    def merge(self, agents: list[AgentSpec]) -> list[MergedCapability]:
        # Collect all capabilities with their sources
        cap_sources: dict[str, list[str]] = {}
        cap_conf: dict[str, float] = {}

        for agent in agents:
            for cap in agent.capabilities:
                cap_sources.setdefault(cap, []).append(agent.name)
                cap_conf[cap] = max(cap_conf.get(cap, 0.0), 0.85)

        # Build base merged list (deduplicated)
        merged: list[MergedCapability] = []
        seen_caps: set[str] = set()

        for cap, sources in cap_sources.items():
            is_dup = len(sources) > 1
            merged.append(MergedCapability(
                name=cap,
                display_name=cap.replace("_", " ").title(),
                confidence=cap_conf[cap],
                source_agents=sources,
                is_composite=False,
                conflict_resolved=is_dup,
                resolution_strategy="union" if is_dup else "direct",
            ))
            seen_caps.add(cap)

        # Detect synergies → emit composite capabilities
        all_caps = set(cap_sources.keys())
        for cap_set, composite_name in _SYNERGIES.items():
            if cap_set.issubset(all_caps) and composite_name not in seen_caps:
                involved_agents = []
                for c in cap_set:
                    involved_agents.extend(cap_sources.get(c, []))
                merged.append(MergedCapability(
                    name=composite_name,
                    display_name=composite_name.replace("_", " ").title(),
                    confidence=0.90,
                    source_agents=list(set(involved_agents)),
                    is_composite=True,
                    conflict_resolved=False,
                    resolution_strategy="synergy",
                    metadata={"component_capabilities": list(cap_set)},
                ))
                seen_caps.add(composite_name)

        # Sort: composite synergies first, then by confidence desc
        merged.sort(key=lambda c: (0 if c.is_composite else 1, -c.confidence))
        return merged

    def score(self, merged: list[MergedCapability]) -> float:
        """Capability coverage score 0-100."""
        if not merged:
            return 0.0
        synergy_count = sum(1 for c in merged if c.is_composite)
        base = min(len(merged) * 5, 60)           # up to 60 for breadth
        synergy_bonus = min(synergy_count * 10, 30)  # up to 30 for synergies
        avg_conf = sum(c.confidence for c in merged) / len(merged)
        conf_score = avg_conf * 10                 # up to ~10
        return min(base + synergy_bonus + conf_score, 100.0)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: TOOL MERGING ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MergedTool:
    name: str
    category: str
    provider: str
    is_deduplicated: bool
    source_agents: list[str]
    permissions: dict          # union of all permissions from source agents
    config: dict
    requires_api_key: bool


# Tools that should always be shared (never duplicated)
_SHARED_TOOL_PATTERNS = {
    "google_search", "tavily", "exa", "serper",   # search — 1 is enough
    "openai", "anthropic",                          # model clients
    "postgres", "redis", "sqlite",                  # databases
    "github",                                       # VCS
}


class ToolMerger:
    """
    Deduplicates tools across agents.
    When the same tool exists in multiple agents: keep one shared instance,
    track all contributing agents, reconcile permissions as union.
    """

    def merge(self, agents: list[AgentSpec]) -> list[MergedTool]:
        # Collect: tool_name → {sources, configs}
        tool_map: dict[str, dict] = {}

        for agent in agents:
            for tool in agent.tools:
                name = tool.get("name", "")
                if not name:
                    continue
                if name not in tool_map:
                    tool_map[name] = {
                        "category": tool.get("category", ""),
                        "provider": tool.get("provider", name),
                        "requires_api_key": tool.get("requires_api_key", False),
                        "sources": [],
                        "permissions": {},
                        "configs": [],
                    }
                tool_map[name]["sources"].append(agent.name)
                tool_map[name]["configs"].append(tool.get("config", {}))
                # Permission union
                for k, v in tool.get("permissions", {}).items():
                    tool_map[name]["permissions"][k] = True  # most permissive

        merged: list[MergedTool] = []
        for name, info in tool_map.items():
            is_dup = len(info["sources"]) > 1
            merged.append(MergedTool(
                name=name,
                category=info["category"],
                provider=info["provider"],
                is_deduplicated=is_dup,
                source_agents=info["sources"],
                permissions=info["permissions"],
                config=info["configs"][0] if info["configs"] else {},
                requires_api_key=info["requires_api_key"],
            ))

        # Sort: shared tools first (most agents use them), then by name
        merged.sort(key=lambda t: (-len(t.source_agents), t.name))
        return merged

    def validate(self, merged: list[MergedTool]) -> list[str]:
        """Returns list of permission/dependency warnings."""
        warnings: list[str] = []
        # Check for conflicting API key tools without a key
        missing_key = [t.name for t in merged if t.requires_api_key]
        if missing_key:
            warnings.append(
                f"These tools require API keys: {', '.join(missing_key[:5])} — provision before deployment"
            )
        return warnings

    def efficiency_score(self, merged: list[MergedTool], source_agents: list[AgentSpec]) -> float:
        """Tool efficiency score: high when dedup ratio is good."""
        total_tools_before = sum(len(a.tools) for a in source_agents)
        if total_tools_before == 0:
            return 80.0
        dedup_ratio = len(merged) / max(total_tools_before, 1)
        # Lower ratio = more efficient (more deduplication)
        score = max(0, 100 - dedup_ratio * 60)
        return min(score + 20, 100)  # floor bonus for having tools


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: MEMORY UNIFICATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class UnifiedMemory:
    memory_system: str
    memory_type: str
    scope: str          # shared | isolated | read_only
    source_agents: list[str]
    read_agents: list[str]
    write_agents: list[str]
    adapter_config: dict
    conflict_strategy: str   # last_write | merge | versioned


# Memory system priority (higher = preferred for shared use)
_MEMORY_PRIORITY: dict[str, int] = {
    "qdrant": 90, "pinecone": 85, "chroma": 80, "weaviate": 80, "faiss": 70,
    "postgres": 75, "redis": 70, "mongodb": 65,
    "langgraph_checkpointer": 60, "mem0": 85, "zep": 80,
    "in_memory": 30,
}

# Memory types that are suitable for sharing between agents
_SHAREABLE_TYPES = {"vector", "relational", "document", "semantic"}


class MemoryUnifier:
    """
    Combines memory systems from N agents into a unified memory plan.

    Strategy:
    - Same system across multiple agents → shared instance, all agents get access
    - Different systems of the same type → pick highest-priority, others as adapters
    - Isolated types (workspace-specific) → keep per-agent with read-through
    """

    def unify(self, agents: list[AgentSpec]) -> list[UnifiedMemory]:
        # Collect all memory systems
        system_agents: dict[str, list[str]] = {}
        system_types: dict[str, str] = {}

        for agent in agents:
            for mem in agent.memory_systems:
                sys_name = mem.get("system", "")
                if not sys_name:
                    continue
                system_agents.setdefault(sys_name, []).append(agent.name)
                system_types[sys_name] = mem.get("memory_type", "kv")

        # Also add a default shared workspace memory
        all_agent_names = [a.name for a in agents]
        unified: list[UnifiedMemory] = []
        seen: set[str] = set()

        for sys_name, sources in system_agents.items():
            mem_type = system_types.get(sys_name, "kv")
            is_shared = mem_type in _SHAREABLE_TYPES and len(sources) >= 1

            unified.append(UnifiedMemory(
                memory_system=sys_name,
                memory_type=mem_type,
                scope="shared" if is_shared else "isolated",
                source_agents=sources,
                read_agents=all_agent_names if is_shared else sources,
                write_agents=sources,
                adapter_config=self._build_adapter_config(sys_name),
                conflict_strategy="last_write" if mem_type == "kv" else "merge",
            ))
            seen.add(sys_name)

        # Always add shared in-memory context for agent-to-agent communication
        if "__composite_context__" not in seen:
            unified.append(UnifiedMemory(
                memory_system="__composite_context__",
                memory_type="workspace",
                scope="shared",
                source_agents=all_agent_names,
                read_agents=all_agent_names,
                write_agents=all_agent_names,
                adapter_config={"type": "in_memory", "ttl_seconds": 3600},
                conflict_strategy="versioned",
            ))

        # Sort by priority (most capable first)
        unified.sort(key=lambda m: -_MEMORY_PRIORITY.get(m.memory_system, 50))
        return unified

    def _build_adapter_config(self, sys_name: str) -> dict:
        configs: dict[str, dict] = {
            "qdrant": {"url": "${QDRANT_URL}", "collection": "composite_${AGENT_ID}"},
            "redis": {"url": "${REDIS_URL}", "prefix": "composite:${AGENT_ID}:"},
            "postgres": {"url": "${DATABASE_URL}", "schema": "composite"},
            "chroma": {"path": "./chroma_data/${AGENT_ID}"},
            "mem0": {"api_key": "${MEM0_API_KEY}", "user_id": "${AGENT_ID}"},
        }
        return configs.get(sys_name, {"system": sys_name})

    def coherence_score(self, unified: list[UnifiedMemory]) -> float:
        """Memory coherence: high when agents share a coherent memory plan."""
        if not unified:
            return 60.0
        shared = sum(1 for m in unified if m.scope == "shared")
        has_context = any(m.memory_system == "__composite_context__" for m in unified)
        score = min(shared * 20, 60) + (20 if has_context else 0)
        return min(score + 20, 100)  # baseline 20


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: WORKFLOW COMPOSITION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowStep:
    step_id: str
    agent_id: str
    agent_name: str
    step_type: str        # process | decision | parallel_start | parallel_end | human_gate
    inputs: list[str]     # field names from previous steps
    outputs: list[str]    # field names this step produces
    depends_on: list[str] # step_ids
    config: dict = field(default_factory=dict)
    estimated_ms: int = 500


@dataclass
class ComposedWorkflow:
    name: str
    trigger: str
    dag: list[WorkflowStep]
    estimated_latency_ms: int
    has_parallelism: bool
    has_human_in_loop: bool
    retry_config: dict
    timeout_seconds: int


# Intent keywords → workflow pattern
_WORKFLOW_PATTERNS: dict[str, list[str]] = {
    "research": ["search", "retrieve", "gather"],
    "analyze": ["analyze", "process", "evaluate", "score"],
    "write": ["write", "generate", "draft", "create", "compose"],
    "review": ["review", "validate", "check", "verify", "proofread"],
    "publish": ["publish", "post", "send", "deliver", "distribute"],
    "notify": ["notify", "alert", "message", "remind"],
    "schedule": ["schedule", "book", "calendar", "appointment"],
}


class WorkflowComposer:
    """
    Generates a workflow DAG from N agents.
    Uses capability analysis to determine optimal execution order.
    Detects parallelism opportunities.
    """

    def compose(
        self, agents: list[AgentSpec], intent: str = "",
        parallel_groups: list[list[str]] = None
    ) -> ComposedWorkflow:
        if not agents:
            return self._empty_workflow()

        parallel_groups = parallel_groups or []
        parallel_set = {aid for group in parallel_groups for aid in group}

        # Order agents by their role in the pipeline
        ordered = self._order_by_role(agents, intent)

        dag: list[WorkflowStep] = []
        prev_step_id: Optional[str] = None

        i = 0
        while i < len(ordered):
            agent = ordered[i]
            step_id = f"step_{i + 1}_{agent.id[:8]}"

            # Detect if this agent can run in parallel with next
            is_parallel = agent.id in parallel_set and i + 1 < len(ordered)

            step = WorkflowStep(
                step_id=step_id,
                agent_id=agent.id,
                agent_name=agent.name,
                step_type="parallel_start" if is_parallel else "process",
                inputs=["context"] if i == 0 else [f"step_{i}_{ordered[i-1].id[:8]}_output"],
                outputs=[f"{step_id}_output"],
                depends_on=[prev_step_id] if prev_step_id else [],
                estimated_ms=self._estimate_ms(agent),
            )
            dag.append(step)
            prev_step_id = step_id
            i += 1

        # Check for human-in-loop need
        has_hitl = any(
            "human_in_loop" in a.capabilities or "human_approval" in a.capabilities
            for a in agents
        )

        # Total latency (sum of sequential steps, parallel steps use max)
        parallel_agent_ids = {aid for grp in parallel_groups for aid in grp}
        sequential_ms = sum(
            s.estimated_ms for s in dag if s.agent_id not in parallel_agent_ids
        )
        if parallel_groups:
            # Add max of each parallel group
            for grp in parallel_groups:
                grp_steps = [s for s in dag if s.agent_id in grp]
                if grp_steps:
                    sequential_ms += max(s.estimated_ms for s in grp_steps)

        workflow_name = self._infer_name(agents, intent)

        return ComposedWorkflow(
            name=workflow_name,
            trigger="manual",
            dag=dag,
            estimated_latency_ms=sequential_ms,
            has_parallelism=bool(parallel_groups),
            has_human_in_loop=has_hitl,
            retry_config={"max_retries": 2, "backoff_seconds": 5},
            timeout_seconds=300,
        )

    def _order_by_role(self, agents: list[AgentSpec], intent: str) -> list[AgentSpec]:
        """Sort agents into a logical pipeline order based on capabilities."""
        _ROLE_ORDER = {
            "web_search": 10, "web_scraping": 11,       # gather first
            "data_analysis": 20, "reasoning": 21,        # analyze second
            "document_processing": 30,                   # process third
            "write": 40,                                 # generate fourth
            "review": 45,                                # review fifth
            "email": 50, "notifications": 51,           # communicate last
            "calendar": 50, "schedule": 50,
            "planning": 5, "multi_agent": 5,            # orchestration first
        }
        def agent_order(a: AgentSpec) -> int:
            scores = [_ROLE_ORDER.get(cap, 35) for cap in a.capabilities]
            return min(scores) if scores else 35

        return sorted(agents, key=agent_order)

    def _estimate_ms(self, agent: AgentSpec) -> int:
        """Rough latency estimate per agent based on its capabilities."""
        base = 500
        if "web_search" in agent.capabilities: base += 800
        if "web_scraping" in agent.capabilities: base += 1500
        if "data_analysis" in agent.capabilities: base += 600
        if "reasoning" in agent.capabilities: base += 400
        return base

    def _infer_name(self, agents: list[AgentSpec], intent: str) -> str:
        if intent:
            # Take first 4 words of intent, title-case
            words = re.sub(r"[^\w\s]", "", intent).split()[:4]
            return " ".join(w.title() for w in words) + " Workflow"
        names = [a.name for a in agents[:3]]
        return " + ".join(names) + " Workflow"

    def _empty_workflow(self) -> ComposedWorkflow:
        return ComposedWorkflow(
            name="Empty Workflow", trigger="manual", dag=[],
            estimated_latency_ms=0, has_parallelism=False,
            has_human_in_loop=False, retry_config={}, timeout_seconds=60,
        )
