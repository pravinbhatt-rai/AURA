"""
Routing Optimization — Phase B
Analyzes execution graph for sequential bottlenecks and parallelization.
"""
from __future__ import annotations
import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass
class RoutingOptimizerResult:
    findings: list[dict]
    recommendations: list[dict]
    parallelization_opportunities: int
    estimated_latency_reduction_percent: float


class RoutingOptimizer:
    def analyze(
        self,
        graph_nodes: list[dict],
        graph_edges: list[dict],
        frameworks: list[str],
    ) -> RoutingOptimizerResult:
        findings: list[dict] = []
        recommendations: list[dict] = []
        parallel_opportunities = 0

        # Detect sequential tool chains that could be parallelized
        tool_nodes = [n for n in graph_nodes if n.get("node_type") == "tool"]
        agent_nodes = [n for n in graph_nodes if n.get("node_type") == "agent"]

        if len(tool_nodes) >= 3:
            parallel_opportunities = len(tool_nodes) // 2
            if "langgraph" in frameworks:
                recommendations.append({
                    "category": "routing",
                    "priority": 5,
                    "title": f"Parallelize {len(tool_nodes)} sequential tool calls",
                    "description": (
                        f"{len(tool_nodes)} tools are called sequentially. "
                        "Multiple independent tools can run concurrently."
                    ),
                    "rationale": (
                        "LangGraph supports parallel node execution via Send API "
                        "or parallel branches."
                    ),
                    "current_state": f"{len(tool_nodes)} tools running sequentially",
                    "recommended_change": (
                        "Group independent tools into parallel branches using "
                        "LangGraph's parallel execution"
                    ),
                    "expected_impact": (
                        f"~{min(60, parallel_opportunities * 15)}% latency reduction "
                        "for tool-heavy workflows"
                    ),
                    "effort_level": "medium",
                    "confidence": 0.70,
                    "projected_latency_reduction_ms": parallel_opportunities * 300.0,
                    "code_hint": (
                        "# LangGraph parallel execution:\n"
                        "# Instead of: tool_a → tool_b → tool_c\n"
                        "# Use: parallel_branch(tool_a, tool_b) → tool_c\n"
                        "# graph.add_node('parallel_tools', "
                        "RunnableParallel(a=tool_a, b=tool_b))"
                    ),
                    "metadata": {"tool_count": len(tool_nodes)},
                })
                findings.append({
                    "category": "routing",
                    "severity": "medium",
                    "title": f"{len(tool_nodes)} tools running sequentially",
                    "description": (
                        "Sequential tool execution wastes latency when tools are independent."
                    ),
                    "evidence": f"Detected {len(tool_nodes)} tool nodes in knowledge graph",
                    "source": "static",
                    "metadata": {"tool_count": len(tool_nodes)},
                })

        if len(agent_nodes) > 3:
            findings.append({
                "category": "architecture",
                "severity": "low",
                "title": f"High agent count ({len(agent_nodes)} agents)",
                "description": (
                    "Many agents increase coordination overhead. "
                    "Verify each agent has a distinct, non-overlapping role."
                ),
                "evidence": f"Agents: {[n.get('label') for n in agent_nodes[:5]]}",
                "source": "static",
                "metadata": {"agent_count": len(agent_nodes)},
            })

        latency_reduction = min(50.0, parallel_opportunities * 12.0)
        return RoutingOptimizerResult(
            findings=findings,
            recommendations=recommendations,
            parallelization_opportunities=parallel_opportunities,
            estimated_latency_reduction_percent=latency_reduction,
        )
