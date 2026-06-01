from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class MarketplacePublisher(Base):
    __tablename__ = "marketplace_publishers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    website_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_org: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    org_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    total_installs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_revenue_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    payout_method: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payout_config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    listings: Mapped[list[MarketplaceListing]] = relationship("MarketplaceListing", back_populates="publisher")


class MarketplaceCategory(Base):
    __tablename__ = "marketplace_categories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    slug: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    listing_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class MarketplaceListing(Base):
    __tablename__ = "marketplace_listings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    publisher_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                     ForeignKey("marketplace_publishers.id", ondelete="CASCADE"),
                                                     nullable=False)
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                              ForeignKey("marketplace_categories.id",
                                                                         ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    tagline: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    long_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    agent_source: Mapped[str] = mapped_column(String(32), nullable=False, default="standalone")
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    capabilities: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tools: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    models_used: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    frameworks: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tags: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    screenshots: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    documentation_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    github_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    demo_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pricing: Mapped[dict] = mapped_column(JSONB, nullable=False, default=lambda: {"model": "free"})
    license_type: Mapped[str] = mapped_column(String(32), nullable=False, default="mit")
    license_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_private: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    private_org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    install_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_installs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_revenue_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    aura_package_yaml: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    secrets_required: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    runtime_requirements: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    search_vector: Mapped[Optional[str]] = mapped_column(TSVECTOR, nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    publisher: Mapped[MarketplacePublisher] = relationship("MarketplacePublisher", back_populates="listings")
    certification: Mapped[Optional[MarketplaceCertification]] = relationship(
        "MarketplaceCertification", back_populates="listing", uselist=False, cascade="all, delete-orphan"
    )
    reviews: Mapped[list[MarketplaceReview]] = relationship(
        "MarketplaceReview", back_populates="listing", cascade="all, delete-orphan"
    )
    installs: Mapped[list[MarketplaceInstall]] = relationship(
        "MarketplaceInstall", back_populates="listing", cascade="all, delete-orphan"
    )


class MarketplaceCertification(Base):
    __tablename__ = "marketplace_certifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("marketplace_listings.id", ondelete="CASCADE"),
                                                   nullable=False)
    tier: Mapped[str] = mapped_column(String(32), nullable=False, default="bronze")
    badges: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    security_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    compatibility_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    scan_results: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    certified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    listing: Mapped[MarketplaceListing] = relationship("MarketplaceListing", back_populates="certification")


class MarketplaceLicense(Base):
    __tablename__ = "marketplace_licenses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("marketplace_listings.id", ondelete="CASCADE"),
                                                   nullable=False)
    license_type: Mapped[str] = mapped_column(String(32), nullable=False)
    license_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    allows_commercial: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allows_modification: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allows_distribution: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    requires_attribution: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_users: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_requests_per_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    enterprise_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    custom_terms: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class MarketplaceReview(Base):
    __tablename__ = "marketplace_reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("marketplace_listings.id", ondelete="CASCADE"),
                                                   nullable=False)
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                              ForeignKey("users.id", ondelete="SET NULL"),
                                                              nullable=True)
    stars: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version_reviewed: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_verified_install: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    usage_duration_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    helpful_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    listing: Mapped[MarketplaceListing] = relationship("MarketplaceListing", back_populates="reviews")


class MarketplaceInstall(Base):
    __tablename__ = "marketplace_installs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("marketplace_listings.id", ondelete="CASCADE"),
                                                   nullable=False)
    installer_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                               ForeignKey("users.id", ondelete="SET NULL"),
                                                               nullable=True)
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    version_installed: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    secrets_configured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    installed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    uninstalled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    listing: Mapped[MarketplaceListing] = relationship("MarketplaceListing", back_populates="installs")


class MarketplacePurchase(Base):
    __tablename__ = "marketplace_purchases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("marketplace_listings.id", ondelete="RESTRICT"),
                                                   nullable=False)
    buyer_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                           ForeignKey("users.id", ondelete="SET NULL"),
                                                           nullable=True)
    amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    payment_provider: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payment_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    license_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class MarketplaceSubscription(Base):
    __tablename__ = "marketplace_subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("marketplace_listings.id", ondelete="RESTRICT"),
                                                   nullable=False)
    subscriber_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                                ForeignKey("users.id", ondelete="SET NULL"),
                                                                nullable=True)
    plan: Mapped[str] = mapped_column(String(32), nullable=False, default="monthly")
    amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    payment_provider: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    provider_subscription_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    trial_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class MarketplaceRevenueEvent(Base):
    __tablename__ = "marketplace_revenue_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    publisher_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    gross_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    platform_fee_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    publisher_net_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    usage_units: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    reference_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    event_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    shares: Mapped[list[MarketplaceRevenueShare]] = relationship(
        "MarketplaceRevenueShare", back_populates="event", cascade="all, delete-orphan"
    )


class MarketplaceRevenueShare(Base):
    __tablename__ = "marketplace_revenue_shares"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    revenue_event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                         ForeignKey("marketplace_revenue_events.id",
                                                                    ondelete="CASCADE"), nullable=False)
    recipient_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    recipient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False)
    share_pct: Mapped[float] = mapped_column(Float, nullable=False)
    amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    source_agent_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    event: Mapped[MarketplaceRevenueEvent] = relationship("MarketplaceRevenueEvent", back_populates="shares")


class MarketplaceAnalytics(Base):
    __tablename__ = "marketplace_analytics"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("marketplace_listings.id", ondelete="CASCADE"),
                                                   nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    page_views: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_installs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_installs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    uninstalls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    api_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tool_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revenue_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_rate_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
