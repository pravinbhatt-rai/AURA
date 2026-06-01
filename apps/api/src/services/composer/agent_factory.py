"""
Parts 6-12: Agent Factory, Validation, Copilot Intent, Learning Integration,
            Deployment, Monetization

Part 6  — Agent Factory (metadata, package, runtime config, deployment config)
Part 7  — Composition Validation (engine, risk detection, compatibility score)
Part 8  — Copilot Composition (intent mapping, recommendations, preview)
Part 9  — Studio Integration (node/flow generation descriptors)
Part 10 — Learning Integration (composition analytics, pattern mining)
Part 11 — Deployment Integration (runtime packaging, scaling, resource allocation)
Part 12 — Monetization Readiness (revenue rules, contributor splits, licensing)
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Optional

from src.services.composer.composition_engine import (
    AgentSpec,
    CompositionGraph,
    MergedCapability,
    MergedTool,
    UnifiedMemory,
    ComposedWorkflow,
    DependencyConflict,
)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: AGENT FACTORY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CompositePackage:
    name: str
    slug: str
    description: str
    version: str
    category: str
    tags: list[str]
    source_agent_ids: list[str]
    source_agent_names: list[str]
    merged_capabilities: list[dict]
    merged_tools: list[dict]
    merged_memory: list[dict]
    workflow_dag: list[dict]
    runtime_config: dict
    deployment_config: dict
    aura_package_yaml: str
    intent: str


# Domain inference: capabilities → business category
_DOMAIN_MAP: dict[frozenset, str] = {
    frozenset({"voice_speech", "calendar", "notifications"}): "Healthcare / Appointment",
    frozenset({"trading", "data_analysis"}): "FinTech / Trading",
    frozenset({"web_search", "document_processing", "write"}): "Content / Research",
    frozenset({"email", "calendar", "notifications"}): "Communication Suite",
    frozenset({"web_scraping", "data_analysis", "reasoning"}): "Market Intelligence",
    frozenset({"multi_agent", "planning", "reasoning"}): "AI Orchestration",
    frozenset({"file_operations", "database_query", "api_calling"}): "Data Engineering",
    frozenset({"voice_speech", "notifications", "scheduling"}): "Scheduling Assistant",
}

_GENERAL_TAGS: dict[str, list[str]] = {
    "web_search": ["search", "research"],
    "trading": ["finance", "trading", "crypto"],
    "voice_speech": ["voice", "speech", "audio"],
    "calendar": ["calendar", "scheduling"],
    "email": ["email", "communication"],
    "data_analysis": ["data", "analytics"],
    "write": ["content", "writing"],
    "web_scraping": ["scraping", "data-collection"],
}


class AgentFactory:
    """
    Takes composition results and produces a deployable CompositePackage.
    No LLM calls — pure deterministic generation.
    """

    def create(
        self,
        name: str,
        intent: str,
        agents: list[AgentSpec],
        capabilities: list[MergedCapability],
        tools: list[MergedTool],
        memories: list[UnifiedMemory],
        workflow: ComposedWorkflow,
        compatibility_score: float,
    ) -> CompositePackage:

        slug = re.sub(r"[^\w\-]", "-", name.lower().strip()).strip("-")
        version = "1.0.0"
        category = self._infer_category(capabilities)
        tags = self._infer_tags(capabilities)

        runtime_config = self._build_runtime(agents, tools, memories)
        deployment_config = self._build_deployment(agents, runtime_config)
        yaml_content = self._build_yaml(
            name=name, slug=slug, version=version, intent=intent,
            agents=agents, capabilities=capabilities, tools=tools,
            memories=memories, workflow=workflow,
            runtime_config=runtime_config, compatibility_score=compatibility_score,
        )

        return CompositePackage(
            name=name, slug=slug,
            description=self._generate_description(intent, agents, capabilities),
            version=version, category=category, tags=tags,
            source_agent_ids=[a.id for a in agents],
            source_agent_names=[a.name for a in agents],
            merged_capabilities=[
                {"name": c.name, "display_name": c.display_name,
                 "confidence": c.confidence, "source_agents": c.source_agents,
                 "is_composite": c.is_composite}
                for c in capabilities
            ],
            merged_tools=[
                {"name": t.name, "category": t.category,
                 "is_deduplicated": t.is_deduplicated, "source_agents": t.source_agents,
                 "requires_api_key": t.requires_api_key}
                for t in tools
            ],
            merged_memory=[
                {"memory_system": m.memory_system, "memory_type": m.memory_type,
                 "scope": m.scope, "read_agents": m.read_agents, "write_agents": m.write_agents}
                for m in memories
            ],
            workflow_dag=[
                {"step_id": s.step_id, "agent_id": s.agent_id, "agent_name": s.agent_name,
                 "step_type": s.step_type, "depends_on": s.depends_on,
                 "estimated_ms": s.estimated_ms}
                for s in workflow.dag
            ],
            runtime_config=runtime_config,
            deployment_config=deployment_config,
            aura_package_yaml=yaml_content,
            intent=intent,
        )

    def _infer_category(self, capabilities: list[MergedCapability]) -> str:
        cap_names = {c.name for c in capabilities}
        for cap_set, domain in _DOMAIN_MAP.items():
            if cap_set.issubset(cap_names):
                return domain
        return "General AI Agent"

    def _infer_tags(self, capabilities: list[MergedCapability]) -> list[str]:
        tags: set[str] = {"composite-agent", "aura"}
        for cap in capabilities:
            for tag in _GENERAL_TAGS.get(cap.name, []):
                tags.add(tag)
        return sorted(tags)[:10]

    def _generate_description(self, intent: str, agents: list[AgentSpec],
                               capabilities: list[MergedCapability]) -> str:
        if intent:
            return f"Composite agent built from {len(agents)} agents to: {intent}"
        agent_names = ", ".join(a.name for a in agents[:3])
        cap_names = ", ".join(c.display_name for c in capabilities[:4] if c.is_composite)
        base = f"Composite agent combining {agent_names}"
        if cap_names:
            base += f" with capabilities: {cap_names}"
        return base

    def _build_runtime(self, agents: list[AgentSpec],
                       tools: list[MergedTool],
                       memories: list[UnifiedMemory]) -> dict:
        frameworks = list({a.framework for a in agents})
        all_secrets = list({s for a in agents for s in a.secrets})
        key_deps = list({
            dep
            for a in agents
            for dep in (a.tags or [])  # tags reused as dep hints
        })[:10]

        return {
            "frameworks": frameworks,
            "python_version": "3.11",
            "entry_class": "CompositeAgent",
            "env_vars_required": all_secrets,
            "tool_count": len(tools),
            "memory_systems": [m.memory_system for m in memories if m.memory_system != "__composite_context__"],
            "shared_context": True,
            "estimated_memory_mb": 512 + len(agents) * 256,
            "estimated_cpu_cores": max(1.0, len(agents) * 0.5),
        }

    def _build_deployment(self, agents: list[AgentSpec], runtime_config: dict) -> dict:
        return {
            "type": "kubernetes",
            "replicas": 1,
            "auto_scale": {"min": 1, "max": len(agents) * 2, "target_cpu_pct": 70},
            "resources": {
                "memory_mb": runtime_config["estimated_memory_mb"],
                "cpu_cores": runtime_config["estimated_cpu_cores"],
            },
            "health_check": {"path": "/health", "interval_seconds": 30},
            "restart_policy": "always",
            "env_secrets": runtime_config["env_vars_required"],
        }

    def _build_yaml(self, name: str, slug: str, version: str, intent: str,
                    agents: list[AgentSpec], capabilities: list[MergedCapability],
                    tools: list[MergedTool], memories: list[UnifiedMemory],
                    workflow: ComposedWorkflow,
                    runtime_config: dict, compatibility_score: float) -> str:
        lines = [
            "# Auto-generated by Aura Agent Factory",
            f"# Composite: {name}",
            "",
            "aura_package_version: '1.0'",
            "kind: CompositeAgentPackage",
            "",
            "metadata:",
            f"  name: {name}",
            f"  slug: {slug}",
            f"  version: {version}",
            f"  intent: \"{intent[:100]}\"",
            "",
            "source_agents:",
        ]
        for agent in agents:
            lines.append(f"  - id: {agent.id}")
            lines.append(f"    name: {agent.name}")
            lines.append(f"    framework: {agent.framework}")

        lines += ["", "capabilities:"]
        for cap in capabilities[:10]:
            lines.append(f"  - name: {cap.name}")
            lines.append(f"    composite: {str(cap.is_composite).lower()}")
            lines.append(f"    confidence: {cap.confidence:.2f}")

        lines += ["", "tools:"]
        for tool in tools[:15]:
            lines.append(f"  - name: {tool.name}")
            lines.append(f"    shared: {str(tool.is_deduplicated).lower()}")
            lines.append(f"    requires_api_key: {str(tool.requires_api_key).lower()}")

        lines += [
            "",
            "workflow:",
            f"  name: {workflow.name}",
            f"  steps: {len(workflow.dag)}",
            f"  parallelism: {str(workflow.has_parallelism).lower()}",
            f"  estimated_latency_ms: {workflow.estimated_latency_ms}",
            "",
            "runtime:",
            f"  python_version: '{runtime_config['python_version']}'",
            f"  estimated_memory_mb: {runtime_config['estimated_memory_mb']}",
            f"  estimated_cpu_cores: {runtime_config['estimated_cpu_cores']}",
            "",
            "aura:",
            f"  compatibility_score: {compatibility_score:.1f}",
            f"  deployment_ready: {str(compatibility_score >= 60).lower()}",
            "  mesh_enabled: true",
            "  studio_node_type: composite_agent",
        ]
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 7: COMPOSITION VALIDATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ValidationFinding:
    level: str    # error | warning | info
    code: str
    message: str
    suggestion: str


@dataclass
class CompositionValidationResult:
    passed: bool
    overall_score: float
    capability_coverage: float
    tool_efficiency: float
    memory_coherence: float
    workflow_quality: float
    security_score: float
    deployment_readiness: float
    grade: str
    findings: list[ValidationFinding]
    risks: list[dict]
    recommendations: list[str]


class CompositionValidator:
    """
    Validates a composition across 6 dimensions.
    Returns a 0-100 score per dimension and an overall grade.
    """

    def validate(
        self,
        agents: list[AgentSpec],
        capabilities: list[MergedCapability],
        tools: list[MergedTool],
        memories: list[UnifiedMemory],
        workflow: ComposedWorkflow,
        conflicts: list[DependencyConflict],
        cap_score: float,
        tool_score: float,
        mem_score: float,
    ) -> CompositionValidationResult:
        findings: list[ValidationFinding] = []
        risks: list[dict] = []
        recs: list[str] = []

        # ── Minimum composition check ─────────────────────────────────────────
        if len(agents) < 2:
            findings.append(ValidationFinding(
                level="error", code="TOO_FEW_AGENTS",
                message="Composition requires at least 2 agents",
                suggestion="Add more agents to create a meaningful composite",
            ))

        # ── Capability coverage ───────────────────────────────────────────────
        if not capabilities:
            findings.append(ValidationFinding(
                level="warning", code="NO_CAPABILITIES",
                message="No capabilities detected from source agents",
                suggestion="Ensure source agents have capability metadata",
            ))
            cap_score = 0.0

        # ── Tool issues ───────────────────────────────────────────────────────
        missing_keys = [t.name for t in tools if t.requires_api_key]
        if missing_keys:
            findings.append(ValidationFinding(
                level="warning", code="MISSING_SECRETS",
                message=f"{len(missing_keys)} tool(s) require API keys: {', '.join(missing_keys[:3])}",
                suggestion="Provision all required secrets before deployment",
            ))
            risks.append({"level": "medium", "code": "MISSING_SECRETS",
                          "tools": missing_keys[:5]})

        # ── Workflow validation ───────────────────────────────────────────────
        workflow_score = 100.0
        if not workflow.dag:
            workflow_score = 0.0
            findings.append(ValidationFinding(
                level="error", code="EMPTY_WORKFLOW",
                message="Workflow has no steps",
                suggestion="Ensure agents have proper capabilities for workflow generation",
            ))
        elif workflow.estimated_latency_ms > 30_000:
            workflow_score = 60.0
            findings.append(ValidationFinding(
                level="warning", code="HIGH_LATENCY",
                message=f"Estimated workflow latency is {workflow.estimated_latency_ms}ms",
                suggestion="Consider parallelizing independent agents",
            ))
            recs.append("Enable parallelism for independent agents to reduce latency")

        # ── Security score ────────────────────────────────────────────────────
        security_score = 100.0
        for conflict in conflicts:
            if conflict.level == "error":
                security_score -= 30
                risks.append({"level": "high", "code": conflict.code, "message": conflict.message})
                findings.append(ValidationFinding(
                    level="error", code=conflict.code, message=conflict.message,
                    suggestion=conflict.resolution,
                ))
            elif conflict.level == "warning":
                security_score -= 10
                findings.append(ValidationFinding(
                    level="warning", code=conflict.code, message=conflict.message,
                    suggestion=conflict.resolution,
                ))
        security_score = max(security_score, 0)

        # ── Deployment readiness ──────────────────────────────────────────────
        error_count = sum(1 for f in findings if f.level == "error")
        deployment_readiness = max(100.0 - error_count * 25, 0)

        # ── Recommendations ───────────────────────────────────────────────────
        composite_caps = [c for c in capabilities if c.is_composite]
        if composite_caps:
            recs.append(f"Composite capabilities detected: {', '.join(c.display_name for c in composite_caps[:3])}")
        if not memories:
            recs.append("Add a shared memory system for agent-to-agent context passing")
        if len(agents) > 5:
            recs.append("Large composition (>5 agents) — consider splitting into sub-compositions")

        # ── Overall score (weighted) ──────────────────────────────────────────
        overall = (
            cap_score          * 0.25 +
            tool_score         * 0.15 +
            mem_score          * 0.15 +
            workflow_score     * 0.20 +
            security_score     * 0.10 +
            deployment_readiness * 0.15
        )

        grade = "A" if overall >= 90 else "B" if overall >= 80 else "C" if overall >= 70 else "D" if overall >= 60 else "F"
        passed = error_count == 0

        return CompositionValidationResult(
            passed=passed,
            overall_score=round(overall, 1),
            capability_coverage=round(cap_score, 1),
            tool_efficiency=round(tool_score, 1),
            memory_coherence=round(mem_score, 1),
            workflow_quality=round(workflow_score, 1),
            security_score=round(security_score, 1),
            deployment_readiness=round(deployment_readiness, 1),
            grade=grade,
            findings=findings,
            risks=risks,
            recommendations=recs,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 8: COPILOT COMPOSITION (Intent Mapping)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CompositionPreview:
    suggested_name: str
    suggested_agents: list[str]    # agent names/types to look for
    suggested_capabilities: list[str]
    suggested_workflow: list[str]  # step names in order
    explanation: str
    confidence: float


# Intent → required capabilities
_INTENT_BLUEPRINTS: dict[str, dict] = {
    "appointment": {
        "agents": ["Voice Agent", "Scheduler Agent", "Calendar Agent", "Reminder Agent"],
        "capabilities": ["voice_speech", "calendar", "notifications", "scheduling"],
        "workflow": ["Receive call/request", "Check availability", "Book appointment",
                     "Confirm & send reminder"],
        "name_suffix": "Appointment Suite",
    },
    "content": {
        "agents": ["Research Agent", "SEO Agent", "Writer Agent", "Publisher Agent"],
        "capabilities": ["web_search", "data_analysis", "write", "publish"],
        "workflow": ["Research topic", "SEO analysis", "Generate content",
                     "Review & edit", "Publish"],
        "name_suffix": "Content Company",
    },
    "trading": {
        "agents": ["Market Data Agent", "Analysis Agent", "Risk Agent", "Execution Agent"],
        "capabilities": ["data_analysis", "trading", "reasoning", "api_calling"],
        "workflow": ["Fetch market data", "Analyze signals", "Risk assessment",
                     "Execute trade", "Notify"],
        "name_suffix": "Trading System",
    },
    "customer_support": {
        "agents": ["Intake Agent", "Knowledge Agent", "Response Agent", "Escalation Agent"],
        "capabilities": ["reasoning", "document_processing", "email", "notifications"],
        "workflow": ["Receive query", "Search knowledge base", "Generate response",
                     "Escalate if needed", "Follow up"],
        "name_suffix": "Support Suite",
    },
    "research": {
        "agents": ["Search Agent", "Scraper Agent", "Analysis Agent", "Report Agent"],
        "capabilities": ["web_search", "web_scraping", "data_analysis", "write"],
        "workflow": ["Define research scope", "Gather data", "Analyze findings",
                     "Generate report"],
        "name_suffix": "Research Pipeline",
    },
    "e-commerce": {
        "agents": ["Product Agent", "Pricing Agent", "Inventory Agent", "Notification Agent"],
        "capabilities": ["api_calling", "data_analysis", "notifications", "database_query"],
        "workflow": ["Monitor inventory", "Adjust pricing", "Update listings", "Notify team"],
        "name_suffix": "E-Commerce Suite",
    },
    "seo": {
        "agents": ["Keyword Agent", "Competitor Agent", "Content Agent", "Rank Tracker"],
        "capabilities": ["web_search", "data_analysis", "write", "web_scraping"],
        "workflow": ["Keyword research", "Competitor analysis", "Content generation",
                     "Performance tracking"],
        "name_suffix": "SEO Platform",
    },
}

_KEYWORD_PATTERNS: dict[str, list[str]] = {
    "appointment": ["appointment", "doctor", "clinic", "schedule", "book", "reservation", "booking"],
    "content": ["content", "blog", "article", "seo", "publish", "write", "media"],
    "trading": ["trade", "trading", "stock", "crypto", "market", "invest", "portfolio"],
    "customer_support": ["support", "helpdesk", "customer", "ticket", "faq", "service"],
    "research": ["research", "investigate", "analyze", "report", "study", "intelligence"],
    "e-commerce": ["ecommerce", "shop", "store", "product", "inventory", "price"],
    "seo": ["seo", "keyword", "ranking", "serp", "optimization", "organic"],
}


class CopilotCompositionEngine:
    """
    Part 8: Maps natural language intent to a composition preview.
    Provides agent recommendations and workflow preview without needing
    agents to already exist in the system.
    """

    def map_intent(self, user_intent: str) -> CompositionPreview:
        intent_lower = user_intent.lower()
        best_match: Optional[str] = None
        best_score = 0

        for domain, keywords in _KEYWORD_PATTERNS.items():
            score = sum(1 for kw in keywords if kw in intent_lower)
            if score > best_score:
                best_score = score
                best_match = domain

        if not best_match or best_score == 0:
            return self._generic_preview(user_intent)

        blueprint = _INTENT_BLUEPRINTS[best_match]
        confidence = min(best_score / 3, 1.0)  # normalize

        # Extract business context from intent for name
        words = re.sub(r"[^\w\s]", "", user_intent).split()
        # Find nouns that aren't keywords
        stopwords = {"build", "me", "a", "an", "the", "for", "and", "or", "with", "using", "create"}
        suffix_words = {w.lower() for w in blueprint["name_suffix"].split()}
        name_words = [w.title() for w in words if w.lower() not in stopwords and w.lower() not in suffix_words][:2]
        name = (" ".join(name_words) + " " + blueprint["name_suffix"]).strip() if name_words else blueprint["name_suffix"]

        return CompositionPreview(
            suggested_name=name,
            suggested_agents=blueprint["agents"],
            suggested_capabilities=blueprint["capabilities"],
            suggested_workflow=blueprint["workflow"],
            explanation=(
                f"Based on your intent, I recommend combining {len(blueprint['agents'])} agents "
                f"covering: {', '.join(blueprint['capabilities'][:3])}. "
                f"The workflow will execute in {len(blueprint['workflow'])} stages."
            ),
            confidence=round(confidence, 2),
        )

    def _generic_preview(self, intent: str) -> CompositionPreview:
        return CompositionPreview(
            suggested_name="Custom AI Suite",
            suggested_agents=["Research Agent", "Processing Agent", "Output Agent"],
            suggested_capabilities=["web_search", "data_analysis", "write"],
            suggested_workflow=["Gather input", "Process", "Generate output"],
            explanation=(
                "I'll help you build a custom agent composition. "
                "Start by selecting agents from your library or importing from GitHub."
            ),
            confidence=0.5,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 9: STUDIO INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════════

class StudioIntegrationBuilder:
    """
    Generates Studio canvas descriptors for a composite agent.
    The composite agent appears as a grouped node in Studio.
    """

    def build_studio_nodes(self, package: CompositePackage) -> dict:
        nodes = []
        edges = []

        # Group node for the whole composite
        group_id = f"composite_{package.slug}"
        nodes.append({
            "id": group_id,
            "type": "composite_agent",
            "data": {
                "label": package.name,
                "description": package.description,
                "capabilities": package.merged_capabilities[:5],
                "agent_count": len(package.source_agent_ids),
                "compatibility_score": None,  # filled by caller
            },
            "position": {"x": 0, "y": 0},
            "style": {"background": "linear-gradient(135deg, #7c3aed, #4f46e5)"},
        })

        # Sub-nodes for each source agent
        for i, (agent_id, agent_name) in enumerate(
            zip(package.source_agent_ids, package.source_agent_names)
        ):
            node_id = f"agent_{agent_id[:8]}"
            nodes.append({
                "id": node_id,
                "type": "imported_agent",
                "parentNode": group_id,
                "data": {"label": agent_name, "agent_id": agent_id},
                "position": {"x": 220 * i, "y": 100},
            })
            if i > 0:
                prev_id = f"agent_{package.source_agent_ids[i-1][:8]}"
                edges.append({"id": f"e_{prev_id}_{node_id}", "source": prev_id, "target": node_id})

        return {"nodes": nodes, "edges": edges, "group_id": group_id}


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: LEARNING INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CompositionPattern:
    pattern_id: str
    capability_combination: list[str]
    agent_count: int
    success_rate: float
    avg_compatibility_score: float
    usage_count: int
    top_domains: list[str]


class CompositionLearningEngine:
    """
    Stores composition analytics and mines successful patterns.
    Runs at composition time to recommend validated patterns.
    """

    # In-memory pattern store (backed by learning DB table in production)
    _KNOWN_PATTERNS: list[dict] = [
        {"caps": ["web_search", "data_analysis", "write"], "success": 0.92, "domain": "content"},
        {"caps": ["voice_speech", "calendar", "notifications"], "success": 0.88, "domain": "scheduling"},
        {"caps": ["trading", "data_analysis", "reasoning"], "success": 0.85, "domain": "fintech"},
        {"caps": ["web_scraping", "data_analysis", "reasoning"], "success": 0.87, "domain": "intelligence"},
        {"caps": ["multi_agent", "planning", "reasoning"], "success": 0.90, "domain": "orchestration"},
    ]

    def find_similar_patterns(self, capabilities: list[str]) -> list[CompositionPattern]:
        cap_set = set(capabilities)
        results: list[CompositionPattern] = []

        for i, pattern in enumerate(self._KNOWN_PATTERNS):
            overlap = len(cap_set & set(pattern["caps"])) / max(len(pattern["caps"]), 1)
            if overlap >= 0.5:
                results.append(CompositionPattern(
                    pattern_id=f"pattern_{i}",
                    capability_combination=pattern["caps"],
                    agent_count=len(pattern["caps"]),
                    success_rate=pattern["success"],
                    avg_compatibility_score=pattern["success"] * 100,
                    usage_count=10 + i * 3,
                    top_domains=[pattern["domain"]],
                ))

        results.sort(key=lambda p: -p.success_rate)
        return results[:3]

    def build_analytics_record(
        self, composite_id: str, agents: list[AgentSpec],
        capabilities: list[MergedCapability], score: float
    ) -> dict:
        return {
            "composite_agent_id": composite_id,
            "agent_count": len(agents),
            "frameworks_used": list({a.framework for a in agents}),
            "capability_names": [c.name for c in capabilities],
            "synergy_capabilities": [c.name for c in capabilities if c.is_composite],
            "compatibility_score": score,
            "timestamp": "now",
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 11: DEPLOYMENT INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DeploymentPlan:
    deployment_type: str   # kubernetes | docker | serverless
    resource_request: dict
    resource_limit: dict
    scaling: dict
    env_config: dict
    startup_command: str
    health_check: dict
    estimated_monthly_cost_usd: float


class DeploymentPlanner:
    """
    Generates a concrete deployment plan for a composite agent.
    """

    def plan(
        self, package: CompositePackage, target: str = "kubernetes"
    ) -> DeploymentPlan:
        mem_mb = package.runtime_config.get("estimated_memory_mb", 512)
        cpu = package.runtime_config.get("estimated_cpu_cores", 1.0)
        agent_count = len(package.source_agent_ids)

        scaling = {
            "min_replicas": 1,
            "max_replicas": max(2, agent_count),
            "target_cpu_pct": 70,
            "scale_down_delay_seconds": 300,
        }

        env_config = {
            k: f"${{{k}}}" for k in package.runtime_config.get("env_vars_required", [])
        }

        # Cost estimate: $0.10/GB/hour * avg replicas
        avg_replicas = (scaling["min_replicas"] + scaling["max_replicas"]) / 2
        cost_per_hour = (mem_mb / 1024) * 0.10 * avg_replicas
        monthly_cost = cost_per_hour * 730

        return DeploymentPlan(
            deployment_type=target,
            resource_request={"memory": f"{mem_mb}Mi", "cpu": f"{int(cpu * 500)}m"},
            resource_limit={"memory": f"{mem_mb * 2}Mi", "cpu": f"{int(cpu * 1000)}m"},
            scaling=scaling,
            env_config=env_config,
            startup_command="python -m aura_composite_agent",
            health_check={"path": "/health", "port": 8080, "interval_seconds": 30},
            estimated_monthly_cost_usd=round(monthly_cost, 2),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: MONETIZATION READINESS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RevenueRule:
    pricing_model: str      # free | per_call | subscription | revenue_share
    price_per_call_usd: Optional[float]
    subscription_price_usd: Optional[float]
    revenue_share_pct: Optional[float]
    contributor_splits: list[dict]   # [{agent_name, creator_id, share_pct}]
    platform_fee_pct: float
    license: str


class MonetizationBuilder:
    """
    Prepares a composite agent for marketplace publishing.
    Calculates fair contributor splits based on capability contribution.
    """

    PLATFORM_FEE_PCT = 20.0

    def build_revenue_rules(
        self,
        agents: list[AgentSpec],
        capabilities: list[MergedCapability],
        pricing_model: str = "free",
        price_per_call: Optional[float] = None,
        subscription_price: Optional[float] = None,
        revenue_share_pct: Optional[float] = None,
    ) -> RevenueRule:

        # Calculate each agent's capability contribution
        total_caps = max(len(capabilities), 1)
        splits: list[dict] = []

        for agent in agents:
            # Count how many merged capabilities this agent contributed to
            contributed = sum(
                1 for cap in capabilities
                if agent.name in cap.source_agents
            )
            share_pct = round((contributed / total_caps) * (100 - self.PLATFORM_FEE_PCT), 2)
            splits.append({
                "agent_name": agent.name,
                "agent_id": agent.id,
                "contribution_caps": contributed,
                "share_pct": share_pct,
            })

        # Normalize splits to sum to (100 - platform fee)
        total_share = sum(s["share_pct"] for s in splits)
        available = 100 - self.PLATFORM_FEE_PCT
        if total_share > 0:
            for s in splits:
                s["share_pct"] = round(s["share_pct"] / total_share * available, 2)

        return RevenueRule(
            pricing_model=pricing_model,
            price_per_call_usd=price_per_call,
            subscription_price_usd=subscription_price,
            revenue_share_pct=revenue_share_pct if pricing_model == "revenue_share" else None,
            contributor_splits=splits,
            platform_fee_pct=self.PLATFORM_FEE_PCT,
            license="proprietary",
        )
