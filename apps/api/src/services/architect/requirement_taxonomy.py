"""
Parts 1, 7, 8: Requirement Taxonomy + Domain Blueprints + Requirement Graph

This is the knowledge base for the Requirement Collection Engine.

Architecture:
  RequirementField — a single piece of information we need to collect
  DomainBlueprint  — the complete requirement profile for a domain
  RequirementGraph — dependency relationships between requirements
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# REQUIREMENT FIELD — atomic requirement definition
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RequirementField:
    key: str                        # machine key: "calendar_provider"
    category: str                   # "integrations" | "business" | "workflow" | "security" | "deployment" | "ux"
    display_name: str               # "Calendar Provider"
    question_text: str              # "Which calendar provider will you use?"
    question_type: str              # "single_choice" | "multi_choice" | "free_text" | "yes_no" | "number"
    options: list[str]              # ["google_calendar", "outlook", "cal_com"]
    option_labels: list[str]        # ["Google Calendar", "Microsoft Outlook", "Cal.com"]
    why_asking: str                 # "This determines which OAuth flow and API credentials are needed"
    example_answer: str             # "Google Calendar"
    priority: int                   # 1=critical, 2=important, 3=nice_to_have
    impact_score: float             # 0.0-1.0 — architectural impact
    blocks: list[str]               # req keys blocked until this is answered
    depends_on: list[str]           # req keys that must be answered first
    skip_if: list[tuple[str, str]]  # [(key, value)] — skip if these are already known
    default_value: Optional[str]    # default if optional and skipped
    multi_select: bool = False
    is_critical: bool = False       # must have to generate valid architecture
    triggers: list[str] = field(default_factory=list)  # new req keys revealed by this answer
    placeholder: str = ""


# ═══════════════════════════════════════════════════════════════════════════════
# DOMAIN BLUEPRINT — per-domain requirement profiles
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DomainBlueprint:
    domain: str
    display_name: str
    fields: list[RequirementField]
    common_tools: list[str] = field(default_factory=list)
    common_models: list[str] = field(default_factory=list)
    initial_text_extractors: list[tuple[str, str]] = field(default_factory=list)
    # (pattern, req_key) — regex patterns that extract requirements from initial text


# ─── Shared field library ─────────────────────────────────────────────────────

def _make_yesno(key: str, category: str, name: str, question: str, why: str,
                priority: int = 2, impact: float = 0.5,
                blocks: list[str] = None, depends_on: list[str] = None) -> RequirementField:
    return RequirementField(
        key=key, category=category, display_name=name,
        question_text=question, question_type="yes_no",
        options=["yes", "no"], option_labels=["Yes", "No"],
        why_asking=why, example_answer="Yes",
        priority=priority, impact_score=impact,
        blocks=blocks or [], depends_on=depends_on or [],
        skip_if=[], default_value=None, is_critical=priority == 1,
    )


SHARED_FIELDS: dict[str, RequirementField] = {
    "notification_channels": RequirementField(
        key="notification_channels", category="communication",
        display_name="Notification Channels",
        question_text="How should users receive notifications and reminders?",
        question_type="multi_choice",
        options=["email", "sms", "whatsapp", "push", "slack"],
        option_labels=["Email", "SMS", "WhatsApp", "Push Notifications", "Slack"],
        why_asking="This determines which messaging APIs (SendGrid, Twilio, etc.) are needed and affects cost significantly",
        example_answer="Email and SMS",
        priority=1, impact_score=0.9, multi_select=True, is_critical=True,
        blocks=["notification_provider"], depends_on=[],
        skip_if=[], default_value="email",
    ),
    "payment_required": _make_yesno(
        "payment_required", "workflow", "Online Payments",
        "Do you need to accept online payments?",
        "If yes, we need to configure Stripe or another payment gateway, which affects the billing flow",
        priority=1, impact=0.85, blocks=["payment_provider"],
    ),
    "payment_provider": RequirementField(
        key="payment_provider", category="integrations",
        display_name="Payment Provider",
        question_text="Which payment provider should we integrate?",
        question_type="single_choice",
        options=["stripe", "paypal", "square", "braintree"],
        option_labels=["Stripe", "PayPal", "Square", "Braintree"],
        why_asking="Each provider has different APIs, fees, and supported countries",
        example_answer="Stripe",
        priority=1, impact_score=0.85, is_critical=True,
        blocks=[], depends_on=["payment_required"],
        skip_if=[("payment_required", "no")],
        default_value=None,
    ),
    "auth_method": RequirementField(
        key="auth_method", category="security",
        display_name="Authentication Method",
        question_text="How will users authenticate?",
        question_type="multi_choice",
        options=["email_password", "google_oauth", "phone_otp", "magic_link"],
        option_labels=["Email + Password", "Google Sign-In", "Phone OTP", "Magic Link"],
        why_asking="Authentication method determines security requirements, user experience, and required integrations",
        example_answer="Email + Password and Google Sign-In",
        priority=1, impact_score=0.80, multi_select=True, is_critical=True,
        blocks=["oauth_provider"], depends_on=[],
        skip_if=[], default_value="email_password",
    ),
    "scale_users": RequirementField(
        key="scale_users", category="deployment",
        display_name="Expected Users",
        question_text="Approximately how many active users do you expect?",
        question_type="single_choice",
        options=["<100", "100-1000", "1000-10000", "10000+"],
        option_labels=["<100 (small)", "100-1,000 (medium)", "1,000-10,000 (growing)", "10,000+ (large)"],
        why_asking="Scale affects infrastructure choices, database sizing, and whether we need horizontal scaling",
        example_answer="100-1,000",
        priority=2, impact_score=0.60,
        blocks=[], depends_on=[],
        skip_if=[], default_value="100-1000",
    ),
    "multi_tenant": _make_yesno(
        "multi_tenant", "business", "Multi-Tenant",
        "Will multiple organisations share the same system (multi-tenant)?",
        "Multi-tenancy fundamentally changes the data model, requiring tenant isolation at every layer",
        priority=1, impact=0.90, blocks=["tenant_isolation"],
    ),
    "cloud_provider": RequirementField(
        key="cloud_provider", category="deployment",
        display_name="Cloud Provider",
        question_text="Which cloud provider will you use?",
        question_type="single_choice",
        options=["aws", "gcp", "azure", "self_hosted", "no_preference"],
        option_labels=["AWS", "Google Cloud", "Azure", "Self-hosted", "No preference"],
        why_asking="Cloud provider affects deployment scripts, managed services available, and cost estimates",
        example_answer="AWS",
        priority=3, impact_score=0.40,
        blocks=[], depends_on=[],
        skip_if=[], default_value="no_preference",
    ),
    "existing_tech_stack": RequirementField(
        key="existing_tech_stack", category="business",
        display_name="Existing Technology",
        question_text="Is there an existing technology stack or infrastructure to integrate with?",
        question_type="free_text",
        options=[], option_labels=[],
        why_asking="Existing systems constrain our tool choices and may require specific API adapters",
        example_answer="We use PostgreSQL and have an existing React frontend",
        priority=2, impact_score=0.50,
        blocks=[], depends_on=[],
        skip_if=[], default_value="none",
        placeholder="e.g., PostgreSQL database, existing React frontend",
    ),
}


# ─── Healthcare blueprint ─────────────────────────────────────────────────────

HEALTHCARE_BLUEPRINT = DomainBlueprint(
    domain="healthcare",
    display_name="Healthcare",
    common_tools=["google_calendar", "sendgrid", "twilio", "database", "stripe"],
    common_models=["gpt-4o-mini", "whisper"],
    initial_text_extractors=[
        (r"\bgoogle calendar\b", "calendar_provider=google_calendar"),
        (r"\boutlook\b|\boffice 365\b", "calendar_provider=outlook"),
        (r"\bsms\b|\btext message\b", "notification_channels=sms"),
        (r"\bstripe\b", "payment_provider=stripe"),
        (r"\bsingle clinic\b|\bone clinic\b", "multi_tenant=no"),
        (r"\bmulti.clinic\b|\bmultiple clinic\b", "multi_tenant=yes"),
    ],
    fields=[
        RequirementField(
            key="clinic_type",
            category="business",
            display_name="Clinic Type",
            question_text="Single clinic or multiple clinic locations?",
            question_type="single_choice",
            options=["single", "multi"],
            option_labels=["Single clinic", "Multiple clinics / chain"],
            why_asking="Multi-clinic requires separate calendars, staff management, and location routing logic",
            example_answer="Single clinic",
            priority=1, impact_score=0.95, is_critical=True,
            blocks=["location_management", "staff_management"],
            depends_on=[], skip_if=[], default_value=None,
        ),
        RequirementField(
            key="calendar_provider",
            category="integrations",
            display_name="Calendar Provider",
            question_text="Which calendar system will doctors use?",
            question_type="single_choice",
            options=["google_calendar", "outlook", "cal_com", "custom"],
            option_labels=["Google Calendar", "Microsoft Outlook", "Cal.com (open source)", "Custom / None"],
            why_asking="The calendar provider determines the booking API, OAuth setup, and availability sync mechanism",
            example_answer="Google Calendar",
            priority=1, impact_score=0.90, is_critical=True,
            blocks=["oauth_calendar"],
            depends_on=[], skip_if=[], default_value=None,
        ),
        SHARED_FIELDS["notification_channels"],
        SHARED_FIELDS["payment_required"],
        SHARED_FIELDS["payment_provider"],
        RequirementField(
            key="hipaa_required",
            category="security",
            display_name="HIPAA Compliance",
            question_text="Does this system need to be HIPAA compliant (handling protected health information)?",
            question_type="yes_no",
            options=["yes", "no"],
            option_labels=["Yes, full HIPAA compliance required", "No, not handling PHI"],
            why_asking="HIPAA compliance requires end-to-end encryption, audit logs, BAA agreements with vendors, and specific data handling procedures",
            example_answer="Yes",
            priority=1, impact_score=0.95, is_critical=True,
            blocks=["encryption_standard", "audit_logging"],
            depends_on=[], skip_if=[], default_value=None,
        ),
        RequirementField(
            key="reminder_timing",
            category="workflow",
            display_name="Reminder Timing",
            question_text="When should appointment reminders be sent?",
            question_type="multi_choice",
            options=["24h_before", "2h_before", "30min_before", "on_booking"],
            option_labels=["24 hours before", "2 hours before", "30 minutes before", "Immediately on booking"],
            why_asking="Reminder timing affects the scheduling system architecture and notification queue design",
            example_answer="24 hours before and 2 hours before",
            priority=2, impact_score=0.55, multi_select=True,
            blocks=[], depends_on=["notification_channels"],
            skip_if=[], default_value="24h_before",
        ),
        SHARED_FIELDS["auth_method"],
        SHARED_FIELDS["scale_users"],
    ],
)


# ─── Trading blueprint ────────────────────────────────────────────────────────

TRADING_BLUEPRINT = DomainBlueprint(
    domain="trading",
    display_name="Trading & Finance",
    common_tools=["yfinance", "polygon", "sendgrid", "database"],
    common_models=["gpt-4o", "o1-mini"],
    initial_text_extractors=[
        (r"\bstocks?\b|\bequit", "asset_class=stocks"),
        (r"\bcrypto\b|\bbitcoin\b|\bethereum\b", "asset_class=crypto"),
        (r"\bforex\b|\bcurrenc", "asset_class=forex"),
        (r"\bpaper trading\b|\bsimulat", "trading_mode=paper"),
        (r"\blive trading\b|\breal money\b", "trading_mode=live"),
        (r"\balpaca\b", "broker=alpaca"),
        (r"\binteractive brokers\b|\bibkr\b", "broker=interactive_brokers"),
    ],
    fields=[
        RequirementField(
            key="asset_class",
            category="business",
            display_name="Asset Class",
            question_text="What assets will the agent trade?",
            question_type="multi_choice",
            options=["stocks", "crypto", "forex", "options", "futures"],
            option_labels=["Stocks / Equities", "Cryptocurrency", "Forex / FX", "Options", "Futures"],
            why_asking="Asset class determines which data providers, brokers, and trading APIs are available",
            example_answer="Stocks",
            priority=1, impact_score=0.95, is_critical=True, multi_select=True,
            blocks=["broker", "data_provider"], depends_on=[], skip_if=[], default_value=None,
        ),
        RequirementField(
            key="trading_mode",
            category="workflow",
            display_name="Trading Mode",
            question_text="Paper trading (simulation) or live trading with real money?",
            question_type="single_choice",
            options=["paper", "live", "both"],
            option_labels=["Paper trading only (simulation)", "Live trading with real money", "Both"],
            why_asking="Live trading requires broker API credentials, real-time data, and strict risk controls",
            example_answer="Paper trading first, then live",
            priority=1, impact_score=0.90, is_critical=True,
            blocks=["risk_controls"], depends_on=[], skip_if=[], default_value=None,
        ),
        RequirementField(
            key="strategy_type",
            category="workflow",
            display_name="Strategy Type",
            question_text="What type of trading strategy?",
            question_type="multi_choice",
            options=["technical_analysis", "fundamental_analysis", "sentiment", "mean_reversion", "momentum", "custom"],
            option_labels=["Technical Analysis (indicators)", "Fundamental Analysis", "Sentiment / News", "Mean Reversion", "Momentum", "Custom / ML"],
            why_asking="Strategy type determines which data sources, ML models, and signal generation logic are needed",
            example_answer="Technical Analysis and Sentiment",
            priority=1, impact_score=0.85, multi_select=True,
            blocks=["data_provider", "model_selection"], depends_on=[], skip_if=[], default_value=None,
        ),
        RequirementField(
            key="broker",
            category="integrations",
            display_name="Broker / Exchange",
            question_text="Which broker or exchange will you connect to?",
            question_type="single_choice",
            options=["alpaca", "interactive_brokers", "binance", "coinbase", "td_ameritrade", "none"],
            option_labels=["Alpaca (stocks)", "Interactive Brokers", "Binance (crypto)", "Coinbase", "TD Ameritrade", "No broker yet"],
            why_asking="Each broker has a different API, fee structure, and supported order types",
            example_answer="Alpaca",
            priority=1, impact_score=0.85, is_critical=True,
            blocks=[], depends_on=["asset_class"], skip_if=[], default_value=None,
        ),
        RequirementField(
            key="risk_controls",
            category="security",
            display_name="Risk Controls",
            question_text="What risk controls should be enforced?",
            question_type="multi_choice",
            options=["max_position_size", "daily_loss_limit", "stop_loss", "human_approval_above_threshold"],
            option_labels=["Max position size", "Daily loss limit", "Automatic stop-loss", "Human approval for large trades"],
            why_asking="Risk controls are mandatory for live trading to prevent catastrophic losses",
            example_answer="Daily loss limit and stop-loss",
            priority=1, impact_score=0.95, is_critical=True, multi_select=True,
            blocks=[], depends_on=["trading_mode"],
            skip_if=[("trading_mode", "paper")], default_value="daily_loss_limit",
        ),
        SHARED_FIELDS["notification_channels"],
        SHARED_FIELDS["scale_users"],
    ],
)


# ─── Customer Support blueprint ───────────────────────────────────────────────

CUSTOMER_SUPPORT_BLUEPRINT = DomainBlueprint(
    domain="customer_support",
    display_name="Customer Support",
    common_tools=["zendesk", "sendgrid", "database"],
    common_models=["gpt-4o-mini", "claude-3-5-sonnet"],
    initial_text_extractors=[
        (r"\bzendesk\b", "ticketing_system=zendesk"),
        (r"\bintercom\b", "ticketing_system=intercom"),
        (r"\bchat\b|\blive chat\b", "channels=live_chat"),
        (r"\bemail\b", "channels=email"),
    ],
    fields=[
        RequirementField(
            key="channels",
            category="communication",
            display_name="Support Channels",
            question_text="Which support channels should the agent handle?",
            question_type="multi_choice",
            options=["email", "live_chat", "social_media", "phone", "whatsapp"],
            option_labels=["Email", "Live Chat (website)", "Social Media (Twitter/FB)", "Phone", "WhatsApp"],
            why_asking="Each channel requires different integration (email API vs. chat SDK vs. social API)",
            example_answer="Email and Live Chat",
            priority=1, impact_score=0.90, is_critical=True, multi_select=True,
            blocks=["channel_integrations"], depends_on=[], skip_if=[], default_value="email",
        ),
        RequirementField(
            key="ticketing_system",
            category="integrations",
            display_name="Ticketing System",
            question_text="Is there an existing ticketing system to integrate with?",
            question_type="single_choice",
            options=["zendesk", "freshdesk", "intercom", "jira", "none"],
            option_labels=["Zendesk", "Freshdesk", "Intercom", "Jira Service Desk", "Build new / None"],
            why_asking="Existing ticketing systems have APIs for ticket creation, routing, and status updates",
            example_answer="Zendesk",
            priority=1, impact_score=0.85, is_critical=True,
            blocks=[], depends_on=[], skip_if=[], default_value="none",
        ),
        RequirementField(
            key="escalation_policy",
            category="workflow",
            display_name="Escalation Policy",
            question_text="When should the AI escalate to a human agent?",
            question_type="multi_choice",
            options=["low_confidence", "angry_customer", "complex_issue", "legal_mention", "vip_customer"],
            option_labels=["AI confidence below threshold", "Angry / frustrated customer", "Complex multi-step issue", "Legal / compliance mention", "VIP customer"],
            why_asking="Escalation logic directly impacts customer satisfaction and determines the human handoff architecture",
            example_answer="Low confidence and angry customer",
            priority=1, impact_score=0.80, multi_select=True,
            blocks=[], depends_on=[], skip_if=[], default_value="low_confidence",
        ),
        RequirementField(
            key="knowledge_base",
            category="integrations",
            display_name="Knowledge Base",
            question_text="Where is your product knowledge base stored?",
            question_type="single_choice",
            options=["notion", "confluence", "intercom_articles", "custom_docs", "none"],
            option_labels=["Notion", "Confluence", "Intercom Articles", "Custom / Own website", "No existing KB"],
            why_asking="The knowledge base source determines how we build the RAG retrieval pipeline",
            example_answer="Notion",
            priority=2, impact_score=0.70,
            blocks=[], depends_on=[], skip_if=[], default_value="none",
        ),
        SHARED_FIELDS["multi_tenant"],
        SHARED_FIELDS["scale_users"],
        SHARED_FIELDS["auth_method"],
    ],
)


# ─── Research blueprint ───────────────────────────────────────────────────────

RESEARCH_BLUEPRINT = DomainBlueprint(
    domain="research",
    display_name="Research & Intelligence",
    common_tools=["tavily", "firecrawl", "database", "pypdf"],
    common_models=["claude-3-5-sonnet", "gpt-4o"],
    initial_text_extractors=[
        (r"\bacademic\b|\bscientific\b|\bpapers?\b", "research_type=academic"),
        (r"\bmarket research\b|\bcompetitor\b", "research_type=market"),
        (r"\bsummary\b|\bsummarise\b", "output_format=summary"),
        (r"\breport\b", "output_format=report"),
    ],
    fields=[
        RequirementField(
            key="research_type",
            category="business",
            display_name="Research Type",
            question_text="What type of research will the agent perform?",
            question_type="multi_choice",
            options=["academic", "market", "competitive", "news", "scientific"],
            option_labels=["Academic / Scientific papers", "Market research", "Competitive intelligence", "News monitoring", "Technical / Patent"],
            why_asking="Research type determines data sources (arXiv, Crunchbase, NewsAPI) and retrieval strategy",
            example_answer="Academic and market research",
            priority=1, impact_score=0.90, is_critical=True, multi_select=True,
            blocks=["data_sources"], depends_on=[], skip_if=[], default_value="academic",
        ),
        RequirementField(
            key="output_format",
            category="workflow",
            display_name="Output Format",
            question_text="How should research results be delivered?",
            question_type="multi_choice",
            options=["summary", "report", "structured_data", "citations", "slides"],
            option_labels=["Executive summary", "Full research report", "Structured data / JSON", "Citations list", "Presentation slides"],
            why_asking="Output format determines the document generation pipeline and export integrations needed",
            example_answer="Summary and report",
            priority=2, impact_score=0.65, multi_select=True,
            blocks=[], depends_on=[], skip_if=[], default_value="summary",
        ),
        RequirementField(
            key="update_frequency",
            category="workflow",
            display_name="Update Frequency",
            question_text="Should research be updated automatically on a schedule?",
            question_type="single_choice",
            options=["one_shot", "daily", "weekly", "real_time", "on_demand"],
            option_labels=["One-time only", "Daily updates", "Weekly digest", "Real-time monitoring", "On demand only"],
            why_asking="Scheduled research requires a job queue, storage for historical results, and change detection",
            example_answer="Weekly digest",
            priority=2, impact_score=0.60,
            blocks=["scheduler"], depends_on=[], skip_if=[], default_value="on_demand",
        ),
        SHARED_FIELDS["notification_channels"],
        SHARED_FIELDS["scale_users"],
    ],
)


# ─── DevOps blueprint ─────────────────────────────────────────────────────────

DEVOPS_BLUEPRINT = DomainBlueprint(
    domain="devops",
    display_name="DevOps & Infrastructure",
    common_tools=["github", "prometheus", "docker", "kubernetes"],
    common_models=["gpt-4o-mini", "claude-3-5-sonnet"],
    initial_text_extractors=[
        (r"\bgithub\b", "vcs=github"),
        (r"\bgitlab\b", "vcs=gitlab"),
        (r"\bkubernetes\b|\bk8s\b", "orchestration=kubernetes"),
        (r"\bdocker\b", "containerization=docker"),
        (r"\baws\b", "cloud_provider=aws"),
        (r"\bgcp\b|\bgoogle cloud\b", "cloud_provider=gcp"),
        (r"\bazure\b", "cloud_provider=azure"),
    ],
    fields=[
        RequirementField(
            key="vcs",
            category="integrations",
            display_name="Version Control",
            question_text="Which version control system do you use?",
            question_type="single_choice",
            options=["github", "gitlab", "bitbucket", "azure_devops"],
            option_labels=["GitHub", "GitLab", "Bitbucket", "Azure DevOps"],
            why_asking="VCS determines which webhook events, PR APIs, and CI/CD runners are available",
            example_answer="GitHub",
            priority=1, impact_score=0.90, is_critical=True,
            blocks=["ci_cd_platform"], depends_on=[], skip_if=[], default_value=None,
        ),
        RequirementField(
            key="monitoring_stack",
            category="integrations",
            display_name="Monitoring Stack",
            question_text="What monitoring tools are already in use?",
            question_type="multi_choice",
            options=["prometheus", "datadog", "grafana", "cloudwatch", "newrelic", "none"],
            option_labels=["Prometheus", "Datadog", "Grafana", "AWS CloudWatch", "New Relic", "None yet"],
            why_asking="Existing monitoring tools determine how agent alerts integrate and what metrics are available",
            example_answer="Prometheus and Grafana",
            priority=2, impact_score=0.70, multi_select=True,
            blocks=[], depends_on=[], skip_if=[], default_value="none",
        ),
        SHARED_FIELDS["cloud_provider"],
        SHARED_FIELDS["notification_channels"],
    ],
)


# ─── Generic fallback blueprint ───────────────────────────────────────────────

GENERIC_BLUEPRINT = DomainBlueprint(
    domain="generic",
    display_name="General Automation",
    common_tools=["http", "database", "sendgrid"],
    common_models=["gpt-4o-mini"],
    initial_text_extractors=[],
    fields=[
        RequirementField(
            key="primary_users",
            category="business",
            display_name="Primary Users",
            question_text="Who are the primary users of this system?",
            question_type="free_text",
            options=[], option_labels=[],
            why_asking="User types determine authentication requirements, permissions, and UX patterns",
            example_answer="Internal employees and external customers",
            priority=1, impact_score=0.80, is_critical=True,
            blocks=["auth_method"], depends_on=[], skip_if=[], default_value="end_users",
            placeholder="e.g., customers, admins, employees",
        ),
        RequirementField(
            key="core_workflow",
            category="workflow",
            display_name="Core Workflow",
            question_text="What is the single most important action the system should perform?",
            question_type="free_text",
            options=[], option_labels=[],
            why_asking="The core workflow defines the primary DAG and agent roles",
            example_answer="Schedule and confirm appointments automatically",
            priority=1, impact_score=0.90, is_critical=True,
            blocks=[], depends_on=[], skip_if=[], default_value=None,
            placeholder="e.g., book appointments, process orders, generate reports",
        ),
        SHARED_FIELDS["notification_channels"],
        SHARED_FIELDS["payment_required"],
        SHARED_FIELDS["auth_method"],
        SHARED_FIELDS["scale_users"],
        SHARED_FIELDS["cloud_provider"],
    ],
)


# ─── Blueprint registry ───────────────────────────────────────────────────────

DOMAIN_BLUEPRINT_REGISTRY: dict[str, DomainBlueprint] = {
    "healthcare": HEALTHCARE_BLUEPRINT,
    "trading": TRADING_BLUEPRINT,
    "finance": TRADING_BLUEPRINT,   # similar to trading
    "customer_support": CUSTOMER_SUPPORT_BLUEPRINT,
    "ecommerce": CUSTOMER_SUPPORT_BLUEPRINT,  # similar support needs
    "research": RESEARCH_BLUEPRINT,
    "analytics": RESEARCH_BLUEPRINT,
    "devops": DEVOPS_BLUEPRINT,
    "cybersecurity": DEVOPS_BLUEPRINT,
    "education": GENERIC_BLUEPRINT,
    "legal": GENERIC_BLUEPRINT,
    "hr": GENERIC_BLUEPRINT,
    "marketing": GENERIC_BLUEPRINT,
    "automation": GENERIC_BLUEPRINT,
}


def get_blueprint(domain: str) -> DomainBlueprint:
    return DOMAIN_BLUEPRINT_REGISTRY.get(domain, GENERIC_BLUEPRINT)


# ═══════════════════════════════════════════════════════════════════════════════
# REQUIREMENT GRAPH — dependency relationships
# ═══════════════════════════════════════════════════════════════════════════════

# (from_req, to_req, edge_type, reason)
REQUIREMENT_GRAPH_EDGES: list[tuple[str, str, str, str]] = [
    ("calendar_provider", "oauth_calendar", "requires", "Calendar API access requires OAuth credentials"),
    ("notification_channels", "notification_provider", "requires", "Notification channels need a provider API"),
    ("payment_required", "payment_provider", "implies", "If payments are required, a provider must be chosen"),
    ("payment_provider", "pci_compliance", "requires", "Payment processing requires PCI DSS compliance"),
    ("trading_mode", "risk_controls", "requires", "Live trading mandates risk controls"),
    ("asset_class", "broker", "requires", "Trading assets requires a broker connection"),
    ("hipaa_required", "encryption_standard", "requires", "HIPAA mandates end-to-end encryption"),
    ("hipaa_required", "audit_logging", "requires", "HIPAA mandates audit logging of PHI access"),
    ("multi_tenant", "tenant_isolation", "requires", "Multi-tenancy requires data isolation at every layer"),
    ("vcs", "ci_cd_platform", "implies", "VCS choice affects available CI/CD options"),
    ("knowledge_base", "rag_pipeline", "implies", "A knowledge base needs a RAG retrieval pipeline"),
    ("scale_users", "infrastructure_tier", "implies", "User scale determines infrastructure sizing"),
    ("auth_method", "oauth_provider", "conditional", "If Google OAuth selected, OAuth provider config needed"),
    ("ticketing_system", "webhook_setup", "requires", "Ticketing system integration needs webhook configuration"),
]


def get_downstream_requirements(req_key: str) -> list[tuple[str, str, str]]:
    """Return all requirements downstream of req_key."""
    return [(to, edge_type, reason) for (frm, to, edge_type, reason) in REQUIREMENT_GRAPH_EDGES if frm == req_key]


def get_blocking_requirements(req_key: str) -> list[tuple[str, str, str]]:
    """Return requirements that block req_key from being answered."""
    return [(frm, edge_type, reason) for (frm, to, edge_type, reason) in REQUIREMENT_GRAPH_EDGES if to == req_key]


# ─── Initial text extraction ──────────────────────────────────────────────────

def extract_facts_from_text(text: str, domain: str) -> dict[str, str]:
    """
    Extract requirement values directly from the initial requirement text.
    Returns {req_key: value} dict.
    This prevents us from asking about things already mentioned.
    """
    text_lower = text.lower()
    facts: dict[str, str] = {}

    blueprint = get_blueprint(domain)
    for pattern, kv in blueprint.initial_text_extractors:
        if re.search(pattern, text_lower):
            key, value = kv.split("=", 1)
            facts[key] = value

    # Universal extractors
    universal = [
        (r"\bstripe\b", "payment_provider=stripe"),
        (r"\bpaypal\b", "payment_provider=paypal"),
        (r"\btwilio\b", "notification_channels=sms"),
        (r"\bsendgrid\b|\bemail\b", "notification_channels=email"),
        (r"\bwhatsapp\b", "notification_channels=whatsapp"),
        (r"\bgoogle auth\b|\bgoogle sign.in\b", "auth_method=google_oauth"),
        (r"\baws\b|\bamazon web\b", "cloud_provider=aws"),
        (r"\bgcp\b|\bgoogle cloud\b", "cloud_provider=gcp"),
        (r"\bazure\b", "cloud_provider=azure"),
        (r"\bno payment\b|\bfree\b|\bno charge\b", "payment_required=no"),
        (r"\bpay\b|\bpayment\b|\bbill\b|\bcharge\b", "payment_required=yes"),
        (r"\bsingle\b.*\buser\b|\bone user\b|\bpersonal\b", "multi_tenant=no"),
    ]
    for pattern, kv in universal:
        if re.search(pattern, text_lower):
            key, value = kv.split("=", 1)
            if key not in facts:
                facts[key] = value

    return facts
