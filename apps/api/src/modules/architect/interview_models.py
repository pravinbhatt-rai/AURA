from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class ArchitectInterviewState(Base):
    __tablename__ = "architect_interview_states"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_sessions.id", ondelete="CASCADE"), nullable=False, unique=True)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="collecting")
    domain: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    initial_requirement: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_facts: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    total_questions_planned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    questions_asked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    questions_skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_question_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completeness_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    critical_missing_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    optional_missing_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blueprint_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_blueprints.id", ondelete="SET NULL"), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    requirements: Mapped[list[ArchitectRequirement]] = relationship("ArchitectRequirement", back_populates="interview", cascade="all, delete-orphan")
    questions: Mapped[list[ArchitectQuestion]] = relationship("ArchitectQuestion", back_populates="interview", cascade="all, delete-orphan", order_by="ArchitectQuestion.question_index")
    answers: Mapped[list[ArchitectAnswer]] = relationship("ArchitectAnswer", back_populates="interview", cascade="all, delete-orphan")


class ArchitectRequirement(Base):
    __tablename__ = "architect_requirements"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    interview_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_interview_states.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    req_key: Mapped[str] = mapped_column(String(255), nullable=False)
    req_category: Mapped[str] = mapped_column(String(64), nullable=False)
    req_value: Mapped[str] = mapped_column(Text, nullable=False)
    raw_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="answer")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    interview: Mapped[ArchitectInterviewState] = relationship("ArchitectInterviewState", back_populates="requirements")


class ArchitectQuestion(Base):
    __tablename__ = "architect_questions"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    interview_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_interview_states.id", ondelete="CASCADE"), nullable=False)
    question_index: Mapped[int] = mapped_column(Integer, nullable=False)
    req_key: Mapped[str] = mapped_column(String(255), nullable=False)
    req_category: Mapped[str] = mapped_column(String(64), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False, default="single_choice")
    options: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    placeholder: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    why_asking: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    example_answer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    blocks: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    skipped_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    interview: Mapped[ArchitectInterviewState] = relationship("ArchitectInterviewState", back_populates="questions")
    answers: Mapped[list[ArchitectAnswer]] = relationship("ArchitectAnswer", back_populates="question", cascade="all, delete-orphan")


class ArchitectAnswer(Base):
    __tablename__ = "architect_answers"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_questions.id", ondelete="CASCADE"), nullable=False)
    interview_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_interview_states.id", ondelete="CASCADE"), nullable=False)
    raw_answer: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parsed_values: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    interview: Mapped[ArchitectInterviewState] = relationship("ArchitectInterviewState", back_populates="answers")
    question: Mapped[ArchitectQuestion] = relationship("ArchitectQuestion", back_populates="answers")
