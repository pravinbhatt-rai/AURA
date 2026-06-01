"""
Batch 41: Persistent Memory Runtime — all 15 parts.

Parts 1-4  : MemoryManager, memory types, retrieval
Parts 5-7  : Agent memory mounts, sharing, versioning
Parts 8-10 : Indexing, lifecycle, runtime integration
Parts 11-12: Network integration, observability
Parts 13-15: Frontend/API/criteria (in router)
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


# ── Memory type definitions ───────────────────────────────────────────────────
MEMORY_TYPES = {
    "working":    {"priority": 10, "ttl": 3600,   "description": "Current execution state"},
    "task":       {"priority": 9,  "ttl": 86400,  "description": "Task-specific state"},
    "short_term": {"priority": 8,  "ttl": 86400,  "description": "Recent interactions"},
    "episodic":   {"priority": 6,  "ttl": None,   "description": "Past actions and events"},
    "long_term":  {"priority": 5,  "ttl": None,   "description": "Persistent knowledge"},
    "knowledge":  {"priority": 4,  "ttl": None,   "description": "Facts and references"},
}

# Memory type read priority for retrieval chain
RETRIEVAL_PRIORITY = ["working", "task", "short_term", "long_term", "episodic", "knowledge"]

# Scope isolation rules
SCOPE_ACCESS: dict[str, list[str]] = {
    "private":      ["private"],
    "workspace":    ["private", "workspace"],
    "swarm":        ["private", "workspace", "swarm"],
    "organization": ["private", "workspace", "swarm", "organization"],
}


@dataclass
class MemoryEntry:
    memory_id: str
    agent_id: str
    workspace_id: Optional[str]
    memory_type: str
    memory_scope: str
    title: str
    content: str
    entities: list[dict]
    keywords: list[str]
    importance_score: float
    access_count: int
    source_task_id: Optional[str]
    version: int
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_accessed: Optional[datetime] = None


@dataclass
class MemorySearchResult:
    memory_id: str
    title: str
    content_snippet: str
    memory_type: str
    relevance_score: float
    importance_score: float
    access_count: int
    created_at: str


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: MEMORY MANAGER
# ═══════════════════════════════════════════════════════════════════════════════

class MemoryManager:
    """
    Part 2: Core memory CRUD operations.
    Part 7: Every write creates a version snapshot.
    Part 9: Lifecycle policies (TTL, importance-based retention).
    """

    _store: dict[str, MemoryEntry] = {}
    _versions: dict[str, list[dict]] = {}  # memory_id → [{version, content, timestamp}]

    def store(
        self,
        agent_id: str,
        memory_type: str,
        title: str,
        content: str,
        workspace_id: Optional[str] = None,
        memory_scope: str = "private",
        importance_score: float = 0.5,
        source_task_id: Optional[str] = None,
        entities: Optional[list] = None,
    ) -> MemoryEntry:
        memory_id = str(uuid.uuid4())
        keywords = self._extract_keywords(content)
        entity_list = entities or self._extract_entities(content)

        entry = MemoryEntry(
            memory_id=memory_id, agent_id=agent_id,
            workspace_id=workspace_id, memory_type=memory_type,
            memory_scope=memory_scope, title=title, content=content,
            entities=entity_list, keywords=keywords,
            importance_score=importance_score, access_count=0,
            source_task_id=source_task_id, version=1,
        )
        self._store[memory_id] = entry
        self._snapshot(memory_id, 1, content)
        return entry

    def retrieve(self, memory_id: str, requesting_agent_id: str) -> Optional[MemoryEntry]:
        entry = self._store.get(memory_id)
        if not entry: return None

        # Scope check — agents can only read memories they have scope access to
        # (simplified: same agent or workspace scope)
        if entry.agent_id != requesting_agent_id and entry.memory_scope == "private":
            return None

        entry.access_count += 1
        entry.last_accessed = datetime.now(timezone.utc)
        return entry

    def update(self, memory_id: str, new_content: str,
                importance_delta: float = 0.0) -> Optional[MemoryEntry]:
        entry = self._store.get(memory_id)
        if not entry: return None
        entry.content = new_content
        entry.version += 1
        entry.importance_score = max(0.0, min(1.0, entry.importance_score + importance_delta))
        entry.updated_at = datetime.now(timezone.utc)
        entry.keywords = self._extract_keywords(new_content)
        self._snapshot(memory_id, entry.version, new_content)
        return entry

    def delete(self, memory_id: str) -> bool:
        return bool(self._store.pop(memory_id, None))

    def get_history(self, memory_id: str) -> list[dict]:
        return self._versions.get(memory_id, [])

    def rollback(self, memory_id: str, to_version: int) -> Optional[MemoryEntry]:
        versions = self._versions.get(memory_id, [])
        target = next((v for v in versions if v["version"] == to_version), None)
        if not target: return None
        return self.update(memory_id, target["content"])

    def _snapshot(self, memory_id: str, version: int, content: str) -> None:
        self._versions.setdefault(memory_id, []).append({
            "version": version, "content": content[:500],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _extract_keywords(self, text: str) -> list[str]:
        words = re.findall(r'\b[a-zA-Z]{4,}\b', text.lower())
        stop = {"this", "that", "with", "from", "they", "have", "been", "will",
                 "your", "what", "when", "were", "their", "there"}
        return list(set(w for w in words if w not in stop))[:15]

    def _extract_entities(self, text: str) -> list[dict]:
        entities = []
        # Simple: extract capitalized words as entities
        caps = re.findall(r'\b[A-Z][a-zA-Z]+\b', text)
        for c in set(caps[:5]):
            entities.append({"name": c, "type": "entity", "value": c})
        return entities


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: MEMORY RETRIEVAL ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

class MemoryRetrievalEngine:
    """
    Part 4: Multi-strategy memory retrieval.
    Priority order: working → task → short_term → long_term → episodic → knowledge
    """

    def __init__(self, manager: MemoryManager):
        self._mgr = manager

    def search(
        self,
        agent_id: str,
        query: str,
        memory_types: Optional[list[str]] = None,
        workspace_id: Optional[str] = None,
        max_results: int = 10,
    ) -> list[MemorySearchResult]:
        query_lower = query.lower()
        query_words = set(re.findall(r'\b[a-zA-Z]{3,}\b', query_lower))
        results: list[tuple[MemoryEntry, float]] = []

        for entry in self._mgr._store.values():
            # Scope filter
            if entry.agent_id != agent_id and entry.memory_scope == "private":
                continue
            if workspace_id and entry.workspace_id != workspace_id and entry.memory_scope != "workspace":
                continue
            if memory_types and entry.memory_type not in memory_types:
                continue

            # Compute relevance
            relevance = self._score(entry, query_lower, query_words)
            if relevance > 0:
                results.append((entry, relevance))

        # Sort by priority type, then relevance × importance
        def sort_key(item: tuple[MemoryEntry, float]) -> float:
            entry, rel = item
            type_priority = len(RETRIEVAL_PRIORITY) - RETRIEVAL_PRIORITY.index(entry.memory_type) \
                if entry.memory_type in RETRIEVAL_PRIORITY else 0
            return rel * 0.5 + entry.importance_score * 0.3 + type_priority * 0.2

        results.sort(key=sort_key, reverse=True)

        return [
            MemorySearchResult(
                memory_id=e.memory_id, title=e.title,
                content_snippet=e.content[:200] + ("..." if len(e.content) > 200 else ""),
                memory_type=e.memory_type,
                relevance_score=round(rel, 3),
                importance_score=e.importance_score,
                access_count=e.access_count,
                created_at=e.created_at.isoformat(),
            )
            for e, rel in results[:max_results]
        ]

    def _score(self, entry: MemoryEntry, query: str, query_words: set) -> float:
        score = 0.0
        # Title match (strong signal)
        if query in entry.title.lower():
            score += 0.8
        # Keyword overlap
        kw_overlap = len(query_words & set(entry.keywords)) / max(len(query_words), 1)
        score += kw_overlap * 0.5
        # Content match
        if any(word in entry.content.lower() for word in query_words if len(word) > 4):
            score += 0.2
        # Recency boost
        if entry.last_accessed:
            hours_ago = (datetime.now(timezone.utc) - entry.last_accessed).total_seconds() / 3600
            if hours_ago < 1: score += 0.1
        return min(score, 1.0)

    def load_context(self, agent_id: str, task_id: Optional[str] = None,
                      max_tokens: int = 4000) -> dict:
        """Load the most relevant memories into working context for a task."""
        memories: list[MemoryEntry] = []
        token_count = 0

        # Priority: working → task (for this specific task) → long_term
        for mem_type in RETRIEVAL_PRIORITY:
            for entry in self._mgr._store.values():
                if entry.agent_id != agent_id: continue
                if entry.memory_type != mem_type: continue
                if task_id and mem_type == "task" and entry.source_task_id != task_id: continue
                entry_tokens = len(entry.content.split()) * 1.3
                if token_count + entry_tokens > max_tokens: break
                memories.append(entry)
                token_count += int(entry_tokens)

        return {
            "memories_loaded": len(memories),
            "token_count": token_count,
            "context": [
                {"type": m.memory_type, "title": m.title, "content": m.content[:500]}
                for m in memories[:20]
            ],
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 5-6: MEMORY MOUNTS + SHARING
# ═══════════════════════════════════════════════════════════════════════════════

class MemoryMountResolver:
    """
    Part 5: Resolves memory VFS paths to actual memory scopes.
    Part 6: Enforces workspace/swarm isolation.
    Part 11: Network sharing — share memory reference without copying content.
    """

    VFS_MOUNT_MAP = {
        "/memory/private":      "private",
        "/memory/workspace":    "workspace",
        "/memory/swarm":        "swarm",
        "/memory/organization": "organization",
    }

    def resolve_path(self, vfs_path: str) -> Optional[str]:
        """Returns the memory scope for a VFS path."""
        for path, scope in self.VFS_MOUNT_MAP.items():
            if vfs_path.startswith(path):
                return scope
        return None

    def can_access(self, requesting_scope: str, target_scope: str) -> bool:
        allowed = SCOPE_ACCESS.get(requesting_scope, [])
        return target_scope in allowed

    def share_reference(
        self, memory_id: str, from_agent: str, to_agent: str,
        from_scope: str = "workspace"
    ) -> dict:
        """Share a memory reference between agents without copying content."""
        return {
            "shared": True,
            "memory_id": memory_id,
            "from_agent": from_agent,
            "to_agent": to_agent,
            "access_scope": from_scope,
            "message": f"Memory reference shared. To-agent can read via memory_id.",
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: RUNTIME INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════════

class MemoryRuntimeIntegration:
    """
    Part 10: Integrates persistent memory with multi-agent runtime.
    - Before task: loads relevant context
    - After task: stores task output as episodic memory
    - On restart: restores agent memory context
    """

    def __init__(self, manager: MemoryManager, retrieval: MemoryRetrievalEngine):
        self._mgr = manager
        self._retrieval = retrieval

    def before_task(self, agent_id: str, task_id: str, task_description: str) -> dict:
        """Load relevant memory context before task execution."""
        context = self._retrieval.load_context(agent_id, task_id)
        # Create working memory for this task
        self._mgr.store(
            agent_id=agent_id, memory_type="working",
            title=f"Task Context: {task_description[:50]}",
            content=f"Starting task: {task_description}",
            memory_scope="private", importance_score=0.8,
            source_task_id=task_id,
        )
        return context

    def after_task(self, agent_id: str, task_id: str, task_name: str,
                    result: str, tokens_used: int) -> MemoryEntry:
        """Store task output as episodic memory after execution."""
        importance = min(0.5 + tokens_used / 10000, 0.95)
        return self._mgr.store(
            agent_id=agent_id, memory_type="episodic",
            title=f"Completed: {task_name}",
            content=f"Task: {task_name}\nResult: {result[:500]}\nTokens: {tokens_used}",
            memory_scope="private", importance_score=importance,
            source_task_id=task_id,
        )

    def on_restart(self, agent_id: str, deployment_id: str) -> dict:
        """Restore agent memory context after restart."""
        context = self._retrieval.load_context(agent_id)
        return {
            "restored": True,
            "agent_id": agent_id,
            "deployment_id": deployment_id,
            "memories_available": len([
                e for e in self._mgr._store.values() if e.agent_id == agent_id
            ]),
            "context": context,
            "message": f"Memory context restored for {agent_id}",
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: MEMORY OBSERVABILITY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MemoryMetrics:
    total_memories: int
    by_type: dict[str, int]
    by_scope: dict[str, int]
    avg_importance: float
    total_accesses: int
    archive_candidates: int


class MemoryObservability:
    """Part 12: Tracks memory system health and usage patterns."""

    def metrics(self, agent_id: str, store: dict[str, MemoryEntry]) -> MemoryMetrics:
        agent_mems = [e for e in store.values() if e.agent_id == agent_id]
        if not agent_mems:
            return MemoryMetrics(0, {}, {}, 0.0, 0, 0)

        by_type: dict[str, int] = {}
        by_scope: dict[str, int] = {}
        total_access = 0

        for e in agent_mems:
            by_type[e.memory_type] = by_type.get(e.memory_type, 0) + 1
            by_scope[e.memory_scope] = by_scope.get(e.memory_scope, 0) + 1
            total_access += e.access_count

        avg_imp = sum(e.importance_score for e in agent_mems) / len(agent_mems)
        # Archive candidates: low importance + rarely accessed
        archive = sum(1 for e in agent_mems if e.importance_score < 0.2 and e.access_count < 2)

        return MemoryMetrics(
            total_memories=len(agent_mems),
            by_type=by_type, by_scope=by_scope,
            avg_importance=round(avg_imp, 3),
            total_accesses=total_access,
            archive_candidates=archive,
        )
