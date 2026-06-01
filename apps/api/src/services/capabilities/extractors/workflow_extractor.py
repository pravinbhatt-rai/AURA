"""
Workflow Extractor — discovers agent execution flows from static code.

Detects:
  - LangGraph StateGraph node/edge chains
  - CrewAI Task chains
  - Sequential function call patterns
  - FastAPI route workflows
  - Explicit agent handoffs
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from .base import BaseExtractor, DetectedItem, Evidence, RepoAnalysis, SIGNAL_WEIGHTS


@dataclass
class WorkflowStep:
    name: str
    step_type: str   # agent | tool | model | decision | memory
    tool: str | None = None
    model: str | None = None
    next_steps: list[str] = field(default_factory=list)


class WorkflowExtractor(BaseExtractor):

    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        workflows: list[DetectedItem] = []

        for f in analysis.files:
            # ── LangGraph workflows ──────────────────────────────────────────
            lg_workflows = self._extract_langgraph_workflows(f.raw_text, f.path)
            workflows.extend(lg_workflows)

            # ── CrewAI task chains ───────────────────────────────────────────
            crew_workflows = self._extract_crewai_workflows(f.raw_text, f.path)
            workflows.extend(crew_workflows)

            # ── Sequential function chains ───────────────────────────────────
            chain_workflows = self._extract_function_chains(f, analysis)
            workflows.extend(chain_workflows)

        return workflows

    def _extract_langgraph_workflows(self, text: str, filepath: str) -> list[DetectedItem]:
        """Detect StateGraph.add_node() / .add_edge() patterns."""
        workflows = []

        # Find StateGraph instantiation
        graph_names = re.findall(r'(\w+)\s*=\s*StateGraph\s*\(', text)
        if not graph_names:
            return []

        for graph_name in graph_names:
            nodes = re.findall(
                rf'{re.escape(graph_name)}\.add_node\s*\(\s*["\']([^"\']+)["\']',
                text,
            )
            edges = re.findall(
                rf'{re.escape(graph_name)}\.add_edge\s*\(\s*["\']([^"\']+)["\']\s*,\s*["\']([^"\']+)["\']',
                text,
            )
            conditional = re.findall(
                rf'{re.escape(graph_name)}\.add_conditional_edges',
                text,
            )

            if not nodes:
                continue

            steps = [WorkflowStep(name=n, step_type="agent") for n in nodes]
            has_cycles = any(e[0] in {e2[1] for e2 in edges} for e in edges)
            workflow_type = "conditional" if conditional else ("loop" if has_cycles else "sequential")

            workflows.append(DetectedItem(
                name=graph_name,
                confidence=0.92,
                evidence=[Evidence(
                    signal_type="class",
                    signal_value="StateGraph",
                    source_file=filepath,
                    weight=SIGNAL_WEIGHTS["class"],
                )],
                extra={
                    "workflow_type": workflow_type,
                    "entry_point": filepath,
                    "steps": [{"name": s.name, "type": s.step_type} for s in steps],
                    "tools_used": [],
                    "models_used": [],
                    "agents_involved": nodes,
                    "has_cycles": has_cycles,
                },
            ))

        return workflows

    def _extract_crewai_workflows(self, text: str, filepath: str) -> list[DetectedItem]:
        """Detect CrewAI Crew(tasks=[...]) patterns."""
        workflows = []

        # Find Crew(...) instantiations
        crew_blocks = re.findall(
            r'Crew\s*\([^)]*tasks\s*=\s*\[([^\]]+)\]',
            text, re.DOTALL,
        )
        for i, block in enumerate(crew_blocks):
            task_names = re.findall(r'\b(\w+_task|\w+Task)\b', block)
            if not task_names:
                task_names = re.findall(r'\b(\w+)\b', block)[:8]

            workflows.append(DetectedItem(
                name=f"crew_workflow_{i+1}",
                confidence=0.85,
                evidence=[Evidence(
                    signal_type="class",
                    signal_value="Crew",
                    source_file=filepath,
                    weight=SIGNAL_WEIGHTS["class"],
                )],
                extra={
                    "workflow_type": "sequential",
                    "entry_point": filepath,
                    "steps": [{"name": t, "type": "task"} for t in task_names[:10]],
                    "agents_involved": task_names[:10],
                    "has_cycles": False,
                },
            ))

        return workflows

    def _extract_function_chains(self, f, analysis: RepoAnalysis) -> list[DetectedItem]:
        """
        Detect sequential agent function call patterns.
        Look for functions that call multiple agent-like sub-functions in sequence.
        """
        workflows = []

        # Find functions that call >= 3 other functions sequentially
        try:
            tree = ast.parse(f.raw_text)
        except SyntaxError:
            return []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("_"):
                continue

            calls = []
            for child in ast.walk(node):
                if isinstance(child, ast.Call):
                    if isinstance(child.func, ast.Name):
                        calls.append(child.func.id)
                    elif isinstance(child.func, ast.Attribute):
                        calls.append(child.func.attr)

            # Filter to agent-like calls
            agent_calls = [
                c for c in calls
                if any(kw in c.lower() for kw in (
                    "agent", "search", "analyze", "generate", "plan", "execute",
                    "summarize", "review", "fetch", "process"
                ))
            ]

            if len(set(agent_calls)) >= 2:
                steps = [{"name": c, "type": "function"} for c in list(dict.fromkeys(agent_calls))[:8]]
                workflows.append(DetectedItem(
                    name=f"{node.name}_workflow",
                    confidence=0.65,
                    evidence=[Evidence(
                        signal_type="function",
                        signal_value=node.name,
                        source_file=f.path,
                        weight=SIGNAL_WEIGHTS["function"],
                    )],
                    extra={
                        "workflow_type": "sequential",
                        "entry_point": f.path,
                        "steps": steps,
                        "has_cycles": False,
                    },
                ))

        return workflows
