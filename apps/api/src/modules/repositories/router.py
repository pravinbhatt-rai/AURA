from __future__ import annotations

import hashlib
import hmac
import re
import uuid
from collections import defaultdict
from typing import Any, Optional

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.core.exceptions.base import ForbiddenError, NotFoundError, RateLimitError, ValidationError
from src.modules.projects.models import ProjectRole
from src.modules.repositories.models import IngestionStatus
from src.modules.repositories.schemas import (
    AgentInfo,
    ArchitectureResponse,
    GraphStats,
    IngestionStatusResponse,
    ModelInfo,
    PromptInfo,
    RepositoryImportRequest,
    RepositoryListItem,
    RepositoryQueryRequest,
    RepositoryQueryResponse,
    RepositoryResponse,
    SummaryResponse,
    ToolInfo,
)
from src.modules.users.models import User
from src.repositories.project_repository import ProjectRepository
from src.repositories.repository_repository import RepositoryRepository
from src.utils.pagination import PaginatedResponse, PaginationParams, paginate
from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/repositories", tags=["Repositories"])

# Rate limiting state (in production, use Redis-backed limiter)
_query_rate_limit: dict[str, list[float]] = defaultdict(list)
_QUERY_RATE_LIMIT_PER_MINUTE = 20


# ─── Helpers ──────────────────────────────────────────────────────────────────


