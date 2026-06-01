"""
Framework Detector — analyses a cloned repository and determines
which agent framework(s) it uses, with confidence scores.
"""
from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class DetectionResult:
    framework: str
    confidence: float          # 0.0 – 1.0
    entrypoint: Optional[str]  # relative path to main file
    agent_class: Optional[str]
    detected_agents: list[str] = field(default_factory=list)
    detected_tools: list[str] = field(default_factory=list)
    detected_models: list[str] = field(default_factory=list)
    signals: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)


# ── Detection signals per framework ──────────────────────────────────────────

_FRAMEWORK_SIGNALS: dict[str, dict] = {
    "langgraph": {
        "packages": ["langgraph"],
        "imports": ["langgraph", "StateGraph", "CompiledStateGraph", "END", "START"],
        "config_files": ["langgraph.json"],
        "code_patterns": [r"StateGraph\s*\(", r"\.add_node\s*\(", r"\.add_edge\s*\(", r"\.compile\s*\("],
        "file_patterns": ["graph.py", "*_graph.py", "workflow.py"],
    },
    "crewai": {
        "packages": ["crewai"],
        "imports": ["crewai", "Crew", "Agent", "Task"],
        "config_files": ["crew.yaml", ".crewai"],
        "code_patterns": [r"Crew\s*\(", r"@agent\b", r"@task\b", r"kickoff\s*\("],
        "file_patterns": ["crew.py", "*_crew.py"],
    },
    "pydantic_ai": {
        "packages": ["pydantic-ai", "pydantic_ai"],
        "imports": ["pydantic_ai"],
        "config_files": [],
        "code_patterns": [r"Agent\s*\(", r"@agent\.tool", r"\.run_sync\s*\(", r"RunContext"],
        "file_patterns": [],
    },
    "openai_agents": {
        "packages": ["openai-agents", "agents"],
        "imports": ["agents", "openai_agents"],
        "config_files": [],
        "code_patterns": [r"Agent\s*\(.*model=", r"Runner\.run\s*\(", r"@agent\.tool", r"handoff\s*\("],
        "file_patterns": [],
    },
    "autogen": {
        "packages": ["pyautogen", "autogen"],
        "imports": ["autogen"],
        "config_files": ["OAI_CONFIG_LIST"],
        "code_patterns": [r"ConversableAgent\s*\(", r"AssistantAgent\s*\(", r"UserProxyAgent\s*\(", r"initiate_chat\s*\("],
        "file_patterns": [],
    },
    "llama_index": {
        "packages": ["llama-index", "llama_index"],
        "imports": ["llama_index", "llama-index"],
        "config_files": [],
        "code_patterns": [r"VectorStoreIndex\s*\(", r"QueryEngine", r"ReActAgent\s*\("],
        "file_patterns": [],
    },
    "fastapi": {
        "packages": ["fastapi"],
        "imports": ["fastapi"],
        "config_files": [],
        "code_patterns": [r"app\s*=\s*FastAPI\s*\(", r"@app\.post\s*\(", r"@app\.get\s*\("],
        "file_patterns": ["main.py", "app.py", "server.py"],
    },
    "cli": {
        "packages": ["click", "argparse", "typer"],
        "imports": ["click", "argparse", "typer"],
        "config_files": [],
        "code_patterns": [r"@click\.command", r"argparse\.ArgumentParser", r"@app\.command\b"],
        "file_patterns": ["cli.py", "main.py"],
    },
}


