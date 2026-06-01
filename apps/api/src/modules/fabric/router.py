"""
Aura Global Runtime Fabric API — Part 24

GET  /fabric/regions                List all regions
POST /fabric/regions/seed           Seed global regions
GET  /fabric/clusters               List clusters
POST /fabric/clusters               Register a cluster
GET  /fabric/deployments            List deployments
POST /fabric/deployments            Deploy an agent globally
GET  /fabric/deployments/{id}       Get deployment detail
POST /fabric/routing                Get routing decision
GET  /fabric/health                 Global fabric health
POST /fabric/scaling/evaluate       Evaluate autoscaling decision
GET  /fabric/cost/optimize          Get cost optimization plan
GET  /fabric/registry               List artifact registry
POST /fabric/registry/scan          Scan an image
GET  /fabric/k8s/manifest           Generate k8s manifest
POST /fabric/deploy                 Full fabric orchestration (Part 26)
GET  /fabric/scheduler/modes        Scheduling policies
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
from src.modules.fabric.models import (
    FabricRegion, FabricCluster, FabricNode, FabricDeployment,
    FabricRoute, FabricScaling, FabricHealth, FabricFailover,
    FabricCapacity, FabricRegistry,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/fabric", tags=["Global Runtime Fabric"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class DeployRequest(BaseModel):
    agent_name: str = Field(..., min_length=2)
    org_id: str
    image: str = Field(..., min_length=3)
    tag: str = "latest"
    strategy: str = Field("rolling", pattern="^(rolling|blue_green|canary|shadow)$")
    regions: list[str] = Field(default_factory=list)
    require_gpu: bool = False
    compliance: Optional[str] = None
    plan: str = "pro"
    namespace: Optional[str] = None


class RoutingRequest(BaseModel):
    agent_name: str
    org_id: Optional[str] = None
    policy: str = "latency"
    required_region: Optional[str] = None
    compliance: Optional[str] = None
    require_gpu: bool = False


class ScalingEvaluateRequest(BaseModel):
    deployment_id: str
    current_replicas: int = 1
    cpu_pct: float = 0.0
    memory_pct: float = 0.0
    request_rate: float = 0.0
    token_throughput: float = 0.0
    queue_depth: float = 0.0
    min_replicas: int = 1
    max_replicas: int = 10
    target_cpu_pct: int = 70


class ImageScanRequest(BaseModel):
    image_name: str
    tag: str = "latest"
    org_id: Optional[uuid.UUID] = None


class ManifestRequest(BaseModel):
    agent_name: str
    namespace: str = "default"
    image: str
    tag: str = "latest"
    replicas: int = 1
    cpu_request: str = "500m"
    memory_request: str = "512Mi"
    gpu_count: int = 0
    strategy: str = "rolling"
    env_vars: dict = Field(default_factory=dict)


# ── Regions ───────────────────────────────────────────────────────────────────

@router.get("/regions")
async def list_regions(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = (await session.execute(
        select(FabricRegion).order_by(FabricRegion.is_primary.desc(), FabricRegion.name)
    )).scalars().all()
    return [
        {"id": str(r.id), "name": r.name, "display_name": r.display_name,
         "geography": r.geography, "status": r.status, "is_primary": r.is_primary,
         "supports_gpu": r.supports_gpu, "supports_edge": r.supports_edge,
         "cost_multiplier": r.cost_multiplier, "latency_ms": r.latency_baseline_ms,
         "compliance_zones": r.compliance_zones}
        for r in rows
    ]


@router.post("/regions/seed")
async def seed_regions(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.fabric.control_plane import GLOBAL_REGIONS, COMPLIANCE_REGIONS
    existing = (await session.execute(select(FabricRegion))).scalars().all()
    if existing:
        return {"message": f"Already seeded: {len(existing)} regions"}

    compliance_map: dict[str, list[str]] = {}
    for std, regions in COMPLIANCE_REGIONS.items():
        for r in regions:
            compliance_map.setdefault(r, []).append(std)

    for r in GLOBAL_REGIONS:
        session.add(FabricRegion(
            name=r["name"], display_name=r["display"],
            geography=r["geography"], cloud_provider="cloud_agnostic",
            status="active", is_primary=r["primary"],
            supports_gpu=r["gpu"], supports_edge=r["edge"],
            cost_multiplier=r["cost"], latency_baseline_ms=r["latency_ms"],
            compliance_zones=[{"standard": s, "enabled": True}
                               for s in compliance_map.get(r["name"], [])],
        ))
    await session.commit()
    return {"message": f"Seeded {len(GLOBAL_REGIONS)} regions"}


# ── Clusters ──────────────────────────────────────────────────────────────────

@router.get("/clusters")
async def list_clusters(
    region: Optional[str] = Query(None),
    status_filter: str = Query("active"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(FabricCluster).order_by(FabricCluster.is_primary.desc())
    if status_filter:
        stmt = stmt.where(FabricCluster.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()

    # Optionally filter by region name
    if region:
        region_row = (await session.execute(
            select(FabricRegion).where(FabricRegion.name == region)
        )).scalar_one_or_none()
        if region_row:
            rows = [r for r in rows if r.region_id == region_row.id]

    return [
        {"id": str(c.id), "name": c.name, "cluster_type": c.cluster_type,
         "status": c.status, "node_count": c.node_count,
         "total_cpu": c.total_cpu, "used_cpu": c.used_cpu,
         "total_memory_gb": c.total_memory_gb, "total_gpu": c.total_gpu,
         "active_deployments": c.active_deployments, "active_pods": c.active_pods,
         "is_primary": c.is_primary, "is_edge": c.is_edge,
         "cpu_utilization_pct": round(c.used_cpu / max(c.total_cpu or 1, 1) * 100, 1),
         "memory_utilization_pct": round(c.used_memory_gb / max(c.total_memory_gb or 1, 1) * 100, 1),
         "last_heartbeat": c.last_heartbeat.isoformat() if c.last_heartbeat else None}
        for c in rows
    ]


# ── Deployments ───────────────────────────────────────────────────────────────

@router.get("/deployments")
async def list_deployments(
    org_id: Optional[uuid.UUID] = Query(None),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(FabricDeployment).order_by(FabricDeployment.created_at.desc()).limit(limit)
    if org_id:
        stmt = stmt.where(FabricDeployment.org_id == org_id)
    if status_filter:
        stmt = stmt.where(FabricDeployment.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [_dep_to_dict(d) for d in rows]


@router.get("/deployments/{dep_id}")
async def get_deployment(
    dep_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    d = await session.get(FabricDeployment, dep_id)
    if not d:
        raise HTTPException(status_code=404, detail="Deployment not found")
    return _dep_to_dict(d)


# ── Full fabric orchestration (Part 26) ───────────────────────────────────────

@router.post("/deploy", status_code=status.HTTP_201_CREATED)
async def fabric_deploy(
    body: DeployRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Part 26: Full fabric deployment — globally orchestrated."""
    from src.services.fabric.fabric_engine import FabricOrchestrator
    orch = FabricOrchestrator()
    result = orch.deploy(
        agent_name=body.agent_name,
        org_id=body.org_id,
        image=body.image,
        tag=body.tag,
        strategy=body.strategy,
        regions=body.regions or None,
        require_gpu=body.require_gpu,
        compliance=body.compliance,
        plan=body.plan,
    )

    # Find or use first active cluster
    cluster = (await session.execute(
        select(FabricCluster).where(FabricCluster.status == "active").limit(1)
    )).scalar_one_or_none()

    if cluster:
        dep = FabricDeployment(
            cluster_id=cluster.id,
            org_id=uuid.UUID(body.org_id) if body.org_id else None,
            agent_name=body.agent_name,
            namespace=body.namespace or f"aura-{body.org_id[:8]}",
            strategy=body.strategy,
            status="rolling_out",
            desired_replicas=result.replicas,
            ready_replicas=0,
            image=body.image,
            image_tag=body.tag,
            endpoint=result.endpoint,
            cost_per_hour_usd=result.cost_per_month_usd / 730,
        )
        session.add(dep)
        await session.flush()

        # Scaling config
        scaling = FabricScaling(
            deployment_id=dep.id, min_replicas=1, max_replicas=10,
            current_replicas=result.replicas, target_cpu_pct=70,
            use_spot_for_burst=True, scale_to_zero=False,
        )
        session.add(scaling)
        cluster.active_deployments += 1
        await session.commit()

        logger.info("Fabric deployment created", dep_id=str(dep.id),
                    agent=body.agent_name, region=result.selected_region)

    return {
        "correlation_id": result.correlation_id,
        "agent_name": result.agent_name,
        "region": result.selected_region,
        "cluster": result.selected_cluster,
        "strategy": result.strategy,
        "endpoint": result.endpoint,
        "replicas": result.replicas,
        "scaling_configured": result.scaling_configured,
        "memory_configured": result.memory_configured,
        "mtls_enabled": result.mtls_enabled,
        "network_policy_applied": result.network_policy_applied,
        "image_scan_clean": result.image_scan_clean,
        "cost_per_month_usd": result.cost_per_month_usd,
        "k8s_manifests": result.k8s_manifests,
        "summary": result.summary,
        "processing_ms": result.processing_ms,
    }


