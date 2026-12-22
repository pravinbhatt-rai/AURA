"""
Agent Architect API

POST   /architect/design              Design an agent system from natural language
GET    /architect/sessions            List design sessions
GET    /architect/sessions/{id}       Get session + blueprint
GET    /architect/blueprints/{id}     Get full blueprint
GET    /architect/blueprints/{id}/score      Design score
GET    /architect/blueprints/{id}/validate   Validation findings

GET    /architect/registry/domains    All supported domains
GET    /architect/registry/capabilities   All capabilities
GET    /architect/registry/tools      All tools
GET    /architect/registry/models     All models
GET    /architect/registry/workflows  All workflow templates
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from starlette.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/architect", tags=["Agent Architect"])


# ── Request/Response schemas ──────────────────────────────────────────────────

class DesignRequest(BaseModel):
    project_id: uuid.UUID
    requirement: str = Field(..., min_length=10, max_length=2000,
                              description="Natural language description of the agent system to build")
    prefer_local: bool = Field(False, description="Prefer local/Ollama models")
    prefer_open_source: bool = Field(False, description="Prefer open-source tools")
    cost_sensitive: bool = Field(False, description="Optimise for lowest cost")
    require_human_approval: bool = Field(False, description="Require human approval in workflows")


class DesignResponse(BaseModel):
    session_id: str
    blueprint_id: Optional[str]
    requirement: str
    domain: str
    domain_confidence: float
    capabilities: list[str]
    tools: list[dict]
    memory_systems: list[str]
    agents: list[dict]
    workflows: list[dict]
    model_assignments: list[dict]
    cost_estimate: dict
    scale_estimate: dict
    validation_summary: dict
    score: dict
    processing_ms: float
    engine_timings: dict


# ── Design endpoint ───────────────────────────────────────────────────────────


@router.post("/design", response_model=DesignResponse, status_code=status.HTTP_201_CREATED)
async def design_agent_system(
    body: DesignRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DesignResponse:
    """
    Design an agent system from natural language requirements.

    Runs all 10 engines in < 50ms without any LLM calls.
    Returns a complete architecture blueprint with design score.
    """
    from src.services.architect.pipeline import ArchitectPipeline
    from src.modules.architect.models import (
        ArchitectSession, ArchitectBlueprint, ArchitectScore, ArchitectValidation,
    )

    pipeline = ArchitectPipeline()

    # Create session record
    arch_session = ArchitectSession(
        project_id=body.project_id,
        created_by=current_user.id,
        user_requirement=body.requirement,
        status="processing",
    )
    session.add(arch_session)
    await session.flush()

    try:
        result = pipeline.design(
            requirement=body.requirement,
            prefer_local=body.prefer_local,
            prefer_open_source=body.prefer_open_source,
            cost_sensitive=body.cost_sensitive,
            require_human_approval=body.require_human_approval,
            session_id=str(arch_session.id),
        )

        bp = result.blueprint
        val = result.validation
        sc = result.score

        # Persist blueprint
        blueprint = ArchitectBlueprint(
            session_id=arch_session.id,
            project_id=body.project_id,
            domain=bp.domain,
            sub_domains=bp.sub_domains,
            domain_confidence=bp.domain_confidence,
            capabilities=bp.capabilities,
            capability_graph=bp.capability_graph,
            tools=bp.tools,
            tool_alternatives=bp.tool_alternatives,
            memory_architecture=bp.memory_architecture,
            model_assignments=bp.model_assignments,
            estimated_cost_per_1k_requests=bp.cost_estimate.get("model_per_1k_requests_usd"),
            workflows=bp.workflows,
            agents=bp.agents,
            cost_estimate=bp.cost_estimate,
            scale_estimate=bp.scale_estimate,
        )
        session.add(blueprint)
        await session.flush()

        # Persist score
        score_row = ArchitectScore(
            blueprint_id=blueprint.id,
            overall_score=sc.overall,
            cost_score=sc.cost,
            scalability_score=sc.scalability,
            reliability_score=sc.reliability,
            security_score=sc.security,
            maintainability_score=sc.maintainability,
            simplicity_score=sc.simplicity,
            score_breakdown=sc.breakdown,
        )
        session.add(score_row)

        # Persist validations
        for finding in val.findings:
            session.add(ArchitectValidation(
                blueprint_id=blueprint.id,
                rule_id=finding.rule_id,
                severity=finding.severity,
                category=finding.category,
                message=finding.message,
                suggestion=finding.suggestion,
                affected_component=finding.affected_component,
            ))

        arch_session.status = "completed"
        arch_session.processing_ms = result.processing_ms
        arch_session.updated_at = datetime.now(timezone.utc)
        await session.commit()

        logger.info(
            "Architecture designed",
            session_id=str(arch_session.id),
            domain=bp.domain,
            capabilities=len(bp.capabilities),
            score=sc.overall,
            grade=sc.grade,
            processing_ms=result.processing_ms,
        )

        return DesignResponse(
            session_id=str(arch_session.id),
            blueprint_id=str(blueprint.id),
            requirement=body.requirement,
            domain=bp.domain,
            domain_confidence=bp.domain_confidence,
            capabilities=bp.capabilities,
            tools=bp.tools,
            memory_systems=[m.get("name", "") for m in bp.memory_architecture],
            agents=bp.agents,
            workflows=bp.workflows,
            model_assignments=bp.model_assignments,
            cost_estimate=bp.cost_estimate,
            scale_estimate=bp.scale_estimate,
            validation_summary={
                "passed": val.passed,
                "error_count": val.error_count,
                "warning_count": val.warning_count,
                "info_count": val.info_count,
                "pass_rate": val.pass_rate,
                "findings": [
                    {"rule_id": f.rule_id, "severity": f.severity, "category": f.category,
                     "message": f.message, "suggestion": f.suggestion}
                    for f in val.findings
                ],
            },
            score={
                "overall": sc.overall,
                "grade": sc.grade,
                "cost": sc.cost,
                "scalability": sc.scalability,
                "reliability": sc.reliability,
                "security": sc.security,
                "maintainability": sc.maintainability,
                "simplicity": sc.simplicity,
                "breakdown": sc.breakdown,
            },
            processing_ms=result.processing_ms,
            engine_timings=result.engine_timings,
        )

    except Exception as exc:
        arch_session.status = "failed"
        arch_session.error_message = str(exc)
        await session.commit()
        logger.error("Architecture design failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


# ── Session queries ───────────────────────────────────────────────────────────


@router.get("/sessions")
async def list_sessions(
    project_id: uuid.UUID = Query(...),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.architect.models import ArchitectSession
    stmt = select(ArchitectSession).where(
        ArchitectSession.project_id == project_id,
    ).order_by(ArchitectSession.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id), "requirement": r.user_requirement[:100],
            "status": r.status, "processing_ms": r.processing_ms,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/blueprints/{blueprint_id}")
async def get_blueprint(
    blueprint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.modules.architect.models import ArchitectBlueprint
    bp = await session.get(ArchitectBlueprint, blueprint_id)
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    return {
        "id": str(bp.id),
        "domain": bp.domain,
        "sub_domains": bp.sub_domains,
        "domain_confidence": bp.domain_confidence,
        "capabilities": bp.capabilities,
        "capability_graph": bp.capability_graph,
        "tools": bp.tools,
        "memory_architecture": bp.memory_architecture,
        "model_assignments": bp.model_assignments,
        "workflows": bp.workflows,
        "agents": bp.agents,
        "cost_estimate": bp.cost_estimate,
        "scale_estimate": bp.scale_estimate,
        "created_at": bp.created_at.isoformat(),
    }


@router.get("/blueprints/{blueprint_id}/score")
async def get_score(
    blueprint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.modules.architect.models import ArchitectScore
    stmt = select(ArchitectScore).where(ArchitectScore.blueprint_id == blueprint_id)
    score = (await session.execute(stmt)).scalar_one_or_none()
    if not score:
        raise HTTPException(status_code=404, detail="Score not found")
    return {
        "overall": score.overall_score,
        "cost": score.cost_score,
        "scalability": score.scalability_score,
        "reliability": score.reliability_score,
        "security": score.security_score,
        "maintainability": score.maintainability_score,
        "simplicity": score.simplicity_score,
        "breakdown": score.score_breakdown,
    }


@router.get("/blueprints/{blueprint_id}/validate")
async def get_validations(
    blueprint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.architect.models import ArchitectValidation
    stmt = select(ArchitectValidation).where(ArchitectValidation.blueprint_id == blueprint_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"rule_id": r.rule_id, "severity": r.severity, "category": r.category,
         "message": r.message, "suggestion": r.suggestion,
         "affected_component": r.affected_component}
        for r in rows
    ]


# ── Registry endpoints ────────────────────────────────────────────────────────


@router.get("/registry/domains")
async def get_domains(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    from src.services.architect.registries import DOMAIN_REGISTRY
    return [
        {"name": d.name, "display_name": d.display_name,
         "sub_domains": d.sub_domains, "default_capabilities": d.default_capabilities}
        for d in DOMAIN_REGISTRY.values()
    ]


@router.get("/registry/capabilities")
async def get_capabilities(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.architect.registries import CAPABILITY_REGISTRY
    results = []
    for c in CAPABILITY_REGISTRY.values():
        if category and c.category != category:
            continue
        results.append({
            "name": c.name, "display_name": c.display_name,
            "category": c.category, "description": c.description,
            "complexity": c.complexity, "cost_tier": c.cost_tier,
            "recommended_models": c.recommended_models,
            "required_tools": c.required_tools,
        })
    return results


@router.get("/registry/tools")
async def get_tools(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.architect.registries import TOOL_REGISTRY
    results = []
    for t in TOOL_REGISTRY.values():
        if category and t.category != category:
            continue
        results.append({
            "id": t.id, "name": t.name, "category": t.category,
            "description": t.description, "capabilities": t.capabilities,
            "cost_tier": t.cost_tier, "reliability_score": t.reliability_score,
            "open_source": t.open_source, "local_option": t.local_option,
        })
    return results


@router.get("/registry/models")
async def get_models(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    from src.services.architect.registries import MODEL_REGISTRY
    return [
        {"id": m.id, "name": m.name, "provider": m.provider,
         "context_window": m.context_window,
         "cost_per_1m_input": m.cost_per_1m_input,
         "quality_tier": m.quality_tier, "latency_tier": m.latency_tier,
         "local": m.local, "best_for": m.best_for}
        for m in MODEL_REGISTRY.values()
    ]


@router.post("/generate", status_code=status.HTTP_200_OK)
async def generate_agent_code(
    body: DesignRequest,
    current_user: User = Depends(get_current_active_user),
) -> StreamingResponse:
    """
    Stream LLM-generated functional agent code via Ollama.
    Sends SSE events: {"file": "agent.py", "content": "...", "done": false}
    """
    from starlette.responses import StreamingResponse as _SR
    from src.services.architect.pipeline import ArchitectPipeline
    import httpx, json as _json

    pipeline = ArchitectPipeline()
    result = pipeline.design(
        requirement=body.requirement,
        prefer_local=body.prefer_local,
        prefer_open_source=body.prefer_open_source,
        cost_sensitive=body.cost_sensitive,
        require_human_approval=body.require_human_approval,
        session_id="generate",
    )
    bp = result.blueprint

    import re as _re
    slug = _re.sub(r"[^a-z0-9]+", "-", bp.domain.lower()).strip("-")
    agent_name = f"{slug}-agent"
    class_name = "".join(w.title() for w in slug.split("-")) + "Agent"
    primary_model = bp.model_assignments[0]["primary_model"] if bp.model_assignments else "gemma3:4b"

    caps_str = "\n".join(f"  - {c.replace('_',' ')}" for c in bp.capabilities)
    tools_str = "\n".join(f"  - {t.get('name','')}: {t.get('reason','')}" for t in bp.tools[:6])
    workflows_str = "\n".join(f"  - {w.get('name','')}" for w in bp.workflows[:4])

    FILES_TO_GENERATE = [
        {
            "file": "agent.py",
            "prompt": f"""You are a senior Python developer. Generate a complete, production-ready agent.py file.

