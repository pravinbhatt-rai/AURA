from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class ApprovalPolicy(Base):
    __tablename__ = "approval_policies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False, default="action_type")
    trigger_value: Mapped[str] = mapped_column(String(255), nullable=False)
    min_approvers: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    required_roles: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    required_departments: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    require_sequential: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_timeout_hours: Mapped[float] = mapped_column(Float, nullable=False, default=24.0)
    escalation_delay_hours: Mapped[float] = mapped_column(Float, nullable=False, default=4.0)
    auto_deny_on_expire: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    require_evidence: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    require_simulation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class ApprovalTemplate(Base):
    __tablename__ = "approval_templates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    action_type: Mapped[str] = mapped_column(String(128), nullable=False)
    title_template: Mapped[str] = mapped_column(String(255), nullable=False)
    description_template: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_policy_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    evidence_schema: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    required_context_fields: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requester_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    requester_agent_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    requester_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    requester_type: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    action_type: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    resource_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    action_payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    policy_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    template_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    required_approvers: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approvals_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    denials_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    workflow: Mapped[Optional[ApprovalWorkflow]] = relationship("ApprovalWorkflow", back_populates="request",
                                                                  uselist=False, cascade="all, delete-orphan")
    decisions: Mapped[list[ApprovalDecision]] = relationship("ApprovalDecision", back_populates="request",
                                                               cascade="all, delete-orphan")
    evidence: Mapped[Optional[ApprovalEvidence]] = relationship("ApprovalEvidence", back_populates="request",
                                                                  uselist=False, cascade="all, delete-orphan")
    simulation: Mapped[Optional[ApprovalSimulation]] = relationship("ApprovalSimulation", back_populates="request",
                                                                      uselist=False, cascade="all, delete-orphan")
    escalations: Mapped[list[ApprovalEscalation]] = relationship("ApprovalEscalation", back_populates="request",
                                                                   cascade="all, delete-orphan")


class ApprovalWorkflow(Base):
    __tablename__ = "approval_workflows"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    workflow_type: Mapped[str] = mapped_column(String(32), nullable=False, default="sequential")
    total_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_step: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    request: Mapped[ApprovalRequest] = relationship("ApprovalRequest", back_populates="workflow")
    steps: Mapped[list[ApprovalStep]] = relationship("ApprovalStep", back_populates="workflow",
                                                       cascade="all, delete-orphan",
                                                       order_by="ApprovalStep.step_number")


class ApprovalStep(Base):
    __tablename__ = "approval_steps"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                     ForeignKey("approval_workflows.id", ondelete="CASCADE"),
                                                     nullable=False)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    step_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    required_role: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    required_department: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    approver_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    approver_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    decision: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    workflow: Mapped[ApprovalWorkflow] = relationship("ApprovalWorkflow", back_populates="steps")


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    step_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    approver_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    approver_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    approver_role: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_final: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    request: Mapped[ApprovalRequest] = relationship("ApprovalRequest", back_populates="decisions")


class ApprovalEvidence(Base):
    __tablename__ = "approval_evidence"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    agent_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tool_calls: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    files_changed: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    affected_resources: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    risk_analysis: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    simulation_result: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    cost_estimate: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    rollback_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    test_results: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    swarm_votes: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    additional_context: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    request: Mapped[ApprovalRequest] = relationship("ApprovalRequest", back_populates="evidence")


class ApprovalSimulation(Base):
    __tablename__ = "approval_simulations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    simulation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    success_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    downtime_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_impact_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_factors: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    warnings: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    rollback_feasible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rollback_steps: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    blast_radius: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    raw_output: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    request: Mapped[ApprovalRequest] = relationship("ApprovalRequest", back_populates="simulation")


class ApprovalEscalation(Base):
    __tablename__ = "approval_escalations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    from_approver_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    to_approver_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    to_approver_role: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    escalation_type: Mapped[str] = mapped_column(String(32), nullable=False, default="timeout")
    escalation_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    request: Mapped[ApprovalRequest] = relationship("ApprovalRequest", back_populates="escalations")


class ApprovalNotification(Base):
    __tablename__ = "approval_notifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    recipient_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    recipient_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    notification_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class ApprovalAuditLog(Base):
    __tablename__ = "approval_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    actor_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    actor_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    event_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class AgentApprovalRequest(Base):
    __tablename__ = "agent_approval_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    agent_id: Mapped[str] = mapped_column(String(255), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(255), nullable=False)
    agent_source: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    sandbox_session_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    permission_code: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tool_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    capability: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    agent_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trust_level: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class SwarmApprovalRequest(Base):
    __tablename__ = "swarm_approval_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("approval_requests.id", ondelete="CASCADE"),
                                                    nullable=False)
    swarm_id: Mapped[str] = mapped_column(String(255), nullable=False)
    swarm_name: Mapped[str] = mapped_column(String(255), nullable=False)
    swarm_goal: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    member_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    votes: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    approve_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reject_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    abstain_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    consensus_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    swarm_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    swarm_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