# ── Routing ───────────────────────────────────────────────────────────────────

@router.post("/routing")
async def get_routing_decision(
    body: RoutingRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.fabric.control_plane import (
        GlobalAgentScheduler, ClusterCandidate, SchedulingConstraints, GLOBAL_REGIONS
    )
    constraints = SchedulingConstraints(
        required_region=body.required_region,
        compliance_requirement=body.compliance,
        require_gpu=body.require_gpu,
    )
    candidates = [
        ClusterCandidate(
            cluster_id=f"cluster-{r['name']}", cluster_name=f"k8s-{r['name']}",
            region=r["name"], geography=r["geography"],
            cost_multiplier=r["cost"], latency_ms=r["latency_ms"],
            cpu_available=32.0, memory_gb_available=64.0,
            gpu_available=2 if r["gpu"] else 0,
            is_edge=r["edge"], supports_gpu=r["gpu"], status="active",
        )
        for r in GLOBAL_REGIONS
    ]
    scheduler = GlobalAgentScheduler()
    decision = scheduler.schedule(candidates, body.policy, constraints)

    return {
        "agent_name": body.agent_name,
        "selected_cluster": decision.selected_cluster_id,
        "selected_region": decision.selected_region,
        "policy": decision.policy_used,
        "score": decision.score,
        "rationale": decision.rationale,
        "alternatives": decision.alternatives,
        "estimated_latency_ms": decision.estimated_latency_ms,
        "estimated_cost_multiplier": decision.estimated_cost_multiplier,
    }


# ── Health ────────────────────────────────────────────────────────────────────

@router.get("/health")
async def get_fabric_health(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.fabric.fabric_engine import GlobalObservabilityEngine
    from sqlalchemy import func

    clusters = (await session.execute(select(FabricCluster))).scalars().all()
    deployments = (await session.execute(select(FabricDeployment))).scalars().all()
    health_records = (await session.execute(
        select(FabricHealth).order_by(FabricHealth.recorded_at.desc()).limit(100)
    )).scalars().all()

    obs = GlobalObservabilityEngine()
    snapshot = obs.snapshot(
        clusters=[{"name": c.name, "status": c.status, "region_id": str(c.region_id),
                    "total_cpu": c.total_cpu, "used_cpu": c.used_cpu,
                    "total_memory_gb": c.total_memory_gb, "used_memory_gb": c.used_memory_gb,
                    "active_pods": c.active_pods}
                   for c in clusters],
        health_records=[{"request_rate": h.request_rate, "error_rate_pct": h.error_rate_pct,
                          "p99_latency_ms": h.p99_latency_ms, "entity_name": h.entity_name,
                          "status": h.status}
                         for h in health_records],
        deployments=[{"status": d.status} for d in deployments],
    )
    return snapshot.__dict__


# ── Autoscaling ───────────────────────────────────────────────────────────────

@router.post("/scaling/evaluate")
async def evaluate_scaling(
    body: ScalingEvaluateRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    from src.services.fabric.fabric_engine import AutoscalingEngine
    engine = AutoscalingEngine()
    decision = engine.evaluate(
        deployment_id=body.deployment_id,
        current_replicas=body.current_replicas,
        metrics={
            "cpu_pct": body.cpu_pct, "memory_pct": body.memory_pct,
            "request_rate": body.request_rate,
            "token_throughput": body.token_throughput,
            "queue_depth": body.queue_depth,
        },
        scaling_config={
            "min_replicas": body.min_replicas, "max_replicas": body.max_replicas,
            "target_cpu_pct": body.target_cpu_pct,
        },
    )
    return decision.__dict__


# ── Cost optimization ─────────────────────────────────────────────────────────

@router.get("/cost/optimize")
async def get_cost_optimization(
    org_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.fabric.fabric_engine import CostOptimizationEngine
    stmt = select(FabricDeployment)
    if org_id:
        stmt = stmt.where(FabricDeployment.org_id == org_id)
    deployments = (await session.execute(stmt)).scalars().all()
    engine = CostOptimizationEngine()
    plan = engine.analyze(
        deployments=[{"agent_name": d.agent_name, "cost_per_hour_usd": d.cost_per_hour_usd,
                       "desired_replicas": d.desired_replicas, "workload_type": d.workload_type}
                      for d in deployments],
        scaling_configs=[],
    )
    return plan.__dict__


# ── Registry ──────────────────────────────────────────────────────────────────

@router.get("/registry")
async def list_registry(
    artifact_type: Optional[str] = Query(None),
    scan_status: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(FabricRegistry).order_by(FabricRegistry.created_at.desc()).limit(limit)
    if artifact_type:
        stmt = stmt.where(FabricRegistry.artifact_type == artifact_type)
    if scan_status:
        stmt = stmt.where(FabricRegistry.scan_status == scan_status)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"id": str(r.id), "name": r.name, "tag": r.tag, "type": r.artifact_type,
         "scan_status": r.scan_status, "vulnerabilities": r.vulnerabilities_count,
         "is_approved": r.is_approved, "size_mb": r.size_mb,
         "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@router.post("/registry/scan", status_code=status.HTTP_201_CREATED)
async def scan_image(
    body: ImageScanRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.fabric.fabric_engine import RuntimeSecurityEngine
    engine = RuntimeSecurityEngine()
    result = engine.scan_image(body.image_name, body.tag)

    reg = FabricRegistry(
        org_id=body.org_id,
        name=body.image_name, tag=body.tag,
        artifact_type="image",
        scan_status=result.scan_status,
        scan_results={"findings": result.findings},
        vulnerabilities_count=result.vulnerabilities,
        is_approved=result.is_approved,
    )
    session.add(reg)
    await session.commit()

    return {
        "artifact": f"{body.image_name}:{body.tag}",
        "scan_status": result.scan_status,
        "vulnerabilities": result.vulnerabilities,
        "critical": result.critical_vulns,
        "high": result.high_vulns,
        "is_approved": result.is_approved,
        "findings": result.findings,
    }


# ── K8s manifest generator ────────────────────────────────────────────────────

@router.post("/k8s/manifest")
async def generate_manifest(
    body: ManifestRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    from src.services.fabric.control_plane import KubernetesRuntime, K8sDeploymentSpec
    k8s = KubernetesRuntime()
    spec = K8sDeploymentSpec(
        name=body.agent_name, namespace=body.namespace,
        image=body.image, tag=body.tag, replicas=body.replicas,
        cpu_request=body.cpu_request, cpu_limit="2000m",
        memory_request=body.memory_request, memory_limit="2Gi",
        env_vars=body.env_vars, secrets=[],
        labels={"managed-by": "aura-fabric"},
        workload_type="deployment",
        strategy="RollingUpdate",
        gpu_count=body.gpu_count,
    )
    deployment = k8s.generate_deployment_manifest(spec)
    service = k8s.generate_service_manifest(body.agent_name, body.namespace)
    hpa = k8s.generate_hpa_manifest(body.agent_name, body.namespace, 1, 10, 70)
    mtls = k8s.generate_network_policy(body.agent_name, body.namespace, [body.namespace])

    return {
        "deployment": deployment.yaml_content,
        "service": service.yaml_content,
        "hpa": hpa.yaml_content,
        "network_policy": mtls.yaml_content,
    }


# ── Scheduler modes ───────────────────────────────────────────────────────────

@router.get("/scheduler/modes")
async def get_scheduler_modes(
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.fabric.control_plane import GlobalAgentScheduler
    return [{"mode": k, "description": v}
            for k, v in GlobalAgentScheduler.POLICIES.items()]


# ── Global regions overview (no auth) ─────────────────────────────────────────

@router.get("/regions/catalogue")
async def regions_catalogue(
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.fabric.control_plane import GLOBAL_REGIONS, COMPLIANCE_REGIONS
    compliance_map: dict[str, list[str]] = {}
    for std, regions in COMPLIANCE_REGIONS.items():
        for r in regions:
            compliance_map.setdefault(r, []).append(std)

    return [
        {"name": r["name"], "display": r["display"],
         "geography": r["geography"], "primary": r["primary"],
         "gpu": r["gpu"], "edge": r["edge"],
         "cost_multiplier": r["cost"], "latency_ms": r["latency_ms"],
         "compliance": compliance_map.get(r["name"], [])}
        for r in GLOBAL_REGIONS
    ]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _dep_to_dict(d: FabricDeployment) -> dict:
    return {
        "id": str(d.id), "agent_name": d.agent_name,
        "namespace": d.namespace, "strategy": d.strategy,
        "status": d.status, "desired_replicas": d.desired_replicas,
        "ready_replicas": d.ready_replicas, "image": d.image,
        "image_tag": d.image_tag, "endpoint": d.endpoint,
        "cost_per_hour_usd": d.cost_per_hour_usd,
        "total_cost_usd": d.total_cost_usd,
        "created_at": d.created_at.isoformat(),
    }