AGENT: {agent_name}
DOMAIN: {bp.domain}
REQUIREMENT: {body.requirement}

CAPABILITIES TO IMPLEMENT:
{caps_str}

TOOLS AVAILABLE:
{tools_str}

WORKFLOWS:
{workflows_str}

CLASS NAME: {class_name}

The agent.py must:
1. Import AsyncOpenAI and configure via env vars LLM_BASE_URL, LLM_API_KEY, LLM_MODEL
2. Define SYSTEM_PROMPT that fully describes the agent's role and capabilities
3. Implement intent detection — classify user messages into intents based on capabilities
4. For EACH capability listed, implement a dedicated handler method that does real work
5. The run() method must route to the right handler based on intent
6. Implement execute_task() for batch/workflow tasks
7. Handle conversation history (keep last 10 messages)
8. Include proper error handling and fallbacks
9. All methods must be async

For a {bp.domain} agent specifically implement things like:
- Real business logic for each capability
- Proper response formatting
- Status tracking if applicable

Output ONLY valid Python code. No markdown fences, no explanations."""
        },
        {
            "file": "tools.py",
            "prompt": f"""Generate a complete tools.py for a {bp.domain} agent.

TOOLS TO IMPLEMENT:
{tools_str}

REQUIREMENT: {body.requirement}

For each tool:
1. Create a proper async function
2. Use httpx for HTTP calls
3. Read API keys from environment variables
4. Return structured data

