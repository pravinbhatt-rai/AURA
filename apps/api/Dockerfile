# =============================================================================
# Aura API — Multi-stage Dockerfile
# Python 3.12 / FastAPI / Uvicorn
# =============================================================================

# =============================================================================
# Stage 1: Base — common setup
# =============================================================================
FROM python:3.12-slim AS base

# Metadata
LABEL org.opencontainers.image.title="Aura API"
LABEL org.opencontainers.image.description="Aura AI Agent Engineering Platform — FastAPI Backend"
LABEL org.opencontainers.image.version="0.1.0"

# Prevent interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Python environment
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PYTHONHASHSEED=random \
    # pip
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=100 \
    # virtualenv
    VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        libpq-dev \
        libffi-dev \
        libssl-dev \
        git \
        # For health checks
        netcat-openbsd \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd --gid 1001 aura \
    && useradd --uid 1001 --gid aura --shell /bin/bash --create-home aura

WORKDIR /app

# =============================================================================
# Stage 2: Builder — install Python dependencies
# =============================================================================
FROM base AS builder

# Create virtualenv
RUN python -m venv /app/.venv

# Install production dependencies
COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel \
    && pip install -r requirements.txt

# =============================================================================
# Stage 3: Development — additional dev dependencies + live reload
# =============================================================================
FROM builder AS development

# Install dev dependencies
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt

# Install watchdog for auto-reload
RUN pip install watchdog[watchmedo]

# Copy application source
COPY --chown=aura:aura . .

# Switch to non-root user
USER aura

# Expose ports
EXPOSE 8000

# Development: uvicorn with reload
CMD ["uvicorn", "src.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--reload", \
     "--reload-dir", "/app/src", \
     "--log-level", "debug"]

# =============================================================================
# Stage 4: Production — minimal, hardened image
# =============================================================================
FROM base AS production

# Only copy production virtualenv (no dev deps)
COPY --from=builder /app/.venv /app/.venv

# Copy application source (no tests, no dev files)
COPY --chown=aura:aura src/ ./src/
COPY --chown=aura:aura alembic/ ./alembic/
COPY --chown=aura:aura alembic.ini ./alembic.ini
COPY --chown=aura:aura pyproject.toml ./pyproject.toml

# Create necessary directories
RUN mkdir -p /app/logs /app/celery-beat /app/tmp \
    && chown -R aura:aura /app

# Switch to non-root user
USER aura

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

# Production: uvicorn with multiple workers
CMD ["uvicorn", "src.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "4", \
     "--loop", "uvloop", \
     "--http", "httptools", \
     "--proxy-headers", \
     "--forwarded-allow-ips", "*", \
     "--access-log", \
     "--log-level", "info"]