async def _resolve_repository(
    repository_id: uuid.UUID,
    current_user: User,
    session: AsyncSession,
    require_ready: bool = False,
) -> Any:
    """
    Load a repository and verify the current user has access via project membership.
    Returns the repository ORM object.
    Raises NotFoundError or ForbiddenError as appropriate.
    """
    repo_repo = RepositoryRepository(session)
    repo = await repo_repo.get_by_id(repository_id)
    if repo is None:
        raise NotFoundError("Repository", repository_id)

    # Verify project membership
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(repo.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(
            message="You do not have access to this repository"
        )

    if require_ready and repo.ingestion_status != IngestionStatus.ready:
        raise ValidationError(
            message=(
                f"Repository is not ready for queries. "
                f"Current status: {repo.ingestion_status.value}"
            )
        )

    return repo


async def _check_owner_or_admin(
    repo: Any,
    current_user: User,
    session: AsyncSession,
) -> None:
    """Raise ForbiddenError if user is not OWNER or ADMIN of the repository's project."""
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(repo.project_id, current_user.id)
    if role not in (ProjectRole.OWNER, ProjectRole.ADMIN):
        raise ForbiddenError(
            message="This action requires OWNER or ADMIN role"
        )


def _parse_github_url(url: str) -> tuple[str, str]:
    """Parse owner and repo name from a GitHub URL."""
    match = re.match(
        r"^https://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/?$",
        url,
    )
    if not match:
        raise ValidationError(message=f"Cannot parse GitHub URL: {url}")
    return match.group(1), match.group(2)


def _simple_rate_check(user_id: uuid.UUID) -> None:
    """Simple in-memory rate limiter (20 requests/minute per user)."""
    import time

    now = time.monotonic()
    key = str(user_id)
    window = 60.0
    _query_rate_limit[key] = [
        ts for ts in _query_rate_limit[key] if now - ts < window
    ]
    if len(_query_rate_limit[key]) >= _QUERY_RATE_LIMIT_PER_MINUTE:
        raise RateLimitError(
            message="Query rate limit exceeded. Maximum 20 queries per minute.",
            retry_after=60,
        )
    _query_rate_limit[key].append(now)


# ─── Endpoints ────────────────────────────────────────────────────────────────


@router.post(
    "/import",
    response_model=RepositoryResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Import a GitHub repository",
    description=(
        "Import a GitHub repository into the platform. "
        "The repository will be cloned, scanned, and indexed asynchronously. "
        "Returns 202 Accepted immediately; poll /status for progress."
    ),
)
async def import_repository(
    data: RepositoryImportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RepositoryResponse:
    # Verify the user is a member of the target project
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(data.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You are not a member of this project")
    if role == ProjectRole.VIEWER:
        raise ForbiddenError(
            message="VIEWER role cannot import repositories. "
            "Requires MEMBER, ADMIN, or OWNER."
        )

    # Parse owner/repo from URL
    github_owner, github_repo = _parse_github_url(data.github_url)
    repo_name = github_repo

    repo_repository = RepositoryRepository(session)

    # Check for duplicate within the same project
    existing = await repo_repository.get_by_github_url(data.github_url)
    if existing is not None and str(existing.project_id) == str(data.project_id):
        raise ValidationError(
            message=f"Repository '{data.github_url}' is already imported into this project"
        )

    # Create the repository record
    branch = data.branch or "main"
    repo = await repo_repository.create(
        {
            "project_id": data.project_id,
            "name": repo_name,
            "github_url": data.github_url,
            "github_owner": github_owner,
            "github_repo": github_repo,
            "github_default_branch": branch,
            "ingestion_status": IngestionStatus.pending,
        }
    )

    # Enqueue the ingestion pipeline (Celery with BackgroundTasks fallback)
    celery_queued = False
    try:
        celery_app.send_task(
            "repository.pipeline.full",
            kwargs={"repository_id": str(repo.id)},
            queue="repository_processing",
        )
        celery_queued = True
    except Exception as exc:
        logger.warning(
            "Celery unavailable — falling back to BackgroundTasks for ingestion",
            repository_id=str(repo.id),
            error=str(exc),
        )

    if not celery_queued:
        async def _run_ingestion(repo_id: str) -> None:
            from src.core.database.session import AsyncSessionFactory
            from src.services.intelligence.ingestion_service import IngestionService
            async with AsyncSessionFactory() as bg_session:
                try:
                    await IngestionService(bg_session).ingest(uuid.UUID(repo_id))
                except Exception as e:
                    logger.error("BackgroundTasks ingestion failed", repo_id=repo_id, error=str(e))

        background_tasks.add_task(_run_ingestion, str(repo.id))

    logger.info(
        "Repository import initiated",
        repository_id=str(repo.id),
        github_url=data.github_url,
        user_id=str(current_user.id),
    )

    return RepositoryResponse.model_validate(repo)


@router.get(
    "",
    response_model=PaginatedResponse[RepositoryListItem],
    status_code=status.HTTP_200_OK,
    summary="List repositories",
    description="List repositories for a project. Requires project membership.",
)
async def list_repositories(
    project_id: uuid.UUID = Query(..., description="Filter by project ID"),
    ingestion_status: Optional[IngestionStatus] = Query(
        default=None,
        description="Filter by ingestion status",
    ),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[RepositoryListItem]:
    # Verify membership
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You are not a member of this project")

    repo_repository = RepositoryRepository(session)
    repos, total = await repo_repository.get_by_project(
        project_id=project_id,
        status=ingestion_status,
        skip=pagination.skip,
        limit=pagination.limit,
    )

    items = [RepositoryListItem.model_validate(r) for r in repos]
    return paginate(items, total, pagination)


@router.get(
    "/{repository_id}",
    response_model=RepositoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get repository details",
    description="Get full details of a repository. Requires project membership.",
)
async def get_repository(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RepositoryResponse:
    repo = await _resolve_repository(repository_id, current_user, session)
    return RepositoryResponse.model_validate(repo)


@router.get(
    "/{repository_id}/status",
    response_model=IngestionStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get ingestion status",
    description="Poll ingestion progress for a repository.",
)
async def get_ingestion_status(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> IngestionStatusResponse:
    repo = await _resolve_repository(repository_id, current_user, session)

    repo_repository = RepositoryRepository(session)
    files_total = await repo_repository.count_files(repository_id)
    embeddings_created = await repo_repository.count_embeddings(repository_id)

    # Derive progress percentage from status
    status_progress = {
        IngestionStatus.pending: 0,
        IngestionStatus.cloning: 10,
        IngestionStatus.scanning: 25,
        IngestionStatus.parsing: 45,
        IngestionStatus.embedding: 65,
        IngestionStatus.graph_building: 80,
        IngestionStatus.summarizing: 90,
        IngestionStatus.ready: 100,
        IngestionStatus.failed: 0,
    }
    progress = status_progress.get(repo.ingestion_status, 0)

    return IngestionStatusResponse(
        repository_id=repo.id,
        status=repo.ingestion_status,
        progress_percent=progress,
        current_step=repo.ingestion_status.value,
        files_total=files_total,
        files_scanned=files_total if repo.ingestion_status == IngestionStatus.ready else 0,
        embeddings_total=embeddings_created,
        embeddings_created=embeddings_created,
        error=repo.ingestion_error,
    )


@router.get(
    "/{repository_id}/summary",
    response_model=list[SummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List repository summaries",
    description="Get all generated summaries for a repository.",
)
async def list_summaries(
    repository_id: uuid.UUID,
    summary_type: Optional[str] = Query(
        default=None,
        description="Filter by summary type: architecture, agent, service, module, dependencies",
    ),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[SummaryResponse]:
    await _resolve_repository(repository_id, current_user, session)

    repo_repository = RepositoryRepository(session)
    summaries = await repo_repository.get_summaries(
        repo_id=repository_id,
        summary_type=summary_type,
    )
    return [SummaryResponse.model_validate(s) for s in summaries]


@router.get(
    "/{repository_id}/architecture",
    response_model=ArchitectureResponse,
    status_code=status.HTTP_200_OK,
    summary="Get architecture overview",
    description=(
        "Get a high-level architecture overview including detected agents, "
        "models, tools, prompts, and graph statistics."
    ),
)
async def get_architecture(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ArchitectureResponse:
    repo = await _resolve_repository(repository_id, current_user, session)
    repo_repository = RepositoryRepository(session)

    # Load all entities in parallel queries
    model_usages = await repo_repository.get_models(repository_id)
    tools = await repo_repository.get_tools(repository_id)
    prompts_raw = await repo_repository.get_prompts(repository_id, skip=0, limit=20)
    graph_nodes = await repo_repository.get_graph_nodes(repository_id)
    graph_edges = await repo_repository.get_graph_edges(repository_id)

    # Build model info (aggregate by model_identifier)
    model_map: dict[str, ModelInfo] = {}
    for mu in model_usages:
        key = mu.model_identifier
        if key not in model_map:
            model_map[key] = ModelInfo(
                model_identifier=mu.model_identifier,
                provider=mu.provider,
                context_window=mu.context_window,
                usage_count=0,
                files_using=[],
            )
        model_map[key].usage_count += mu.usage_count

    models_info = list(model_map.values())

    # Build tool info
    tools_info = [
        ToolInfo(
            id=t.id,
            name=t.name,
            tool_type=t.tool_type,
            description=t.description,
            parameters_count=len(t.parameters) if t.parameters else 0,
            framework=t.framework,
            file_path=t.implementation_file,
        )
        for t in tools
    ]

    # Build prompt info (preview only)
    prompts_info = [
        PromptInfo(
            id=p.id,
            name=p.name,
            prompt_type=p.prompt_type,
            content_preview=p.content[:200],
            model_used=p.model_used,
        )
        for p in prompts_raw
    ]

    # Build agent info from findings tagged as agent_detected
    findings = await repo_repository.get_findings(
        repository_id, finding_type="agent_detected"
    )
    agents_info: list[AgentInfo] = []
    for finding in findings:
        meta = finding.metadata or {}
        agents_info.append(
            AgentInfo(
                name=finding.title,
                agent_type=meta.get("agent_type"),
                framework=meta.get("framework"),
                tools=meta.get("tools", []),
                models=meta.get("models", []),
                prompts_count=meta.get("prompts_count", 0),
            )
        )

    # Graph stats
    node_type_counts: dict[str, int] = defaultdict(int)
    for node in graph_nodes:
        node_type_counts[node.node_type] += 1

    graph_stats = GraphStats(
        nodes=len(graph_nodes),
        edges=len(graph_edges),
        node_types=dict(node_type_counts),
    )

    return ArchitectureResponse(
        repository_id=repo.id,
        summary=repo.architecture_summary,
        agents=agents_info,
        models=models_info,
        tools=tools_info,
        prompts=prompts_info,
        graph_stats=graph_stats,
    )


@router.get(
    "/{repository_id}/graph",
    response_model=dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Get code graph",
    description="Get the repository code graph (nodes and edges). Limited to 500 nodes.",
)
async def get_graph(
    repository_id: uuid.UUID,
    node_type: Optional[str] = Query(
        default=None,
        description="Filter nodes by type",
    ),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _resolve_repository(repository_id, current_user, session)
    repo_repository = RepositoryRepository(session)

    nodes = await repo_repository.get_graph_nodes(
        repository_id, node_type=node_type, limit=500
    )
    # Only include edges where both endpoints are in the visible node set
    node_ids = {n.node_id for n in nodes}
    all_edges = await repo_repository.get_graph_edges(repository_id)
    filtered_edges = [
        e
        for e in all_edges
        if e.source_node_id in node_ids and e.target_node_id in node_ids
    ]

    return {
        "repository_id": str(repository_id),
        "nodes": [
            {
                "id": n.node_id,
                "type": n.node_type,
                "label": n.label,
                "properties": n.properties,
            }
            for n in nodes
        ],
        "edges": [
            {
                "source": e.source_node_id,
                "target": e.target_node_id,
                "type": e.edge_type,
                "properties": e.properties,
            }
            for e in filtered_edges
        ],
        "total_nodes": len(nodes),
        "total_edges": len(filtered_edges),
    }


@router.post(
    "/{repository_id}/query",
    response_model=RepositoryQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Query repository knowledge base",
    description=(
        "Ask a natural language question against the indexed repository. "
        "Repository must be in 'ready' status. Rate limited to 20 requests/minute."
    ),
)
async def query_repository(
    repository_id: uuid.UUID,
    data: RepositoryQueryRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RepositoryQueryResponse:
    # Rate limit check
    _simple_rate_check(current_user.id)

    repo = await _resolve_repository(
        repository_id, current_user, session, require_ready=True
    )

    # In a full implementation, this delegates to the vector search service.
    # We return a structured empty result here so the router is fully wired.
    logger.info(
        "Repository query",
        repository_id=str(repository_id),
        query=data.query[:100],
        user_id=str(current_user.id),
    )

    # Placeholder: real implementation calls QdrantSearchService
    return RepositoryQueryResponse(
        query=data.query,
        repository_id=repository_id,
        results=[],
    )


@router.post(
    "/{repository_id}/reindex",
    response_model=dict[str, str],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger repository reindex",
    description="Force a full re-scan and re-indexing of the repository. Requires OWNER or ADMIN role.",
)
async def reindex_repository(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    repo = await _resolve_repository(repository_id, current_user, session)
    await _check_owner_or_admin(repo, current_user, session)

    repo_repository = RepositoryRepository(session)
    await repo_repository.update_status(
        id=repo.id,
        status=IngestionStatus.pending,
    )

    try:
        celery_app.send_task(
            "repository.pipeline.full",
            kwargs={"repository_id": str(repo.id)},
            queue="repository_processing",
        )
    except Exception as exc:
        logger.warning(
            "Failed to enqueue reindex task",
            repository_id=str(repo.id),
            error=str(exc),
        )

    logger.info(
        "Reindex queued",
        repository_id=str(repository_id),
        user_id=str(current_user.id),
    )
    return {"message": "Reindex queued"}


@router.get(
    "/{repository_id}/agents",
    response_model=list[AgentInfo],
    status_code=status.HTTP_200_OK,
    summary="List detected agents",
    description="List all AI agents detected within the repository.",
)
async def list_agents(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[AgentInfo]:
    await _resolve_repository(repository_id, current_user, session)
    repo_repository = RepositoryRepository(session)

    findings = await repo_repository.get_findings(
        repository_id, finding_type="agent_detected"
    )
    agents: list[AgentInfo] = []
    for finding in findings:
        meta = finding.metadata or {}
        agents.append(
            AgentInfo(
                name=finding.title,
                agent_type=meta.get("agent_type"),
                framework=meta.get("framework"),
                tools=meta.get("tools", []),
                models=meta.get("models", []),
                prompts_count=meta.get("prompts_count", 0),
            )
        )
    return agents


@router.get(
    "/{repository_id}/prompts",
    response_model=PaginatedResponse[PromptInfo],
    status_code=status.HTTP_200_OK,
    summary="List extracted prompts",
    description="List all prompts extracted from the repository.",
)
async def list_prompts(
    repository_id: uuid.UUID,
    prompt_type: Optional[str] = Query(
        default=None,
        description="Filter by prompt type: system, user, tool, template, few_shot, unknown",
    ),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[PromptInfo]:
    await _resolve_repository(repository_id, current_user, session)
    repo_repository = RepositoryRepository(session)

    prompts, total = await repo_repository.get_prompts_paginated(
        repo_id=repository_id,
        prompt_type=prompt_type,
        skip=pagination.skip,
        limit=pagination.limit,
    )

    items = [
        PromptInfo(
            id=p.id,
            name=p.name,
            prompt_type=p.prompt_type,
            content_preview=p.content[:200],
            model_used=p.model_used,
        )
        for p in prompts
    ]
    return paginate(items, total, pagination)


@router.get(
    "/{repository_id}/tools",
    response_model=list[ToolInfo],
    status_code=status.HTTP_200_OK,
    summary="List detected tools",
    description="List all tools defined or registered in the repository.",
)
async def list_tools(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ToolInfo]:
    await _resolve_repository(repository_id, current_user, session)
    repo_repository = RepositoryRepository(session)

    tools = await repo_repository.get_tools(repository_id)
    return [
        ToolInfo(
            id=t.id,
            name=t.name,
            tool_type=t.tool_type,
            description=t.description,
            parameters_count=len(t.parameters) if t.parameters else 0,
            framework=t.framework,
            file_path=t.implementation_file,
        )
        for t in tools
    ]


@router.get(
    "/{repository_id}/models",
    response_model=list[ModelInfo],
    status_code=status.HTTP_200_OK,
    summary="List AI model usages",
    description="List all AI models referenced in the repository, aggregated by model identifier.",
)
async def list_models(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ModelInfo]:
    await _resolve_repository(repository_id, current_user, session)
    repo_repository = RepositoryRepository(session)

    model_usages = await repo_repository.get_models(repository_id)

    # Aggregate by model_identifier
    model_map: dict[str, ModelInfo] = {}
    for mu in model_usages:
        key = mu.model_identifier
        if key not in model_map:
            model_map[key] = ModelInfo(
                model_identifier=mu.model_identifier,
                provider=mu.provider,
                context_window=mu.context_window,
                usage_count=0,
                files_using=[],
            )
        model_map[key].usage_count += mu.usage_count

    return list(model_map.values())


@router.delete(
    "/{repository_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a repository",
    description=(
        "Soft-delete (archive) a repository. "
        "Vectors are cleaned up asynchronously. Requires OWNER or ADMIN role."
    ),
)
async def delete_repository(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    repo = await _resolve_repository(repository_id, current_user, session)
    await _check_owner_or_admin(repo, current_user, session)

    repo_repository = RepositoryRepository(session)
    await repo_repository.update_status(
        id=repo.id,
        status=IngestionStatus.failed,  # mark as archived via dedicated status
    )
    # Use archived ingestion status via a separate field-level update
    await repo_repository.archive(repo.id)

    # Enqueue async vector cleanup
    try:
        celery_app.send_task(
            "repository.cleanup",
            kwargs={"repository_id": str(repo.id)},
            queue="repository_processing",
        )
    except Exception as exc:
        logger.warning(
            "Failed to enqueue vector cleanup task",
            repository_id=str(repo.id),
            error=str(exc),
        )

    logger.info(
        "Repository archived",
        repository_id=str(repository_id),
        user_id=str(current_user.id),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ─── GitHub Webhooks ──────────────────────────────────────────────────────────

webhook_router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@webhook_router.post(
    "/github",
    response_model=dict[str, str],
    status_code=status.HTTP_200_OK,
    summary="GitHub webhook receiver",
    description=(
        "Receive GitHub webhook events. "
        "Verifies X-Hub-Signature-256. "
        "Handles push events (incremental reindex) and installation events."
    ),
)
async def github_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(default=None, alias="X-Hub-Signature-256"),
    x_github_event: Optional[str] = Header(default=None, alias="X-GitHub-Event"),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    from src.core.config import get_settings

    settings = get_settings()
    raw_body = await request.body()

    # Verify signature if webhook secret is configured
    webhook_secret = getattr(settings, "GITHUB_WEBHOOK_SECRET", None)
    if webhook_secret:
        if not x_hub_signature_256:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing X-Hub-Signature-256 header",
            )
        expected_sig = (
            "sha256="
            + hmac.new(
                webhook_secret.encode(),
                raw_body,
                hashlib.sha256,
            ).hexdigest()  # hmac.new is the stdlib constructor
        )
        if not hmac.compare_digest(expected_sig, x_hub_signature_256):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook signature",
            )

    import json

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        )

    event = x_github_event or "unknown"
    logger.info("GitHub webhook received", event=event)

    if event == "push":
        await _handle_push_event(payload, session)
    elif event in ("installation", "installation_repositories"):
        await _handle_installation_event(payload, session)
    elif event == "ping":
        logger.info("GitHub webhook ping received")
    else:
        logger.debug("Unhandled GitHub event", event=event)

    return {"status": "ok", "event": event}


async def _handle_push_event(payload: dict[str, Any], session: AsyncSession) -> None:
    """Handle GitHub push event — trigger incremental reindex."""
    repo_data = payload.get("repository", {})
    html_url = repo_data.get("html_url", "")
    ref = payload.get("ref", "")
    after_sha = payload.get("after", "")

    if not html_url:
        return

    repo_repository = RepositoryRepository(session)
    db_repo = await repo_repository.get_by_github_url(html_url)
    if db_repo is None:
        return

    # Only reindex if the push is to the tracked branch
    branch = db_repo.github_default_branch or "main"
    pushed_branch = ref.replace("refs/heads/", "")
    if pushed_branch != branch:
        logger.debug(
            "Push to non-tracked branch, skipping",
            pushed=pushed_branch,
            tracked=branch,
        )
        return

    if after_sha and after_sha == db_repo.last_commit_sha:
        logger.debug("Push SHA unchanged, skipping reindex")
        return

    try:
        celery_app.send_task(
            "repository.pipeline.incremental",
            kwargs={
                "repository_id": str(db_repo.id),
                "changed_files": None,
            },
            queue="repository_processing",
        )
        logger.info(
            "Incremental reindex triggered by push",
            repository_id=str(db_repo.id),
            sha=after_sha,
        )
    except Exception as exc:
        logger.error(
            "Failed to enqueue incremental reindex",
            repository_id=str(db_repo.id),
            error=str(exc),
        )


async def _handle_installation_event(
    payload: dict[str, Any], session: AsyncSession
) -> None:
    """Handle GitHub App installation or repository events."""
    installation_id = str(payload.get("installation", {}).get("id", ""))
    action = payload.get("action", "")
    logger.info("GitHub installation event", action=action, installation_id=installation_id)
    # Future: store installation_id for GitHub App auth flows