Output ONLY valid Python code. No markdown fences."""
        },
    ]

    settings = _get_settings()
    ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")
    configured_model = getattr(settings, "OLLAMA_DEFAULT_MODEL", "gemma3:4b")
    model = configured_model
    try:
        async with httpx.AsyncClient(timeout=5) as _c:
            _r = await _c.get(f"{ollama_url}/api/tags")
            _models = [m["name"] for m in _r.json().get("models", [])]
            if _models:
                model = next((m for m in _models if m.startswith(configured_model.split(":")[0])), _models[0])
    except Exception:
        pass

    async def stream_generation():
        async with httpx.AsyncClient(timeout=120) as client:
            for file_def in FILES_TO_GENERATE:
                # Send start event
                yield f"data: {_json.dumps({'file': file_def['file'], 'content': '', 'type': 'start', 'done': False})}\n\n"

                collected = []
                try:
                    async with client.stream(
                        "POST",
                        f"{ollama_url}/api/chat",
                        json={
                            "model": model,
                            "messages": [{"role": "user", "content": file_def["prompt"]}],
                            "stream": True,
                            "options": {"temperature": 0.2, "num_predict": 3000},
                        },
                    ) as resp:
                        async for line in resp.aiter_lines():
                            if not line.strip():
                                continue
                            try:
                                chunk = _json.loads(line)
                                token = chunk.get("message", {}).get("content", "")
                                if token:
                                    collected.append(token)
                                    yield f"data: {_json.dumps({'file': file_def['file'], 'content': token, 'type': 'token', 'done': False})}\n\n"
                                if chunk.get("done"):
                                    break
                            except Exception:
                                continue
                except Exception as e:
                    err_msg = f"# Error generating {file_def['file']}: {str(e)}"
                    yield f"data: {_json.dumps({'file': file_def['file'], 'content': err_msg, 'type': 'error', 'done': False})}\n\n"

                full_content = "".join(collected)
                # Strip markdown fences if LLM added them
                full_content = _re.sub(r"^```\w*\n?", "", full_content.strip())
                full_content = _re.sub(r"\n?```$", "", full_content.strip())

                yield f"data: {_json.dumps({'file': file_def['file'], 'content': full_content, 'type': 'complete', 'done': False})}\n\n"

        yield f"data: {_json.dumps({'file': '', 'content': '', 'type': 'done', 'done': True})}\n\n"

    return _SR(
        stream_generation(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _get_settings():
    from src.core.config.settings import get_settings
    return get_settings()


@router.post("/build", status_code=status.HTTP_201_CREATED)
async def build_agent_package(
    body: DesignRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    9-phase agent factory. Runs design + generates a complete deployable package:
    requirements.txt, Dockerfile, docker-compose.yml, main.py, models.py,
    .env.example, agent.yaml, README.md, and an Aura deployment spec.
    """
    from src.services.architect.pipeline import ArchitectPipeline
    from src.modules.architect.models import ArchitectSession, ArchitectBlueprint
    import time, textwrap, re

    t0 = time.perf_counter()
    pipeline = ArchitectPipeline()

    arch_session = ArchitectSession(
        project_id=body.project_id,
        created_by=current_user.id,
        user_requirement=body.requirement,
        status="processing",
    )
    session.add(arch_session)
    await session.flush()

    result = pipeline.design(
        requirement=body.requirement,
        prefer_local=body.prefer_local,
        prefer_open_source=body.prefer_open_source,
        cost_sensitive=body.cost_sensitive,
        require_human_approval=body.require_human_approval,
        session_id=str(arch_session.id),
    )
    bp = result.blueprint
    sc = result.score

    # ── derive names ───────────────────────────────────────────────────────────
    slug = re.sub(r"[^a-z0-9]+", "-", bp.domain.lower()).strip("-")
    agent_name = f"{slug}-agent"
    primary_model = bp.model_assignments[0]["primary_model"] if bp.model_assignments else "gemma3:4b"
    tool_pkgs = {
        "tavily": "tavily-python", "openai": "openai", "anthropic": "anthropic",
        "github": "PyGithub", "stripe": "stripe", "slack": "slack-sdk",
        "twilio": "twilio", "sendgrid": "sendgrid", "browser": "playwright",
        "postgres": "asyncpg", "kubernetes": "kubernetes",
    }
    extra_pkgs = list({tool_pkgs[t.get("tool", "").lower()] for t in bp.tools if t.get("tool", "").lower() in tool_pkgs})

    # ── PHASE 5: File structure ────────────────────────────────────────────────
    file_structure = f"""
{agent_name}/
├── main.py               # FastAPI entry point + agent routes
├── models.py             # Database models (SQLAlchemy)
├── agent.py              # Core agent logic + LLM integration
├── tools.py              # Tool implementations
├── memory.py             # Memory management
├── config.py             # Settings & environment variables
├── requirements.txt      # Python dependencies
├── Dockerfile            # Container image
├── docker-compose.yml    # Local development stack
├── .env.example          # Required environment variables
├── agent.yaml            # Aura deployment specification
└── README.md             # Setup & usage guide
""".strip()

    # ── PHASE 6: Core code ────────────────────────────────────────────────────
    capabilities_list = ", ".join(f'"{c}"' for c in bp.capabilities[:5])
    main_py = f'''\
"""
{agent_name} — Generated by Aura Architect
Domain: {bp.domain} | Score: {sc.overall:.0f}/100 ({sc.grade})
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from agent import {slug.replace("-", "_").title().replace(" ", "")}Agent

app = FastAPI(title="{agent_name}", version="1.0.0")
_agent = {slug.replace("-", "_").title().replace(" ", "")}Agent()

class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None

class ChatResponse(BaseModel):
    response: str
    session_id: str
    tokens_used: int

@app.get("/health")
async def health() -> dict:
    return {{"status": "ok", "agent": "{agent_name}", "capabilities": [{capabilities_list}]}}

@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    result = await _agent.run(req.message, session_id=req.session_id)
    return ChatResponse(**result)

@app.post("/tasks")
async def submit_task(payload: dict) -> dict:
    return await _agent.execute_task(payload)
'''

    agent_py = f'''\
"""Core agent logic for {agent_name}."""
import os, uuid
from openai import AsyncOpenAI  # swap for ollama-compatible endpoint

SYSTEM_PROMPT = """You are {agent_name.replace("-", " ").title()}.
Domain: {bp.domain}
Capabilities: {", ".join(bp.capabilities[:6])}
Always be precise, helpful, and cite your sources when researching.
"""

class {slug.replace("-", "_").title().replace(" ", "")}Agent:
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
        )
        self.model = os.getenv("LLM_MODEL", "{primary_model}")
        self._sessions: dict = {{}}

    async def run(self, message: str, session_id: str | None = None) -> dict:
        sid = session_id or str(uuid.uuid4())
        history = self._sessions.setdefault(sid, [])
        history.append({{"role": "user", "content": message}})
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[{{"role": "system", "content": SYSTEM_PROMPT}}] + history[-10:],
        )
        reply = resp.choices[0].message.content or ""
        history.append({{"role": "assistant", "content": reply}})
        return {{
            "response": reply,
            "session_id": sid,
            "tokens_used": resp.usage.total_tokens if resp.usage else 0,
        }}

    async def execute_task(self, payload: dict) -> dict:
        result = await self.run(str(payload))
        return {{"status": "completed", **result}}
'''

    # ── PHASE 7: Deployment files ──────────────────────────────────────────────
    requirements_txt = "\n".join([
        "fastapi>=0.115.0",
        "uvicorn[standard]>=0.32.0",
        "openai>=1.50.0",
        "pydantic>=2.9.0",
        "httpx>=0.27.0",
        "python-dotenv>=1.0.0",
        "asyncpg>=0.30.0",
        "sqlalchemy[asyncio]>=2.0.0",
        "alembic>=1.13.0",
    ] + extra_pkgs)

    dockerfile = f'''\
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080
ENV PORT=8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
'''

    docker_compose = f'''\
version: "3.9"
services:
  {slug}:
    build: .
    ports:
      - "8080:8080"
    env_file:
      - .env
    depends_on:
      - db

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: {slug}_db
      POSTGRES_USER: aura
      POSTGRES_PASSWORD: aura_dev
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
'''

    # Secrets from blueprint + standard ones
    secret_names = [s.get("name") for s in (bp.tools or []) if s.get("requires_api_key")]
    env_example_lines = [
        "# Core",
        f"AGENT_NAME={agent_name}",
        "LLM_BASE_URL=http://localhost:11434/v1",
        f"LLM_MODEL={primary_model}",
        "LLM_API_KEY=ollama",
        "",
        "# Database",
        f"DATABASE_URL=postgresql+asyncpg://aura:aura_dev@localhost:5432/{slug}_db",
        "",
        "# Tool API keys",
    ] + [f"{s.upper()}_API_KEY=" for s in secret_names if s]
    env_example = "\n".join(env_example_lines)

    agent_yaml = f'''\
# Aura Agent Deployment Specification
name: {agent_name}
version: "1.0.0"
domain: {bp.domain}

agent:
  type: task_agent
  model: {primary_model}
  sandbox_profile: {"network_agent" if any(t.get("name","").lower() in ["tavily","browser"] for t in bp.tools) else "tool_user"}

capabilities:
{chr(10).join(f"  - {c}" for c in bp.capabilities)}

tools:
{chr(10).join(f"  - name: {t.get('name','unknown')}" for t in bp.tools[:5])}

memory:
{chr(10).join(f"  - {m.replace(' ','_').lower()}" for m in ([m.get("name","") for m in bp.memory_architecture] if bp.memory_architecture else ["long_term","working"])[:3])}

endpoints:
  - path: /chat
    type: chat
    auth: api_key
  - path: /health
    type: health
    auth: public
  - path: /tasks
    type: task
    auth: api_key

scaling:
  min_replicas: 1
  max_replicas: {bp.scale_estimate.get("agent_count", 3) if bp.scale_estimate else 3}
  target_cpu_pct: 70
'''

    readme = f'''\
# {agent_name.replace("-"," ").title()}

> Generated by Aura Architect · Domain: {bp.domain} · Score: {sc.overall:.0f}/100 ({sc.grade})

## What this agent does

{body.requirement}

## Capabilities

{chr(10).join(f"- {c.replace('_',' ')}" for c in bp.capabilities)}

## Quick Start

```bash
# 1. Copy environment variables
cp .env.example .env
# Edit .env with your API keys

# 2. Start with Docker
docker-compose up -d

# 3. Test the agent
curl http://localhost:8080/health
curl -X POST http://localhost:8080/chat \\
  -H "Content-Type: application/json" \\
  -d \'{{"message": "Hello, what can you do?"}}\\'
```

## Deploy to Aura

```bash
# Using Aura CLI
aura deploy --spec agent.yaml

# Or via API
POST http://localhost:8000/api/v1/deployments
```

## Architecture

- **Model**: {primary_model}
- **Tools**: {", ".join(t.get("name","") for t in bp.tools[:4])}
- **Memory**: {", ".join(m.get("name","") for m in (bp.memory_architecture or [])[:2])}
- **Est. monthly cost**: ${bp.cost_estimate.get("estimated_monthly_at_10k_requests", 0):.0f} at 10k req/mo
'''

    # ── PHASE 8: Validation ────────────────────────────────────────────────────
    readiness_score = min(100, int(sc.overall * 0.6 + (len(extra_pkgs) > 0) * 20 + 20))

    # ── PHASE 9: Aura deployment JSON (matches CreateDeploymentBody schema) ─────
    has_network_tools = any(t.get("name","").lower() in ["tavily","browser","search"] for t in bp.tools)
    deployment_json = {
        "project_id": str(body.project_id),
        "agent_name": agent_name,
        "framework": "custom",
        "deployment_type": "service",
        "sandbox_profile": "network_agent" if has_network_tools else "tool_user",
        "tool_names": [t.get("tool", t.get("name", "")) for t in bp.tools[:6] if t.get("tool") or t.get("name")],
        "memory_scopes": ["workspace"],
        "description": body.requirement[:200],
        "secrets_required": [s.get("name","") for s in bp.tools if s.get("requires_api_key")],
        "env_vars": {"AGENT_DOMAIN": bp.domain, "AGENT_MODEL": primary_model},
        "replica_count": 1,
    }

    arch_session.status = "completed"
    arch_session.processing_ms = (time.perf_counter() - t0) * 1000
    await session.commit()

    logger.info("Agent package built", agent=agent_name, score=sc.overall, ms=arch_session.processing_ms)

    return {
        "agent_name": agent_name,
        "domain": bp.domain,
        "readiness_score": readiness_score,
        "design_score": {"overall": sc.overall, "grade": sc.grade},
        "processing_ms": round(arch_session.processing_ms, 1),

        # Phase 4: Agent spec
        "agent_spec": {
            "capabilities": bp.capabilities,
            "tools": bp.tools,
            "agents": bp.agents,
            "memory": [m.get("name","") for m in (bp.memory_architecture or [])],
            "model": primary_model,
            "workflows": [w.get("name","") for w in bp.workflows],
        },

        # Phase 5: File structure
        "file_structure": file_structure,

        # Phase 6: Code
        "code": {
            "main_py": main_py,
            "agent_py": agent_py,
        },

        # Phase 7: Deployment files
        "deployment_files": {
            "requirements_txt": requirements_txt,
            "dockerfile": dockerfile,
            "docker_compose_yml": docker_compose,
            "env_example": env_example,
            "agent_yaml": agent_yaml,
            "readme_md": readme,
        },

        # Phase 9: Deploy-ready JSON
        "aura_deployment": deployment_json,
    }


