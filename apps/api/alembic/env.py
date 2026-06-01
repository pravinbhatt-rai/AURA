from __future__ import annotations

import asyncio
import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

# ── Ensure project root is on sys.path ─────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ── Import all models so they register with metadata ───────────────────────────
# ORDER MATTERS: import base first, then all models
from src.core.database.base import Base  # noqa: E402

# Import all models explicitly to ensure they're registered with Base.metadata
from src.modules.users.models import User  # noqa: E402, F401
from src.modules.auth.models import RefreshToken  # noqa: E402, F401
from src.modules.projects.models import Project, ProjectMember  # noqa: E402, F401
from src.modules.users.api_key_model import APIKey  # noqa: E402, F401
from src.modules.users.audit_log_model import AuditLog  # noqa: E402, F401
from src.modules.analysis.models import AnalysisRun  # noqa: E402, F401
from src.modules.evaluation.models import EvaluationRun  # noqa: E402, F401
from src.modules.optimization.models import OptimizationRun  # noqa: E402, F401
from src.modules.deployments.models import Deployment  # noqa: E402, F401
from src.modules.observability.models import ObsTrace  # noqa: E402, F401
from src.modules.learning.models import LearnAgentDNA  # noqa: E402, F401
from src.modules.reasoning.models import RRTreeNode  # noqa: E402, F401
from src.modules.copilot.models import CopilotSession  # noqa: E402, F401
from src.modules.registry.models import RegistryPackage  # noqa: E402, F401
from src.modules.cloud.models import (  # noqa: E402, F401
    CloudCluster, CloudImage, CloudDeployment, CloudReplica,
    CloudNetworking, CloudSecret, CloudAutoscaling, CloudEvent,
    CloudMetric, CloudLog, CloudResourceAllocation,
)
from src.modules.architect.interview_models import (  # noqa: E402, F401
    ArchitectInterviewState, ArchitectRequirement, ArchitectQuestion, ArchitectAnswer,
)
from src.modules.workflow.models import (  # noqa: E402, F401
    WorkflowGeneration, WorkflowNode as WFNode, WorkflowEdge as WFEdge,
    WorkflowSimulation, WorkflowScore, WorkflowCompilation, WorkflowTemplate,
)
from src.modules.architect.models import (  # noqa: E402, F401
    ArchitectSession, ArchitectBlueprint, ArchitectScore, ArchitectValidation,
)
from src.modules.studio.models import (  # noqa: E402, F401
    StudioWorkflow, WorkflowVersion, WorkflowNode, WorkflowEdge,
    WorkflowExecution, WorkflowTemplate, WorkflowSimulation,
)
from src.modules.memory.models import (  # noqa: E402, F401
    Workspace, WorkspaceMember, WorkspaceMemory, WorkspaceEntity,
    WorkspaceRelationship, WorkspaceTask, WorkspaceGoal, WorkspaceDecision,
    WorkspaceDocument, WorkspaceArtifact, WorkspaceConversation,
    WorkspaceMemoryEvent, WorkspaceMemoryVersion, WorkspaceMemoryStat,
)
from src.modules.mesh.models import (  # noqa: E402, F401
    AgentMailbox, MeshMessage as MeshAgentMessage, MeshTask as MeshAgentTask,
    AgentEvent, AgentRoute, AgentHeartbeat, AgentPermission, AgentCollaboration,
)
from src.modules.capabilities.models import (  # noqa: E402, F401
    CapabilityTaxonomy, CapabilityExtractionRun, RepositoryCapability,
    RepositorySkill, RepositoryWorkflow, RepositoryRole,
    RepositoryFingerprint, CapabilityCoOccurrence,
)
from src.modules.runtime.models import (  # noqa: E402, F401
    AgentRuntime, RuntimeSession, RuntimeExecution,
    RuntimeEvent, RuntimeHealth, RuntimeCapability, RuntimeArtifact,
)
from src.modules.importer.models import ImportJob, ImportReport, ImportVersion  # noqa: E402, F401
from src.modules.composer.models import (  # noqa: E402, F401
    CompositeAgent, AgentComposition, CompositionScore,
    CompositionVersion, CompositionRevenueRule,
)
from src.modules.marketplace.models import (  # noqa: E402, F401
    MarketplacePublisher, MarketplaceCategory, MarketplaceListing,
    MarketplaceCertification, MarketplaceLicense, MarketplaceReview,
    MarketplaceInstall, MarketplacePurchase, MarketplaceSubscription,
    MarketplaceRevenueEvent, MarketplaceRevenueShare, MarketplaceAnalytics,
)
from src.modules.swarm.models import (  # noqa: E402, F401
    Swarm, SwarmMember, SwarmSession, SwarmTask, SwarmObservation,
    SwarmDebate, SwarmVote, SwarmConsensus, SwarmPrediction,
    SwarmReputation, SwarmLearning, SwarmLeadership,
)
from src.modules.marketplace_deploy.models import (  # noqa: E402, F401
    MarketplaceDeployment, MarketplaceInstallation,
)
from src.modules.toolruntime.models import (  # noqa: E402, F401
    ToolRuntimeSession, ToolRuntimeExecution, ToolRuntimeMetrics,
)
from src.modules.gateway.models import (  # noqa: E402, F401
    GatewayRoute, GatewayRequest, GatewayRateLimit,
)
from src.modules.multiagent.models import (  # noqa: E402, F401
    RuntimeAgent, RuntimeTask, RuntimeTaskAssignment,
)
from src.modules.agent_memory.models import (  # noqa: E402, F401
    AgentMemory, MemorySession, MemoryAccessLog,
)
from src.modules.network.models import (  # noqa: E402, F401
    AgentNetworkNode, AgentNetworkMessage, AgentNetworkPresence,
    AgentEndpoint, EndpointRequest, EndpointApiKey,
)
from src.modules.hosting.models import (  # noqa: E402, F401
    AgentDeployment, DeploymentEvent, DeploymentMemoryMount, DeploymentTool,
    Sandbox, SandboxMount, SandboxRtEvent,
)
from src.modules.approvals.models import (  # noqa: E402, F401
    ApprovalPolicy, ApprovalTemplate, ApprovalRequest, ApprovalWorkflow,
    ApprovalStep, ApprovalDecision, ApprovalEvidence, ApprovalSimulation,
    ApprovalEscalation, ApprovalNotification, ApprovalAuditLog,
    AgentApprovalRequest, SwarmApprovalRequest,
)
from src.modules.permissions.models import (  # noqa: E402, F401
    ToolDefinition, ToolCapability, ToolPermission, PermissionGroup,
    AgentIdentity, PermissionRequest, PermissionApproval,
    PermissionPolicy, PermissionAudit, PermissionRiskScore, ToolPermissionGraph,
)
from src.modules.sandbox.models import (  # noqa: E402, F401
    SandboxProfile, SandboxPolicy, SandboxSession, SandboxPermission,
    SandboxEvent, SandboxMetric, SandboxRiskReport, SandboxSecretLease,
    SandboxApproval,
)
from src.modules.fabric.models import (  # noqa: E402, F401
    FabricRegion, FabricCluster, FabricNode, FabricDeployment,
    FabricRoute, FabricScaling, FabricHealth, FabricFailover,
    FabricCapacity, FabricRegistry,
)
from src.modules.evolution_engine.models import (  # noqa: E402, F401
    EvolutionPattern, EvolutionRecommendation, EvolutionBenchmark,
    EvolutionPrediction, EvolutionSimulation, EvolutionFailure,
    EvolutionReputation, EvolutionRanking, EvolutionApproval, EvolutionGraph,
)
from src.modules.os.models import (  # noqa: E402, F401
    OSResource, OSTask, OSProcess, OSEvent as OSEventRecord,
    OSSchedulerRecord, OSRuntime, OSMemoryRoute,
    OSResourceGraph, OSStateSnapshot, OSWorkflowRun,
)
from src.modules.enterprise.models import (  # noqa: E402, F401
    Organization, Department, Team, Role, Membership, Permission,
    Policy, EnterpriseAuditLog, EnterpriseApprovalRequest, EnterpriseApprovalStep,
    Budget, BudgetEvent, OrganizationMemory, ComplianceControl, SsoProvider,
)

# ── Alembic Config ──────────────────────────────────────────────────────────────
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata for autogenerate
target_metadata = Base.metadata


def get_url() -> str:
    """Get database URL from settings, overriding alembic.ini."""
    from src.core.config import get_settings
    settings = get_settings()
    return settings.ASYNC_DATABASE_URL


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    In this scenario we don't need an actual DB connection — just the URL.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        include_schemas=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: object) -> None:
    context.configure(
        connection=connection,  # type: ignore[arg-type]
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        include_schemas=True,
        render_as_batch=False,  # PostgreSQL supports DDL transactions
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    Uses async engine for asyncpg driver compatibility.
    """
    url = get_url()

    connectable = create_async_engine(url, echo=False)

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
