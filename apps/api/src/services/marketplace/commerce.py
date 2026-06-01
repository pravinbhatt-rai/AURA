"""
Parts 5, 8, 9, 10, 11, 12, 15, 16:
  Part 5  — Installation Engine (one-click install, secret config, deploy)
  Part 8  — Revenue Sharing Engine (creator/platform/contributor splits)
  Part 9  — Composition Attribution (lineage tracking for composite agents)
  Part 10 — Usage Metering (requests, tokens, tool calls, runtime hours)
  Part 11 — Payment Integration Abstraction (provider-agnostic)
  Part 12 — Ratings & Reviews
  Part 15 — Analytics (publisher dashboard rollup)
  Part 16 — Enterprise Private Marketplace
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: INSTALLATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class InstallStep:
    step: str
    status: str   # pending | done | skipped | failed
    message: str = ""


@dataclass
class InstallPlan:
    listing_id: str
    listing_name: str
    version: str
    steps: list[InstallStep]
    secrets_needed: list[str]
    estimated_deploy_seconds: int
    auto_deployable: bool


class InstallationEngine:
    """Part 5: One-click install flow — plan generation only (execution is async)."""

    def plan(self, listing: dict) -> InstallPlan:
        secrets = [s.get("name", "") for s in (listing.get("secrets_required") or [])]
        runtime = listing.get("runtime_requirements") or {}

        steps = [
            InstallStep("validate_license", "pending", "Check license and entitlements"),
            InstallStep("resolve_dependencies", "pending", "Verify runtime requirements"),
        ]

        if secrets:
            steps.append(InstallStep("collect_secrets", "pending",
                                     f"Configure {len(secrets)} required secret(s)"))

        steps += [
            InstallStep("provision_runtime", "pending", "Allocate compute resources"),
            InstallStep("deploy_agent", "pending", "Start agent in Aura Cloud Runtime"),
            InstallStep("health_check", "pending", "Verify agent is responding"),
        ]

        return InstallPlan(
            listing_id=listing["id"],
            listing_name=listing["name"],
            version=listing.get("version", "1.0.0"),
            steps=steps,
            secrets_needed=secrets,
            estimated_deploy_seconds=30 + len(secrets) * 5,
            auto_deployable=not bool(secrets),
        )

    def get_install_status_message(self, status: str) -> str:
        messages = {
            "pending": "Install queued",
            "configuring": "Collecting secrets and configuration",
            "deploying": "Provisioning runtime and deploying",
            "active": "Agent is running and ready to use",
            "paused": "Agent is paused",
            "uninstalled": "Agent has been removed",
        }
        return messages.get(status, status)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 8 + 9: REVENUE SHARING + COMPOSITION ATTRIBUTION
# ═══════════════════════════════════════════════════════════════════════════════

PLATFORM_FEE_PCT = 20.0

@dataclass
class RevenueShareRecord:
    recipient_name: str
    recipient_id: Optional[str]
    role: str           # creator | contributor | platform | importer
    share_pct: float
    amount_usd: float
    source_agent_id: Optional[str] = None


@dataclass
class RevenueDistribution:
    gross_usd: float
    platform_fee_usd: float
    publisher_net_usd: float
    shares: list[RevenueShareRecord]
    is_composite: bool
    attribution_chain: list[str]   # for explainability


class RevenueDistributor:
    """
    Parts 8 & 9: Calculates exact revenue shares including composite agent attribution.
    Every distribution is auditable and traceable.
    """

    def distribute(
        self,
        gross_usd: float,
        publisher_name: str,
        publisher_id: Optional[str],
        contributor_splits: list[dict] = None,  # from composer revenue rules
        is_composite: bool = False,
        source_agents: list[dict] = None,        # [{name, creator_id, share_pct}]
    ) -> RevenueDistribution:
        shares: list[RevenueShareRecord] = []
        attribution: list[str] = []

        # Platform always gets 20%
        platform_fee = round(gross_usd * PLATFORM_FEE_PCT / 100, 6)
        publisher_pool = gross_usd - platform_fee

        shares.append(RevenueShareRecord(
            recipient_name="Aura Platform", recipient_id=None,
            role="platform", share_pct=PLATFORM_FEE_PCT, amount_usd=platform_fee,
        ))
        attribution.append(f"Aura Platform: {PLATFORM_FEE_PCT}% platform fee")

        if is_composite and contributor_splits:
            # Composite agent — split publisher pool among contributors
            total = sum(c.get("share_pct", 0) for c in contributor_splits)
            for c in contributor_splits:
                pct_of_pool = c.get("share_pct", 0) / max(total, 1)
                amount = round(publisher_pool * pct_of_pool, 6)
                shares.append(RevenueShareRecord(
                    recipient_name=c.get("agent_name", c.get("name", "Unknown")),
                    recipient_id=str(c.get("agent_id") or c.get("creator_id", "")),
                    role="contributor",
                    share_pct=round(pct_of_pool * (100 - PLATFORM_FEE_PCT), 2),
                    amount_usd=amount,
                    source_agent_id=str(c.get("agent_id", "")),
                ))
                attribution.append(f"{c.get('agent_name', 'Agent')}: {round(pct_of_pool * 100, 1)}% of publisher pool")
        else:
            # Simple single-creator listing
            shares.append(RevenueShareRecord(
                recipient_name=publisher_name, recipient_id=publisher_id,
                role="creator",
                share_pct=100 - PLATFORM_FEE_PCT,
                amount_usd=publisher_pool,
            ))
            attribution.append(f"{publisher_name}: {100 - PLATFORM_FEE_PCT}% publisher net")

        return RevenueDistribution(
            gross_usd=gross_usd,
            platform_fee_usd=platform_fee,
            publisher_net_usd=publisher_pool,
            shares=shares,
            is_composite=is_composite,
            attribution_chain=attribution,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: USAGE METERING
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class UsageEvent:
    install_id: str
    listing_id: str
    event_type: str   # request | token | tool_call | runtime_hour | storage_mb | bandwidth_mb
    quantity: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict = field(default_factory=dict)


@dataclass
class UsageSummary:
    install_id: str
    listing_id: str
    period_start: datetime
    period_end: datetime
    total_requests: int
    total_tokens: int
    total_tool_calls: int
    runtime_hours: float
    estimated_cost_usd: float


class UsageMeter:
    """Part 10: Metering engine — tracks all dimensions of agent usage."""

    # Cost per unit (USD) for usage-based billing
    COST_PER_REQUEST = 0.001
    COST_PER_1K_TOKENS = 0.002
    COST_PER_TOOL_CALL = 0.0005
    COST_PER_RUNTIME_HOUR = 0.05

    def calculate_cost(
        self,
        requests: int,
        tokens: int,
        tool_calls: int,
        runtime_hours: float,
        per_request_usd: Optional[float] = None,
    ) -> float:
        rate = per_request_usd or self.COST_PER_REQUEST
        return round(
            requests * rate
            + (tokens / 1000) * self.COST_PER_1K_TOKENS
            + tool_calls * self.COST_PER_TOOL_CALL
            + runtime_hours * self.COST_PER_RUNTIME_HOUR,
            6,
        )

    def summarize(self, events: list[UsageEvent], listing_id: str,
                  install_id: str) -> UsageSummary:
        filtered = [e for e in events if e.install_id == install_id]
        if not filtered:
            now = datetime.now(timezone.utc)
            return UsageSummary(install_id=install_id, listing_id=listing_id,
                                period_start=now, period_end=now,
                                total_requests=0, total_tokens=0, total_tool_calls=0,
                                runtime_hours=0.0, estimated_cost_usd=0.0)

        by_type: dict[str, float] = {}
        for e in filtered:
            by_type[e.event_type] = by_type.get(e.event_type, 0) + e.quantity

        requests = int(by_type.get("request", 0))
        tokens = int(by_type.get("token", 0))
        tools = int(by_type.get("tool_call", 0))
        hours = by_type.get("runtime_hour", 0.0)

        return UsageSummary(
            install_id=install_id, listing_id=listing_id,
            period_start=min(e.timestamp for e in filtered),
            period_end=max(e.timestamp for e in filtered),
            total_requests=requests, total_tokens=tokens,
            total_tool_calls=tools, runtime_hours=hours,
            estimated_cost_usd=self.calculate_cost(requests, tokens, tools, hours),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 11: PAYMENT INTEGRATION ABSTRACTION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PaymentIntent:
    provider: str
    amount_usd: float
    currency: str
    listing_id: str
    buyer_id: str
    metadata: dict = field(default_factory=dict)


@dataclass
class PaymentResult:
    success: bool
    provider: str
    provider_reference: str
    amount_charged_usd: float
    error_message: Optional[str] = None


class PaymentGateway:
    """Abstract base — all providers implement this interface."""
    provider_name: str = "abstract"

    def create_checkout(self, intent: PaymentIntent) -> dict:
        raise NotImplementedError

    def verify_webhook(self, payload: bytes, signature: str) -> dict:
        raise NotImplementedError

    def refund(self, payment_ref: str, amount_usd: float) -> bool:
        raise NotImplementedError


class MockPaymentGateway(PaymentGateway):
    """
    Part 11: Mock gateway for development.
    Swap with StripeGateway, RazorpayGateway, LemonSqueezyGateway in production
    by registering via PAYMENT_PROVIDER env var.
    """
    provider_name = "mock"

    def create_checkout(self, intent: PaymentIntent) -> dict:
        ref = f"mock_{uuid.uuid4().hex[:12]}"
        return {
            "checkout_url": f"/marketplace/checkout/mock/{ref}",
            "reference": ref,
            "expires_at": (datetime.now(timezone.utc)).isoformat(),
        }

    def verify_webhook(self, payload: bytes, signature: str) -> dict:
        return {"event": "payment.completed", "reference": "mock_ref", "amount": 0}

    def refund(self, payment_ref: str, amount_usd: float) -> bool:
        return True


class PaymentRouter:
    """
    Part 11: Routes payment operations to the active provider.
    Provider is configured via PAYMENT_PROVIDER env var.
    Supports: mock | stripe | razorpay | lemonsqueezy | paddle
    """
    _registry: dict[str, type[PaymentGateway]] = {"mock": MockPaymentGateway}

    @classmethod
    def register(cls, name: str, gateway_cls: type[PaymentGateway]) -> None:
        cls._registry[name] = gateway_cls

    @classmethod
    def get(cls, provider: str = "mock") -> PaymentGateway:
        gateway_cls = cls._registry.get(provider, MockPaymentGateway)
        return gateway_cls()

    @classmethod
    def active(cls) -> PaymentGateway:
        import os
        provider = os.getenv("PAYMENT_PROVIDER", "mock")
        return cls.get(provider)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: RATINGS ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RatingSummary:
    avg_rating: float
    review_count: int
    distribution: dict  # {1: n, 2: n, 3: n, 4: n, 5: n}
    verified_pct: float  # % of reviews from verified installs
    sentiment_label: str  # Excellent | Good | Mixed | Poor


def compute_rating_summary(reviews: list[dict]) -> RatingSummary:
    if not reviews:
        return RatingSummary(0.0, 0, {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}, 0.0, "No Reviews")

    distribution = {i: 0 for i in range(1, 6)}
    for r in reviews:
        stars = max(1, min(5, int(r.get("stars", 3))))
        distribution[stars] = distribution.get(stars, 0) + 1

    total = len(reviews)
    avg = sum(r.get("stars", 3) * distribution.get(r.get("stars", 3), 1)
              for r in reviews) / total
    verified = sum(1 for r in reviews if r.get("is_verified_install"))

    if avg >= 4.5: label = "Excellent"
    elif avg >= 4.0: label = "Good"
    elif avg >= 3.0: label = "Mixed"
    else: label = "Poor"

    return RatingSummary(
        avg_rating=round(avg, 2),
        review_count=total,
        distribution=distribution,
        verified_pct=round(verified / total * 100, 1),
        sentiment_label=label,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 15: ANALYTICS ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PublisherDashboard:
    listing_id: str
    listing_name: str
    total_installs: int
    active_installs: int
    churn_rate_pct: float
    total_revenue_usd: float
    avg_revenue_per_install: float
    avg_rating: float
    total_reviews: int
    top_capability: str
    last_30d_requests: int
    last_30d_tokens: int


def build_publisher_dashboard(
    listing: dict,
    analytics_rows: list[dict],
    total_revenue: float,
) -> PublisherDashboard:
    total_installs = listing.get("install_count", 0)
    active = listing.get("active_installs", 0)
    churn = round((1 - active / max(total_installs, 1)) * 100, 1)
    avg_rev = round(total_revenue / max(total_installs, 1), 4)

    last_30d_req = sum(r.get("api_requests", 0) for r in analytics_rows)
    last_30d_tok = sum(r.get("tokens_used", 0) for r in analytics_rows)

    caps = listing.get("capabilities") or []
    top_cap = caps[0] if caps else "—"

    return PublisherDashboard(
        listing_id=listing["id"],
        listing_name=listing["name"],
        total_installs=total_installs,
        active_installs=active,
        churn_rate_pct=churn,
        total_revenue_usd=round(total_revenue, 2),
        avg_revenue_per_install=avg_rev,
        avg_rating=listing.get("avg_rating") or 0.0,
        total_reviews=listing.get("review_count", 0),
        top_capability=top_cap,
        last_30d_requests=last_30d_req,
        last_30d_tokens=last_30d_tok,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 16: ENTERPRISE PRIVATE MARKETPLACE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EnterpriseAccessPolicy:
    org_id: str
    allowed_listing_ids: Optional[list[str]]  # None = allow all private listings for org
    blocked_listing_ids: list[str]
    max_installs_per_listing: Optional[int]
    require_approval: bool


def check_enterprise_access(
    listing: dict,
    user_org_id: Optional[str],
    policy: Optional[EnterpriseAccessPolicy] = None,
) -> tuple[bool, str]:
    """Part 16: Determine if a user in an org can access a listing."""
    is_private = listing.get("is_private", False)
    private_org = listing.get("private_org_id")

    if not is_private:
        return True, "Public listing"

    if not user_org_id:
        return False, "Private listing — requires organization membership"

    if private_org and str(private_org) != str(user_org_id):
        return False, "Private listing — restricted to a different organization"

    if policy:
        if policy.blocked_listing_ids and listing["id"] in policy.blocked_listing_ids:
            return False, "Access blocked by organization policy"
        if policy.allowed_listing_ids is not None and listing["id"] not in policy.allowed_listing_ids:
            return False, "Not in organization's approved listing list"
        if policy.require_approval:
            return False, "Requires organization admin approval"

    return True, "Enterprise access granted"