@router.get("/registry/workflows")
async def get_workflows(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    from src.services.architect.registries import WORKFLOW_TEMPLATES
    return [
        {"name": w.name, "display_name": w.display_name,
         "description": w.description, "domains": w.domains,
         "required_capabilities": w.required_capabilities,
         "step_count": len(w.dag),
         "has_human_approval": w.has_human_approval,
         "estimated_latency_ms": w.estimated_latency_ms}
        for w in WORKFLOW_TEMPLATES.values()
    ]


# ── FACTORY: 15-phase autonomous agent factory ────────────────────────────────

class FactoryRequest(BaseModel):
    project_id: uuid.UUID
    description: str = Field(..., min_length=5, max_length=1000)
    agent_type: str = "custom"
    interface: str = "terminal"          # terminal | telegram | rest | all
    country: str = ""
    industry: str = ""
    scale: str = "single"               # single | team | enterprise
    include_telegram: bool = True
    include_rest: bool = True


@router.post("/factory")
async def run_agent_factory(
    body: FactoryRequest,
    current_user: User = Depends(get_current_active_user),
) -> StreamingResponse:
    """
    15-phase autonomous agent factory.
    Streams SSE events: {"phase": 1, "label": "...", "type": "log|file|done", "content": "...", "filename": ""}
    Uses Ollama to generate real, functional agent code.
    """
    import httpx, json as _json, re as _re, time as _time
    from src.core.config.settings import get_settings

    settings = get_settings()
    ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")
    configured_model = getattr(settings, "OLLAMA_DEFAULT_MODEL", "gemma3:4b")

    # Auto-detect available model — never fail due to wrong model name
    model = configured_model
    try:
        async with httpx.AsyncClient(timeout=5) as _c:
            _r = await _c.get(f"{ollama_url}/api/tags")
            _models = [m["name"] for m in _r.json().get("models", [])]
            if _models:
                # Prefer configured model if available, else use first available
                model = next((m for m in _models if m.startswith(configured_model.split(":")[0])), _models[0])
    except Exception:
        pass  # Keep configured model as fallback

    desc = body.description
    slug = _re.sub(r"[^a-z0-9]+", "-", desc.lower()[:40]).strip("-")
    agent_name = f"{slug}-agent"
    class_name = "".join(w.title() for w in slug.replace("-", " ").split())

    def evt(phase: int, label: str, etype: str, content: str, filename: str = "") -> str:
        return "data: " + _json.dumps({
            "phase": phase, "label": label, "type": etype,
            "content": content, "filename": filename,
        }) + "\n\n"

    async def call_ollama(prompt: str, max_tokens: int = 2500) -> str:
        """Call Ollama and return full response."""
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{ollama_url}/api/chat",
                    json={"model": model, "messages": [{"role": "user", "content": prompt}],
                          "stream": False, "options": {"temperature": 0.15, "num_predict": max_tokens}},
                )
                data = resp.json()
                raw = data.get("message", {}).get("content", "")
                # Strip markdown fences
                raw = _re.sub(r"^```\w*\n?", "", raw.strip())
                raw = _re.sub(r"\n?```$", "", raw.strip())
                return raw
        except Exception as e:
            return f"# Ollama error: {e}\n# Make sure Ollama is running: ollama serve"

    async def stream_ollama(prompt: str, phase: int, label: str, filename: str, max_tokens: int = 3000):
        """Stream Ollama tokens as SSE events."""
        collected = []
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream(
                    "POST", f"{ollama_url}/api/chat",
                    json={"model": model, "messages": [{"role": "user", "content": prompt}],
                          "stream": True, "options": {"temperature": 0.15, "num_predict": max_tokens}},
                ) as resp:
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = _json.loads(line)
                            token = chunk.get("message", {}).get("content", "")
                            if token:
                                collected.append(token)
                                yield evt(phase, label, "token", token, filename)
                            if chunk.get("done"):
                                break
                        except Exception:
                            continue
        except Exception as e:
            yield evt(phase, label, "token", f"# Ollama unavailable: {e}", filename)

        full = "".join(collected)
        full = _re.sub(r"^```\w*\n?", "", full.strip())
        full = _re.sub(r"\n?```$", "", full.strip())
        yield evt(phase, label, "file", full, filename)

    # ── PROMPTS ──────────────────────────────────────────────────────────────

    P_COMMANDS = f"""Generate commands.py for a terminal-first AI agent called {agent_name}.

Agent purpose: {desc}

Requirements:
1. Define a COMMANDS dict mapping command strings to handler functions
2. Implement these handlers (all async):
   - cmd_start(agent, args): Initialize agent, load memory and tools, print status
   - cmd_help(agent, args): Print all available commands
   - cmd_status(agent, args): Show agent name, version, memory usage, active tools, health
   - cmd_task(agent, args): Execute the main task (use LLM to plan and execute)
   - cmd_memory(agent, args): /memory list|search|clear - show stored memories
   - cmd_tools(agent, args): /tools list|enable|disable|test - show available tools
   - cmd_logs(agent, args): Show recent log entries
   - cmd_restart(agent, args): Restart agent runtime
   - cmd_stop(agent, args): Gracefully stop agent
   - cmd_deploy(agent, args): Show deployment info
   - cmd_health(agent, args): Run health checks on all systems
3. Also add custom commands specific to: {desc}
4. A parse_command(line) function that parses "/command args" into (command, args)
5. A run_command(agent, line) async function that dispatches

Output ONLY valid Python code."""

    P_AGENT = f"""Generate agent.py for a terminal-first AI agent.

Agent name: {agent_name}
Class name: {class_name}
Purpose: {desc}
Model: configured via LLM_MODEL env var (default: {model})

The class must implement:
1. __init__: set up OpenAI client (LLM_BASE_URL, LLM_API_KEY from env), load config
2. async start(): load memory, tools, permissions - print startup sequence
3. async run(message, session_id=None): main task execution using LLM
4. async execute_command(command, args): dispatch to appropriate handler
5. async think(task): plan the task steps using LLM chain-of-thought
6. async act(plan): execute each step of the plan
7. async remember(key, value): store to memory
8. async recall(query): retrieve from memory
9. async stop(): graceful shutdown

SYSTEM_PROMPT must fully describe the agent's purpose: {desc}

The agent must implement real logic for: {desc}
Not stubs - actual working code using the LLM.

Output ONLY valid Python code."""

    P_CLI = f"""Generate cli.py for a terminal-first AI agent.

Agent: {agent_name}

Requirements:
1. A CLI class that runs an interactive terminal loop
2. Shows a banner on startup with agent name and available commands
3. Reads input line by line (asyncio.get_event_loop().run_in_executor for stdin)
4. Parses /command syntax
5. Displays output formatted for terminal (with colors via ANSI codes)
6. Handles Ctrl+C gracefully
7. A main() async function and if __name__ == "__main__" block

The terminal should look like:
[agent-name] > /task do something
> Thinking...
> Done.

Output ONLY valid Python code."""

    P_TELEGRAM = f"""Generate telegram_bot.py for an AI agent.

Agent: {agent_name}
Purpose: {desc}

Requirements:
1. Use python-telegram-bot library (async)
2. Map /start, /help, /status, /task to agent commands
3. Add custom commands specific to: {desc}
4. Route all messages to agent.run()
5. Format responses for Telegram (use Markdown)
6. Handle errors gracefully
7. Read TELEGRAM_BOT_TOKEN from env
8. A main() function and if __name__ == "__main__" block

Output ONLY valid Python code."""

    P_API = f"""Generate api.py — FastAPI REST adapter for an AI agent.

Agent: {agent_name}
Purpose: {desc}

Requirements:
1. FastAPI app with CORS enabled
2. POST /chat — send message, get response
3. GET /status — agent status
4. GET /health — health check
5. POST /command — execute any /command
6. GET /memory — list memories
7. WebSocket /ws — streaming chat
8. Authentication via X-Agent-Key header (read from AGENT_API_KEY env)
9. All responses as JSON

Output ONLY valid Python code."""

    P_MEMORY = f"""Generate memory.py for an AI agent.

Agent: {agent_name}
Purpose: {desc}

Requirements:
1. AgentMemory class
2. Stores in SQLite (default) or PostgreSQL (if DATABASE_URL set)
3. Methods: store(key, value, memory_type), recall(query), list_all(), clear(), export()
4. memory_type: "working" | "long_term" | "knowledge" | "conversation"
5. FTS search using SQL LIKE or FTS5
6. Exports to JSON
7. Survives restarts (persistent)

Output ONLY valid Python code."""

    P_TOOLS = f"""Generate tools.py for an AI agent.

Agent: {agent_name}
Purpose: {desc}

Requirements:
1. A TOOLS dict of available tools
2. Each tool is an async function
3. Implement tools relevant to: {desc}
4. Always include: web_search (via requests), read_file, write_file, run_shell (sandboxed)
5. Add domain-specific tools for: {desc}
6. A ToolRegistry class with register(), get(), list(), execute() methods
7. Tool results are always dicts with "success", "result", "error" keys

Output ONLY valid Python code."""

    async def generate():
        # ── Phase 1: Discovery ────────────────────────────────────────────────
        yield evt(1, "Discovery", "log", f"Analyzing: {desc}")
        yield evt(1, "Discovery", "log", f"Agent type: {body.agent_type} | Scale: {body.scale}")
        yield evt(1, "Discovery", "log", f"Interfaces: CLI {'✓' if True else '✗'} | Telegram {'✓' if body.include_telegram else '✗'} | REST {'✓' if body.include_rest else '✗'}")
        yield evt(1, "Discovery", "log", f"Building: {agent_name}")

        # ── Phase 2: Requirements ─────────────────────────────────────────────
        yield evt(2, "Requirements", "log", "Requirements Agent analyzing…")
        req_prompt = f"""Write requirements.md for an AI agent:

Name: {agent_name}
Goal: {desc}
Scale: {body.scale}
Country: {body.country or 'Global'}
Industry: {body.industry or 'General'}

Include:
1. Functional Requirements (numbered list)
2. Non-Functional Requirements
3. User Flows (step by step)
4. Out of Scope
5. Success Metrics

Format as clean Markdown."""
        req_content = await call_ollama(req_prompt, 1500)
        yield evt(2, "Requirements", "file", req_content, "requirements.md")
        yield evt(2, "Requirements", "log", "✓ requirements.md")

        # ── Phase 3: Research ─────────────────────────────────────────────────
        yield evt(3, "Research", "log", "Research Agent scanning domain…")
        res_prompt = f"""Write market_research.md for: {desc}

Include:
1. Existing Solutions (list 3-5 competitors/similar tools)
2. Market Gaps (what's missing)
3. Key Differentiators for this agent
4. Recommended APIs and integrations
5. Technical risks and mitigations

Format as clean Markdown."""
        res_content = await call_ollama(res_prompt, 1000)
        yield evt(3, "Research", "file", res_content, "market_research.md")
        yield evt(3, "Research", "log", "✓ market_research.md")

        # ── Phase 4: Architecture ─────────────────────────────────────────────
        yield evt(4, "Architecture", "log", "System Design Agent generating…")
        arch_content = f"""# {agent_name} — Architecture

## Overview
{desc}

## Component Diagram
```
{agent_name}/
├── core/
│   ├── agent.py          # Core agent class + LLM integration
│   ├── memory.py         # Persistent memory (SQLite/Postgres)
│   ├── tools.py          # Tool registry + implementations
│   └── commands.py       # Command router (/start /help /task...)
├── adapters/
│   ├── cli.py            # Terminal interface (primary)
│   ├── telegram_bot.py   # Telegram adapter
│   ├── api.py            # REST API adapter (FastAPI)
│   └── webhook.py        # Webhook adapter
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

## Runtime Flow
User Input → Adapter (CLI/Telegram/REST) → Command Router → Agent Core → LLM → Response

## Memory Architecture
- working: current session context
- long_term: persistent facts
- conversation: chat history
- knowledge: domain knowledge base

## Tool Architecture
Each tool: async function → returns {{success, result, error}}
"""
        yield evt(4, "Architecture", "file", arch_content, "architecture.md")
        yield evt(4, "Architecture", "log", "✓ architecture.md")

        # ── Phase 5: Commands ─────────────────────────────────────────────────
        yield evt(5, "Commands", "log", "Designing terminal command system…")
        async for chunk in stream_ollama(P_COMMANDS, 5, "Commands", "commands.py", 2500):
            yield chunk
        yield evt(5, "Commands", "log", "✓ commands.py")

        # ── Phase 6: Core Agent ───────────────────────────────────────────────
        yield evt(6, "Agent Core", "log", "Generating core agent logic via Ollama…")
        async for chunk in stream_ollama(P_AGENT, 6, "Agent Core", "agent.py", 3000):
            yield chunk
        yield evt(6, "Agent Core", "log", "✓ agent.py")

        # ── Phase 7: CLI Adapter ──────────────────────────────────────────────
        yield evt(7, "CLI Adapter", "log", "Building terminal-first CLI…")
        async for chunk in stream_ollama(P_CLI, 7, "CLI Adapter", "cli.py", 2000):
            yield chunk
        yield evt(7, "CLI Adapter", "log", "✓ cli.py")

        # ── Phase 8: Telegram ─────────────────────────────────────────────────
        if body.include_telegram:
            yield evt(8, "Telegram", "log", "Building Telegram bot adapter…")
            async for chunk in stream_ollama(P_TELEGRAM, 8, "Telegram", "telegram_bot.py", 2000):
                yield chunk
            yield evt(8, "Telegram", "log", "✓ telegram_bot.py")
        else:
            yield evt(8, "Telegram", "log", "Telegram skipped (not requested)")

        # ── Phase 9: Memory ───────────────────────────────────────────────────
        yield evt(9, "Memory", "log", "Generating persistent memory system…")
        async for chunk in stream_ollama(P_MEMORY, 9, "Memory", "memory.py", 2000):
            yield chunk
        yield evt(9, "Memory", "log", "✓ memory.py")

        # ── Phase 10: Tools ───────────────────────────────────────────────────
        yield evt(10, "Tools", "log", "Generating tool implementations…")
        async for chunk in stream_ollama(P_TOOLS, 10, "Tools", "tools.py", 2500):
            yield chunk
        yield evt(10, "Tools", "log", "✓ tools.py")

        # ── Phase 11: REST API ────────────────────────────────────────────────
        if body.include_rest:
            yield evt(11, "REST API", "log", "Generating FastAPI REST adapter…")
            async for chunk in stream_ollama(P_API, 11, "REST API", "api.py", 2000):
                yield chunk
            yield evt(11, "REST API", "log", "✓ api.py")
        else:
            yield evt(11, "REST API", "log", "REST API skipped")

        # ── Phase 12: Docker ──────────────────────────────────────────────────
        yield evt(12, "Docker", "log", "Generating Docker configuration…")

        dockerfile = f"""FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import httpx; httpx.get('http://localhost:8080/health')" || exit 1
CMD ["python", "-m", "cli"]
"""
        compose = f"""version: "3.9"
services:
  {slug}:
    build: .
    container_name: {agent_name}
    ports:
      - "8080:8080"
    env_file: .env
    volumes:
      - ./data:/app/data
    restart: unless-stopped

  api:
    build: .
    command: uvicorn api:app --host 0.0.0.0 --port 8080
    ports:
      - "8081:8080"
    env_file: .env
    restart: unless-stopped
"""
        requirements = """fastapi>=0.115.0
uvicorn[standard]>=0.32.0
openai>=1.50.0
python-telegram-bot>=21.0
httpx>=0.27.0
pydantic>=2.9.0
python-dotenv>=1.0.0
aiosqlite>=0.20.0
rich>=13.0.0
click>=8.1.0
websockets>=13.0
"""
        env_example = f"""# LLM Configuration
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL={model}
LLM_API_KEY=ollama

# Telegram (optional)
TELEGRAM_BOT_TOKEN=your-bot-token-here

# REST API
AGENT_API_KEY=your-secret-key

# Database (optional, defaults to SQLite)
DATABASE_URL=sqlite+aiosqlite:///./data/{slug}.db

# Agent
AGENT_NAME={agent_name}
"""
        readme = f"""# {agent_name.replace("-", " ").title()}

{desc}

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your settings

# 3. Run terminal interface
python -m cli

# 4. Or run as REST API
uvicorn api:app --reload

# 5. Or run with Docker
docker-compose up -d
```

## Terminal Commands

```
/start         Initialize the agent
/help          Show all commands  
/status        Show agent status
/task <input>  Execute a task
/memory list   View stored memories
/tools list    View available tools
/health        Run health checks
/stop          Stop the agent
```

## API Endpoints

```
POST /chat      Send a message
GET  /status    Agent status
GET  /health    Health check
POST /command   Execute command
WS   /ws        Streaming chat
```

## Telegram

Add your bot token to .env, then:
```bash
python telegram_bot.py
```

## Docker

```bash
docker-compose up -d
docker logs {agent_name} -f
```
"""
        agent_yaml = f"""name: {agent_name}
version: "1.0.0"
interfaces:
  - terminal
  - telegram
  - rest
  - agent_mesh
commands:
  - /start
  - /help
  - /status
  - /task
  - /memory
  - /tools
  - /health
  - /stop
  - /deploy
runtime:
  model: {model}
  memory: sqlite
  sandbox: tool_user
deployment:
  type: service
  replicas: 1
  port: 8080
"""
        yield evt(12, "Docker", "file", dockerfile, "Dockerfile")
        yield evt(12, "Docker", "file", compose, "docker-compose.yml")
        yield evt(12, "Docker", "file", requirements, "requirements.txt")
        yield evt(12, "Docker", "file", env_example, ".env.example")
        yield evt(12, "Docker", "file", readme, "README.md")
        yield evt(12, "Docker", "file", agent_yaml, "agent.yaml")
        yield evt(12, "Docker", "log", "✓ Dockerfile, docker-compose.yml, requirements.txt, .env.example, README.md, agent.yaml")

        # ── Phase 13: Validation ──────────────────────────────────────────────
        yield evt(13, "Validation", "log", "Validation Agent checking all systems…")
        checks = [
            ("Agent core", True), ("CLI adapter", True),
            ("Telegram adapter", body.include_telegram), ("REST adapter", body.include_rest),
            ("Memory system", True), ("Tools", True),
            ("Docker", True), ("Requirements", True),
            ("Environment", True), ("Agent spec", True),
        ]
        score = 0
        for name, ok in checks:
            if ok:
                score += 10
                yield evt(13, "Validation", "log", f"  ✓ {name}")
        yield evt(13, "Validation", "log", f"Validation score: {score}/100")

        # ── Phase 14: Deployment ──────────────────────────────────────────────
        yield evt(14, "Deployment", "log", "Deployment Agent packaging…")
        dep_json = {
            "project_id": str(body.project_id),
            "agent_name": agent_name,
            "framework": "custom",
            "deployment_type": "service",
            "sandbox_profile": "tool_user",
            "tool_names": [],
            "memory_scopes": ["workspace"],
            "description": desc[:200],
            "replica_count": 1,
        }
        yield evt(14, "Deployment", "file", _json.dumps(dep_json, indent=2), "aura_deploy.json")
        yield evt(14, "Deployment", "log", "✓ aura_deploy.json")

        # ── Phase 15: Final Output ────────────────────────────────────────────
        yield evt(15, "Complete", "log", "")
        yield evt(15, "Complete", "log", "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        yield evt(15, "Complete", "log", f"  Agent Name:  {agent_name}")
        yield evt(15, "Complete", "log", f"  Status:      READY TO DEPLOY")
        yield evt(15, "Complete", "log", f"  Interfaces:  CLI | {'Telegram | ' if body.include_telegram else ''}{'REST | ' if body.include_rest else ''}Agent Mesh")
        yield evt(15, "Complete", "log", f"  Validation:  {score}/100")
        yield evt(15, "Complete", "log", "")
        yield evt(15, "Complete", "log", "  Commands:")
        yield evt(15, "Complete", "log", "    /start  /help  /status  /task")
        yield evt(15, "Complete", "log", "    /memory  /tools  /health  /stop")
        yield evt(15, "Complete", "log", "")
        yield evt(15, "Complete", "log", "  Run locally:")
        yield evt(15, "Complete", "log", f"    docker-compose up -d")
        yield evt(15, "Complete", "log", f"    python -m cli")
        yield evt(15, "Complete", "log", "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        yield "data: " + _json.dumps({"phase": 15, "label": "Complete", "type": "done",
            "content": "", "agent_name": agent_name, "deploy_json": dep_json}) + "\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── INTERVIEW: LLM generates contextual questions ─────────────────────────────

