from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class WorkflowGeneration(Base):
    __tablename__ = "wfe_generations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    template_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("wfe_templates.id", ondelete="SET NULL"), nullable=True)
    architect_blueprint_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_blueprints.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(128), nullable=False)
    capabilities_input: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tools_input: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    requirements_input: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="generating")
    generation_strategy: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    processing_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    studio_workflow_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("studio_workflows.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    nodes: Mapped[list[WorkflowNode]] = relationship("WorkflowNode", back_populates="generation", cascade="all, delete-orphan")
    edges: Mapped[list[WorkflowEdge]] = relationship("WorkflowEdge", back_populates="generation", cascade="all, delete-orphan")
    simulation: Mapped[Optional[WorkflowSimulation]] = relationship("WorkflowSimulation", back_populates="generation", uselist=False, cascade="all, delete-orphan")
    score: Mapped[Optional[WorkflowScore]] = relationship("WorkflowScore", back_populates="generation", uselist=False, cascade="all, delete-orphan")
    compilations: Mapped[list[WorkflowCompilation]] = relationship("WorkflowCompilation", back_populates="generation", cascade="all, delete-orphan")


class WorkflowNode(Base):
    __tablename__ = "wfe_nodes"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    generation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False)
    node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    capability: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    tool: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    position_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    position_y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_parallel: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    estimated_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    step_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    generation: Mapped[WorkflowGeneration] = relationship("WorkflowGeneration", back_populates="nodes")


class WorkflowEdge(Base):
    __tablename__ = "wfe_edges"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    generation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False)
    edge_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    target_node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    edge_type: Mapped[str] = mapped_column(String(64), nullable=False, default="task_flow")
    label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    condition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    generation: Mapped[WorkflowGeneration] = relationship("WorkflowGeneration", back_populates="edges")


class WorkflowSimulation(Base):
    __tablename__ = "wfe_simulations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    generation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False, unique=True)
    estimated_total_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_cost_per_run_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_monthly_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_total_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    model_calls: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tool_calls: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    memory_operations: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    parallel_paths: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    critical_path: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    bottlenecks: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    failure_points: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    warnings: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    generation: Mapped[WorkflowGeneration] = relationship("WorkflowGeneration", back_populates="simulation")


class WorkflowScore(Base):
    __tablename__ = "wfe_scores"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    generation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False, unique=True)
    overall: Mapped[float] = mapped_column(Float, nullable=False)
    reliability: Mapped[float] = mapped_column(Float, nullable=False)
    scalability: Mapped[float] = mapped_column(Float, nullable=False)
    cost_efficiency: Mapped[float] = mapped_column(Float, nullable=False)
    latency: Mapped[float] = mapped_column(Float, nullable=False)
    maintainability: Mapped[float] = mapped_column(Float, nullable=False)
    agent_reuse: Mapped[float] = mapped_column(Float, nullable=False)
    grade: Mapped[str] = mapped_column(String(4), nullable=False)
    breakdown: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    suggestions: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    generation: Mapped[WorkflowGeneration] = relationship("WorkflowGeneration", back_populates="score")


class WorkflowCompilation(Base):
    __tablename__ = "wfe_compilations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    generation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False)
    target_runtime: Mapped[str] = mapped_column(String(64), nullable=False)
    compiled_plan: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    execution_graph: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    deployment_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    validation_errors: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    generation: Mapped[WorkflowGeneration] = relationship("WorkflowGeneration", back_populates="compilations")


class WorkflowTemplate(Base):
    __tablename__ = "wfe_templates"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capability_pattern: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    node_definitions: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    edge_definitions: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    version: Mapped[str] = mapped_column(String(16), nullable=False, default="1.0")
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    success_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
