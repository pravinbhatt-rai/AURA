from __future__ import annotations

import re
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.registry.schemas import (
    CertificationResponse,
    InstallPackageRequest,
    InstallationResponse,
    PublishPackageRequest,
    RegistryPackageResponse,
    RegistryVersionResponse,
    SearchPackagesRequest,
    WorkspaceAgentResponse,
)
from src.modules.users.models import User
from src.repositories.registry_repository import RegistryRepository

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/registry", tags=["Registry"])

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _make_slug(name: str, version: str) -> str:
    base = f"{name}-{version}"
    return _SLUG_RE.sub("-", base.lower()).strip("-")


# ── Publish ────────────────────────────────────────────────────────────────────


@router.post(
    "/publish",
    status_code=status.HTTP_201_CREATED,
    response_model=RegistryPackageResponse,
    summary="Publish an agent package to the registry",
)
async def publish_package(
    body: PublishPackageRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RegistryPackageResponse:
    repo = RegistryRepository(session)

    existing = await repo.get_package_by_name(body.manifest.name)
    if existing is None:
        package = await repo.create_package(
            {
                "publisher_id": current_user.id,
                "name": body.manifest.name,
                "slug": _make_slug(body.manifest.name, body.manifest.version),
                "description": body.manifest.description,
                "status": "draft",
                "category": body.manifest.runtime.get("category", "general"),
                "tags": [],
                "latest_version": body.manifest.version,
                "is_public": body.is_public,
                "license": body.license,
                "source_url": body.source_url,
                "readme": body.readme,
            }
        )
    else:
        package = existing

    await repo.create_version(
        package.id,
        {
            "version": body.manifest.version,
            "manifest": body.manifest.model_dump(),
            "runtime_python": body.manifest.runtime.get("python", "3.12"),
            "entrypoint": body.manifest.entrypoint,
            "permissions": body.manifest.permissions,
            "models": body.manifest.models,
            "tools": body.manifest.tools,
            "min_memory_mb": body.manifest.resources.get("memory_mb", 256),
            "min_cpu_millicores": body.manifest.resources.get("cpu_millicores", 100),
            "changelog": body.changelog,
            "is_prerelease": "alpha" in body.manifest.version or "beta" in body.manifest.version,
        },
    )

    await repo.update_package(package.id, latest_version=body.manifest.version)

    await repo.log_action(
        user_id=current_user.id,
        action="publish",
        resource_type="package",
        resource_id=str(package.id),
        details={"name": body.manifest.name, "version": body.manifest.version},
        ip_address=request.client.host if request.client else None,
    )

    refreshed = await repo.get_package_by_name(body.manifest.name)
    return RegistryPackageResponse.model_validate(refreshed)


# ── Search ─────────────────────────────────────────────────────────────────────


@router.get(
    "/search",
    response_model=list[RegistryPackageResponse],
    summary="Search agent packages in the registry",
)
async def search_packages(
    query: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    certification_level: Optional[str] = Query(None),
    is_official: Optional[bool] = Query(None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[RegistryPackageResponse]:
    repo = RegistryRepository(session)
    packages = await repo.search_packages(
        query=query,
        category=category,
        cert_level=certification_level,
        is_official=is_official,
        limit=limit,
        offset=offset,
    )
    return [RegistryPackageResponse.model_validate(p) for p in packages]


# ── Package detail ─────────────────────────────────────────────────────────────


@router.get(
    "/packages/{name}",
    response_model=RegistryPackageResponse,
    summary="Get a registry package by name",
)
async def get_package(
    name: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RegistryPackageResponse:
    repo = RegistryRepository(session)
    package = await repo.get_package_by_name(name)
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    return RegistryPackageResponse.model_validate(package)


@router.get(
    "/packages/{name}/{version}",
    response_model=RegistryVersionResponse,
    summary="Get a specific version of a registry package",
)
async def get_package_version(
    name: str,
    version: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RegistryVersionResponse:
    repo = RegistryRepository(session)
    package = await repo.get_package_by_name(name)
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    ver = await repo.get_version(package.id, version)
    if ver is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")
    return RegistryVersionResponse.model_validate(ver)


# ── Install / Uninstall ────────────────────────────────────────────────────────


@router.post(
    "/install",
    status_code=status.HTTP_201_CREATED,
    response_model=InstallationResponse,
    summary="Install a package to a project",
)
async def install_package(
    body: InstallPackageRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> InstallationResponse:
    repo = RegistryRepository(session)

    package = await repo.get_package_by_name(body.package_name)
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")

    target_version = body.version or package.latest_version
    version_obj = None
    if target_version:
        version_obj = await repo.get_version(package.id, target_version)

    installation = await repo.create_installation(
        {
            "package_id": package.id,
            "version_id": version_obj.id if version_obj else None,
            "project_id": body.project_id,
            "installed_by": current_user.id,
            "status": "pending",
            "alias": body.alias,
            "config_overrides": body.config_overrides,
            "version_pinned": target_version,
        }
    )

    await repo.log_action(
        user_id=current_user.id,
        action="install",
        resource_type="installation",
        resource_id=str(installation.id),
        details={
            "package_name": body.package_name,
            "version": target_version,
            "project_id": str(body.project_id),
        },
        ip_address=request.client.host if request.client else None,
    )

    return InstallationResponse.model_validate(installation)


@router.get(
    "/installations",
    response_model=list[InstallationResponse],
    summary="List installations for a project",
)
async def list_installations(
    project_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[InstallationResponse]:
    repo = RegistryRepository(session)
    installations = await repo.list_installations(project_id)
    return [InstallationResponse.model_validate(i) for i in installations]


@router.delete(
    "/installations/{installation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Uninstall a package installation",
)
async def uninstall_package(
    installation_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    repo = RegistryRepository(session)
    installation = await repo.get_installation(installation_id)
    if installation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Installation not found"
        )
    await repo.delete_installation(installation_id)
    await repo.log_action(
        user_id=current_user.id,
        action="uninstall",
        resource_type="installation",
        resource_id=str(installation_id),
        details={},
        ip_address=request.client.host if request.client else None,
    )


# ── Certification ──────────────────────────────────────────────────────────────


@router.post(
    "/certify/{version_id}",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue certification pipeline for a package version",
)
async def queue_certification(
    version_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    repo = RegistryRepository(session)

    import secrets
    cert_id = f"AURA-CERT-{uuid.uuid4().hex[:8].upper()}"
    await repo.upsert_certification(
        version_id,
        {
            "level": "none",
            "passed_checks": [],
            "failed_checks": [],
            "certificate_id": cert_id,
            "is_current": True,
        },
    )
    await repo.log_action(
        user_id=current_user.id,
        action="certify",
        resource_type="version",
        resource_id=str(version_id),
        details={"certificate_id": cert_id},
        ip_address=request.client.host if request.client else None,
    )
    return {"status": "queued", "certificate_id": cert_id}


@router.get(
    "/certify/{version_id}",
    response_model=CertificationResponse,
    summary="Get certification record for a package version",
)
async def get_certification(
    version_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> CertificationResponse:
    repo = RegistryRepository(session)
    cert = await repo.get_certification(version_id)
    if cert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No certification found for this version",
        )
    return CertificationResponse.model_validate(cert)


# ── Workspace agents ───────────────────────────────────────────────────────────


@router.get(
    "/workspace/agents",
    response_model=list[WorkspaceAgentResponse],
    summary="List workspace agents for a project",
)
async def list_workspace_agents(
    project_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[WorkspaceAgentResponse]:
    repo = RegistryRepository(session)
    agents = await repo.list_workspace_agents(project_id)
    return [WorkspaceAgentResponse.model_validate(a) for a in agents]


@router.post(
    "/workspace/agents",
    status_code=status.HTTP_201_CREATED,
    response_model=WorkspaceAgentResponse,
    summary="Assign an agent to a project workspace",
)
async def assign_workspace_agent(
    body: dict,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> WorkspaceAgentResponse:
    repo = RegistryRepository(session)

    installation_id_raw = body.get("installation_id")
    project_id_raw = body.get("project_id")
    if not installation_id_raw or not project_id_raw:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'installation_id' and 'project_id' are required",
        )

    installation = await repo.get_installation(uuid.UUID(str(installation_id_raw)))
    if installation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Installation not found"
        )

    agent = await repo.assign_workspace_agent(
        {
            "project_id": uuid.UUID(str(project_id_raw)),
            "installation_id": uuid.UUID(str(installation_id_raw)),
            "package_id": installation.package_id,
            "assigned_by": current_user.id,
            "role": body.get("role", "worker"),
            "priority": body.get("priority", 5),
            "config": body.get("config", {}),
        }
    )
    return WorkspaceAgentResponse.model_validate(agent)


# ── Audit log ──────────────────────────────────────────────────────────────────


@router.get(
    "/audit",
    response_model=list[dict],
    summary="Query registry audit log",
)
async def get_audit_log(
    resource_type: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.registry.models import RegistryAuditLog

    stmt = select(RegistryAuditLog).order_by(RegistryAuditLog.created_at.desc())
    if resource_type:
        stmt = stmt.where(RegistryAuditLog.resource_type == resource_type)
    if action:
        stmt = stmt.where(RegistryAuditLog.action == action)
    stmt = stmt.limit(limit)

    result = await session.execute(stmt)
    logs = result.scalars().all()
    return [
        {
            "id": str(log.id),
            "user_id": str(log.user_id) if log.user_id else None,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "details": log.details,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
