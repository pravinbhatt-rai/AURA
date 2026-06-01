"""
Workflow Generation Engine API

POST   /workflow/generate              Generate workflow from architecture
POST   /workflow/simulate              Simulate existing workflow
GET    /workflow/{id}                  Get full workflow
GET    /workflow/{id}/score            Quality score
GET    /workflow/{id}/runtime-plan     Compiled runtime plan
POST   /workflow/{id}/compile          Compile for specific runtime
POST   /workflow/{id}/publish          Push to Agent Studio
GET    /workflow/templates             List all templates
GET    /workflow/templates/{name}      Get specific template
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/workflow", tags=["Workflow Engine"])


class GenerateRequest(BaseModel):
    project_id: uuid.UUID
    domain: str
    capabilities: list[str] = Field(..., min_length=1)
    tools: list[str] = Field(default_factory=list)
    memory_systems: list[str] = Field(default_factory=list)
    workspace_slug: str = "default"
    architect_blueprint_id: Optional[uuid.UUID] = None
    target_runtimes: list[str] = Field(default=["aura_runtime", "langgraph"])
    require_human_approval: bool = False


class CompileRequest(BaseModel):
    target_runtime: str = "aura_runtime"


@router.post("/generate", status_code=status.HTTP_201_CREATED)
async def generate_workflow(
    body: GenerateRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Generate a complete workflow from architecture components.
    Returns DAG, studio canvas, simulation, score, and runtime plans.
    """
    from src.services.workflow.workflow_pipeline import WorkflowPipeline
    from src.services.workflow.workflow_domain import TargetRuntime
    from src.modules.workflow.models import (
        WorkflowGeneration, WorkflowNode, WorkflowEdge,
        WorkflowSimulation, WorkflowScore, WorkflowCompilation,
    )

    pipeline = WorkflowPipeline()

    # Validate target runtimes
    valid_runtimes = {rt.value for rt in TargetRuntime}
    target_runtimes = [TargetRuntime(rt) for rt in body.target_runtimes if rt in valid_runtimes]
    if not target_runtimes:
        target_runtimes = [TargetRuntime.AURA_RUNTIME]

    result = pipeline.generate(
        domain=body.domain,
        capabilities=body.capabilities,
        tools=body.tools,
        memory_systems=body.memory_systems or ["workspace_memory"],
        workspace_slug=body.workspace_slug,
        target_runtimes=target_runtimes,
        require_human_approval=body.require_human_approval,
    )

    dag = result.dag
    sim = result.simulation
    sc = result.score

    # Persist generation record
    gen = WorkflowGeneration(
        project_id=body.project_id,
        created_by=current_user.id,
        architect_blueprint_id=body.architect_blueprint_id,
        title=dag.title,
        domain=body.domain,
        capabilities_input=body.capabilities,
        tools_input=body.tools,
        requirements_input=body.memory_systems,
        status="complete",
        generation_strategy=dag.generation_strategy,
        processing_ms=result.processing_ms,
    )
    gen.id = uuid.UUID(result.generation_id)
    session.add(gen)
    await session.flush()

    # Persist nodes
    for n in dag.nodes:
        session.add(WorkflowNode(
            generation_id=gen.id,
            node_id=n.node_id, node_type=n.node_type.value,
            label=n.label, description=n.description,
            capability=n.capability, tool=n.tool, model=n.model,
            config=n.config, position_x=n.position_x, position_y=n.position_y,
            is_parallel=n.is_parallel, is_critical=n.is_critical,
            estimated_latency_ms=n.estimated_latency_ms,
            estimated_cost_usd=n.estimated_cost_usd,
            evidence=n.evidence, step_index=n.step_index,
        ))

    # Persist edges
    for e in dag.edges:
        session.add(WorkflowEdge(
            generation_id=gen.id,
            edge_id=e.edge_id, source_node_id=e.source_node_id,
            target_node_id=e.target_node_id, edge_type=e.edge_type.value,
            label=e.label, condition=e.condition, evidence=e.evidence,
        ))

    # Persist simulation
    session.add(WorkflowSimulation(
        generation_id=gen.id,
        estimated_total_latency_ms=sim.total_latency_ms,
        estimated_cost_per_run_usd=sim.cost_per_run_usd,
        estimated_monthly_cost_usd=sim.estimated_monthly_usd,
        estimated_total_tokens=sim.total_tokens,
        model_calls=sim.model_calls, tool_calls=sim.tool_calls,
        memory_operations=sim.memory_ops, parallel_paths=sim.parallel_paths,
        critical_path=sim.critical_path, bottlenecks=sim.bottlenecks,
        failure_points=sim.failure_points, warnings=sim.warnings,
    ))

    # Persist score
    session.add(WorkflowScore(
        generation_id=gen.id,
        overall=sc.overall, reliability=sc.reliability,
        scalability=sc.scalability, cost_efficiency=sc.cost_efficiency,
        latency=sc.latency, maintainability=sc.maintainability,
        agent_reuse=sc.agent_reuse, grade=sc.grade,
        breakdown=sc.breakdown, suggestions=sc.suggestions,
    ))

    # Persist compilations
    for rp in result.runtime_plans:
        session.add(WorkflowCompilation(
            generation_id=gen.id,
            target_runtime=rp.target_runtime.value,
            compiled_plan=rp.compiled_plan,
            execution_graph=rp.execution_graph,
            deployment_metadata=rp.deployment_metadata,
            is_valid=rp.is_valid,
            validation_errors=rp.validation_errors,
        ))

    await session.commit()

    logger.info("Workflow generated and persisted", id=str(gen.id), domain=body.domain, score=sc.overall)

    return {
        "generation_id": str(gen.id),
        "title": dag.title,
        "domain": dag.domain,
        "strategy": dag.generation_strategy,
        "template_used": dag.template_id,
        "nodes": [{"id": n.node_id, "label": n.label, "type": n.node_type.value, "capability": n.capability} for n in dag.nodes],
        "edges": [{"id": e.edge_id, "from": e.source_node_id, "to": e.target_node_id, "type": e.edge_type.value} for e in dag.edges],
        "agents": [{"name": a.name, "role": a.role, "model": a.model, "capabilities": a.capabilities} for a in dag.agents],
        "studio_canvas": result.studio_canvas,
        "simulation": {
            "total_latency_ms": sim.total_latency_ms,
            "cost_per_run_usd": sim.cost_per_run_usd,
            "estimated_monthly_usd": sim.estimated_monthly_usd,
            "total_tokens": sim.total_tokens,
            "warnings": sim.warnings,
        },
        "score": {
            "overall": sc.overall, "grade": sc.grade,
            "reliability": sc.reliability, "cost_efficiency": sc.cost_efficiency,
            "latency": sc.latency, "scalability": sc.scalability,
            "suggestions": sc.suggestions[:3],
        },
        "runtime_plans": [
            {"runtime": rp.target_runtime.value, "is_valid": rp.is_valid}
            for rp in result.runtime_plans
        ],
        "processing_ms": result.processing_ms,
        "engine_timings": result.engine_timings,
    }


