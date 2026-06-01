from __future__ import annotations

from fastapi import APIRouter

from src.modules.analysis.router import repo_analysis_router
from src.modules.analysis.router import router as analysis_router
from src.modules.auth.router import router as auth_router
from src.modules.evaluation.router import router as evaluation_router
from src.modules.evaluation.router import repo_evaluation_router
from src.modules.deployments.router import router as deployments_router
from src.modules.deployments.router import project_deployments_router
from src.modules.optimization.router import router as optimization_router
from src.modules.optimization.router import repo_optimization_router
from src.modules.github.router import router as github_router
from src.modules.projects.router import router as projects_router
from src.modules.learning.router import router as learning_router
from src.modules.observability.router import ingest_router, query_router
from src.modules.copilot.router import router as copilot_router
from src.modules.reasoning.router import router as reasoning_router
from src.modules.registry.router import router as registry_router
from src.modules.repositories.router import router as repositories_router
from src.modules.runtime.router import router as runtime_router
from src.modules.capabilities.router import router as capabilities_router
from src.modules.mesh.router import router as mesh_router
from src.modules.memory.router import router as memory_router
from src.modules.studio.router import router as studio_router
from src.modules.cloud.router import router as cloud_router
from src.modules.architect.router import router as architect_router
from src.modules.architect.interview_router import router as interview_router
from src.modules.workflow.router import router as workflow_router
from src.modules.repositories.router import webhook_router
from src.modules.users.router import router as users_router
from src.modules.importer.router import router as importer_router
from src.modules.composer.router import router as composer_router
from src.modules.marketplace.router import router as marketplace_router
from src.modules.swarm.router import router as swarm_router
from src.modules.enterprise.router import router as enterprise_router
from src.modules.os.router import router as os_router
from src.modules.evolution_engine.router import router as evolution_router
from src.modules.fabric.router import router as fabric_router
from src.modules.sandbox.router import router as sandbox_router
from src.modules.permissions.router import router as permissions_router
from src.modules.approvals.router import router as approvals_router
from src.modules.hosting.router import router as hosting_router
from src.modules.network.router import network_router, endpoints_router
from src.modules.multiagent.router import router as runtime_router
from src.modules.agent_memory.router import router as agent_memory_router
from src.modules.toolruntime.router import router as toolruntime_router
from src.modules.gateway.router import router as gateway_router
from src.modules.marketplace_deploy.router import router as mktpl_deploy_router
from src.modules.launch.router import router as launch_router
from src.modules.permissions.router import tools_router
from src.modules.enterprise.router import approvals_router
from src.modules.enterprise.router import governance_router

# Main API v1 router
api_v1_router = APIRouter(prefix="/api/v1")

# Register sub-routers
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(repositories_router)
api_v1_router.include_router(github_router)
api_v1_router.include_router(webhook_router)
api_v1_router.include_router(analysis_router)
api_v1_router.include_router(repo_analysis_router)
api_v1_router.include_router(evaluation_router)
api_v1_router.include_router(repo_evaluation_router)
api_v1_router.include_router(optimization_router)
api_v1_router.include_router(repo_optimization_router)
api_v1_router.include_router(deployments_router)
api_v1_router.include_router(project_deployments_router)
api_v1_router.include_router(ingest_router)
api_v1_router.include_router(query_router)
api_v1_router.include_router(learning_router)
api_v1_router.include_router(reasoning_router)
api_v1_router.include_router(copilot_router)
api_v1_router.include_router(registry_router)
api_v1_router.include_router(runtime_router)
api_v1_router.include_router(capabilities_router)
api_v1_router.include_router(mesh_router)
api_v1_router.include_router(memory_router)
api_v1_router.include_router(studio_router)
api_v1_router.include_router(cloud_router)
api_v1_router.include_router(architect_router)
api_v1_router.include_router(interview_router)
api_v1_router.include_router(workflow_router)
api_v1_router.include_router(importer_router)
api_v1_router.include_router(composer_router)
api_v1_router.include_router(marketplace_router)
api_v1_router.include_router(swarm_router)
api_v1_router.include_router(enterprise_router)
api_v1_router.include_router(os_router)
api_v1_router.include_router(evolution_router)
api_v1_router.include_router(fabric_router)
api_v1_router.include_router(sandbox_router)
api_v1_router.include_router(permissions_router)
api_v1_router.include_router(tools_router)
api_v1_router.include_router(approvals_router)
api_v1_router.include_router(governance_router)
api_v1_router.include_router(hosting_router)
api_v1_router.include_router(network_router)
api_v1_router.include_router(endpoints_router)
api_v1_router.include_router(runtime_router)
api_v1_router.include_router(agent_memory_router)
api_v1_router.include_router(toolruntime_router)
api_v1_router.include_router(gateway_router)
api_v1_router.include_router(mktpl_deploy_router)
api_v1_router.include_router(launch_router)
