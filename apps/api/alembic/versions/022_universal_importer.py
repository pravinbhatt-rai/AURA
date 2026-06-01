"""Universal Agent Importer — import jobs, reports, versions

Revision ID: 022
Revises: 021
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "022"
down_revision: Union[str, None] = "021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── import_jobs ────────────────────────────────────────────────────────────
    op.create_table(
        "import_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("github_url", sa.Text, nullable=False),
        sa.Column("repo_name", sa.String(255), nullable=True),
        sa.Column("repo_owner", sa.String(255), nullable=True),
        sa.Column("branch", sa.String(128), nullable=False, server_default="main"),
        sa.Column("commit_sha", sa.String(40), nullable=True),
        # status: pending|cloning|parsing|detecting_framework|extracting_capabilities
        #         |discovering_tools|discovering_models|discovering_memory|analyzing_runtime
        #         |detecting_secrets|building_package|validating|computing_compatibility
        #         |generating_adapters|registering|completing|complete|failed
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("current_stage", sa.String(64), nullable=True),
        sa.Column("progress_pct", sa.Float, nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("processing_ms", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_import_jobs_project_id", "import_jobs", ["project_id"])
    op.create_index("ix_import_jobs_status", "import_jobs", ["status"])

    # ── import_reports ─────────────────────────────────────────────────────────
    op.create_table(
        "import_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("primary_framework", sa.String(64), nullable=True),
        sa.Column("framework_confidence", sa.Float, nullable=True),
        sa.Column("all_frameworks", postgresql.JSONB, nullable=True),
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("tools", postgresql.JSONB, nullable=True),
        sa.Column("models", postgresql.JSONB, nullable=True),
        sa.Column("memory_systems", postgresql.JSONB, nullable=True),
        sa.Column("runtime_profile", postgresql.JSONB, nullable=True),
        sa.Column("secrets_required", postgresql.JSONB, nullable=True),
        sa.Column("compatibility_score", sa.Float, nullable=True),
        sa.Column("deployment_readiness", sa.Float, nullable=True),
        sa.Column("risk_factors", postgresql.JSONB, nullable=True),
        sa.Column("recommendations", postgresql.JSONB, nullable=True),
        sa.Column("validation_passed", sa.Boolean, nullable=True),
        sa.Column("validation_score", sa.Float, nullable=True),
        sa.Column("validation_issues", postgresql.JSONB, nullable=True),
        sa.Column("adapter_code", sa.Text, nullable=True),
        sa.Column("adapter_type", sa.String(64), nullable=True),
        sa.Column("aura_package_yaml", sa.Text, nullable=True),
        sa.Column("files_analyzed", sa.Integer, nullable=True),
        sa.Column("lines_analyzed", sa.Integer, nullable=True),
        sa.Column("evidence_summary", postgresql.JSONB, nullable=True),
        sa.Column("quality_report", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_import_reports_job_id", "import_reports", ["job_id"])

    # ── import_versions ────────────────────────────────────────────────────────
    op.create_table(
        "import_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("commit_sha", sa.String(40), nullable=False),
        sa.Column("branch", sa.String(128), nullable=False),
        sa.Column("tag", sa.String(128), nullable=True),
        sa.Column("change_summary", postgresql.JSONB, nullable=True),
        sa.Column("framework_changed", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("capabilities_changed", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("tools_changed", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_import_versions_job_id", "import_versions", ["job_id"])


def downgrade() -> None:
    op.drop_table("import_versions")
    op.drop_table("import_reports")
    op.drop_table("import_jobs")