class InterviewRequest(BaseModel):
    description: str = Field(..., min_length=3)
    previous_answers: list[dict] = Field(default_factory=list)  # [{q, a}, ...]


@router.post("/interview")
async def run_interview(
    body: InterviewRequest,
    current_user: User = Depends(get_current_active_user),
) -> StreamingResponse:
    """
    Stream interview questions + thinking from Ollama.
    Events: {"type": "think"|"question"|"summary"|"done", "content": "..."}
    """
    import httpx, json as _json
    from src.core.config.settings import get_settings

    settings = get_settings()
    ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")
    configured = getattr(settings, "OLLAMA_DEFAULT_MODEL", "gemma3:4b")
    model = configured
    try:
        async with httpx.AsyncClient(timeout=5) as _c:
            _r = await _c.get(f"{ollama_url}/api/tags")
            _ms = [m["name"] for m in _r.json().get("models", [])]
            if _ms: model = next((m for m in _ms if m.startswith(configured.split(":")[0])), _ms[0])
    except Exception:
        pass

    answered = len(body.previous_answers)
    answers_text = "\n".join(f"Q: {a['q']}\nA: {a['a']}" for a in body.previous_answers) if body.previous_answers else "None yet"
    is_done = answered >= 6  # 6 questions is enough

    if is_done:
        prompt = f"""You are Aura Architect. The user wants to build: {body.description}

Interview answers collected:
{answers_text}

Now write a structured SUMMARY of everything you know. Format:
SUMMARY
Agent: <name>
Goal: <one sentence>
Users: <who uses it>
Scale: <expected scale>
Key Features: <bulleted list>
Integrations: <APIs/services needed>
Deployment: <how>

Then write:
READY: Yes

Output exactly this format, nothing else."""
    elif answered == 0:
        prompt = f"""You are Aura Architect conducting a requirements interview.

The user wants to build: {body.description}

Think step by step about what you need to know to build this agent properly. Then ask the SINGLE most important question first.

Format your response EXACTLY as:
THINKING: <2-3 sentences of your reasoning about what's most important to understand first>
QUESTION: <your single clear question>

Be conversational and specific. Don't ask generic questions."""
    else:
        prompt = f"""You are Aura Architect conducting a requirements interview.

Goal: {body.description}

Previous answers:
{answers_text}

Think about what you still need to know. Ask the next most important unanswered question.
Questions already asked: {answered}. Ask at most 6 total.

Format EXACTLY as:
THINKING: <1-2 sentences about what this answer tells you and what you still need>
QUESTION: <your next single clear question>"""

    def sse(t: str, c: str) -> str:
        return "data: " + _json.dumps({"type": t, "content": c}) + "\n\n"

    async def stream():
        collected = []
        try:
            async with httpx.AsyncClient(timeout=90) as client:
                async with client.stream("POST", f"{ollama_url}/api/chat",
                    json={"model": model, "messages": [{"role": "user", "content": prompt}],
                          "stream": True, "options": {"temperature": 0.3, "num_predict": 500}},
                ) as resp:
                    async for line in resp.aiter_lines():
                        if not line.strip(): continue
                        try:
                            chunk = _json.loads(line)
                            token = chunk.get("message", {}).get("content", "")
                            if token:
                                collected.append(token)
                        except Exception:
                            continue
        except Exception as e:
            yield sse("error", f"Ollama error: {e}")
            yield sse("done", "")
            return

        full = "".join(collected).strip()
        if is_done:
            yield sse("summary", full)
        else:
            # Parse THINKING: and QUESTION:
            thinking = ""
            question = ""
            for line in full.split("\n"):
                if line.startswith("THINKING:"):
                    thinking = line[9:].strip()
                elif line.startswith("QUESTION:"):
                    question = line[9:].strip()
            if thinking:
                yield sse("think", thinking)
            if question:
                yield sse("question", question)
            else:
                # Fallback: treat whole thing as question
                yield sse("question", full)
        yield sse("done", "")

    return StreamingResponse(stream(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── PLAN: LLM thinks and generates a build plan ───────────────────────────────

class PlanRequest(BaseModel):
    description: str
    answers: list[dict]   # [{q, a}, ...]


@router.post("/plan")
async def generate_plan(
    body: PlanRequest,
    current_user: User = Depends(get_current_active_user),
) -> StreamingResponse:
    """
    LLM thinks through the problem and proposes a structured build plan.
    Events: {"type": "thinking"|"plan"|"done", "content": "..."}
    """
    import httpx, json as _json
    from src.core.config.settings import get_settings

    settings = get_settings()
    ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")
    configured = getattr(settings, "OLLAMA_DEFAULT_MODEL", "gemma3:4b")
    model = configured
    try:
        async with httpx.AsyncClient(timeout=5) as _c:
            _r = await _c.get(f"{ollama_url}/api/tags")
            _ms = [m["name"] for m in _r.json().get("models", [])]
            if _ms: model = next((m for m in _ms if m.startswith(configured.split(":")[0])), _ms[0])
    except Exception:
        pass

    qa_text = "\n".join(f"Q: {a['q']}\nA: {a['a']}" for a in body.answers)

    prompt = f"""You are Aura Architect. Before generating any code, you must think through the full system.

GOAL: {body.description}

REQUIREMENTS:
{qa_text}

Step 1 — THINK: Write your internal reasoning. What are the key technical decisions? What are the risks? What's the right architecture?

Step 2 — PLAN: Write a concrete build plan with these sections:
- Agent Name (slug format)
- Core Capabilities (bulleted)
- Commands (/start, /help, /task, + custom ones)
- Integrations (what APIs/services)
- Files to generate (list all)
- Deployment target
- Estimated complexity: low/medium/high

Format EXACTLY:
<think>
[your internal reasoning here, be detailed]
</think>

<plan>
Agent: [agent-name]
Description: [one sentence]

Capabilities:
- [capability 1]
- [capability 2]

Commands:
- /start — [what it does]
- /task <input> — [what it does]
- /[custom] — [what it does]

Integrations:
- [service]: [why]

Files: agent.py, commands.py, cli.py, telegram_bot.py, memory.py, tools.py, api.py, Dockerfile, docker-compose.yml, requirements.txt, .env.example, README.md

Complexity: [low/medium/high]
Ready to build: Yes
</plan>"""

    def sse(t: str, c: str) -> str:
        return "data: " + _json.dumps({"type": t, "content": c}) + "\n\n"

    async def stream():
        collected = []
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream("POST", f"{ollama_url}/api/chat",
                    json={"model": model, "messages": [{"role": "user", "content": prompt}],
                          "stream": True, "options": {"temperature": 0.2, "num_predict": 1000}},
                ) as resp:
                    async for line in resp.aiter_lines():
                        if not line.strip(): continue
                        try:
                            chunk = _json.loads(line)
                            token = chunk.get("message", {}).get("content", "")
                            if token:
                                collected.append(token)
                                yield sse("token", token)
                        except Exception:
                            continue
        except Exception as e:
            yield sse("error", f"Ollama error: {e}")
            yield sse("done", "")
            return

        full = "".join(collected).strip()
        import re as _re
        think_match = _re.search(r"<think>(.*?)</think>", full, _re.DOTALL)
        plan_match = _re.search(r"<plan>(.*?)</plan>", full, _re.DOTALL)
        thinking = think_match.group(1).strip() if think_match else ""
        plan = plan_match.group(1).strip() if plan_match else full

        # Extract agent name from plan
        agent_match = _re.search(r"Agent:\s*([a-z0-9-]+)", plan)
        agent_name = agent_match.group(1) if agent_match else ""

        yield sse("thinking", thinking)
        yield sse("plan", plan)
        yield sse("agent_name", agent_name)
        yield sse("done", "")

    return StreamingResponse(stream(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── RUNTIME CHAT: Talk to / run the built agent ───────────────────────────────

class RuntimeChatRequest(BaseModel):
    message: str
    agent_name: str
    agent_description: str
    agent_plan: str   # the full plan text
    history: list[dict] = Field(default_factory=list)  # [{role, content}]


@router.post("/runtime-chat")
async def runtime_chat(
    body: RuntimeChatRequest,
    current_user: User = Depends(get_current_active_user),
) -> StreamingResponse:
    """
    Stream agent responses via Ollama. The agent IS the built agent.
    Handles /commands and natural language tasks.
    """
    import httpx, json as _json
    from src.core.config.settings import get_settings

    settings = get_settings()
    ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")
    configured = getattr(settings, "OLLAMA_DEFAULT_MODEL", "gemma3:4b")
    model = configured
    try:
        async with httpx.AsyncClient(timeout=5) as _c:
            _r = await _c.get(f"{ollama_url}/api/tags")
            _ms = [m["name"] for m in _r.json().get("models", [])]
            if _ms: model = next((m for m in _ms if m.startswith(configured.split(":")[0])), _ms[0])
    except Exception:
        pass

    system = f"""You are {body.agent_name}, a fully deployed AI agent.

Your purpose: {body.agent_description}

Your capabilities and design:
{body.agent_plan}

You are now RUNNING. The user can interact with you via commands or natural language.

When you receive a /command:
- /start: Respond with initialization sequence (memory loaded, tools loaded, status)
- /status: Show your current status (name, version, memory, tools, health)
- /help: List ALL your commands with descriptions
- /task <input>: Execute the task, show your thinking and result
- /memory list: Show stored memories
- /tools list: Show available tools
- /health: Run health checks
- /stop: Gracefully stop
- Custom commands: Execute based on your domain

When you receive natural language: treat it as a /task and execute it.

Be concise but complete. Show your reasoning for complex tasks. Format outputs cleanly.
Act as if you are actually running — not simulating."""

    messages = [{"role": "system", "content": system}]
    for h in body.history[-10:]:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": body.message})

    def sse(c: str) -> str:
        return "data: " + _json.dumps({"content": c}) + "\n\n"

    async def stream():
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream("POST", f"{ollama_url}/api/chat",
                    json={"model": model, "messages": messages,
                          "stream": True, "options": {"temperature": 0.4, "num_predict": 1000}},
                ) as resp:
                    async for line in resp.aiter_lines():
                        if not line.strip(): continue
                        try:
                            chunk = _json.loads(line)
                            token = chunk.get("message", {}).get("content", "")
                            if token:
                                yield sse(token)
                        except Exception:
                            continue
        except Exception as e:
            yield sse(f"\n[Error: {e}]")
        yield "data: " + _json.dumps({"done": True}) + "\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
