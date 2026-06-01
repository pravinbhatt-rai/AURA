"""
Batch 44: Marketplace Deployment API

POST /marketplace/install         Install listing + record
POST /marketplace/deploy          Install + Deploy in one step
POST /marketplace/upgrade         Upgrade to new version
POST /marketplace/rollback        Rollback to previous version
GET  /marketplace/installations   List installations
GET  /marketplace/deployments     List marketplace deployments
GET  /marketplace/deployments/{id} Get deployment detail
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.marketplace_deploy.models import MarketplaceDeployment, MarketplaceInstallation
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/marketplace", tags=["Marketplace Deployment"])

from src.services.marketplace_deploy.installer import MarketplaceInstaller

_installer = MarketplaceInstaller()


class InstallBody(BaseModel):
    listing_id: uuid.UUID
    workspace_id: Optional[str] = None
    install_type: str = Field("private", pattern="^(private|workspace|organization)$")
    auto_deploy: bool = False
    config_overrides: dict = Field(default_factory=dict)


class DeployBody(BaseModel):
    listing_id: uuid.UUID
    project_id: uuid.UUID
    workspace_id: Optional[str] = None
    install_type: str = "private"
    auto_create_endpoint: bool = True
    auto_create_gateway: bool = True
    config_overrides: dict = Field(default_factory=dict)


class UpgradeBody(BaseModel):
    marketplace_deployment_id: uuid.UUID
    target_version: str


@router.post("/install", status_code=status.HTTP_201_CREATED)
async def install_listing(
    body: InstallBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Install a marketplace listing (record only — no deployment yet)."""
    from src.modules.marketplace.models import MarketplaceListing
    listing = await session.get(MarketplaceListing, body.listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.status != "published":
        raise HTTPException(status_code=422, detail=f"Listing not published (status: {listing.status})")

    installation = MarketplaceInstallation(
        listing_id=body.listing_id, workspace_id=body.workspace_id,
        user_id=current_user.id, version=listing.version or "1.0.0",
        install_type=body.install_type, auto_deploy=body.auto_deploy,
        config_overrides=body.config_overrides,
    )
    session.add(installation)

    # Update marketplace install count
    listing.install_count = (listing.install_count or 0) + 1
    listing.active_installs = (listing.active_installs or 0) + 1

    await session.commit()
    logger.info("Marketplace install", listing=listing.name, user=str(current_user.id))

    return {
        "installation_id": str(installation.id), "listing_id": str(body.listing_id),
        "listing_name": listing.name, "version": installation.version,
        "install_type": body.install_type, "auto_deploy": body.auto_deploy,
        "message": f"'{listing.name}' installed. {'Auto-deploy triggered.' if body.auto_deploy else 'Use /marketplace/deploy to deploy.'}",
    }


@router.post("/deploy", status_code=status.HTTP_201_CREATED)
async def deploy_listing(
    body: DeployBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Full one-click: Install + Deploy + Sandbox + Endpoint + Gateway."""
    from src.modules.marketplace.models import MarketplaceListing
    listing = await session.get(MarketplaceListing, body.listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    # Build listing data dict
    listing_data = {
        "id": str(listing.id), "name": listing.name,
        "version": listing.version or "1.0.0",
        "frameworks": listing.frameworks, "capabilities": listing.capabilities,
        "tools": listing.tools, "secrets_required": listing.secrets_required,
        "runtime_requirements": listing.runtime_requirements,
        "description": listing.description,
    }

    # Run installer
    result = _installer.install_and_deploy(
        listing_data=listing_data,
        project_id=str(body.project_id),
        user_id=str(current_user.id),
        workspace_id=body.workspace_id,
        version=listing.version or "1.0.0",
        install_type=body.install_type,
        user_overrides=body.config_overrides or {},
        auto_create_endpoint=body.auto_create_endpoint,
        auto_create_gateway=body.auto_create_gateway,
    )

    # Persist marketplace deployment record
    dep_id = uuid.UUID(result.deployment_id) if result.deployment_id else None
    mktpl_dep = MarketplaceDeployment(
        id=uuid.UUID(result.mktpl_deployment_id),
        listing_id=body.listing_id,
        deployment_id=dep_id,
        sandbox_id=uuid.UUID(result.sandbox_id) if result.sandbox_id else None,
        gateway_route_id=result.gateway_route_id,
        workspace_id=body.workspace_id, user_id=current_user.id,
        version_installed=listing.version or "1.0.0",
        agent_name=result.config.agent_name,
        sandbox_profile=result.config.sandbox_profile,
        tool_names_mounted=result.config.tool_names,
        memory_scopes_mounted=result.config.memory_scopes,
        endpoint_url=result.endpoint_url, public_url=result.public_url,
        deployment_status=result.deployment_status,
        error_message="; ".join(result.errors) if result.errors else None,
        health_status="healthy" if result.deployment_status == "running" else "unknown",
        dependency_check_passed=result.dependency_check.passed,
        dependencies_resolved={"tools": result.dependency_check.tool_names,
                                "secrets": result.dependency_check.missing_secrets},
        deployment_time_seconds=result.deployment_time_seconds,
        installed_at=datetime.now(timezone.utc),
        deployed_at=datetime.now(timezone.utc) if result.deployment_status == "running" else None,
    )
    session.add(mktpl_dep)

    # Also record installation
    session.add(MarketplaceInstallation(
        listing_id=body.listing_id, workspace_id=body.workspace_id,
        user_id=current_user.id, version=listing.version or "1.0.0",
        install_type=body.install_type, auto_deploy=True,
    ))

    # Update listing stats
    listing.install_count = (listing.install_count or 0) + 1
    listing.active_installs = (listing.active_installs or 0) + 1
    await session.commit()

    if result.deployment_status != "running":
        raise HTTPException(
            status_code=422 if result.errors else 500,
            detail={"message": result.summary, "errors": result.errors, "warnings": result.warnings}
        )

    logger.info("Marketplace deploy complete", listing=listing.name,
                status=result.deployment_status, time_s=result.deployment_time_seconds)

    return {
        "marketplace_deployment_id": result.mktpl_deployment_id,
        "deployment_id": result.deployment_id,
        "listing_name": listing.name,
        "deployment_status": result.deployment_status,
        "endpoint_url": result.endpoint_url,
        "public_url": result.public_url,
        "sandbox_profile": result.config.sandbox_profile,
        "tools_mounted": result.config.tool_names,
        "dependency_check": {
            "passed": result.dependency_check.passed,
            "warnings": result.dependency_check.warnings,
            "secrets_needed": result.dependency_check.missing_secrets,
        },
        "steps": [{"step": s.step, "status": s.status, "message": s.message,
                    "duration_ms": s.duration_ms} for s in result.steps],
        "deployment_time_seconds": result.deployment_time_seconds,
        "warnings": result.warnings, "summary": result.summary,
    }


@router.post("/upgrade")
async def upgrade_version(
    body: UpgradeBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    mktpl_dep = await session.get(MarketplaceDeployment, body.marketplace_deployment_id)
    if not mktpl_dep: raise HTTPException(status_code=404, detail="Not found")
    result = _installer.upgrade_version({}, {"version": body.target_version},
                                          str(mktpl_dep.deployment_id),
                                          "proj", str(current_user.id))
    return result


@router.post("/rollback")
async def rollback_version(
    deployment_id: uuid.UUID, target_version: str = "1.0.0",
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return _installer.rollback_version(str(deployment_id), target_version)


@router.get("/installations")
async def list_installations(
    workspace_id: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(MarketplaceInstallation).where(
        MarketplaceInstallation.user_id == current_user.id
    ).order_by(MarketplaceInstallation.created_at.desc()).limit(limit)
    if workspace_id: stmt = stmt.where(MarketplaceInstallation.workspace_id == workspace_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "listing_id": str(r.listing_id), "version": r.version,
              "install_type": r.install_type, "created_at": r.created_at.isoformat()}
             for r in rows]


@router.get("/deployments")
async def list_mktpl_deployments(
    workspace_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(MarketplaceDeployment).where(
        MarketplaceDeployment.user_id == current_user.id
    ).order_by(MarketplaceDeployment.created_at.desc()).limit(limit)
    if status_filter: stmt = stmt.where(MarketplaceDeployment.deployment_status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "agent_name": r.agent_name,
              "status": r.deployment_status, "health": r.health_status,
              "public_url": r.public_url, "sandbox_profile": r.sandbox_profile,
              "version": r.version_installed, "time_s": r.deployment_time_seconds,
              "deployed_at": r.deployed_at.isoformat() if r.deployed_at else None}
             for r in rows]


@router.get("/deployments/{dep_id}")
async def get_mktpl_deployment(
    dep_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    r = await session.get(MarketplaceDeployment, dep_id)
    if not r: raise HTTPException(status_code=404, detail="Not found")
    return {
        "id": str(r.id), "listing_id": str(r.listing_id), "deployment_id": str(r.deployment_id) if r.deployment_id else None,
        "agent_name": r.agent_name, "status": r.deployment_status, "health": r.health_status,
        "endpoint_url": r.endpoint_url, "public_url": r.public_url,
        "sandbox_profile": r.sandbox_profile, "tools": r.tool_names_mounted,
        "memory_scopes": r.memory_scopes_mounted, "version": r.version_installed,
        "dependency_check": r.dependencies_resolved,
        "deployment_time_s": r.deployment_time_seconds, "error": r.error_message,
        "deployed_at": r.deployed_at.isoformat() if r.deployed_at else None,
    }
