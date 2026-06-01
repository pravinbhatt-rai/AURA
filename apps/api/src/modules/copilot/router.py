from __future__ import annotations

import time
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.copilot.schemas import (
    ChatRequest,
    ChatResponse,
    ContextResponse,
    ExecutiveReportRequest,
    ExecutiveReportResponse,
    MessageResponse,
    SessionResponse,
)
from src.modules.users.models import User
from src.repositories.copilot_repository import CopilotRepository

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/copilot", tags=["Copilot"])


# ─── Intent classification ────────────────────────────────────────────────────


def _classify_intent(question: str) -> str:
    q = question.lower()
    if any(kw in q for kw in ["architect", "structure", "design", "pattern", "module"]):
        return "architecture"
    if any(kw in q for kw in ["slow", "latency", "performance", "speed", "bottleneck"]):
        return "performance"
    if any(kw in q for kw in ["cost", "token", "price", "expensive", "cheap"]):
        return "cost"
    if any(kw in q for kw in ["prompt", "quality", "instruction", "system prompt"]):
        return "prompt_quality"
    if any(kw in q for kw in ["model", "gpt", "claude", "llm", "ollama", "which model"]):
        return "model"
    if any(kw in q for kw in ["tool", "function", "capability", "plugin"]):
        return "tool"
    if any(kw in q for kw in ["deploy", "production", "release", "environment"]):
        return "deployment"
    if any(kw in q for kw in ["optim", "improve", "refactor", "better", "enhance"]):
        return "optimization"
    if any(kw in q for kw in ["secur", "auth", "permission", "vulnerability", "exploit"]):
        return "security"
    if any(kw in q for kw in ["memory", "context window", "remember", "forget"]):
        return "memory"
    if any(kw in q for kw in ["repo", "repository", "codebase", "file", "code"]):
        return "repository"
    if any(kw in q for kw in ["hallucin", "wrong", "incorrect", "fabricat"]):
        return "hallucination"
    return "general"


# ─── Context gathering ────────────────────────────────────────────────────────