class FrameworkDetector:

    def detect(self, repo_path: str) -> DetectionResult:
        """
        Analyse repo_path and return the best-matching framework.
        Uses multi-signal scoring: package deps + imports + code patterns + config files.
        """
        repo = Path(repo_path)
        if not repo.exists():
            return DetectionResult(framework="custom", confidence=0.1, entrypoint=None, agent_class=None)

        requirements = self._read_requirements(repo)
        python_files = self._collect_python_files(repo, max_files=100)
        source_content = self._read_sources(python_files, max_chars=200_000)
        config_files = {p.name for p in repo.rglob("*") if p.is_file() and p.name in {
            "langgraph.json", "crew.yaml", ".crewai", "OAI_CONFIG_LIST", "agent.yaml"
        }}

        scores: dict[str, float] = {}

        for framework, signals in _FRAMEWORK_SIGNALS.items():
            score = 0.0

            # Package match (strong signal)
            for pkg in signals["packages"]:
                if any(pkg.lower() in r.lower() for r in requirements):
                    score += 3.0

            # Config file match (very strong)
            for cfg in signals["config_files"]:
                if cfg in config_files:
                    score += 4.0

            # Import match in source
            for imp in signals["imports"]:
                if imp in source_content:
                    score += 1.5

            # Code pattern match
            for pattern in signals["code_patterns"]:
                count = len(re.findall(pattern, source_content))
                score += min(count * 0.5, 2.0)

            scores[framework] = score

        if not any(s > 0 for s in scores.values()):
            return DetectionResult(
                framework="custom", confidence=0.3, entrypoint=self._find_entrypoint(repo),
                agent_class=None, signals=["no_framework_detected"],
            )

        best = max(scores, key=lambda k: scores[k])
        best_score = scores[best]
        total = sum(scores.values()) or 1.0
        confidence = min(best_score / total + (best_score / 10.0), 1.0)

        signals_found = []
        for s in _FRAMEWORK_SIGNALS[best]["imports"]:
            if s in source_content:
                signals_found.append(f"import:{s}")
        for cfg in _FRAMEWORK_SIGNALS[best]["config_files"]:
            if cfg in config_files:
                signals_found.append(f"config:{cfg}")

        entrypoint = self._find_framework_entrypoint(repo, best, python_files)
        agents = self._extract_agents(source_content, best)
        tools = self._extract_tools(source_content, best)
        models = self._extract_models(source_content)
        capabilities = self._detect_capabilities(source_content, best)

        logger.info(
            "Framework detected",
            framework=best,
            confidence=round(confidence, 2),
            entrypoint=entrypoint,
            scores={k: round(v, 1) for k, v in sorted(scores.items(), key=lambda x: -x[1])[:4]},
        )

        return DetectionResult(
            framework=best,
            confidence=round(confidence, 3),
            entrypoint=entrypoint,
            agent_class=None,
            detected_agents=agents,
            detected_tools=tools,
            detected_models=models,
            signals=signals_found,
            capabilities=capabilities,
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _read_requirements(self, repo: Path) -> list[str]:
        lines: list[str] = []
        for fname in ("requirements.txt", "requirements-dev.txt", "pyproject.toml", "setup.py", "setup.cfg"):
            f = repo / fname
            if f.exists():
                try:
                    lines.extend(f.read_text(encoding="utf-8", errors="ignore").splitlines())
                except Exception:
                    pass
        return lines

    def _collect_python_files(self, repo: Path, max_files: int = 100) -> list[Path]:
        py_files: list[Path] = []
        skip_dirs = {".venv", "venv", "node_modules", "__pycache__", ".git", "dist", "build"}
        for p in repo.rglob("*.py"):
            if any(part in skip_dirs for part in p.parts):
                continue
            py_files.append(p)
            if len(py_files) >= max_files:
                break
        return py_files

    def _read_sources(self, files: list[Path], max_chars: int = 200_000) -> str:
        parts: list[str] = []
        total = 0
        for f in files:
            try:
                text = f.read_text(encoding="utf-8", errors="ignore")
                parts.append(text)
                total += len(text)
                if total >= max_chars:
                    break
            except Exception:
                pass
        return "\n".join(parts)

    def _find_entrypoint(self, repo: Path) -> Optional[str]:
        for candidate in ("main.py", "agent.py", "agents.py", "run.py", "app.py", "cli.py"):
            if (repo / candidate).exists():
                return candidate
        for p in repo.rglob("*.py"):
            if p.name not in ("__init__.py", "setup.py", "conftest.py"):
                return str(p.relative_to(repo))
        return None

    def _find_framework_entrypoint(self, repo: Path, framework: str, py_files: list[Path]) -> Optional[str]:
        preferred = {
            "langgraph": ["graph.py", "workflow.py", "agent.py", "main.py"],
            "crewai": ["crew.py", "main.py", "agents.py"],
            "pydantic_ai": ["agent.py", "main.py"],
            "openai_agents": ["agent.py", "main.py", "agents.py"],
            "fastapi": ["main.py", "app.py", "server.py"],
        }
        for candidate in preferred.get(framework, []):
            for f in py_files:
                if f.name == candidate:
                    return str(f.relative_to(repo))
        return self._find_entrypoint(repo)

    def _extract_agents(self, source: str, framework: str) -> list[str]:
        agents: list[str] = []
        if framework == "langgraph":
            for m in re.finditer(r'StateGraph\s*\(\s*(\w+)\s*\)', source):
                agents.append(m.group(1))
        elif framework == "crewai":
            for m in re.finditer(r'Agent\s*\(\s*role\s*=\s*["\']([^"\']+)["\']', source):
                agents.append(m.group(1))
        elif framework == "openai_agents":
            for m in re.finditer(r'Agent\s*\(\s*name\s*=\s*["\']([^"\']+)["\']', source):
                agents.append(m.group(1))
        return list(dict.fromkeys(agents))[:20]

    def _extract_tools(self, source: str, framework: str) -> list[str]:
        tools: list[str] = []
        for m in re.finditer(r'@(?:agent\.)?tool\s*\n\s*(?:async\s+)?def\s+(\w+)', source):
            tools.append(m.group(1))
        for m in re.finditer(r'Tool\s*\(\s*name\s*=\s*["\']([^"\']+)["\']', source):
            tools.append(m.group(1))
        for m in re.finditer(r'StructuredTool\s*\.\s*from_function\s*\(\s*(?:func\s*=\s*)?(\w+)', source):
            tools.append(m.group(1))
        return list(dict.fromkeys(tools))[:30]

    def _extract_models(self, source: str) -> list[str]:
        models: list[str] = []
        model_patterns = [
            r'model\s*=\s*["\']([^"\']+)["\']',
            r'model_name\s*=\s*["\']([^"\']+)["\']',
            r'ChatOpenAI\s*\(\s*model[_name]*\s*=\s*["\']([^"\']+)["\']',
        ]
        known_providers = ("gpt-", "claude-", "gemini-", "llama", "mistral", "qwen", "deepseek", "o1", "o3")
        for pattern in model_patterns:
            for m in re.finditer(pattern, source):
                name = m.group(1)
                if any(name.lower().startswith(p) for p in known_providers):
                    models.append(name)
        return list(dict.fromkeys(models))[:10]

    def _detect_capabilities(self, source: str, framework: str) -> list[str]:
        caps: list[str] = []
        checks = {
            "streaming": [r"\.astream\b", r"astream_events\b", r"stream_events\b"],
            "tools": [r"@tool\b", r"Tool\s*\(", r"\.bind_tools\s*\("],
            "memory": [r"MemorySaver\b", r"InMemoryStore\b", r"checkpointer\b", r"\.memory\b"],
            "multi_agent": [r"Crew\s*\(", r"handoff\s*\(", r"Swarm\b", r"multi.agent"],
            "human_in_loop": [r"interrupt\b", r"HumanApproval\b", r"human_in_the_loop"],
            "structured_output": [r"BaseModel\b", r"TypedDict\b", r"output_type\s*="],
            "file_access": [r"open\s*\(", r"FileSystemTool\b", r"read_file\b"],
            "web_access": [r"TavilySearch\b", r"DuckDuckGo\b", r"WebSearch\b", r"requests\.get\b"],
        }
        for cap, patterns in checks.items():
            if any(re.search(p, source) for p in patterns):
                caps.append(cap)
        return caps
