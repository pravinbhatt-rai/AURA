"""
Repository Tree Indexer
-----------------------
Builds and maintains the hierarchical tree index from the repository knowledge graph.

Philosophy: Structure-first. The tree IS the primary navigation structure.
Every file, class, function, agent, and tool gets a node.
The tree answers "where is X?" without vector search.
"""
from __future__ import annotations

import hashlib
import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# Architecture role heuristics
ROLE_PATTERNS = {
    "entry_point": ["main", "__main__", "app", "server", "run", "start", "cli"],
    "core_logic":  ["service", "engine", "processor", "handler", "manager"],
    "utility":     ["util", "helper", "common", "shared", "base", "mixin"],
    "config":      ["config", "settings", "constants", "env", "conf"],
    "test":        ["test_", "_test", "spec", "fixture"],
    "model":       ["model", "schema", "entity", "dto"],
    "repository":  ["repository", "repo", "store", "dao"],
    "router":      ["router", "route", "endpoint", "view", "controller"],
}


def _classify_role(name: str, file_path: str | None) -> str:
    text = (name + " " + (file_path or "")).lower()
    for role, keywords in ROLE_PATTERNS.items():
        if any(kw in text for kw in keywords):
            return role
    return "general"


def _content_hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()[:64]


class RepositoryTreeIndexer:
    """
    Builds the repository tree from existing knowledge graph nodes.

    Input:  repository_graph_nodes (from Repository Intelligence Engine)
    Output: rr_tree_nodes + rr_tree_edges (structured hierarchy)

    Does NOT re-parse the repository — works from existing graph data.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def build_tree(self, repository_id: UUID) -> int:
        """
        Build the full tree for a repository.
        Returns count of nodes created.
        """
        from src.repositories.repository_repository import RepositoryRepository
        from src.repositories.reasoning_repository import ReasoningRepository

        repo_repo = RepositoryRepository(self.session)
        reason_repo = ReasoningRepository(self.session)

        # Clear existing tree for fresh rebuild
        await reason_repo.clear_tree(repository_id)

        repo = await repo_repo.get_by_id(repository_id)
        if not repo:
            raise ValueError(f"Repository {repository_id} not found")

        # Fetch all knowledge graph nodes
        all_nodes = await repo_repo.get_graph_nodes(repository_id)

        created = 0
        qualified_to_db_id: dict[str, UUID] = {}

        # Step 1: Create root node (the repository itself)
        root_node = await reason_repo.create_tree_node({
            "repository_id": str(repository_id),
            "parent_id": None,
            "node_type": "repository",
            "name": repo.name,
            "qualified_name": repo.name,
            "file_path": None,
            "depth": 0,
            "sibling_order": 0,
            "architecture_role": "root",
            "language": repo.primary_language,
            "attributes": {
                "framework": repo.detected_frameworks,
                "file_count": repo.file_count,
            },
        })
        qualified_to_db_id[repo.name] = root_node.id
        created += 1

        # Step 2: Map graph node types to tree node types
        type_map = {
            "file": "file",
            "class": "cls",
            "function": "function",
            "agent": "agent",
            "tool": "tool",
            "model": "model",
            "dependency": "module",
            "module": "module",
        }

        # Step 3: Create tree nodes from graph nodes
        for i, gnode in enumerate(all_nodes):
            node_type = type_map.get(gnode.node_type, "file")
            props = gnode.properties or {}

            qualified = gnode.label
            if props.get("path"):
                qualified = props["path"]
            elif props.get("qualified_name"):
                qualified = props["qualified_name"]

            file_path = props.get("file_path") or props.get("path")
            role = _classify_role(gnode.label, file_path)

            tree_node = await reason_repo.create_tree_node({
                "repository_id": str(repository_id),
                "parent_id": str(root_node.id),  # flat under root — edges add hierarchy
                "node_type": node_type,
                "name": gnode.label,
                "qualified_name": qualified,
                "file_path": file_path,
                "depth": 1,
                "sibling_order": i,
                "architecture_role": role,
                "language": repo.primary_language,
                "content_hash": _content_hash(qualified),
                "attributes": props,
                "is_entry_point": role == "entry_point",
            })
            qualified_to_db_id[qualified] = tree_node.id
            created += 1

        logger.info("Tree built", repository_id=str(repository_id), nodes=created)
        return created

    async def build_node_index(self, repository_id: UUID) -> int:
        """
        Build the PageIndex-style summaries for all tree nodes.
        Pure structural analysis — no LLM.
        Returns count of indexed nodes.
        """
        from src.repositories.reasoning_repository import ReasoningRepository

        reason_repo = ReasoningRepository(self.session)
        nodes = await reason_repo.get_tree_nodes(repository_id)

        indexed = 0
        for node in nodes:
            summary = self._summarize_node(node)
            await reason_repo.upsert_node_index(node.id, {
                "repository_id": str(repository_id),
                "summary": summary,
                "purpose": self._infer_purpose(node),
                "key_concepts": self._extract_concepts(node),
                "dependencies": [],
                "consumers": [],
                "complexity_score": self._estimate_complexity(node),
                "architecture_role": node.architecture_role or "general",
                "confidence_score": 0.7,
                "generation_method": "structural",
            })
            indexed += 1

        return indexed

    def _summarize_node(self, node) -> str:
        """Generate a structural summary from node metadata."""
        attrs = node.attributes or {}
        parts = []

        if node.node_type == "repository":
            frameworks = attrs.get("framework", [])
            parts.append(f"Repository with {attrs.get('file_count', 0)} files")
            if frameworks:
                parts.append(f"using {', '.join(frameworks)}")

        elif node.node_type == "agent":
            tools = attrs.get("tools", [])
            parts.append(f"AI agent: {node.name}")
            if tools:
                parts.append(f"with tools: {', '.join(tools[:3])}")

        elif node.node_type == "tool":
            parts.append(f"Tool: {node.name}")
            desc = attrs.get("description")
            if desc:
                parts.append(f"— {desc[:100]}")

        elif node.node_type == "cls":
            methods = attrs.get("method_count", 0)
            parts.append(f"Class {node.name}")
            if methods:
                parts.append(f"with {methods} methods")
            bases = attrs.get("base_classes", [])
            if bases:
                parts.append(f"extends {', '.join(bases[:2])}")

        elif node.node_type == "function":
            is_async = attrs.get("is_async", False)
            prefix = "Async function" if is_async else "Function"
            parts.append(f"{prefix} {node.name}")
            decorators = attrs.get("decorators", [])
            if decorators:
                parts.append(f"decorated with {', '.join(decorators[:2])}")

        elif node.node_type == "file":
            parts.append(f"File: {node.name}")
            role = node.architecture_role
            if role and role != "general":
                parts.append(f"({role})")

        else:
            parts.append(f"{node.node_type.title()}: {node.name}")

        return " ".join(parts) or node.name

    def _infer_purpose(self, node) -> str:
        role = node.architecture_role or "general"
        purposes = {
            "entry_point": "Application entry point — coordinates startup and main execution flow",
            "core_logic": "Core business logic — primary implementation of domain functionality",
            "utility": "Utility/helper — shared functionality used across multiple components",
            "config": "Configuration — settings, constants, and environment variables",
            "test": "Test code — validates correct behavior of other components",
            "model": "Data model — defines structure and schema for entities",
            "repository": "Data access — handles database queries and persistence",
            "router": "HTTP routing — defines API endpoints and request handling",
        }
        return purposes.get(role, "")

    def _extract_concepts(self, node) -> list[str]:
        """Extract key concepts from node name and attributes."""
        concepts = []
        text = (node.name + " " + node.qualified_name).lower()

        concept_keywords = {
            "authentication": ["auth", "login", "logout", "jwt", "token", "session"],
            "authorization": ["permission", "role", "access", "rbac", "policy"],
            "database": ["db", "database", "sql", "orm", "query", "migration"],
            "api": ["api", "rest", "endpoint", "route", "request", "response"],
            "cache": ["cache", "redis", "memcache", "ttl"],
            "background_jobs": ["celery", "task", "worker", "queue", "async"],
            "ai_agent": ["agent", "langgraph", "crewai", "llm", "openai", "anthropic"],
            "testing": ["test", "mock", "fixture", "assert"],
            "deployment": ["deploy", "docker", "kubernetes", "container"],
        }

        for concept, keywords in concept_keywords.items():
            if any(kw in text for kw in keywords):
                concepts.append(concept)

        return concepts[:5]

    def _estimate_complexity(self, node) -> float:
        attrs = node.attributes or {}
        score = 0.0

        method_count = attrs.get("method_count", 0)
        score += min(method_count * 0.3, 3.0)

        decorators = len(attrs.get("decorators", []))
        score += min(decorators * 0.5, 2.0)

        base_classes = len(attrs.get("base_classes", []))
        score += min(base_classes * 0.5, 2.0)

        return min(score, 10.0)
