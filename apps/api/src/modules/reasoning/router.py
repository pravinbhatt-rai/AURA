from __future__ import annotations

import time
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.reasoning.schemas import (
    AgentPackageResponse,
    AgentPackageSchema,
    ArchitectureMetricsResponse,
    GraphViewResponse,
    MemoryEntry,
    MemoryResponse,
    ReasonRequest,
    ReasonResponse,
    SkillResponse,
    SnapshotResponse,
    TreeNodeDetail,
    TreeNodeResponse,
)
from src.modules.users.models import User
from src.repositories.reasoning_repository import ReasoningRepository

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/reason", tags=["Reasoning"])


# ─── Reasoning Query ──────────────────────────────────────────────────────────


@router.post(
    "/query",
    response_model=ReasonResponse,
    summary="Reason over a repository using tree + index navigation",
)
async def reason_query(
    body: ReasonRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ReasonResponse:
    t0 = time.monotonic()
    repo = ReasoningRepository(session)

    # Classify intent
    q = body.question.lower()
    if any(kw in q for kw in ["find", "where", "locate", "which file"]):
        intent = "find"
    elif any(kw in q for kw in ["explain", "what", "how does", "describe"]):
        intent = "explain"
    elif any(kw in q for kw in ["diagnose", "error", "bug", "issue", "problem"]):
        intent = "diagnose"
    elif any(kw in q for kw in ["optim", "improve", "refactor", "speed up"]):
        intent = "optimize"
    elif any(kw in q for kw in ["compar", "differ", "vs", "versus"]):
        intent = "compare"
    else:
        intent = "explain"

    # Extract concepts from question (simple word extraction)
    stopwords = {"the", "a", "an", "of", "in", "for", "is", "are", "what", "how",
                 "where", "which", "does", "do", "find", "explain", "show", "me"}
    concepts = [w for w in q.split() if len(w) > 3 and w not in stopwords][:5]

    evidence: list[dict] = []
    answer = ""
    confidence = 0.5

    if concepts:
        index_entries = await repo.search_node_index(
            body.repository_id, concepts, limit=body.max_depth * 3
        )
        for entry in index_entries:
            node = await repo.get_tree_node_by_id(entry.tree_node_id)
            if node:
                evidence.append({
                    "node_id": str(entry.tree_node_id),
                    "qualified_name": node.qualified_name,
                    "relevance_score": entry.confidence_score,
                    "snippet": entry.summary[:200],
                })

    if evidence:
        top = evidence[0]
        answer = (
            f"Based on repository structure analysis (intent: {intent}), "
            f"the most relevant node is '{top['qualified_name']}'. "
            f"{top['snippet']}"
        )
        confidence = top["relevance_score"]
    else:
        nodes = await repo.get_tree_nodes(body.repository_id, depth_max=1)
        if nodes:
            answer = (
                f"Repository has {len(nodes)} top-level nodes. "
                f"No specific match found for '{body.question}'. "
                f"Try refining your question with specific component names."
            )
        else:
            answer = "No tree index found for this repository. Run a tree analysis first."

    latency_ms = (time.monotonic() - t0) * 1000

    try:
        from src.repositories.repository_repository import RepositoryRepository
        repo_exists = await RepositoryRepository(session).get_by_id(body.repository_id)
        if repo_exists:
            await repo.log_reasoning_session({
                "repository_id": body.repository_id,
                "question": body.question,
                "intent": intent,
                "answer": answer,
                "evidence": evidence,
                "traversal_path": [e["node_id"] for e in evidence],
                "confidence": confidence,
                "latency_ms": latency_ms,
            })
    except Exception as exc:
        logger.warning("Session log skipped", error=str(exc))
        try:
            await session.rollback()
        except Exception:
            pass

    return ReasonResponse(
        question=body.question,
        intent=intent,
        answer=answer,
        evidence=evidence,
        confidence=confidence,
        latency_ms=round(latency_ms, 2),
    )


# ─── Tree ─────────────────────────────────────────────────────────────────────


@router.get(
    "/tree/{repository_id}",
    response_model=list[TreeNodeResponse],
    summary="Get repository tree structure",
)
async def get_tree(
    repository_id: uuid.UUID,
    node_type: Optional[str] = Query(None),
    depth_max: int = Query(default=3, ge=0, le=20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[TreeNodeResponse]:
    repo = ReasoningRepository(session)
    nodes = await repo.get_tree_nodes(
        repository_id, node_type=node_type, depth_max=depth_max
    )
    return [TreeNodeResponse.model_validate(n) for n in nodes]


@router.get(
    "/tree/{repository_id}/node/{qualified_name:path}",
    response_model=TreeNodeDetail,
    summary="Get detail view of a specific node with children and summary",
)
async def get_tree_node(
    repository_id: uuid.UUID,
    qualified_name: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> TreeNodeDetail:
    repo = ReasoningRepository(session)
    node = await repo.get_node_by_qualified_name(repository_id, qualified_name)
    if node is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Node '{qualified_name}' not found in repository",
        )
    children = await repo.get_children(node.id)
    node_index = await repo.get_node_index(node.id)

    detail = TreeNodeDetail.model_validate(node)
    detail.children = [TreeNodeResponse.model_validate(c) for c in children]
    if node_index:
        from src.modules.reasoning.schemas import NodeIndexSummary
        detail.node_index = NodeIndexSummary.model_validate(node_index)
    return detail


# ─── Memory ───────────────────────────────────────────────────────────────────


@router.get(
    "/memory/{repository_id}",
    response_model=list[MemoryResponse],
    summary="Get persistent memory for a repository",
)
async def get_memory(
    repository_id: uuid.UUID,
    layer: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[MemoryResponse]:
    repo = ReasoningRepository(session)
    entries = await repo.get_memory(repository_id, layer=layer)
    return [MemoryResponse.model_validate(e) for e in entries]


@router.post(
    "/memory/{repository_id}",
    response_model=MemoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add or update a memory entry",
)
async def upsert_memory(
    repository_id: uuid.UUID,
    body: MemoryEntry,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MemoryResponse:
    repo = ReasoningRepository(session)
    entry = await repo.upsert_memory(
        repository_id,
        body.layer,
        body.key,
        {
            "content": body.content,
            "source": body.source,
            "importance": body.importance,
        },
    )
    return MemoryResponse.model_validate(entry)


# ─── Graph ────────────────────────────────────────────────────────────────────


@router.get(
    "/graph/{repository_id}",
    response_model=GraphViewResponse,
    summary="Get pre-computed graph view for Obsidian-style visualization",
)
async def get_graph(
    repository_id: uuid.UUID,
    view_type: str = Query(default="full"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> GraphViewResponse:
    repo = ReasoningRepository(session)
    view = await repo.get_graph_view(repository_id, view_type)
    if view is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Graph view '{view_type}' not found for repository",
        )
    return GraphViewResponse.model_validate(view)


# ─── Architecture ─────────────────────────────────────────────────────────────


@router.get(
    "/architecture/{repository_id}",
    response_model=ArchitectureMetricsResponse,
    summary="Get computed architecture metrics",
)
async def get_architecture_metrics(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ArchitectureMetricsResponse:
    repo = ReasoningRepository(session)
    metrics = await repo.get_architecture_metrics(repository_id)
    if metrics is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Architecture metrics not found for repository",
        )
    return ArchitectureMetricsResponse.model_validate(metrics)


# ─── Skills ───────────────────────────────────────────────────────────────────


@router.get(
    "/skills",
    response_model=list[SkillResponse],
    summary="List reusable skills from the skill library",
)
async def list_skills(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[SkillResponse]:
    repo = ReasoningRepository(session)
    skills = await repo.get_skills(category=category)
    result = []
    for skill in skills:
        versions = await repo.get_skill_versions(skill.id)
        sr = SkillResponse.model_validate(skill)
        sr.version_count = len(versions)
        result.append(sr)
    return result


# ─── Snapshots ────────────────────────────────────────────────────────────────


@router.get(
    "/snapshots/{repository_id}",
    response_model=list[SnapshotResponse],
    summary="List snapshots for a repository",
)
async def list_snapshots(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[SnapshotResponse]:
    repo = ReasoningRepository(session)
    snapshots = await repo.list_snapshots(repository_id)
    return [SnapshotResponse.model_validate(s) for s in snapshots]


@router.post(
    "/snapshots/{repository_id}",
    status_code=status.HTTP_201_CREATED,
    summary="Take a manual snapshot of repository state",
)
async def take_snapshot(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    repo = ReasoningRepository(session)
    snapshot = await repo.create_snapshot(
        repository_id,
        snapshot_type="manual",
        state={"triggered_by": str(current_user.id)},
        notes=f"Manual snapshot by user {current_user.id}",
    )
    return {"id": str(snapshot.id), "taken_at": snapshot.taken_at.isoformat()}


# ─── Agent Packages ───────────────────────────────────────────────────────────


@router.post(
    "/packages/validate",
    summary="Validate an agent.yaml manifest",
)
async def validate_package(
    body: AgentPackageSchema,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    errors: list[str] = []

    if not body.name:
        errors.append("name is required")
    if not body.version:
        errors.append("version is required")
    if "python" not in body.runtime:
        errors.append("runtime.python is required")

    valid_permissions = {"internet", "memory", "filesystem", "tools", "models"}
    for perm in body.permissions:
        if perm not in valid_permissions:
            errors.append(f"unknown permission: '{perm}'")

    return {"valid": len(errors) == 0, "errors": errors}


@router.get(
    "/packages",
    response_model=list[AgentPackageResponse],
    summary="List registered agent packages",
)
async def list_packages(
    project_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[AgentPackageResponse]:
    repo = ReasoningRepository(session)
    packages = await repo.get_packages(project_id=project_id)
    return [AgentPackageResponse.model_validate(p) for p in packages]
