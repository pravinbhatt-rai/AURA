"""Agent Marketplace System — 14 tables

Revision ID: 024
Revises: 023
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "024"
down_revision: Union[str, None] = "023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── marketplace_publishers ────────────────────────────────────────────────
    op.create_table(
        "marketplace_publishers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("bio", sa.Text, nullable=True),
        sa.Column("avatar_url", sa.Text, nullable=True),
        sa.Column("website_url", sa.Text, nullable=True),
        sa.Column("is_verified", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_org", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("org_name", sa.String(255), nullable=True),
        sa.Column("total_installs", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_revenue_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("payout_method", sa.String(64), nullable=True),
        sa.Column("payout_config", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_marketplace_publishers_user_id", "marketplace_publishers", ["user_id"])

    # ── marketplace_categories ────────────────────────────────────────────────
    op.create_table(
        "marketplace_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(128), nullable=False, unique=True),
        sa.Column("slug", sa.String(128), nullable=False, unique=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("icon", sa.String(64), nullable=True),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("listing_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
    )

    # ── marketplace_listings ──────────────────────────────────────────────────
    op.create_table(
        "marketplace_listings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("publisher_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_publishers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False, unique=True),
        sa.Column("tagline", sa.String(255), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("long_description", sa.Text, nullable=True),
        sa.Column("version", sa.String(32), nullable=False, server_default="1.0.0"),
        # status: draft | pending_review | published | unlisted | rejected | archived
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        # agent_source: registry | composite | imported | standalone
        sa.Column("agent_source", sa.String(32), nullable=False, server_default="standalone"),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("tools", postgresql.JSONB, nullable=True),
        sa.Column("models_used", postgresql.JSONB, nullable=True),
        sa.Column("frameworks", postgresql.JSONB, nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("screenshots", postgresql.JSONB, nullable=True),
        sa.Column("documentation_url", sa.Text, nullable=True),
        sa.Column("github_url", sa.Text, nullable=True),
        sa.Column("demo_url", sa.Text, nullable=True),
        # pricing: {model: "free"|"one_time"|"monthly"|"usage_based"|"enterprise",
        #           price_usd: float, per_request_usd: float, trial_days: int}
        sa.Column("pricing", postgresql.JSONB, nullable=False,
                  server_default=sa.text("'{\"model\": \"free\"}'::jsonb")),
        # license: mit | apache | gpl | commercial | private | enterprise | custom
        sa.Column("license_type", sa.String(32), nullable=False, server_default="mit"),
        sa.Column("license_url", sa.Text, nullable=True),
        sa.Column("is_private", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("private_org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_featured", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("install_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("active_installs", sa.Integer, nullable=False, server_default="0"),
        sa.Column("avg_rating", sa.Float, nullable=True),
        sa.Column("review_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_revenue_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("aura_package_yaml", sa.Text, nullable=True),
        sa.Column("secrets_required", postgresql.JSONB, nullable=True),
        sa.Column("runtime_requirements", postgresql.JSONB, nullable=True),
        # FTS vector (populated via trigger or update)
        sa.Column("search_vector", postgresql.TSVECTOR, nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_marketplace_listings_publisher_id", "marketplace_listings", ["publisher_id"])
    op.create_index("ix_marketplace_listings_status", "marketplace_listings", ["status"])
    op.create_index("ix_marketplace_listings_category_id", "marketplace_listings", ["category_id"])
    op.create_index("ix_marketplace_listings_is_featured", "marketplace_listings", ["is_featured"])
    op.create_index("ix_marketplace_listings_search", "marketplace_listings",
                    ["search_vector"], postgresql_using="gin")
    # Partial index for fast public discovery
    op.execute(
        "CREATE INDEX ix_marketplace_listings_published ON marketplace_listings(install_count DESC, avg_rating DESC) "
        "WHERE status = 'published' AND is_private = false"
    )

    # ── marketplace_tags ──────────────────────────────────────────────────────
    op.create_table(
        "marketplace_tags",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tag", sa.String(64), nullable=False),
    )
    op.create_index("ix_marketplace_tags_listing_id", "marketplace_tags", ["listing_id"])
    op.create_index("ix_marketplace_tags_tag", "marketplace_tags", ["tag"])

    # ── marketplace_licenses ──────────────────────────────────────────────────
    op.create_table(
        "marketplace_licenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("license_type", sa.String(32), nullable=False),
        sa.Column("license_text", sa.Text, nullable=True),
        sa.Column("allows_commercial", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("allows_modification", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("allows_distribution", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("requires_attribution", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("max_users", sa.Integer, nullable=True),
        sa.Column("max_requests_per_month", sa.Integer, nullable=True),
        sa.Column("enterprise_only", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("custom_terms", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── marketplace_certifications ────────────────────────────────────────────
    op.create_table(
        "marketplace_certifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False),
        # tier: bronze | silver | gold | platinum | elite
        sa.Column("tier", sa.String(32), nullable=False, server_default="bronze"),
        sa.Column("badges", postgresql.JSONB, nullable=True),
        # badges: ["verified","certified","optimized","secure","elite"]
        sa.Column("security_score", sa.Float, nullable=True),
        sa.Column("quality_score", sa.Float, nullable=True),
        sa.Column("compatibility_score", sa.Float, nullable=True),
        sa.Column("scan_results", postgresql.JSONB, nullable=True),
        sa.Column("certified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_marketplace_certifications_listing_id",
                    "marketplace_certifications", ["listing_id"])

    # ── marketplace_reviews ───────────────────────────────────────────────────
    op.create_table(
        "marketplace_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("stars", sa.Integer, nullable=False),  # 1-5
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("body", sa.Text, nullable=True),
        sa.Column("version_reviewed", sa.String(32), nullable=True),
        sa.Column("is_verified_install", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("usage_duration_days", sa.Integer, nullable=True),
        sa.Column("helpful_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_flagged", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_marketplace_reviews_listing_id", "marketplace_reviews", ["listing_id"])
    op.create_index("ix_marketplace_reviews_reviewer_id", "marketplace_reviews", ["reviewer_id"])

    # ── marketplace_installs ──────────────────────────────────────────────────
    op.create_table(
        "marketplace_installs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("installer_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        # status: pending | configuring | deploying | active | paused | uninstalled
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("version_installed", sa.String(32), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("secrets_configured", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uninstalled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_marketplace_installs_listing_id", "marketplace_installs", ["listing_id"])
    op.create_index("ix_marketplace_installs_installer_id", "marketplace_installs", ["installer_id"])

    # ── marketplace_purchases ─────────────────────────────────────────────────
    op.create_table(
        "marketplace_purchases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("buyer_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("amount_usd", sa.Float, nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="USD"),
        # status: pending | completed | refunded | disputed
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("payment_provider", sa.String(64), nullable=True),
        sa.Column("payment_ref", sa.String(255), nullable=True),
        sa.Column("license_key", sa.String(255), nullable=True),
        sa.Column("extra_metadata", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_marketplace_purchases_listing_id", "marketplace_purchases", ["listing_id"])
    op.create_index("ix_marketplace_purchases_buyer_id", "marketplace_purchases", ["buyer_id"])

    # ── marketplace_subscriptions ─────────────────────────────────────────────
    op.create_table(
        "marketplace_subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("subscriber_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("plan", sa.String(32), nullable=False, server_default="monthly"),
        sa.Column("amount_usd", sa.Float, nullable=False),
        # status: trial | active | past_due | cancelled | expired
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("payment_provider", sa.String(64), nullable=True),
        sa.Column("provider_subscription_id", sa.String(255), nullable=True),
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_marketplace_subscriptions_listing_id",
                    "marketplace_subscriptions", ["listing_id"])
    op.create_index("ix_marketplace_subscriptions_subscriber_id",
                    "marketplace_subscriptions", ["subscriber_id"])

    # ── marketplace_revenue_events ────────────────────────────────────────────
    # Immutable append-only audit log of every revenue event
    op.create_table(
        "marketplace_revenue_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("publisher_id", postgresql.UUID(as_uuid=True), nullable=False),
        # event_type: install | purchase | subscription | usage | refund
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("gross_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("platform_fee_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("publisher_net_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("usage_units", sa.Integer, nullable=True),  # requests/tokens
        sa.Column("reference_id", sa.String(255), nullable=True),  # purchase/subscription id
        sa.Column("extra_metadata", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_marketplace_revenue_events_listing_id",
                    "marketplace_revenue_events", ["listing_id"])
    op.create_index("ix_marketplace_revenue_events_publisher_id",
                    "marketplace_revenue_events", ["publisher_id"])
    op.create_index("ix_marketplace_revenue_events_created_at",
                    "marketplace_revenue_events", ["created_at"])

    # ── marketplace_revenue_shares ────────────────────────────────────────────
    # Attribution for composite agents — per-event contributor splits
    op.create_table(
        "marketplace_revenue_shares",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("revenue_event_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_revenue_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("recipient_name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(64), nullable=False),
        # role: creator | contributor | platform | importer
        sa.Column("share_pct", sa.Float, nullable=False),
        sa.Column("amount_usd", sa.Float, nullable=False),
        sa.Column("source_agent_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_marketplace_revenue_shares_event_id",
                    "marketplace_revenue_shares", ["revenue_event_id"])

    # ── marketplace_analytics ─────────────────────────────────────────────────
    # Daily rollup per listing (for publisher dashboard)
    op.create_table(
        "marketplace_analytics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("page_views", sa.Integer, nullable=False, server_default="0"),
        sa.Column("new_installs", sa.Integer, nullable=False, server_default="0"),
        sa.Column("active_installs", sa.Integer, nullable=False, server_default="0"),
        sa.Column("uninstalls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("api_requests", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tool_calls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("revenue_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("error_rate_pct", sa.Float, nullable=True),
    )
    op.create_index("ix_marketplace_analytics_listing_date",
                    "marketplace_analytics", ["listing_id", "date"], unique=True)

    # FTS update function + trigger for listings
    op.execute("""
        CREATE OR REPLACE FUNCTION marketplace_listings_search_update() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('english', coalesce(NEW.name, '')), 'A') ||
                setweight(to_tsvector('english', coalesce(NEW.tagline, '')), 'B') ||
                setweight(to_tsvector('english', coalesce(NEW.description, '')), 'C');
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER marketplace_listings_search_trigger
        BEFORE INSERT OR UPDATE OF name, tagline, description
        ON marketplace_listings
        FOR EACH ROW EXECUTE FUNCTION marketplace_listings_search_update();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS marketplace_listings_search_trigger ON marketplace_listings")
    op.execute("DROP FUNCTION IF EXISTS marketplace_listings_search_update()")
    op.drop_table("marketplace_analytics")
    op.drop_table("marketplace_revenue_shares")
    op.drop_table("marketplace_revenue_events")
    op.drop_table("marketplace_subscriptions")
    op.drop_table("marketplace_purchases")
    op.drop_table("marketplace_installs")
    op.drop_table("marketplace_reviews")
    op.drop_table("marketplace_certifications")
    op.drop_table("marketplace_licenses")
    op.drop_table("marketplace_tags")
    op.drop_table("marketplace_listings")
    op.drop_table("marketplace_categories")
    op.drop_table("marketplace_publishers")
