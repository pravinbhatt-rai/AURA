"""
Parts 3, 4, 5, 6, 7, 8:
  Node Generator, Edge Generator, Parallelization,
  Human Approval, Memory Injection, Agent Team Generator

All deterministic rule-based engines.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Optional

from .workflow_domain import (
    NodeType, EdgeType, WorkflowNode, WorkflowEdge,
    AgentDefinition, WorkflowDAG,
)

# ─── Node pattern library ─────────────────────────────────────────────────────
# capability → ordered list of node definitions

CAPABILITY_NODE_PATTERNS: dict[str, list[dict]] = {
    "scheduling": [
        {"label": "Intent Detection", "type": "agent", "desc": "Classify booking intent (new/reschedule/cancel)", "latency": 600},
        {"label": "Availability Lookup", "type": "tool", "tool": "calendar_api", "desc": "Query available slots", "latency": 500},
        {"label": "Slot Selection", "type": "human_approval", "desc": "User selects preferred slot", "latency": 0},
        {"label": "Booking Confirmation", "type": "tool", "tool": "calendar_api", "desc": "Book the selected slot", "latency": 400},
    ],
    "web_search": [
        {"label": "Query Formation", "type": "agent", "desc": "Formulate optimal search queries", "latency": 500},
        {"label": "Web Search", "type": "tool", "tool": "tavily", "desc": "Execute web search", "latency": 1500},
        {"label": "Result Extraction", "type": "agent", "desc": "Extract relevant content from results", "latency": 800},
    ],
    "information_retrieval": [
        {"label": "Document Fetch", "type": "tool", "tool": "firecrawl", "desc": "Retrieve source documents", "latency": 1200},
        {"label": "Content Parsing", "type": "agent", "desc": "Parse and structure content", "latency": 600},
    ],
    "summarization": [
        {"label": "Content Analysis", "type": "agent", "desc": "Analyse content structure and key points", "latency": 800},
        {"label": "Summary Generation", "type": "agent", "desc": "Generate concise summary", "latency": 2500},
    ],
    "customer_support": [
        {"label": "Intent Classification", "type": "agent", "desc": "Classify support request category", "latency": 600},
        {"label": "Knowledge Lookup", "type": "tool", "tool": "database", "desc": "Search knowledge base", "latency": 400},
        {"label": "Response Generation", "type": "agent", "desc": "Generate personalised response", "latency": 1800},
        {"label": "Escalation Check", "type": "condition", "desc": "Check if human escalation needed", "latency": 50},
    ],
    "market_analysis": [
        {"label": "Market Data Fetch", "type": "tool", "tool": "polygon", "desc": "Fetch OHLCV and market data", "latency": 500},
        {"label": "Technical Analysis", "type": "agent", "desc": "Compute technical indicators", "latency": 1500},
        {"label": "Pattern Recognition", "type": "agent", "desc": "Identify chart patterns and signals", "latency": 1000},
    ],
    "signal_generation": [
        {"label": "Signal Generation", "type": "agent", "desc": "Generate trading signal with confidence", "latency": 2000},
        {"label": "Signal Validation", "type": "agent", "desc": "Validate signal against historical patterns", "latency": 800},
    ],
    "risk_management": [
        {"label": "Risk Assessment", "type": "agent", "desc": "Evaluate risk and position size", "latency": 1000},
        {"label": "Risk Gate", "type": "condition", "desc": "Block execution if risk exceeds limit", "latency": 50},
    ],
    "code_generation": [
        {"label": "Requirements Analysis", "type": "agent", "desc": "Analyse coding requirements", "latency": 800},
        {"label": "Code Generation", "type": "agent", "desc": "Generate code solution", "latency": 4000},
        {"label": "Code Review", "type": "agent", "desc": "Self-review generated code", "latency": 1200},
    ],
    "code_review": [
        {"label": "Code Fetch", "type": "tool", "tool": "github", "desc": "Fetch code changes", "latency": 800},
        {"label": "Code Analysis", "type": "agent", "desc": "AI analysis of code quality", "latency": 3500},
        {"label": "Issues Report", "type": "agent", "desc": "Generate findings report", "latency": 1000},
    ],
    "security_scanning": [
        {"label": "Security Scan", "type": "tool", "tool": "bandit", "desc": "Scan for vulnerabilities", "latency": 1500},
        {"label": "Vulnerability Report", "type": "agent", "desc": "Prioritise and explain findings", "latency": 800},
    ],
    "notifications": [
        {"label": "Notification Send", "type": "tool", "tool": "sendgrid", "desc": "Deliver notification to user", "latency": 350},
    ],
    "email_processing": [
        {"label": "Email Processing", "type": "tool", "tool": "gmail", "desc": "Read and process emails", "latency": 600},
        {"label": "Email Response", "type": "agent", "desc": "Draft appropriate email response", "latency": 1500},
    ],
    "content_generation": [
        {"label": "Content Planning", "type": "agent", "desc": "Plan content structure and outline", "latency": 1500},
        {"label": "Content Writing", "type": "agent", "desc": "Generate full content", "latency": 5000},
    ],
    "seo_optimization": [
        {"label": "Keyword Research", "type": "tool", "tool": "serper", "desc": "Find optimal keywords", "latency": 1200},
        {"label": "SEO Optimisation", "type": "agent", "desc": "Optimise content for search engines", "latency": 1500},
    ],
    "data_analysis": [
        {"label": "Data Loading", "type": "tool", "tool": "database", "desc": "Load data from source", "latency": 400},
        {"label": "Analysis", "type": "agent", "desc": "Perform statistical analysis", "latency": 2000},
        {"label": "Insight Generation", "type": "agent", "desc": "Extract actionable insights", "latency": 1500},
    ],
    "monitoring": [
        {"label": "Metrics Collection", "type": "tool", "tool": "prometheus", "desc": "Collect system metrics", "latency": 300},
        {"label": "Anomaly Detection", "type": "agent", "desc": "Detect anomalies in metrics", "latency": 800},
        {"label": "Alert Check", "type": "condition", "desc": "Check if alert threshold exceeded", "latency": 50},
    ],
    "document_processing": [
        {"label": "Document Parsing", "type": "tool", "tool": "pypdf", "desc": "Parse document content", "latency": 1000},
        {"label": "Content Extraction", "type": "agent", "desc": "Extract structured data", "latency": 2000},
    ],
    "speech_to_text": [
        {"label": "Audio Transcription", "type": "tool", "tool": "whisper", "desc": "Transcribe audio to text", "latency": 2000},
    ],
    "question_answering": [
        {"label": "Context Retrieval", "type": "memory_read", "desc": "Retrieve relevant context", "latency": 200},
        {"label": "Answer Generation", "type": "agent", "desc": "Generate grounded answer", "latency": 1500},
    ],
    "forecasting": [
        {"label": "Historical Data", "type": "tool", "tool": "database", "desc": "Load historical data", "latency": 400},
        {"label": "Forecast Generation", "type": "agent", "desc": "Generate time-series forecast", "latency": 2500},
    ],
    "citation_generation": [
        {"label": "Source Identification", "type": "agent", "desc": "Identify citable sources", "latency": 500},
        {"label": "Citation Formatting", "type": "agent", "desc": "Format citations in required style", "latency": 600},
    ],
}

# ─── Tool → default latency ───────────────────────────────────────────────────

TOOL_LATENCY: dict[str, float] = {
    "tavily": 1500, "serper": 1200, "google_calendar": 500, "twilio": 400,
    "sendgrid": 350, "gmail": 600, "github": 800, "polygon": 500,
    "yfinance": 400, "database": 300, "http": 600, "firecrawl": 1200,
    "pypdf": 1000, "whisper": 2000, "bandit": 1500, "semgrep": 2000,
    "prometheus": 300, "datadog": 400, "docker": 1500, "exa": 1200,
    "calendar_api": 500,
}

# ─── High-stakes domains that need human approval ──────────────────────────────

HIGH_STAKES_DOMAINS = {"trading", "healthcare", "legal", "finance"}
HIGH_STAKES_CAPABILITIES = {"signal_generation", "risk_management", "market_analysis"}


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 3: NODE GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

class NodeGenerator:
    """
    Converts capabilities + tools into workflow nodes.
    Every node is traceable to a specific capability.
    """

    def generate(
        self,
        capabilities: list[str],
        tools: list[str],
        domain: str,
    ) -> list[WorkflowNode]:
        nodes: list[WorkflowNode] = []
        step = 0

        # Start node
        nodes.append(WorkflowNode(
            node_id="start", node_type=NodeType.START,
            label="Start", description="Workflow entry point",
            step_index=step, estimated_latency_ms=0.0,
        ))
        step += 1

        seen_labels: set[str] = set()

        for cap in capabilities:
            pattern = CAPABILITY_NODE_PATTERNS.get(cap, [])
            for node_def in pattern:
                label = node_def["label"]
                if label in seen_labels:
                    continue
                seen_labels.add(label)

                node_type_str = node_def.get("type", "agent")
                node_type = NodeType(node_type_str) if node_type_str in NodeType._value2member_map_ else NodeType.AGENT
                tool = node_def.get("tool")

                # Use actual tool from requirements if available
                if tool == "calendar_api" and "google_calendar" in tools:
                    tool = "google_calendar"
                elif tool == "calendar_api" and "outlook_calendar" in tools:
                    tool = "outlook_calendar"

                latency = TOOL_LATENCY.get(tool, 500) if tool else node_def.get("latency", 800)

                nid = WorkflowNode.make_id(label, step)
                node = WorkflowNode(
                    node_id=nid,
                    node_type=node_type,
                    label=label,
                    description=node_def.get("desc", ""),
                    capability=cap if node_type in (NodeType.AGENT, NodeType.CONDITION) else None,
                    tool=tool,
                    is_parallel=node_def.get("is_parallel", False),
                    step_index=step,
                    estimated_latency_ms=float(latency),
                    evidence=f"Required by capability: {cap}",
                )
                nodes.append(node)
                step += 1

        # End node
        nodes.append(WorkflowNode(
            node_id="end", node_type=NodeType.END,
            label="Complete", description="Workflow exit point",
            step_index=step, estimated_latency_ms=0.0,
        ))

        return nodes


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 4: EDGE GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

class EdgeGenerator:
    """
    Creates directed edges between nodes.
    Default: sequential flow. Detects conditions and merges.
    """

    def generate(self, nodes: list[WorkflowNode]) -> list[WorkflowEdge]:
        edges: list[WorkflowEdge] = []
        non_parallel = [n for n in nodes if not n.is_parallel]

        for i in range(len(non_parallel) - 1):
            src = non_parallel[i]
            tgt = non_parallel[i + 1]

            edge_type = EdgeType.TASK_FLOW
            label = None
            evidence = f"Sequential flow: {src.label} → {tgt.label}"

            if src.node_type == NodeType.CONDITION:
                edge_type = EdgeType.CONDITION_TRUE
                label = "Yes / Proceed"
                evidence = f"Condition passed: {src.label}"

            eid = WorkflowEdge.make_id(src.node_id, tgt.node_id)
            edges.append(WorkflowEdge(
                edge_id=eid, source_node_id=src.node_id,
                target_node_id=tgt.node_id,
                edge_type=edge_type, label=label, evidence=evidence,
            ))

        # Connect parallel nodes to split/merge
        parallel_nodes = [n for n in nodes if n.is_parallel]
        if parallel_nodes:
            # Find the node just before parallel group
            split_idx = min(n.step_index for n in parallel_nodes) - 1
            split_node = next((n for n in nodes if n.step_index == split_idx), None)
            merge_idx = max(n.step_index for n in parallel_nodes) + 1
            merge_node = next((n for n in nodes if n.step_index == merge_idx), None)

            if split_node and merge_node:
                for pn in parallel_nodes:
                    edges.append(WorkflowEdge(
                        edge_id=WorkflowEdge.make_id(split_node.node_id, pn.node_id),
                        source_node_id=split_node.node_id,
                        target_node_id=pn.node_id,
                        edge_type=EdgeType.PARALLEL,
                        label="Parallel",
                        evidence=f"Independent parallel execution",
                    ))
                    edges.append(WorkflowEdge(
                        edge_id=WorkflowEdge.make_id(pn.node_id, merge_node.node_id),
                        source_node_id=pn.node_id,
                        target_node_id=merge_node.node_id,
                        edge_type=EdgeType.MERGE,
                        evidence=f"Merge results from parallel branch",
                    ))

        return edges


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 5: PARALLELIZATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

class ParallelizationEngine:
    """
    Detects which nodes can run in parallel (no data dependency between them).
    Inserts parallel_split and parallel_merge nodes.
    """

    # Capabilities that are naturally independent (can run in parallel)
    _PARALLEL_GROUPS: list[list[str]] = [
        ["web_search", "information_retrieval"],           # search sources simultaneously
        ["market_analysis", "forecasting"],                # independent data analysis
        ["security_scanning", "code_review"],              # independent code checks
        ["notifications", "memory_write"],                 # send + save independently
    ]

    def optimize(self, nodes: list[WorkflowNode], edges: list[WorkflowEdge]) -> tuple[list[WorkflowNode], list[WorkflowEdge]]:
        """
        Identify parallelizable nodes and insert split/merge nodes.
        Returns modified nodes and edges.
        """
        # Find groups of nodes whose capabilities are in _PARALLEL_GROUPS
        parallel_caps_found: list[list[WorkflowNode]] = []

        for group in self._PARALLEL_GROUPS:
            group_nodes = [n for n in nodes if n.capability in group and not n.is_parallel]
            if len(group_nodes) >= 2:
                # Check they're adjacent in step order
                steps = sorted(n.step_index for n in group_nodes)
                if steps[-1] - steps[0] <= len(steps) + 1:  # roughly adjacent
                    parallel_caps_found.append(group_nodes)

        if not parallel_caps_found:
            return nodes, edges

        # Mark nodes as parallel and insert split/merge
        for group in parallel_caps_found:
            for n in group:
                n.is_parallel = True

        return nodes, edges


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 6: HUMAN APPROVAL PLANNER
# ═══════════════════════════════════════════════════════════════════════════════

class HumanApprovalPlanner:
    """
    Inserts human approval nodes at appropriate points.
    Based on domain risk and capability risk scoring.
    """

    def inject(
        self,
        nodes: list[WorkflowNode],
        edges: list[WorkflowEdge],
        domain: str,
        capabilities: list[str],
    ) -> tuple[list[WorkflowNode], list[WorkflowEdge]]:
        """
        For high-stakes domains/capabilities, add a human approval node
        before any irreversible action.
        """
        is_high_stakes = (
            domain in HIGH_STAKES_DOMAINS or
            any(c in HIGH_STAKES_CAPABILITIES for c in capabilities)
        )

        if not is_high_stakes:
            return nodes, edges

        # Already has human approval?
        if any(n.node_type == NodeType.HUMAN_APPROVAL for n in nodes):
            return nodes, edges

        # Find the last "action" node before "end"
        action_nodes = [n for n in nodes if n.node_type in (NodeType.TOOL, NodeType.AGENT)
                        and n.node_id != "end"]
        if not action_nodes:
            return nodes, edges

        # Insert approval before the last action
        last_action = max(action_nodes, key=lambda n: n.step_index)
        approval_step = last_action.step_index

        # Shift subsequent steps
        for n in nodes:
            if n.step_index >= approval_step:
                n.step_index += 1

        approval_node = WorkflowNode(
            node_id=f"human_approval_{approval_step}",
            node_type=NodeType.HUMAN_APPROVAL,
            label="Human Approval",
            description=f"Required review before executing action in {domain} system",
            step_index=approval_step,
            estimated_latency_ms=0.0,
            evidence=f"High-stakes domain ({domain}) requires human verification",
            is_critical=True,
        )
        nodes.insert(approval_step, approval_node)

        return nodes, edges


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 7: MEMORY INJECTION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

class MemoryInjector:
    """
    Injects memory read/write nodes at appropriate positions.
    - Read at start (load context)
    - Write at end (save results)
    - Read before agent nodes that need context
    """

    def inject(
        self,
        nodes: list[WorkflowNode],
        edges: list[WorkflowEdge],
        memory_systems: list[str],
    ) -> tuple[list[WorkflowNode], list[WorkflowEdge]]:
        if not memory_systems:
            return nodes, edges

        # Already has memory nodes?
        has_memory_read = any(n.node_type == NodeType.MEMORY_READ for n in nodes)
        has_memory_write = any(n.node_type == NodeType.MEMORY_WRITE for n in nodes)

        # Insert memory_read after start (index 1)
        if not has_memory_read:
            for n in nodes:
                if n.step_index > 0:
                    n.step_index += 1
            nodes.insert(1, WorkflowNode(
                node_id="memory_read_context",
                node_type=NodeType.MEMORY_READ,
                label="Load Context",
                description="Load relevant context from workspace memory",
                step_index=1,
                estimated_latency_ms=150.0,
                evidence=f"Memory systems available: {', '.join(memory_systems[:2])}",
            ))

        # Insert memory_write before end
        if not has_memory_write:
            end_idx = next((i for i, n in enumerate(nodes) if n.node_id == "end"), len(nodes) - 1)
            write_step = nodes[end_idx].step_index
            for n in nodes[end_idx:]:
                n.step_index += 1
            nodes.insert(end_idx, WorkflowNode(
                node_id="memory_write_results",
                node_type=NodeType.MEMORY_WRITE,
                label="Save Results",
                description="Persist results and decisions to workspace memory",
                step_index=write_step,
                estimated_latency_ms=100.0,
                evidence="Save workflow outputs for future reference and learning",
            ))

        return nodes, edges


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 8: AGENT TEAM GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

# Capability groups → agent roles
_ROLE_CAPABILITY_MAP: list[tuple[list[str], str, str]] = [
    (["market_analysis", "signal_generation", "forecasting"], "analyst", "Analyst Agent"),
    (["web_search", "information_retrieval", "summarization", "citation_generation"], "researcher", "Research Agent"),
    (["customer_support", "question_answering", "knowledge_retrieval"], "support", "Support Agent"),
    (["code_generation", "code_review", "debugging", "testing"], "coder", "Coder Agent"),
    (["scheduling", "notifications", "email_processing"], "coordinator", "Coordinator Agent"),
    (["monitoring", "deployment", "security_scanning"], "ops", "Ops Agent"),
    (["data_analysis", "data_visualization", "reporting"], "analyst", "Data Analyst Agent"),
    (["content_generation", "seo_optimization"], "writer", "Content Agent"),
    (["risk_management", "document_processing"], "reviewer", "Review Agent"),
]

_MODEL_FOR_ROLE: dict[str, str] = {
    "analyst": "gpt-4o", "researcher": "claude-3-5-sonnet",
    "support": "gpt-4o-mini", "coder": "claude-3-5-sonnet",
    "coordinator": "gpt-4o-mini", "ops": "gpt-4o-mini",
    "data_analyst": "claude-3-5-sonnet", "writer": "gpt-4o",
    "reviewer": "claude-3-5-sonnet", "default": "gpt-4o-mini",
}


class AgentTeamGenerator:
    """
    Splits workflow capabilities into specialized agent roles.
    Each agent gets a capability subset, model assignment, and mesh address.
    """

    def generate(
        self,
        capabilities: list[str],
        tools: list[str],
        domain: str,
        workspace_slug: str = "default",
    ) -> list[AgentDefinition]:
        cap_set = set(capabilities)
        assigned: set[str] = set()
        agents: list[AgentDefinition] = []

        for role_caps, role_id, role_name in _ROLE_CAPABILITY_MAP:
            matched = [c for c in role_caps if c in cap_set]
            if len(matched) >= max(1, len(role_caps) // 2):
                unassigned = [c for c in matched if c not in assigned]
                if not unassigned:
                    continue

                # Tools for this role
                agent_tools = [t for t in tools if any(t in (CAPABILITY_NODE_PATTERNS.get(uc) or [{}])[0].get("tool", "") for uc in unassigned)]
                if not agent_tools:
                    agent_tools = tools[:2] if tools else []

                model = _MODEL_FOR_ROLE.get(role_id, _MODEL_FOR_ROLE["default"])
                agent_id = f"{role_id}_agent_{len(agents) + 1}"

                agents.append(AgentDefinition(
                    agent_id=agent_id,
                    name=role_name,
                    role=role_id,
                    capabilities=unassigned,
                    model=model,
                    tools=agent_tools[:3],
                    memory_access=["workspace_memory"],
                    mesh_address=f"agent://{workspace_slug}/{role_id}",
                    description=f"Specialised {role_id} agent for {domain} system",
                ))
                assigned.update(unassigned)

        # Remaining capabilities → general agent
        remaining = [c for c in capabilities if c not in assigned]
        if remaining:
            agents.append(AgentDefinition(
                agent_id=f"general_agent_{len(agents) + 1}",
                name="General Agent",
                role="general",
                capabilities=remaining,
                model=_MODEL_FOR_ROLE["default"],
                tools=tools[:2] if tools else [],
                memory_access=["workspace_memory"],
                mesh_address=f"agent://{workspace_slug}/general",
            ))

        return agents