@router.get("/{generation_id}")
async def get_workflow(
    generation_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.modules.workflow.models import WorkflowGeneration, WorkflowNode as WN, WorkflowEdge as WE

    gen = await session.get(WorkflowGeneration, generation_id)
    if not gen:
        raise HTTPException(status_code=404, detail="Workflow not found")

    nodes_q = (await session.execute(select(WN).where(WN.generation_id == generation_id))).scalars().all()
    edges_q = (await session.execute(select(WE).where(WE.generation_id == generation_id))).scalars().all()

    return {
        "generation_id": str(gen.id),
        "title": gen.title,
        "domain": gen.domain,
        "strategy": gen.generation_strategy,
        "status": gen.status,
        "nodes": [{"id": n.node_id, "label": n.label, "type": n.node_type, "capability": n.capability,
                   "tool": n.tool, "step": n.step_index} for n in sorted(nodes_q, key=lambda x: x.step_index)],
        "edges": [{"id": e.edge_id, "from": e.source_node_id, "to": e.target_node_id} for e in edges_q],
        "created_at": gen.created_at.isoformat(),
    }


@router.get("/{generation_id}/score")
async def get_score(
    generation_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.modules.workflow.models import WorkflowScore
    stmt = select(WorkflowScore).where(WorkflowScore.generation_id == generation_id)
    score = (await session.execute(stmt)).scalar_one_or_none()
    if not score:
        raise HTTPException(status_code=404, detail="Score not found")
    return {
        "overall": score.overall, "grade": score.grade,
        "reliability": score.reliability, "scalability": score.scalability,
        "cost_efficiency": score.cost_efficiency, "latency": score.latency,
        "maintainability": score.maintainability, "agent_reuse": score.agent_reuse,
        "suggestions": score.suggestions,
    }


@router.get("/{generation_id}/runtime-plan")
async def get_runtime_plan(
    generation_id: uuid.UUID,
    target_runtime: str = Query("aura_runtime"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.modules.workflow.models import WorkflowCompilation
    stmt = select(WorkflowCompilation).where(
        WorkflowCompilation.generation_id == generation_id,
        WorkflowCompilation.target_runtime == target_runtime,
    )
    comp = (await session.execute(stmt)).scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="Runtime plan not found")
    return {
        "runtime": comp.target_runtime,
        "is_valid": comp.is_valid,
        "compiled_plan": comp.compiled_plan,
        "deployment_metadata": comp.deployment_metadata,
    }


@router.post("/{generation_id}/publish")
async def publish_to_studio(
    generation_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Push the generated workflow canvas into Agent Studio."""
    from sqlalchemy import select
    from src.modules.workflow.models import WorkflowGeneration, WorkflowNode as WN, WorkflowEdge as WE
    from src.modules.studio.models import StudioWorkflow

    gen = await session.get(WorkflowGeneration, generation_id)
    if not gen:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Re-generate studio canvas from stored nodes/edges
    nodes_q = (await session.execute(select(WN).where(WN.generation_id == generation_id))).scalars().all()
    edges_q = (await session.execute(select(WE).where(WE.generation_id == generation_id))).scalars().all()

    # Build React Flow compatible canvas
    rf_nodes = []
    rf_edges = []
    for n in sorted(nodes_q, key=lambda x: x.step_index):
        rf_nodes.append({
            "id": n.node_id, "type": n.node_type,
            "position": {"x": n.position_x, "y": n.position_y},
            "data": {
                "label": n.label, "nodeType": n.node_type,
                "capability": n.capability, "toolName": n.tool,
                "description": n.description, "generated": True,
            },
        })
    for e in edges_q:
        rf_edges.append({
            "id": e.edge_id, "source": e.source_node_id,
            "target": e.target_node_id, "animated": True,
            "data": {"edgeType": e.edge_type},
        })

    canvas = {"nodes": rf_nodes, "edges": rf_edges, "viewport": {"x": 0, "y": 0, "zoom": 0.8}}

    # Create Studio workflow
    studio_wf = StudioWorkflow(
        project_id=gen.project_id,
        created_by=current_user.id,
        name=gen.title,
        description=f"Auto-generated {gen.domain} workflow",
        tags=["generated", gen.domain],
        canvas_state=canvas,
        node_count=len(rf_nodes),
        edge_count=len(rf_edges),
        status="draft",
    )
    session.add(studio_wf)

    gen.studio_workflow_id = studio_wf.id
    gen.updated_at = datetime.now(timezone.utc)
    await session.commit()

    return {
        "studio_workflow_id": str(studio_wf.id),
        "generation_id": str(generation_id),
        "studio_url": f"/studio/{studio_wf.id}",
        "message": f"✓ Workflow published to Agent Studio. Open /studio/{studio_wf.id} to edit.",
    }


@router.get("/templates/list")
async def list_templates(
    domain: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.workflow.template_registry import TEMPLATES
    result = []
    for name, tpl in TEMPLATES.items():
        if domain and tpl.domain != domain:
            continue
        result.append({
            "name": name, "display_name": tpl.display_name,
            "domain": tpl.domain, "description": tpl.description,
            "capability_pattern": tpl.capability_pattern,
            "node_count": len(tpl.node_sequence),
            "has_parallel": bool(tpl.parallel_groups),
            "has_human_approval": tpl.has_human_approval,
            "estimated_latency_ms": tpl.estimated_latency_ms,
            "estimated_cost_per_run": tpl.estimated_cost_per_run,
        })
    return result
