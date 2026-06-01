"""
Agent Marketplace API

POST   /marketplace/publish               Submit agent for publishing
GET    /marketplace/search                Search & discover listings
GET    /marketplace/listings              List published agents
GET    /marketplace/listing/{id}          Full listing detail
POST   /marketplace/install               One-click install
POST   /marketplace/purchase              Purchase a paid agent
POST   /marketplace/review               Submit a review
GET    /marketplace/analytics             Publisher analytics dashboard
GET    /marketplace/revenue               Publisher revenue breakdown
GET    /marketplace/categories            All categories
POST   /marketplace/publisher/register   Register as a publisher
GET    /marketplace/copilot/recommend    Copilot intent → marketplace recs
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, text

from src.core.deps import get_current_active_user, get_session
from src.modules.marketplace.models import (
    MarketplacePublisher, MarketplaceListing, MarketplaceCertification,
    MarketplaceLicense, MarketplaceReview, MarketplaceInstall,
    MarketplacePurchase, MarketplaceSubscription,
    MarketplaceRevenueEvent, MarketplaceRevenueShare,
    MarketplaceAnalytics, MarketplaceCategory,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/marketplace", tags=["Agent Marketplace"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class PublishRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=200)
    tagline: str = Field("", max_length=200)
    description: str = Field(..., min_length=20)
    long_description: str = ""
    capabilities: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    pricing: dict = Field(default_factory=lambda: {"model": "free"})
    license_type: str = "mit"
    agent_source: str = "standalone"
    source_id: Optional[uuid.UUID] = None
    github_url: Optional[str] = None
    documentation_url: Optional[str] = None
    secrets_required: list[dict] = Field(default_factory=list)
    category_slug: Optional[str] = None
    is_private: bool = False


class InstallRequest(BaseModel):
    listing_id: uuid.UUID
    project_id: uuid.UUID
    config: dict = Field(default_factory=dict)


class ReviewRequest(BaseModel):
    listing_id: uuid.UUID
    stars: int = Field(..., ge=1, le=5)
    title: Optional[str] = None
    body: Optional[str] = None
    version_reviewed: Optional[str] = None
    usage_duration_days: Optional[int] = None


class PublisherRegisterRequest(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=200)
    bio: Optional[str] = None
    website_url: Optional[str] = None
    is_org: bool = False
    org_name: Optional[str] = None


# ── Publisher registration ────────────────────────────────────────────────────

@router.post("/publisher/register", status_code=status.HTTP_201_CREATED)
async def register_publisher(
    body: PublisherRegisterRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # Check if already registered
    existing = (await session.execute(
        select(MarketplacePublisher).where(MarketplacePublisher.user_id == current_user.id)
    )).scalar_one_or_none()
    if existing:
        return _publisher_to_dict(existing)

    publisher = MarketplacePublisher(
        user_id=current_user.id,
        display_name=body.display_name,
        bio=body.bio,
        website_url=body.website_url,
        is_org=body.is_org,
        org_name=body.org_name,
    )
    session.add(publisher)
    await session.commit()
    await session.refresh(publisher)
    return _publisher_to_dict(publisher)


# ── Publish ───────────────────────────────────────────────────────────────────

@router.post("/publish", status_code=status.HTTP_201_CREATED)
async def publish_listing(
    body: PublishRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.marketplace.publishing import PublishingPipeline

    # Get or auto-create publisher
    publisher = (await session.execute(
        select(MarketplacePublisher).where(MarketplacePublisher.user_id == current_user.id)
    )).scalar_one_or_none()
    if not publisher:
        publisher = MarketplacePublisher(
            user_id=current_user.id,
            display_name=getattr(current_user, 'firstName', '') or str(current_user.id)[:8],
        )
        session.add(publisher)
        await session.flush()

    # Run publishing pipeline
    pipeline = PublishingPipeline()
    result = pipeline.run(
        name=body.name, description=body.description,
        capabilities=body.capabilities, pricing_dict=body.pricing,
        license_type=body.license_type,
        org_id=None,  # set from user org if needed
    )

    # Build slug
    import re
    slug_base = re.sub(r"[^\w\-]", "-", body.name.lower()).strip("-")
    slug = slug_base
    i = 1
    while (await session.execute(
        select(MarketplaceListing).where(MarketplaceListing.slug == slug)
    )).scalar_one_or_none():
        slug = f"{slug_base}-{i}"; i += 1

    # Resolve category
    cat_id = None
    if body.category_slug:
        cat = (await session.execute(
            select(MarketplaceCategory).where(MarketplaceCategory.slug == body.category_slug)
        )).scalar_one_or_none()
        if cat: cat_id = cat.id

    listing = MarketplaceListing(
        publisher_id=publisher.id,
        category_id=cat_id,
        name=body.name, slug=slug,
        tagline=body.tagline, description=body.description,
        long_description=body.long_description,
        capabilities=body.capabilities, tools=body.tools,
        frameworks=body.frameworks, tags=body.tags,
        pricing=body.pricing, license_type=body.license_type,
        agent_source=body.agent_source, source_id=body.source_id,
        github_url=body.github_url, documentation_url=body.documentation_url,
        secrets_required=body.secrets_required,
        is_private=body.is_private,
        status=result.status,
        published_at=datetime.now(timezone.utc) if result.can_publish else None,
    )
    session.add(listing)
    await session.flush()

    # Certification
    cert = result.certification
    cert_row = MarketplaceCertification(
        listing_id=listing.id,
        tier=cert.tier, badges=cert.badges,
        security_score=cert.security_score,
        quality_score=cert.quality_score,
        compatibility_score=cert.compatibility_score,
        scan_results=cert.scan_results,
        certified_at=datetime.now(timezone.utc),
    )
    session.add(cert_row)

    # License record
    lp = pipeline._licensing.get_profile(body.license_type)
    license_row = MarketplaceLicense(
        listing_id=listing.id,
        license_type=body.license_type,
        allows_commercial=lp.allows_commercial,
        allows_modification=lp.allows_modification,
        allows_distribution=lp.allows_distribution,
        requires_attribution=lp.requires_attribution,
        enterprise_only=lp.enterprise_only,
    )
    session.add(license_row)
    await session.commit()

    logger.info("Listing published", id=str(listing.id), name=body.name,
                status=listing.status, tier=cert.tier)

    return {
        "id": str(listing.id),
        "slug": listing.slug,
        "status": listing.status,
        "can_publish": result.can_publish,
        "certification": {"tier": cert.tier, "badges": cert.badges,
                          "security_score": cert.security_score},
        "pricing": result.pricing_plan.__dict__,
        "issues": result.issues,
        "publisher_id": str(publisher.id),
    }


# ── Search ────────────────────────────────────────────────────────────────────

@router.get("/search")
async def search_listings(
    q: str = Query("", description="Full-text search query"),
    category: str = Query(""),
    tags: str = Query("", description="Comma-separated tags"),
    capabilities: str = Query(""),
    pricing: str = Query("", description="free|paid|subscription|usage_based"),
    license: str = Query(""),
    framework: str = Query(""),
    min_rating: float = Query(0.0),
    featured: bool = Query(False),
    sort: str = Query("installs", description="relevance|installs|rating|newest"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.marketplace.discovery import SearchFilter, build_search_query

    filters = SearchFilter(
        query=q, category_slug=category,
        tags=tags.split(",") if tags else [],
        capabilities=capabilities.split(",") if capabilities else [],
        pricing_model=pricing, license_type=license,
        framework=framework, min_rating=min_rating,
        is_featured=featured, sort_by=sort,
        limit=limit, offset=offset,
    )

    where, params, order = build_search_query(filters)

    # Execute via raw SQL for FTS support
    count_sql = f"SELECT COUNT(*) FROM marketplace_listings WHERE {where}"
    fetch_sql = (
        f"SELECT id, name, slug, tagline, description, pricing, license_type, "
        f"frameworks, capabilities, tags, avg_rating, review_count, install_count, "
        f"status, is_featured, published_at, publisher_id "
        f"FROM marketplace_listings WHERE {where} ORDER BY {order} "
        f"LIMIT :limit OFFSET :offset"
    )
    params["limit"] = limit
    params["offset"] = offset

    count_result = await session.execute(text(count_sql), params)
    total = count_result.scalar() or 0

    rows_result = await session.execute(text(fetch_sql), params)
    rows = rows_result.mappings().all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "listings": [dict(r) for r in rows],
    }


# ── Listings list ─────────────────────────────────────────────────────────────

@router.get("/listings")
async def list_listings(
    category: Optional[str] = Query(None),
    featured_only: bool = Query(False),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = (
        select(MarketplaceListing)
        .where(MarketplaceListing.status == "published",
               MarketplaceListing.is_private == False)
        .order_by(MarketplaceListing.install_count.desc())
        .limit(limit)
    )
    if featured_only:
        stmt = stmt.where(MarketplaceListing.is_featured == True)

    rows = (await session.execute(stmt)).scalars().all()
    return [_listing_summary(r) for r in rows]


# ── Listing detail ────────────────────────────────────────────────────────────

@router.get("/listing/{listing_id}")
async def get_listing(
    listing_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.marketplace.commerce import compute_rating_summary
    listing = await session.get(MarketplaceListing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    # Fetch reviews
    reviews = (await session.execute(
        select(MarketplaceReview).where(MarketplaceReview.listing_id == listing_id)
        .order_by(MarketplaceReview.helpful_count.desc()).limit(5)
    )).scalars().all()

    rating_summary = compute_rating_summary([
        {"stars": r.stars, "is_verified_install": r.is_verified_install} for r in reviews
    ])

    # Certification
    cert = (await session.execute(
        select(MarketplaceCertification).where(MarketplaceCertification.listing_id == listing_id)
    )).scalar_one_or_none()

    return {
        **_listing_detail(listing),
        "reviews": [_review_to_dict(r) for r in reviews],
        "rating_summary": rating_summary.__dict__,
        "certification": {
            "tier": cert.tier if cert else "bronze",
            "badges": cert.badges if cert else [],
            "security_score": cert.security_score if cert else None,
        } if cert else None,
    }


# ── Install ───────────────────────────────────────────────────────────────────

@router.post("/install", status_code=status.HTTP_201_CREATED)
async def install_agent(
    body: InstallRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.marketplace.commerce import InstallationEngine

    listing = await session.get(MarketplaceListing, body.listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.status != "published":
        raise HTTPException(status_code=422, detail="Listing is not published")

    # Check if already installed
    existing = (await session.execute(
        select(MarketplaceInstall).where(
            and_(MarketplaceInstall.listing_id == body.listing_id,
                 MarketplaceInstall.installer_id == current_user.id,
                 MarketplaceInstall.status != "uninstalled")
        )
    )).scalar_one_or_none()
    if existing:
        return {"install_id": str(existing.id), "status": existing.status,
                "message": "Already installed"}

    install = MarketplaceInstall(
        listing_id=body.listing_id,
        installer_id=current_user.id,
        project_id=body.project_id,
        status="pending",
        version_installed=listing.version,
        config=body.config,
    )
    session.add(install)

    # Update install count
    listing.install_count = (listing.install_count or 0) + 1
    listing.active_installs = (listing.active_installs or 0) + 1
    listing.updated_at = datetime.now(timezone.utc)

    # Free agents: emit zero-value revenue event for tracking
    pricing_model = (listing.pricing or {}).get("model", "free")
    if pricing_model == "free":
        event = MarketplaceRevenueEvent(
            listing_id=body.listing_id,
            publisher_id=listing.publisher_id,
            event_type="install",
            gross_usd=0.0, platform_fee_usd=0.0, publisher_net_usd=0.0,
            reference_id=None,
        )
        session.add(event)

    await session.commit()
    await session.refresh(install)

    engine = InstallationEngine()
    plan = engine.plan({
        "id": str(listing.id), "name": listing.name, "version": listing.version,
        "secrets_required": listing.secrets_required,
        "runtime_requirements": listing.runtime_requirements,
    })

    logger.info("Agent installed", listing_id=str(body.listing_id),
                user=str(current_user.id))

    return {
        "install_id": str(install.id),
        "listing_id": str(listing.id),
        "listing_name": listing.name,
        "status": "pending",
        "install_plan": {
            "steps": [s.__dict__ for s in plan.steps],
            "secrets_needed": plan.secrets_needed,
            "auto_deployable": plan.auto_deployable,
            "estimated_deploy_seconds": plan.estimated_deploy_seconds,
        },
    }


# ── Purchase ──────────────────────────────────────────────────────────────────

@router.post("/purchase")
async def purchase_listing(
    listing_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.marketplace.commerce import PaymentRouter, RevenueDistributor

    listing = await session.get(MarketplaceListing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    pricing = listing.pricing or {}
    model = pricing.get("model", "free")
    if model == "free":
        raise HTTPException(status_code=400, detail="This agent is free — use /install")

    amount = pricing.get("price_usd", 0.0)
    if not amount:
        raise HTTPException(status_code=422, detail="No price configured for this listing")

    # Create payment intent via abstracted gateway
    from src.services.marketplace.commerce import PaymentIntent
    gateway = PaymentRouter.active()
    intent = PaymentIntent(
        provider=gateway.provider_name,
        amount_usd=amount, currency="USD",
        listing_id=str(listing_id), buyer_id=str(current_user.id),
        metadata={"listing_name": listing.name},
    )
    checkout = gateway.create_checkout(intent)

    purchase = MarketplacePurchase(
        listing_id=listing_id, buyer_id=current_user.id,
        amount_usd=amount, status="pending",
        payment_provider=gateway.provider_name,
        payment_ref=checkout.get("reference"),
    )
    session.add(purchase)
    await session.commit()

    return {
        "purchase_id": str(purchase.id),
        "checkout_url": checkout.get("checkout_url"),
        "amount_usd": amount,
        "provider": gateway.provider_name,
    }


# ── Review ────────────────────────────────────────────────────────────────────

@router.post("/review", status_code=status.HTTP_201_CREATED)
async def submit_review(
    body: ReviewRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    listing = await session.get(MarketplaceListing, body.listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    # Check if verified install
    install = (await session.execute(
        select(MarketplaceInstall).where(
            and_(MarketplaceInstall.listing_id == body.listing_id,
                 MarketplaceInstall.installer_id == current_user.id,
                 MarketplaceInstall.status == "active")
        )
    )).scalar_one_or_none()

    review = MarketplaceReview(
        listing_id=body.listing_id, reviewer_id=current_user.id,
        stars=body.stars, title=body.title, body=body.body,
        version_reviewed=body.version_reviewed or listing.version,
        is_verified_install=bool(install),
        usage_duration_days=body.usage_duration_days,
    )
    session.add(review)

    # Update listing avg_rating
    existing_reviews = (await session.execute(
        select(MarketplaceReview.stars).where(MarketplaceReview.listing_id == body.listing_id)
    )).scalars().all()
    all_stars = list(existing_reviews) + [body.stars]
    listing.avg_rating = round(sum(all_stars) / len(all_stars), 2)
    listing.review_count = len(all_stars)
    listing.updated_at = datetime.now(timezone.utc)

    await session.commit()
    return {"review_id": str(review.id), "stars": body.stars,
            "verified": review.is_verified_install}


# ── Analytics ─────────────────────────────────────────────────────────────────

@router.get("/analytics")
async def get_publisher_analytics(
    listing_id: Optional[uuid.UUID] = Query(None),
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from src.services.marketplace.commerce import build_publisher_dashboard

    publisher = (await session.execute(
        select(MarketplacePublisher).where(MarketplacePublisher.user_id == current_user.id)
    )).scalar_one_or_none()
    if not publisher:
        raise HTTPException(status_code=404, detail="Not registered as a publisher")

    stmt = select(MarketplaceListing).where(MarketplaceListing.publisher_id == publisher.id)
    if listing_id:
        stmt = stmt.where(MarketplaceListing.id == listing_id)
    listings = (await session.execute(stmt)).scalars().all()

    results = []
    for listing in listings:
        analytics = (await session.execute(
            select(MarketplaceAnalytics).where(
                MarketplaceAnalytics.listing_id == listing.id
            ).order_by(MarketplaceAnalytics.date.desc()).limit(days)
        )).scalars().all()

        dashboard = build_publisher_dashboard(
            listing={"id": str(listing.id), "name": listing.name,
                     "install_count": listing.install_count,
                     "active_installs": listing.active_installs,
                     "avg_rating": listing.avg_rating,
                     "review_count": listing.review_count,
                     "capabilities": listing.capabilities},
            analytics_rows=[{"api_requests": a.api_requests, "tokens_used": a.tokens_used}
                            for a in analytics],
            total_revenue=listing.total_revenue_usd,
        )
        results.append(dashboard.__dict__)

    return results


# ── Revenue ───────────────────────────────────────────────────────────────────

@router.get("/revenue")
async def get_revenue(
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    publisher = (await session.execute(
        select(MarketplacePublisher).where(MarketplacePublisher.user_id == current_user.id)
    )).scalar_one_or_none()
    if not publisher:
        raise HTTPException(status_code=404, detail="Not registered as a publisher")

    events = (await session.execute(
        select(MarketplaceRevenueEvent)
        .where(MarketplaceRevenueEvent.publisher_id == publisher.id)
        .order_by(MarketplaceRevenueEvent.created_at.desc())
        .limit(200)
    )).scalars().all()

    by_type: dict[str, float] = {}
    for e in events:
        by_type[e.event_type] = by_type.get(e.event_type, 0) + e.publisher_net_usd

    return {
        "publisher_id": str(publisher.id),
        "total_installs": publisher.total_installs,
        "total_revenue_usd": publisher.total_revenue_usd,
        "by_event_type": by_type,
        "recent_events": [
            {"event_type": e.event_type, "gross": e.gross_usd,
             "net": e.publisher_net_usd, "created_at": e.created_at.isoformat()}
            for e in events[:20]
        ],
    }


# ── Categories ────────────────────────────────────────────────────────────────

@router.get("/categories")
async def list_categories(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    cats = (await session.execute(
        select(MarketplaceCategory).order_by(MarketplaceCategory.sort_order)
    )).scalars().all()
    return [{"id": str(c.id), "name": c.name, "slug": c.slug,
             "icon": c.icon, "listing_count": c.listing_count}
            for c in cats]


# ── Copilot recommendations ───────────────────────────────────────────────────

@router.get("/copilot/recommend")
async def copilot_recommend(
    intent: str = Query(..., min_length=5),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.marketplace.discovery import CopilotMarketplaceEngine

    # Fetch a sample of published listings to check availability
    listings = (await session.execute(
        select(MarketplaceListing.id, MarketplaceListing.name, MarketplaceListing.capabilities)
        .where(MarketplaceListing.status == "published")
        .limit(100)
    )).mappings().all()

    engine = CopilotMarketplaceEngine()
    response = engine.respond(intent, [dict(l) for l in listings])

    # Find matching listings from DB
    matching_ids = []
    if response.required_capabilities:
        cap = response.required_capabilities[0]
        match_rows = (await session.execute(
            select(MarketplaceListing.id, MarketplaceListing.name,
                   MarketplaceListing.pricing, MarketplaceListing.avg_rating)
            .where(
                MarketplaceListing.status == "published",
                text(f"capabilities @> '[\"{ cap }\"]'::jsonb"),
            ).limit(6)
        )).mappings().all()
        matching_ids = [dict(r) for r in match_rows]

    return {
        "intent": intent,
        "bundle": response.bundle_name,
        "recommended_agents": response.recommended_agents,
        "required_capabilities": response.required_capabilities,
        "explanation": response.explanation,
        "confidence": response.confidence,
        "marketplace_listings": matching_ids,
        "search_query": response.search_query,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _listing_summary(l: MarketplaceListing) -> dict:
    return {
        "id": str(l.id), "name": l.name, "slug": l.slug,
        "tagline": l.tagline, "description": (l.description or "")[:200],
        "pricing": l.pricing, "license_type": l.license_type,
        "frameworks": l.frameworks, "capabilities": l.capabilities,
        "tags": l.tags, "avg_rating": l.avg_rating,
        "review_count": l.review_count, "install_count": l.install_count,
        "is_featured": l.is_featured, "status": l.status,
        "published_at": l.published_at.isoformat() if l.published_at else None,
    }


def _listing_detail(l: MarketplaceListing) -> dict:
    return {
        **_listing_summary(l),
        "long_description": l.long_description,
        "tools": l.tools, "models_used": l.models_used,
        "documentation_url": l.documentation_url,
        "github_url": l.github_url, "demo_url": l.demo_url,
        "secrets_required": l.secrets_required,
        "runtime_requirements": l.runtime_requirements,
        "version": l.version,
        "total_revenue_usd": l.total_revenue_usd,
        "publisher_id": str(l.publisher_id),
    }


def _review_to_dict(r: MarketplaceReview) -> dict:
    return {
        "id": str(r.id), "stars": r.stars, "title": r.title, "body": r.body,
        "version_reviewed": r.version_reviewed,
        "is_verified_install": r.is_verified_install,
        "helpful_count": r.helpful_count,
        "created_at": r.created_at.isoformat(),
    }


def _publisher_to_dict(p: MarketplacePublisher) -> dict:
    return {
        "id": str(p.id), "display_name": p.display_name,
        "bio": p.bio, "is_verified": p.is_verified,
        "total_installs": p.total_installs,
        "total_revenue_usd": p.total_revenue_usd,
        "created_at": p.created_at.isoformat(),
    }