async def _gather_context(
    repository_id: Optional[uuid.UUID],
    project_id: Optional[uuid.UUID],
    session: AsyncSession,
) -> dict:
    """Pull evidence from all existing engines for the given repository/project."""
    context: dict = {
        "analysis": [],
        "evaluation": [],
        "optimization": [],
        "reasoning": [],
        "observability": [],
        "learning": [],
    }

    if repository_id is None:
        return context

    try:
        from src.repositories.analysis_repository import AnalysisRepository
        analysis_repo = AnalysisRepository(session)
        runs = await analysis_repo.get_runs_for_repository(repository_id, limit=3)
        context["analysis"] = [
            {
                "id": str(r.id),
                "status": r.status,
                "framework": getattr(r, "framework", None),
                "agent_type": getattr(r, "agent_type", None),
                "architecture_summary": getattr(r, "architecture_summary", None),
                "findings_count": len(getattr(r, "findings", []) or []),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    except Exception as exc:
        logger.debug("Analysis context unavailable", error=str(exc))

    try:
        from src.repositories.evaluation_repository import EvaluationRepository
        eval_repo = EvaluationRepository(session)
        runs = await eval_repo.get_runs_for_repository(repository_id, limit=3)
        context["evaluation"] = [
            {
                "id": str(r.id),
                "status": r.status,
                "overall_score": getattr(r, "overall_score", None),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    except Exception as exc:
        logger.debug("Evaluation context unavailable", error=str(exc))

    try:
        from src.repositories.optimization_repository import OptimizationRepository
        opt_repo = OptimizationRepository(session)
        runs = await opt_repo.get_runs_for_repository(repository_id, limit=3)
        context["optimization"] = [
            {
                "id": str(r.id),
                "status": r.status,
                "recommendations_count": len(getattr(r, "recommendations", []) or []),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    except Exception as exc:
        logger.debug("Optimization context unavailable", error=str(exc))

    try:
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(session)
        metrics = await reason_repo.get_architecture_metrics(repository_id)
        if metrics:
            context["reasoning"] = [{
                "total_nodes": metrics.total_nodes,
                "total_edges": metrics.total_edges,
                "max_depth": metrics.max_depth,
                "complexity_score": metrics.complexity_score,
                "maintainability_score": metrics.maintainability_score,
                "circular_deps_count": metrics.circular_deps_count,
            }]
        memory = await reason_repo.get_memory(repository_id)
        context["memory"] = [
            {"layer": m.layer, "key": m.key, "content": m.content[:200]}
            for m in memory[:10]
        ]
    except Exception as exc:
        logger.debug("Reasoning context unavailable", error=str(exc))

    try:
        from src.repositories.observability_repository import ObservabilityRepository
        obs_repo = ObservabilityRepository(session)
        traces = await obs_repo.get_traces_for_repository(repository_id, limit=5)
        context["observability"] = [
            {
                "id": str(t.id),
                "name": getattr(t, "name", None),
                "status": getattr(t, "status", None),
                "latency_ms": getattr(t, "latency_ms", None),
            }
            for t in traces
        ]
    except Exception as exc:
        logger.debug("Observability context unavailable", error=str(exc))

    return context


def _build_system_prompt(intent: str, context: dict) -> str:
    return (
        "You are Aura Copilot — a repository intelligence assistant grounded in real data. "
        "Answer only from the evidence provided. If evidence is insufficient, say so. "
        "Do not hallucinate. Be concise and actionable.\n\n"
        f"Intent: {intent}\n"
        f"Context engines available: {[k for k, v in context.items() if v]}"
    )


def _build_user_prompt(question: str, context: dict) -> str:
    import json
    lines = [f"Question: {question}\n", "Evidence from repository engines:\n"]
    for engine, entries in context.items():
        if entries:
            lines.append(f"[{engine.upper()}]\n{json.dumps(entries, indent=2)}\n")
    lines.append("\nAnswer grounded in the evidence above:")
    return "\n".join(lines)


def _extract_recommendations(intent: str, context: dict) -> list[dict]:
    recs: list[dict] = []

    opt_runs = context.get("optimization", [])
    if opt_runs:
        recs.append({
            "title": "Review optimization findings",
            "action": f"Check {opt_runs[0].get('recommendations_count', 0)} pending recommendations",
            "impact": "medium",
            "confidence": 0.8,
        })

    reasoning = context.get("reasoning", [])
    if reasoning and reasoning[0].get("circular_deps_count", 0) > 0:
        recs.append({
            "title": "Resolve circular dependencies",
            "action": f"Fix {reasoning[0]['circular_deps_count']} circular dependency(ies) detected",
            "impact": "high",
            "confidence": 0.9,
        })

    eval_runs = context.get("evaluation", [])
    if eval_runs and eval_runs[0].get("overall_score") is not None:
        score = eval_runs[0]["overall_score"]
        if score < 0.7:
            recs.append({
                "title": "Improve evaluation score",
                "action": f"Current score {score:.2f} — review evaluation report for improvements",
                "impact": "high",
                "confidence": 0.85,
            })

    return recs[:5]


# ─── Chat ─────────────────────────────────────────────────────────────────────


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Ask Aura Copilot a question grounded in repository intelligence",
)
async def chat(
    body: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ChatResponse:
    t0 = time.monotonic()
    repo = CopilotRepository(session)

    # Resolve or create session
    copilot_session = None
    if body.session_id:
        copilot_session = await repo.get_session(body.session_id)
        if copilot_session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found",
            )

    if copilot_session is None:
        title = body.message[:120].strip()
        # Validate repository_id exists before using it as FK
        validated_repo_id = None
        if body.repository_id:
            from src.repositories.repository_repository import RepositoryRepository
            repo_exists = await RepositoryRepository(session).get_by_id(body.repository_id)
            if repo_exists:
                validated_repo_id = body.repository_id
        copilot_session = await repo.create_session({
            "user_id": current_user.id,
            "project_id": body.project_id,
            "repository_id": validated_repo_id,
            "title": title,
            "model_used": body.model,
        })

    # Classify intent
    intent = _classify_intent(body.message)

    # Gather context from all engines
    context = await _gather_context(body.repository_id, body.project_id, session)

    # Store user message
    await repo.create_message(
        session_id=copilot_session.id,
        role="user",
        content=body.message,
        intent=intent,
    )

    # Call LLM
    from src.utils.llm import call_llm
    system_prompt = _build_system_prompt(intent, context)
    user_prompt = _build_user_prompt(body.message, context)

    llm_answer = await call_llm(
        prompt=user_prompt,
        model=body.model,
        system_prompt=system_prompt,
        max_tokens=1024,
        temperature=0.3,
    )

    if not llm_answer:
        # Fallback: template-based answer from context
        analysis = context.get("analysis", [])
        reasoning = context.get("reasoning", [])
        parts: list[str] = []
        if analysis:
            a = analysis[0]
            parts.append(
                f"Repository analysis ({a.get('framework', 'unknown')} framework, "
                f"agent type: {a.get('agent_type', 'unknown')})."
            )
            if a.get("architecture_summary"):
                parts.append(a["architecture_summary"])
        if reasoning:
            r = reasoning[0]
            parts.append(
                f"Architecture: {r.get('total_nodes', 0)} nodes, "
                f"complexity score {r.get('complexity_score', 0):.2f}, "
                f"maintainability {r.get('maintainability_score', 0):.2f}."
            )
        if not parts:
            parts = [
                f"No repository data available yet for intent '{intent}'. "
                "Run an analysis first to get grounded answers."
            ]
        llm_answer = " ".join(parts)

    # Build evidence list
    evidence: list[dict] = []
    for engine, entries in context.items():
        for entry in entries[:2]:
            evidence.append({
                "source": engine,
                "content": str(entry)[:300],
                "relevance_score": 0.7,
                "citation": f"{engine}_engine",
            })

    latency_ms = (time.monotonic() - t0) * 1000

    # Store assistant message
    assistant_msg = await repo.create_message(
        session_id=copilot_session.id,
        role="assistant",
        content=llm_answer,
        intent=intent,
        evidence=evidence,
        confidence=0.8 if llm_answer else 0.3,
        latency_ms=round(latency_ms, 2),
        model_used=body.model,
    )

    # Update session counters
    from datetime import datetime, timezone
    await repo.update_session(
        copilot_session.id,
        message_count=copilot_session.message_count + 2,
        last_message_at=datetime.now(timezone.utc),
    )

    recommendations = _extract_recommendations(intent, context)

    return ChatResponse(
        session_id=copilot_session.id,
        message_id=assistant_msg.id,
        answer=llm_answer,
        intent=intent,
        confidence=0.8 if llm_answer else 0.3,
        evidence=evidence,
        recommendations=recommendations,
        latency_ms=round(latency_ms, 2),
        model_used=body.model,
    )


# ─── Streaming Chat ───────────────────────────────────────────────────────────


@router.post(
    "/stream",
    summary="Stream Copilot answer via Server-Sent Events",
    response_class=None,
)
async def chat_stream(
    body: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
):
    """
    SSE streaming endpoint. Returns text/event-stream.

    Events emitted:
      data: {"type": "token", "content": "..."}
      data: {"type": "evidence", "items": [...]}
      data: {"type": "done", "intent": "...", "confidence": 0.8, "latency_ms": 1200}
      data: [DONE]
    """
    import json
    from fastapi.responses import StreamingResponse

    repo = CopilotRepository(session)

    # Validate repo FK
    validated_repo_id = None
    if body.repository_id:
        from src.repositories.repository_repository import RepositoryRepository
        repo_exists = await RepositoryRepository(session).get_by_id(body.repository_id)
        if repo_exists:
            validated_repo_id = body.repository_id

    # Get/create session
    copilot_session = None
    if body.session_id:
        copilot_session = await repo.get_session(body.session_id)
    if copilot_session is None:
        copilot_session = await repo.create_session({
            "user_id": current_user.id,
            "project_id": body.project_id,
            "repository_id": validated_repo_id,
            "title": body.message[:120].strip(),
            "model_used": body.model,
        })

    # Store user message
    await repo.create_message(
        session_id=copilot_session.id,
        role="user",
        content=body.message,
    )

    async def generate():
        import time as _time
        start = _time.monotonic()

        try:
            from src.services.copilot.local_model_client import LocalModelClient
            from src.services.copilot.intent_classifier import IntentClassifier
            from src.services.copilot.context_orchestrator import ContextOrchestrator
            from src.services.copilot.evidence_engine import EvidenceEngine

            intent_clf = IntentClassifier()
            intent = intent_clf.classify(body.message)

            # Gather context
            ctx = None
            if validated_repo_id:
                ctx = await ContextOrchestrator(session).gather(
                    validated_repo_id, intent, body.message
                )

            # Extract evidence
            evidence_items = []
            if ctx:
                evidence_items = EvidenceEngine().extract(ctx, intent.intent_type, body.message)

            # Emit evidence early
            if evidence_items:
                evidence_data = [
                    {
                        "source": e.source,
                        "title": e.title,
                        "content": e.content[:300],
                        "citation": e.citation,
                        "relevanceScore": e.relevance_score,
                        "filePath": e.file_path,
                    }
                    for e in evidence_items
                ]
                yield f"data: {json.dumps({'type': 'evidence', 'items': evidence_data})}\n\n"

            # Build prompt
            from src.services.copilot.copilot_service import INTENT_PROMPT_PREFIXES
            ev_engine = EvidenceEngine()
            prompt_parts = []
            if ctx:
                prompt_parts.append(ctx.to_prompt_context(body.message, intent.intent_type))
            if evidence_items:
                prompt_parts.append(ev_engine.to_prompt_citations(evidence_items))
            prefix = INTENT_PROMPT_PREFIXES.get(intent.intent_type, INTENT_PROMPT_PREFIXES["general"])
            prompt_parts.append(f"## Your Task\n{prefix}")
            prompt_parts.append(f"## User Question\n{body.message}")
            full_prompt = "\n\n".join(prompt_parts)

            # Stream from LLM (allow per-request base URL override for local Ollama)
            llm = LocalModelClient.from_settings()
            if body.model:
                llm.model = body.model
            if body.ollama_base_url:
                llm.base_url = body.ollama_base_url.rstrip("/") + "/v1" if not body.ollama_base_url.endswith("/v1") else body.ollama_base_url

            full_response = ""
            tokens_used = 0

            # Auto-select an installed model if the configured one isn't available
            from src.utils.llm import is_ollama_running, list_ollama_models
            if await is_ollama_running(base_url=body.ollama_base_url):
                installed = await list_ollama_models(base_url=body.ollama_base_url)
                if installed and llm.model not in installed:
                    logger.warning(
                        "Configured model not installed, switching to first available",
                        configured=llm.model, switching_to=installed[0],
                    )
                    llm.model = installed[0]

            try:
                from openai import AsyncOpenAI
                from src.services.copilot.local_model_client import DEFAULT_SYSTEM_PROMPT
                client = AsyncOpenAI(api_key=llm.api_key, base_url=llm.base_url)
                stream = await client.chat.completions.create(
                    model=llm.model,
                    messages=[
                        {"role": "system", "content": DEFAULT_SYSTEM_PROMPT},
                        {"role": "user", "content": full_prompt},
                    ],
                    temperature=0.3,
                    max_tokens=1500,
                    stream=True,
                )
                async for chunk in stream:
                    delta = chunk.choices[0].delta.content or ""
                    if delta:
                        full_response += delta
                        yield f"data: {json.dumps({'type': 'token', 'content': delta})}\n\n"
            except Exception as llm_exc:
                err_str = str(llm_exc)
                logger.error("LLM stream failed", model=llm.model, base_url=llm.base_url, error=err_str)
                if "connect" in err_str.lower() or "connection" in err_str.lower():
                    fallback = f"⚠️ Cannot connect to Ollama at {llm.base_url}. Make sure Ollama is running (`ollama serve`) and reachable."
                elif "model" in err_str.lower() and ("not found" in err_str.lower() or "does not exist" in err_str.lower()):
                    fallback = f"⚠️ Model `{llm.model}` is not installed. Run `ollama pull {llm.model}` or select a different model in Settings → AI Models."
                else:
                    fallback = f"⚠️ LLM error: {err_str[:200]}"
                yield f"data: {json.dumps({'type': 'token', 'content': fallback})}\n\n"
                full_response = fallback

            latency_ms = (_time.monotonic() - start) * 1000

            # Store assistant message
            await repo.create_message(
                session_id=copilot_session.id,
                role="assistant",
                content=full_response,
                intent=intent.intent_type,
                confidence=min(intent.confidence + 0.1, 1.0),
                latency_ms=latency_ms,
                tokens_used=tokens_used,
                model_used=llm.model,
            )

            # Emit done
            yield f"data: {json.dumps({'type': 'done', 'session_id': str(copilot_session.id), 'intent': intent.intent_type, 'confidence': min(intent.confidence + 0.1, 1.0), 'latency_ms': round(latency_ms, 1), 'model_used': llm.model})}\n\n"
            yield "data: [DONE]\n\n"

        except Exception as exc:
            logger.error("Streaming error", error=str(exc))
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)[:200]})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ─── Sessions ─────────────────────────────────────────────────────────────────


@router.get(
    "/sessions",
    response_model=list[SessionResponse],
    summary="List Copilot sessions for the current user",
)
async def list_sessions(
    project_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[SessionResponse]:
    repo = CopilotRepository(session)
    sessions = await repo.list_sessions(current_user.id, project_id=project_id, limit=limit)
    return [SessionResponse.model_validate(s) for s in sessions]


@router.get(
    "/sessions/{session_id}",
    response_model=SessionResponse,
    summary="Get a Copilot session by ID",
)
async def get_session_endpoint(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SessionResponse:
    repo = CopilotRepository(session)
    copilot_session = await repo.get_session(session_id)
    if copilot_session is None or copilot_session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    return SessionResponse.model_validate(copilot_session)


@router.get(
    "/sessions/{session_id}/messages",
    response_model=list[MessageResponse],
    summary="Get messages for a Copilot session",
)
async def get_session_messages(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[MessageResponse]:
    repo = CopilotRepository(session)
    copilot_session = await repo.get_session(session_id)
    if copilot_session is None or copilot_session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    messages = await repo.get_messages(session_id)
    return [MessageResponse.model_validate(m) for m in messages]


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Delete a Copilot session",
)
async def delete_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    repo = CopilotRepository(session)
    copilot_session = await repo.get_session(session_id)
    if copilot_session is None or copilot_session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    await repo.delete_session(session_id)


# ─── Executive Reports ────────────────────────────────────────────────────────


@router.post(
    "/report",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue executive report generation for a repository",
)
async def queue_executive_report(
    body: ExecutiveReportRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Queue generation of an executive report. Returns immediately; generation is async."""
    t0 = time.monotonic()
    repo = CopilotRepository(session)

    # Gather context inline (no separate worker for now — keeps it simple)
    context = await _gather_context(body.repository_id, None, session)

    analysis = context.get("analysis", [])
    reasoning = context.get("reasoning", [])
    opt = context.get("optimization", [])

    summary_parts: list[str] = []
    if analysis:
        a = analysis[0]
        summary_parts.append(
            f"Repository uses {a.get('framework', 'unknown')} framework "
            f"with {a.get('findings_count', 0)} analysis findings."
        )
    if reasoning:
        r = reasoning[0]
        summary_parts.append(
            f"Architecture has {r.get('total_nodes', 0)} nodes, "
            f"complexity {r.get('complexity_score', 0):.2f}, "
            f"maintainability {r.get('maintainability_score', 0):.2f}."
        )
    if not summary_parts:
        summary_parts = ["Repository has not been analysed yet. Run analysis first."]

    key_findings: list[dict] = []
    if reasoning and reasoning[0].get("circular_deps_count", 0) > 0:
        key_findings.append({
            "severity": "high",
            "finding": f"{reasoning[0]['circular_deps_count']} circular dependencies detected",
            "evidence": "reasoning_engine",
        })
    if opt:
        key_findings.append({
            "severity": "medium",
            "finding": f"{opt[0].get('recommendations_count', 0)} optimization recommendations pending",
            "evidence": "optimization_engine",
        })

    metrics: dict = {}
    if reasoning:
        r = reasoning[0]
        metrics = {
            "overall_score": r.get("maintainability_score", 0.0),
            "complexity_score": r.get("complexity_score", 0.0),
            "total_nodes": r.get("total_nodes", 0),
        }

    from src.utils.llm import call_llm
    exec_summary_prompt = (
        f"Write a 2-3 sentence executive summary for a {body.report_type} report. "
        f"Context: {' '.join(summary_parts)}"
    )
    exec_summary = await call_llm(exec_summary_prompt, max_tokens=200, temperature=0.3)
    if not exec_summary:
        exec_summary = " ".join(summary_parts)

    latency_ms = (time.monotonic() - t0) * 1000

    from src.repositories.repository_repository import RepositoryRepository
    rr = RepositoryRepository(session)
    repository = await rr.get_by_id(body.repository_id)
    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found",
        )

    report = await repo.upsert_executive_report(
        repository_id=body.repository_id,
        report_type=body.report_type,
        data={
            "project_id": getattr(repository, "project_id", None),
            "title": f"{body.report_type.replace('_', ' ').title()} Report — {repository.name}",
            "executive_summary": exec_summary,
            "key_findings": key_findings,
            "metrics": metrics,
            "recommendations": _extract_recommendations("general", context),
            "model_used": "qwen2.5:3b",
        },
    )

    return {
        "report_id": str(report.id),
        "status": "generated",
        "latency_ms": round(latency_ms, 2),
    }


@router.get(
    "/report/{repository_id}",
    response_model=ExecutiveReportResponse,
    summary="Get the latest executive report for a repository",
)
async def get_executive_report(
    repository_id: uuid.UUID,
    report_type: str = Query(default="full"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ExecutiveReportResponse:
    repo = CopilotRepository(session)
    report = await repo.get_executive_report(repository_id, report_type=report_type)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No '{report_type}' report found. POST /copilot/report to generate one.",
        )
    return ExecutiveReportResponse.model_validate(report)


# ─── Context snapshot ─────────────────────────────────────────────────────────


@router.get(
    "/context/{repository_id}",
    response_model=ContextResponse,
    summary="Quick context snapshot for a repository",
)
async def get_context(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ContextResponse:
    from src.repositories.repository_repository import RepositoryRepository
    rr = RepositoryRepository(session)
    repository = await rr.get_by_id(repository_id)
    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found",
        )

    context = await _gather_context(repository_id, None, session)
    copilot_repo = CopilotRepository(session)

    analysis_runs = context.get("analysis", [])
    framework: list[str] = []
    agent_type: Optional[str] = None
    architecture_summary: Optional[str] = None
    if analysis_runs:
        fw = analysis_runs[0].get("framework")
        if fw:
            framework = [fw] if isinstance(fw, str) else list(fw)
        agent_type = analysis_runs[0].get("agent_type")
        architecture_summary = analysis_runs[0].get("architecture_summary")

    recent_findings: list[dict] = []
    for entry in context.get("reasoning", []):
        recent_findings.append(entry)

    active_recommendations: list[dict] = _extract_recommendations("general", context)

    memory = await copilot_repo.get_workspace_memory(project_id=None, user_id=current_user.id)
    memory_entries = [
        {"key": m.key, "value": m.value[:200], "category": m.category}
        for m in memory[:10]
    ]

    return ContextResponse(
        repository_id=repository_id,
        repository_name=repository.name,
        framework=framework,
        agent_type=agent_type,
        architecture_summary=architecture_summary,
        recent_findings=recent_findings,
        active_recommendations=active_recommendations,
        memory_entries=memory_entries,
    )


# ─── Workspace Memory ─────────────────────────────────────────────────────────


@router.get(
    "/memory",
    response_model=list[dict],
    summary="Get workspace memory entries",
)
async def get_memory(
    project_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    repo = CopilotRepository(session)
    entries = await repo.get_workspace_memory(
        project_id=project_id, user_id=current_user.id
    )
    return [
        {
            "id": str(e.id),
            "key": e.key,
            "value": e.value,
            "category": e.category,
            "importance": e.importance,
            "source": e.source,
        }
        for e in entries
    ]


@router.post(
    "/memory",
    status_code=status.HTTP_201_CREATED,
    summary="Store a workspace memory entry",
)
async def store_memory(
    body: dict,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    repo = CopilotRepository(session)
    key = body.get("key", "")
    value = body.get("value", "")
    category = body.get("category", "context")
    project_id_raw = body.get("project_id")
    project_id = uuid.UUID(str(project_id_raw)) if project_id_raw else None

    if not key or not value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'key' and 'value' are required",
        )

    entry = await repo.upsert_workspace_memory(
        project_id=project_id,
        user_id=current_user.id,
        key=key,
        value=value,
        category=category,
        importance=body.get("importance", 5),
        source=body.get("source", "user"),
    )
    return {
        "id": str(entry.id),
        "key": entry.key,
        "value": entry.value,
        "category": entry.category,
    }


# ─── Models ───────────────────────────────────────────────────────────────────


@router.get(
    "/models",
    summary="List available local models from Ollama",
)
async def list_models(
    base_url: Optional[str] = Query(None, description="Override Ollama base URL"),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    from src.utils.llm import is_ollama_running, list_ollama_models
    from src.core.config import get_settings
    settings = get_settings()

    running = await is_ollama_running(base_url=base_url)
    models: list[str] = []
    if running:
        models = await list_ollama_models(base_url=base_url)

    env_default = getattr(settings, "OLLAMA_DEFAULT_MODEL", "qwen2.5:3b") or "qwen2.5:3b"

    # Use the env default only if it's actually installed; otherwise fall back to first installed model
    if models and env_default not in models:
        effective_default = models[0]
    else:
        effective_default = env_default if models else env_default

    return {
        "models": models,
        "default": effective_default,
        "ollama_running": running,
        "base_url": base_url or getattr(settings, "OPENAI_BASE_URL", "http://localhost:11434/v1"),
    }
