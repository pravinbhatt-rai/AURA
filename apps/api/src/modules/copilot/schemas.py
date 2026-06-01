from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


# ─── Request schemas ──────────────────────────────────────────────────────────


class ChatRequest(BaseModel):
    message: str
    repository_id: Optional[uuid.UUID] = None
    project_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    model: str = "qwen2.5:3b"
    ollama_base_url: Optional[str] = None  # override env OPENAI_BASE_URL at request time


class ExecutiveReportRequest(BaseModel):
    repository_id: uuid.UUID
    report_type: str = "full"


# ─── Response schemas ─────────────────────────────────────────────────────────


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    message_id: uuid.UUID
    answer: str
    intent: str
    confidence: float
    evidence: list[dict]
    recommendations: list[dict]
    latency_ms: float
    model_used: str


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    repository_id: Optional[uuid.UUID]
    model_used: str
    message_count: int
    last_message_at: Optional[datetime]
    created_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    intent: Optional[str]
    evidence: list[Any]
    confidence: float
    created_at: datetime


class ExecutiveReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    project_id: Optional[uuid.UUID]
    report_type: str
    title: str
    executive_summary: str
    key_findings: list[Any]
    metrics: dict[str, Any]
    recommendations: list[Any]
    generated_by: str
    model_used: Optional[str]
    created_at: datetime
    updated_at: datetime


class ContextResponse(BaseModel):
    repository_id: uuid.UUID
    repository_name: str
    framework: list[str]
    agent_type: Optional[str]
    architecture_summary: Optional[str]
    recent_findings: list[dict]
    active_recommendations: list[dict]
    memory_entries: list[dict]
