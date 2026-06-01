"""
Agent Architect Registries — the authoritative knowledge base.

All recommendations derive from these registries.
No hallucination. No free-form guessing.

Rule: every output from the Architect Engine must be traceable
to a specific entry in one of these registries.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# DOMAIN TAXONOMY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DomainEntry:
    name: str
    display_name: str
    keywords: list[str]
    phrases: list[str]          # multi-word signals
    sub_domains: list[str] = field(default_factory=list)
    default_capabilities: list[str] = field(default_factory=list)
    confidence_base: float = 0.7


DOMAIN_REGISTRY: dict[str, DomainEntry] = {
    "healthcare": DomainEntry(
        name="healthcare", display_name="Healthcare & Medical",
        keywords=["doctor", "patient", "medical", "clinic", "hospital", "health", "diagnosis",
                  "prescription", "therapy", "appointment", "nurse", "pharmacist", "ehr",
                  "telemedicine", "radiology", "pathology", "surgery", "insurance", "billing"],
        phrases=["book appointment", "doctor scheduling", "patient records", "medical history",
                 "health monitoring", "clinical workflow", "lab results", "drug interaction"],
        sub_domains=["telemedicine", "mental_health", "dental", "pharmacy", "clinical_trials"],
        default_capabilities=["scheduling", "patient_management", "notifications", "document_processing"],
        confidence_base=0.85,
    ),
    "trading": DomainEntry(
        name="trading", display_name="Trading & Finance",
        keywords=["stock", "trade", "trading", "market", "portfolio", "forex", "crypto",
                  "equity", "option", "futures", "alpha", "beta", "hedge", "arbitrage",
                  "backtesting", "signal", "strategy", "exchange", "order", "bid", "ask"],
        phrases=["stock market", "trading bot", "market analysis", "technical analysis",
                 "portfolio management", "risk management", "algo trading", "sentiment analysis"],
        sub_domains=["crypto_trading", "forex", "options", "quantitative", "hft"],
        default_capabilities=["market_analysis", "signal_generation", "risk_management", "forecasting"],
        confidence_base=0.88,
    ),
    "finance": DomainEntry(
        name="finance", display_name="Finance & Accounting",
        keywords=["finance", "accounting", "invoice", "payment", "payroll", "tax", "audit",
                  "budget", "expense", "revenue", "profit", "loss", "balance", "ledger",
                  "reconciliation", "treasury", "cashflow", "roi"],
        phrases=["financial reporting", "accounts payable", "accounts receivable", "tax filing",
                 "budget planning", "expense management"],
        sub_domains=["accounting", "tax", "payroll", "insurance"],
        default_capabilities=["data_analysis", "document_processing", "reporting", "notifications"],
        confidence_base=0.82,
    ),
    "research": DomainEntry(
        name="research", display_name="Research & Intelligence",
        keywords=["research", "analysis", "study", "literature", "paper", "academic",
                  "survey", "data", "findings", "report", "investigation", "insight",
                  "knowledge", "discovery", "hypothesis"],
        phrases=["research assistant", "literature review", "data collection", "market research",
                 "competitive intelligence", "knowledge base"],
        sub_domains=["academic", "market_research", "competitive_intel", "scientific"],
        default_capabilities=["web_search", "information_retrieval", "summarization", "citation_generation"],
        confidence_base=0.80,
    ),
    "ecommerce": DomainEntry(
        name="ecommerce", display_name="E-Commerce & Retail",
        keywords=["ecommerce", "shop", "store", "product", "cart", "checkout", "order",
                  "inventory", "catalog", "price", "discount", "customer", "shipping",
                  "fulfillment", "returns", "review", "recommendation"],
        phrases=["online store", "product recommendation", "order management", "inventory tracking",
                 "shopping cart", "customer service"],
        sub_domains=["retail", "marketplace", "dropshipping", "subscription"],
        default_capabilities=["customer_support", "data_analysis", "notifications", "web_search"],
        confidence_base=0.82,
    ),
    "marketing": DomainEntry(
        name="marketing", display_name="Marketing & Growth",
        keywords=["marketing", "campaign", "email", "social", "seo", "content", "lead",
                  "funnel", "conversion", "analytics", "engagement", "brand", "ad",
                  "influencer", "copywriting", "newsletter"],
        phrases=["marketing campaign", "email marketing", "social media", "content generation",
                 "lead generation", "seo optimization", "growth hacking"],
        sub_domains=["seo", "email_marketing", "social_media", "content_marketing", "paid_ads"],
        default_capabilities=["content_generation", "seo_optimization", "data_analysis", "email_processing"],
        confidence_base=0.80,
    ),
    "customer_support": DomainEntry(
        name="customer_support", display_name="Customer Support",
        keywords=["support", "helpdesk", "ticket", "customer", "issue", "complaint", "faq",
                  "chat", "bot", "service", "resolution", "escalation", "agent", "response"],
        phrases=["customer service", "help desk", "support ticket", "live chat", "chatbot",
                 "customer success"],
        sub_domains=["chatbot", "ticket_management", "voice_support"],
        default_capabilities=["customer_support", "knowledge_retrieval", "notifications", "scheduling"],
        confidence_base=0.85,
    ),
    "coding": DomainEntry(
        name="coding", display_name="Software Engineering",
        keywords=["code", "programming", "developer", "software", "api", "backend", "frontend",
                  "database", "test", "debug", "refactor", "deploy", "ci", "cd", "git",
                  "review", "architecture"],
        phrases=["code generation", "code review", "software development", "bug fixing",
                 "test generation", "api development"],
        sub_domains=["frontend", "backend", "devops", "mobile", "data_engineering"],
        default_capabilities=["code_generation", "code_review", "testing", "debugging"],
        confidence_base=0.85,
    ),
    "automation": DomainEntry(
        name="automation", display_name="Business Automation",
        keywords=["automate", "automation", "workflow", "process", "trigger", "schedule",
                  "pipeline", "integration", "scrape", "extract", "transform", "load"],
        phrases=["business automation", "workflow automation", "data pipeline", "process automation",
                 "robotic process automation", "rpa"],
        sub_domains=["rpa", "data_pipeline", "integration", "scheduled_tasks"],
        default_capabilities=["workflow_automation", "data_analysis", "email_processing", "web_search"],
        confidence_base=0.78,
    ),
    "devops": DomainEntry(
        name="devops", display_name="DevOps & Infrastructure",
        keywords=["devops", "deploy", "kubernetes", "docker", "ci", "cd", "pipeline",
                  "monitor", "alert", "infrastructure", "terraform", "ansible", "cloud",
                  "scaling", "reliability", "sre"],
        phrases=["ci/cd pipeline", "infrastructure as code", "container orchestration",
                 "deployment automation", "site reliability"],
        sub_domains=["ci_cd", "kubernetes", "cloud_infra", "monitoring"],
        default_capabilities=["monitoring", "deployment", "ci_cd", "code_review"],
        confidence_base=0.85,
    ),
    "cybersecurity": DomainEntry(
        name="cybersecurity", display_name="Cybersecurity",
        keywords=["security", "threat", "vulnerability", "pentest", "siem", "soc", "malware",
                  "exploit", "firewall", "intrusion", "audit", "compliance", "cve", "patch"],
        phrases=["threat detection", "security audit", "vulnerability scanning", "penetration testing",
                 "security monitoring"],
        sub_domains=["threat_intel", "compliance", "soc", "appsec"],
        default_capabilities=["security_scanning", "monitoring", "data_analysis", "reporting"],
        confidence_base=0.88,
    ),
    "education": DomainEntry(
        name="education", display_name="Education & Training",
        keywords=["education", "learning", "teaching", "course", "student", "teacher",
                  "quiz", "exam", "tutoring", "curriculum", "lesson", "school", "university",
                  "assessment", "grade"],
        phrases=["online learning", "personalized tutoring", "course generation", "student assessment",
                 "adaptive learning"],
        sub_domains=["k12", "higher_ed", "corporate_training", "language_learning"],
        default_capabilities=["content_generation", "question_answering", "scheduling", "data_analysis"],
        confidence_base=0.80,
    ),
    "legal": DomainEntry(
        name="legal", display_name="Legal & Compliance",
        keywords=["legal", "law", "contract", "compliance", "regulation", "litigation",
                  "attorney", "counsel", "brief", "clause", "liability", "ip", "patent",
                  "trademark", "due_diligence"],
        phrases=["contract review", "legal research", "compliance monitoring", "document drafting",
                 "due diligence"],
        sub_domains=["contracts", "compliance", "litigation", "ip_law"],
        default_capabilities=["document_processing", "information_retrieval", "summarization", "data_analysis"],
        confidence_base=0.85,
    ),
    "hr": DomainEntry(
        name="hr", display_name="Human Resources",
        keywords=["hr", "hiring", "recruitment", "employee", "onboarding", "payroll",
                  "performance", "training", "leave", "benefits", "interview", "resume",
                  "talent", "workforce"],
        phrases=["talent acquisition", "employee onboarding", "performance review", "job posting",
                 "resume screening"],
        sub_domains=["recruitment", "onboarding", "performance_management", "l_and_d"],
        default_capabilities=["scheduling", "document_processing", "data_analysis", "notifications"],
        confidence_base=0.82,
    ),
    "analytics": DomainEntry(
        name="analytics", display_name="Data Analytics & BI",
        keywords=["analytics", "dashboard", "kpi", "metric", "report", "insight", "data",
                  "bi", "visualization", "trend", "forecast", "anomaly", "etl"],
        phrases=["business intelligence", "data analytics", "reporting dashboard", "kpi monitoring",
                 "predictive analytics"],
        sub_domains=["bi", "predictive", "real_time", "data_viz"],
        default_capabilities=["data_analysis", "data_visualization", "reporting", "forecasting"],
        confidence_base=0.80,
    ),
    "voice": DomainEntry(
        name="voice", display_name="Voice & Conversational AI",
        keywords=["voice", "speech", "audio", "call", "conversation", "ivr", "transcribe",
                  "speak", "narrator", "podcast", "telephony"],
        phrases=["voice assistant", "call center", "speech recognition", "text to speech",
                 "voice bot", "conversational ai"],
        sub_domains=["call_center", "voice_assistant", "podcast", "accessibility"],
        default_capabilities=["speech_to_text", "text_to_speech", "customer_support", "scheduling"],
        confidence_base=0.88,
    ),
}


# ═══════════════════════════════════════════════════════════════════════════════
# CAPABILITY REGISTRY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CapabilityEntry:
    name: str
    display_name: str
    category: str               # perception | reasoning | action | memory | communication
    description: str
    required_tools: list[str] = field(default_factory=list)
    optional_tools: list[str] = field(default_factory=list)
    required_memory: list[str] = field(default_factory=list)
    recommended_models: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    complexity: str = "medium"  # low | medium | high
    cost_tier: str = "medium"   # low | medium | high | very_high


CAPABILITY_REGISTRY: dict[str, CapabilityEntry] = {
    "scheduling": CapabilityEntry(
        name="scheduling", display_name="Scheduling", category="action",
        description="Book, manage, and update time-based appointments and events",
        required_tools=["calendar_api"],
        optional_tools=["google_calendar", "outlook_calendar", "cal_com"],
        required_memory=["workspace_memory"],
        recommended_models=["gpt-4o-mini", "gemma3:4b"],
        complexity="medium", cost_tier="low",
    ),
    "patient_management": CapabilityEntry(
        name="patient_management", display_name="Patient Management", category="action",
        description="CRUD operations on patient records, history, and demographics",
        required_tools=["database"],
        required_memory=["workspace_memory", "document_memory"],
        recommended_models=["gpt-4o-mini"],
        complexity="high", cost_tier="medium",
    ),
    "web_search": CapabilityEntry(
        name="web_search", display_name="Web Search", category="perception",
        description="Search the web and retrieve real-time information",
        required_tools=["tavily", "serper"],
        optional_tools=["exa", "brave_search"],
        recommended_models=["gpt-4o-mini", "gemma3:4b"],
        complexity="low", cost_tier="low",
    ),
    "information_retrieval": CapabilityEntry(
        name="information_retrieval", display_name="Information Retrieval", category="perception",
        description="Retrieve and fetch documents, web pages, and structured data",
        required_tools=["http", "browser"],
        optional_tools=["firecrawl", "jina"],
        required_memory=["workspace_memory"],
        recommended_models=["gpt-4o-mini"],
        complexity="medium", cost_tier="low",
    ),
    "summarization": CapabilityEntry(
        name="summarization", display_name="Summarization", category="reasoning",
        description="Condense long content into structured summaries",
        recommended_models=["claude-3-5-sonnet", "gpt-4o-mini"],
        complexity="low", cost_tier="low",
    ),
    "market_analysis": CapabilityEntry(
        name="market_analysis", display_name="Market Analysis", category="reasoning",
        description="Analyze market data, trends, and indicators",
        required_tools=["yfinance", "polygon"],
        optional_tools=["alpha_vantage", "bloomberg"],
        required_memory=["workspace_memory"],
        recommended_models=["gpt-4o", "claude-3-5-sonnet"],
        depends_on=["data_analysis"],
        complexity="high", cost_tier="high",
    ),
    "signal_generation": CapabilityEntry(
        name="signal_generation", display_name="Trading Signal Generation", category="reasoning",
        description="Generate buy/sell/hold signals from market data",
        required_tools=["yfinance"],
        required_memory=["workspace_memory"],
        recommended_models=["gpt-4o", "o1-mini"],
        depends_on=["market_analysis", "risk_management"],
        complexity="high", cost_tier="high",
    ),
    "risk_management": CapabilityEntry(
        name="risk_management", display_name="Risk Management", category="reasoning",
        description="Assess and manage financial and operational risk",
        recommended_models=["gpt-4o-mini", "o1-mini"],
        complexity="high", cost_tier="medium",
    ),
    "forecasting": CapabilityEntry(
        name="forecasting", display_name="Forecasting & Prediction", category="reasoning",
        description="Time-series forecasting, trend prediction, and projections",
        recommended_models=["gpt-4o", "claude-3-5-sonnet"],
        depends_on=["data_analysis"],
        complexity="high", cost_tier="high",
    ),
    "data_analysis": CapabilityEntry(
        name="data_analysis", display_name="Data Analysis", category="reasoning",
        description="Analyze structured and unstructured data for insights",
        required_tools=["database"],
        optional_tools=["python_repl"],
        recommended_models=["gpt-4o-mini", "claude-3-5-sonnet"],
        complexity="medium", cost_tier="medium",
    ),
    "data_visualization": CapabilityEntry(
        name="data_visualization", display_name="Data Visualization", category="action",
        description="Generate charts, graphs, and visual representations of data",
        depends_on=["data_analysis"],
        recommended_models=["gpt-4o-mini"],
        complexity="medium", cost_tier="low",
    ),
    "code_generation": CapabilityEntry(
        name="code_generation", display_name="Code Generation", category="action",
        description="Generate, complete, and scaffold code",
        recommended_models=["claude-3-5-sonnet", "gpt-4o", "deepseek-v2"],
        complexity="high", cost_tier="high",
    ),
    "code_review": CapabilityEntry(
        name="code_review", display_name="Code Review", category="reasoning",
        description="Review code for quality, bugs, and security",
        recommended_models=["claude-3-5-sonnet", "gpt-4o"],
        complexity="high", cost_tier="high",
    ),
    "testing": CapabilityEntry(
        name="testing", display_name="Automated Testing", category="action",
        description="Generate and run tests, coverage analysis",
        recommended_models=["gpt-4o-mini", "claude-3-5-sonnet"],
        depends_on=["code_generation"],
        complexity="medium", cost_tier="medium",
    ),
    "debugging": CapabilityEntry(
        name="debugging", display_name="Debugging", category="reasoning",
        description="Identify and fix bugs in code",
        recommended_models=["claude-3-5-sonnet", "gpt-4o"],
        complexity="high", cost_tier="high",
    ),
    "monitoring": CapabilityEntry(
        name="monitoring", display_name="System Monitoring", category="perception",
        description="Monitor systems, metrics, and alert on anomalies",
        required_tools=["datadog", "prometheus"],
        optional_tools=["grafana", "sentry"],
        recommended_models=["gpt-4o-mini"],
        complexity="medium", cost_tier="medium",
    ),
    "deployment": CapabilityEntry(
        name="deployment", display_name="Deployment Management", category="action",
        description="Deploy, rollback, and manage software releases",
        required_tools=["docker", "kubernetes"],
        recommended_models=["gpt-4o-mini"],
        depends_on=["monitoring"],
        complexity="high", cost_tier="medium",
    ),
    "notifications": CapabilityEntry(
        name="notifications", display_name="Notifications", category="communication",
        description="Send emails, SMS, push notifications, and alerts",
        required_tools=["sendgrid", "twilio"],
        optional_tools=["slack", "firebase_push"],
        recommended_models=["gpt-4o-mini"],
        complexity="low", cost_tier="low",
    ),
    "email_processing": CapabilityEntry(
        name="email_processing", display_name="Email Processing", category="communication",
        description="Read, compose, and manage emails",
        required_tools=["sendgrid", "gmail"],
        optional_tools=["outlook"],
        recommended_models=["gpt-4o-mini"],
        complexity="medium", cost_tier="low",
    ),
    "customer_support": CapabilityEntry(
        name="customer_support", display_name="Customer Support", category="communication",
        description="Handle customer inquiries, complaints, and support tickets",
        required_tools=["zendesk"],
        optional_tools=["intercom", "freshdesk"],
        required_memory=["workspace_memory", "conversation_memory"],
        recommended_models=["gpt-4o-mini", "claude-3-5-sonnet"],
        complexity="medium", cost_tier="medium",
    ),
    "document_processing": CapabilityEntry(
        name="document_processing", display_name="Document Processing", category="perception",
        description="Parse, extract, and process documents (PDF, DOCX, etc.)",
        required_tools=["pypdf", "unstructured"],
        required_memory=["document_memory"],
        recommended_models=["claude-3-5-sonnet", "gpt-4o"],
        complexity="medium", cost_tier="medium",
    ),
    "content_generation": CapabilityEntry(
        name="content_generation", display_name="Content Generation", category="action",
        description="Write blog posts, marketing copy, social media content",
        recommended_models=["gpt-4o", "claude-3-5-sonnet"],
        complexity="medium", cost_tier="medium",
    ),
    "seo_optimization": CapabilityEntry(
        name="seo_optimization", display_name="SEO Optimization", category="action",
        description="Keyword research, meta optimization, content SEO",
        required_tools=["serper", "semrush"],
        depends_on=["web_search"],
        recommended_models=["gpt-4o-mini"],
        complexity="medium", cost_tier="medium",
    ),
    "speech_to_text": CapabilityEntry(
        name="speech_to_text", display_name="Speech to Text", category="perception",
        description="Transcribe audio and speech to text",
        required_tools=["whisper", "deepgram"],
        recommended_models=["whisper"],
        complexity="medium", cost_tier="medium",
    ),
    "text_to_speech": CapabilityEntry(
        name="text_to_speech", display_name="Text to Speech", category="action",
        description="Synthesize speech from text",
        required_tools=["elevenlabs", "azure_tts"],
        complexity="low", cost_tier="medium",
    ),
    "security_scanning": CapabilityEntry(
        name="security_scanning", display_name="Security Scanning", category="perception",
        description="Scan code, systems, and configs for vulnerabilities",
        required_tools=["bandit", "semgrep"],
        recommended_models=["gpt-4o-mini"],
        complexity="high", cost_tier="medium",
    ),
    "citation_generation": CapabilityEntry(
        name="citation_generation", display_name="Citation Generation", category="action",
        description="Generate academic and professional citations",
        depends_on=["information_retrieval"],
        recommended_models=["gpt-4o-mini"],
        complexity="low", cost_tier="low",
    ),
    "question_answering": CapabilityEntry(
        name="question_answering", display_name="Question Answering", category="reasoning",
        description="Answer questions grounded in provided context",
        required_memory=["workspace_memory"],
        recommended_models=["gpt-4o-mini", "claude-3-haiku"],
        complexity="low", cost_tier="low",
    ),
    "reporting": CapabilityEntry(
        name="reporting", display_name="Report Generation", category="action",
        description="Generate structured reports from data",
        depends_on=["data_analysis"],
        recommended_models=["gpt-4o-mini", "claude-3-5-sonnet"],
        complexity="medium", cost_tier="medium",
    ),
    "knowledge_retrieval": CapabilityEntry(
        name="knowledge_retrieval", display_name="Knowledge Base Retrieval", category="perception",
        description="Query structured knowledge bases and FAQs",
        required_memory=["workspace_memory", "graph_memory"],
        recommended_models=["gpt-4o-mini"],
        complexity="medium", cost_tier="low",
    ),
}


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL REGISTRY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ToolEntry:
    id: str
    name: str
    category: str
    description: str
    capabilities: list[str]
    cost_tier: str              # free | low | medium | high | enterprise
    reliability_score: float   # 0-1
    security_score: float      # 0-1
    setup_complexity: str      # trivial | easy | medium | complex
    requires_api_key: bool = True
    open_source: bool = False
    local_option: bool = False


TOOL_REGISTRY: dict[str, ToolEntry] = {
    "tavily": ToolEntry(id="tavily", name="Tavily Search", category="search",
        description="AI-optimised web search API", capabilities=["web_search"],
        cost_tier="low", reliability_score=0.95, security_score=0.85, setup_complexity="trivial"),
    "serper": ToolEntry(id="serper", name="Serper (Google Search)", category="search",
        description="Google Search API", capabilities=["web_search", "seo_optimization"],
        cost_tier="low", reliability_score=0.92, security_score=0.85, setup_complexity="trivial"),
    "exa": ToolEntry(id="exa", name="Exa Neural Search", category="search",
        description="Neural web search", capabilities=["web_search", "information_retrieval"],
        cost_tier="medium", reliability_score=0.88, security_score=0.85, setup_complexity="trivial"),
    "google_calendar": ToolEntry(id="google_calendar", name="Google Calendar", category="calendar",
        description="Google Calendar API", capabilities=["scheduling"],
        cost_tier="free", reliability_score=0.98, security_score=0.95, setup_complexity="easy"),
    "outlook_calendar": ToolEntry(id="outlook_calendar", name="Microsoft Outlook Calendar", category="calendar",
        description="Microsoft 365 Calendar API", capabilities=["scheduling"],
        cost_tier="medium", reliability_score=0.97, security_score=0.97, setup_complexity="medium"),
    "cal_com": ToolEntry(id="cal_com", name="Cal.com", category="calendar",
        description="Open-source scheduling", capabilities=["scheduling"],
        cost_tier="low", reliability_score=0.90, security_score=0.88, setup_complexity="easy",
        open_source=True),
    "twilio": ToolEntry(id="twilio", name="Twilio", category="communication",
        description="SMS, voice, and messaging", capabilities=["notifications", "speech_to_text", "text_to_speech"],
        cost_tier="medium", reliability_score=0.99, security_score=0.95, setup_complexity="easy"),
    "sendgrid": ToolEntry(id="sendgrid", name="SendGrid", category="communication",
        description="Email delivery platform", capabilities=["notifications", "email_processing"],
        cost_tier="low", reliability_score=0.98, security_score=0.92, setup_complexity="trivial"),
    "gmail": ToolEntry(id="gmail", name="Gmail API", category="communication",
        description="Gmail read/write/send", capabilities=["email_processing"],
        cost_tier="free", reliability_score=0.97, security_score=0.95, setup_complexity="medium"),
    "slack": ToolEntry(id="slack", name="Slack", category="communication",
        description="Team messaging and notifications", capabilities=["notifications", "customer_support"],
        cost_tier="low", reliability_score=0.97, security_score=0.93, setup_complexity="trivial"),
    "whisper": ToolEntry(id="whisper", name="OpenAI Whisper", category="speech",
        description="Speech recognition", capabilities=["speech_to_text"],
        cost_tier="low", reliability_score=0.95, security_score=0.90, setup_complexity="easy",
        open_source=True, local_option=True),
    "deepgram": ToolEntry(id="deepgram", name="Deepgram", category="speech",
        description="Real-time speech recognition", capabilities=["speech_to_text"],
        cost_tier="medium", reliability_score=0.97, security_score=0.92, setup_complexity="easy"),
    "elevenlabs": ToolEntry(id="elevenlabs", name="ElevenLabs", category="speech",
        description="AI voice synthesis", capabilities=["text_to_speech"],
        cost_tier="medium", reliability_score=0.95, security_score=0.88, setup_complexity="trivial"),
    "yfinance": ToolEntry(id="yfinance", name="yfinance", category="finance",
        description="Yahoo Finance market data", capabilities=["market_analysis", "forecasting"],
        cost_tier="free", reliability_score=0.82, security_score=0.80, setup_complexity="trivial",
        requires_api_key=False, open_source=True),
    "polygon": ToolEntry(id="polygon", name="Polygon.io", category="finance",
        description="Real-time market data", capabilities=["market_analysis", "signal_generation"],
        cost_tier="medium", reliability_score=0.96, security_score=0.92, setup_complexity="easy"),
    "alpha_vantage": ToolEntry(id="alpha_vantage", name="Alpha Vantage", category="finance",
        description="Stock and forex data", capabilities=["market_analysis", "forecasting"],
        cost_tier="low", reliability_score=0.88, security_score=0.85, setup_complexity="trivial"),
    "github": ToolEntry(id="github", name="GitHub API", category="development",
        description="Code repositories, PRs, issues", capabilities=["code_review", "deployment", "code_generation"],
        cost_tier="low", reliability_score=0.99, security_score=0.95, setup_complexity="easy"),
    "database": ToolEntry(id="database", name="SQL Database", category="storage",
        description="Relational database (PostgreSQL/SQLite)", capabilities=["data_analysis", "patient_management"],
        cost_tier="low", reliability_score=0.99, security_score=0.90, setup_complexity="medium",
        requires_api_key=False),
    "datadog": ToolEntry(id="datadog", name="Datadog", category="observability",
        description="Infrastructure monitoring", capabilities=["monitoring"],
        cost_tier="high", reliability_score=0.99, security_score=0.97, setup_complexity="medium"),
    "prometheus": ToolEntry(id="prometheus", name="Prometheus", category="observability",
        description="Open-source metrics", capabilities=["monitoring"],
        cost_tier="free", reliability_score=0.96, security_score=0.88, setup_complexity="complex",
        requires_api_key=False, open_source=True),
    "docker": ToolEntry(id="docker", name="Docker", category="infrastructure",
        description="Container runtime", capabilities=["deployment"],
        cost_tier="free", reliability_score=0.97, security_score=0.88, setup_complexity="medium",
        requires_api_key=False, open_source=True),
    "kubernetes": ToolEntry(id="kubernetes", name="Kubernetes", category="infrastructure",
        description="Container orchestration", capabilities=["deployment", "monitoring"],
        cost_tier="free", reliability_score=0.98, security_score=0.92, setup_complexity="complex",
        requires_api_key=False, open_source=True),
    "bandit": ToolEntry(id="bandit", name="Bandit", category="security",
        description="Python security scanner", capabilities=["security_scanning"],
        cost_tier="free", reliability_score=0.90, security_score=0.95, setup_complexity="trivial",
        requires_api_key=False, open_source=True),
    "semgrep": ToolEntry(id="semgrep", name="Semgrep", category="security",
        description="Static analysis", capabilities=["security_scanning", "code_review"],
        cost_tier="low", reliability_score=0.92, security_score=0.96, setup_complexity="easy",
        open_source=True),
    "zendesk": ToolEntry(id="zendesk", name="Zendesk", category="crm",
        description="Customer support platform", capabilities=["customer_support"],
        cost_tier="high", reliability_score=0.97, security_score=0.93, setup_complexity="medium"),
    "http": ToolEntry(id="http", name="HTTP Client", category="utility",
        description="Generic HTTP API calls", capabilities=["information_retrieval", "web_search"],
        cost_tier="free", reliability_score=0.95, security_score=0.80, setup_complexity="trivial",
        requires_api_key=False, open_source=True),
    "firecrawl": ToolEntry(id="firecrawl", name="Firecrawl", category="scraping",
        description="Web scraping and crawling", capabilities=["information_retrieval"],
        cost_tier="low", reliability_score=0.90, security_score=0.82, setup_complexity="easy"),
    "pypdf": ToolEntry(id="pypdf", name="PyPDF", category="document",
        description="PDF parsing and extraction", capabilities=["document_processing"],
        cost_tier="free", reliability_score=0.92, security_score=0.88, setup_complexity="trivial",
        requires_api_key=False, open_source=True),
    "unstructured": ToolEntry(id="unstructured", name="Unstructured.io", category="document",
        description="Multi-format document parsing", capabilities=["document_processing"],
        cost_tier="low", reliability_score=0.90, security_score=0.85, setup_complexity="easy",
        open_source=True),
}


# ═══════════════════════════════════════════════════════════════════════════════
# MEMORY REGISTRY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MemoryEntry:
    name: str
    display_name: str
    memory_type: str            # workspace | semantic | episodic | decision | artifact | graph
    description: str
    best_for: list[str]
    retrieval_strategy: str     # exact | semantic | graph | temporal | hybrid
    storage_backend: str        # postgres | redis | qdrant | neo4j
    sizing_factor: float        # relative size per agent (1.0 = baseline)
    latency_tier: str           # realtime | fast | batch


MEMORY_REGISTRY: dict[str, MemoryEntry] = {
    "workspace_memory": MemoryEntry(
        name="workspace_memory", display_name="Workspace Memory",
        memory_type="workspace", description="Shared tasks, decisions, goals for agent team",
        best_for=["multi_agent", "task_tracking", "coordination"],
        retrieval_strategy="exact", storage_backend="postgres", sizing_factor=1.0, latency_tier="fast"),
    "conversation_memory": MemoryEntry(
        name="conversation_memory", display_name="Conversation Memory",
        memory_type="episodic", description="History of agent-user interactions",
        best_for=["chatbot", "support", "personalization"],
        retrieval_strategy="temporal", storage_backend="redis", sizing_factor=0.5, latency_tier="realtime"),
    "document_memory": MemoryEntry(
        name="document_memory", display_name="Document Store",
        memory_type="artifact", description="Stored documents, reports, files",
        best_for=["research", "legal", "healthcare", "rag"],
        retrieval_strategy="semantic", storage_backend="qdrant", sizing_factor=10.0, latency_tier="fast"),
    "semantic_memory": MemoryEntry(
        name="semantic_memory", display_name="Semantic / Vector Memory",
        memory_type="semantic", description="Embeddings for semantic similarity retrieval",
        best_for=["rag", "knowledge_base", "recommendation"],
        retrieval_strategy="semantic", storage_backend="qdrant", sizing_factor=5.0, latency_tier="fast"),
    "graph_memory": MemoryEntry(
        name="graph_memory", display_name="Knowledge Graph Memory",
        memory_type="graph", description="Entity-relationship graph for connected knowledge",
        best_for=["research", "knowledge_management", "reasoning"],
        retrieval_strategy="graph", storage_backend="postgres", sizing_factor=3.0, latency_tier="fast"),
    "decision_memory": MemoryEntry(
        name="decision_memory", display_name="Decision Memory",
        memory_type="decision", description="Records of decisions with reasoning and outcomes",
        best_for=["auditing", "trading", "legal", "compliance"],
        retrieval_strategy="exact", storage_backend="postgres", sizing_factor=0.3, latency_tier="batch"),
    "patient_records": MemoryEntry(
        name="patient_records", display_name="Patient Records",
        memory_type="workspace", description="Healthcare patient information store",
        best_for=["healthcare"],
        retrieval_strategy="exact", storage_backend="postgres", sizing_factor=2.0, latency_tier="fast"),
    "market_data_cache": MemoryEntry(
        name="market_data_cache", display_name="Market Data Cache",
        memory_type="workspace", description="Cached financial market data",
        best_for=["trading", "finance"],
        retrieval_strategy="exact", storage_backend="redis", sizing_factor=0.5, latency_tier="realtime"),
    "code_context": MemoryEntry(
        name="code_context", display_name="Code Context Memory",
        memory_type="workspace", description="Codebase knowledge, symbols, functions",
        best_for=["coding", "devops"],
        retrieval_strategy="semantic", storage_backend="qdrant", sizing_factor=8.0, latency_tier="fast"),
    "research_memory": MemoryEntry(
        name="research_memory", display_name="Research Memory",
        memory_type="artifact", description="Research findings, citations, papers",
        best_for=["research", "education", "legal"],
        retrieval_strategy="hybrid", storage_backend="qdrant", sizing_factor=15.0, latency_tier="fast"),
}


# ═══════════════════════════════════════════════════════════════════════════════
# MODEL REGISTRY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ModelEntry:
    id: str
    name: str
    provider: str
    capabilities: list[str]    # what it's good at
    context_window: int        # tokens
    cost_per_1m_input: float   # USD
    cost_per_1m_output: float  # USD
    latency_tier: str          # realtime | fast | standard | slow
    quality_tier: str          # basic | good | great | best
    local: bool = False
    best_for: list[str] = field(default_factory=list)


MODEL_REGISTRY: dict[str, ModelEntry] = {
    "gpt-4o": ModelEntry(
        id="gpt-4o", name="GPT-4o", provider="openai",
        capabilities=["reasoning", "coding", "analysis", "vision", "tool_use"],
        context_window=128000, cost_per_1m_input=5.0, cost_per_1m_output=15.0,
        latency_tier="standard", quality_tier="best",
        best_for=["complex_reasoning", "coding", "analysis", "vision"]),
    "gpt-4o-mini": ModelEntry(
        id="gpt-4o-mini", name="GPT-4o mini", provider="openai",
        capabilities=["reasoning", "tool_use", "classification"],
        context_window=128000, cost_per_1m_input=0.15, cost_per_1m_output=0.6,
        latency_tier="fast", quality_tier="good",
        best_for=["classification", "routing", "simple_tasks", "cost_sensitive"]),
    "claude-3-5-sonnet": ModelEntry(
        id="claude-3-5-sonnet", name="Claude 3.5 Sonnet", provider="anthropic",
        capabilities=["coding", "reasoning", "analysis", "long_context"],
        context_window=200000, cost_per_1m_input=3.0, cost_per_1m_output=15.0,
        latency_tier="standard", quality_tier="best",
        best_for=["coding", "document_analysis", "long_context", "nuanced_reasoning"]),
    "claude-3-haiku": ModelEntry(
        id="claude-3-haiku", name="Claude 3 Haiku", provider="anthropic",
        capabilities=["tool_use", "classification", "routing"],
        context_window=200000, cost_per_1m_input=0.25, cost_per_1m_output=1.25,
        latency_tier="realtime", quality_tier="good",
        best_for=["fast_routing", "classification", "cost_sensitive"]),
    "o1-mini": ModelEntry(
        id="o1-mini", name="o1-mini", provider="openai",
        capabilities=["reasoning", "math", "coding", "planning"],
        context_window=128000, cost_per_1m_input=3.0, cost_per_1m_output=12.0,
        latency_tier="slow", quality_tier="best",
        best_for=["complex_planning", "math", "multi_step_reasoning"]),
    "gemma3:4b": ModelEntry(
        id="gemma3:4b", name="Gemma 3 4B (Local)", provider="ollama",
        capabilities=["reasoning", "tool_use", "classification"],
        context_window=8192, cost_per_1m_input=0.0, cost_per_1m_output=0.0,
        latency_tier="fast", quality_tier="good",
        local=True, best_for=["local_deployment", "cost_zero", "classification"]),
    "qwen2.5:3b": ModelEntry(
        id="qwen2.5:3b", name="Qwen 2.5 3B (Local)", provider="ollama",
        capabilities=["reasoning", "coding", "tool_use"],
        context_window=32768, cost_per_1m_input=0.0, cost_per_1m_output=0.0,
        latency_tier="fast", quality_tier="good",
        local=True, best_for=["local_deployment", "coding", "cost_zero"]),
    "whisper": ModelEntry(
        id="whisper", name="Whisper", provider="openai",
        capabilities=["speech_recognition"],
        context_window=0, cost_per_1m_input=0.006, cost_per_1m_output=0.0,
        latency_tier="standard", quality_tier="best",
        best_for=["speech_to_text", "transcription"]),
    "deepseek-v2": ModelEntry(
        id="deepseek-v2", name="DeepSeek V2", provider="deepseek",
        capabilities=["coding", "reasoning", "analysis"],
        context_window=128000, cost_per_1m_input=0.14, cost_per_1m_output=0.28,
        latency_tier="fast", quality_tier="great",
        best_for=["coding", "cost_efficient_reasoning"]),
}


# ═══════════════════════════════════════════════════════════════════════════════
# WORKFLOW TEMPLATES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowTemplate:
    name: str
    display_name: str
    description: str
    domains: list[str]
    required_capabilities: list[str]
    dag: list[dict]             # ordered steps with parallel groups
    has_human_approval: bool = False
    has_retry: bool = True
    estimated_latency_ms: int = 2000


WORKFLOW_TEMPLATES: dict[str, WorkflowTemplate] = {
    "appointment_booking": WorkflowTemplate(
        name="appointment_booking", display_name="Appointment Booking",
        description="End-to-end appointment scheduling flow",
        domains=["healthcare", "education", "hr"],
        required_capabilities=["scheduling", "notifications"],
        dag=[
            {"step": "intent_detection", "type": "classification", "parallel": False},
            {"step": "availability_check", "type": "tool_call", "tool": "calendar_api", "parallel": False},
            {"step": "slot_selection", "type": "user_input", "parallel": False},
            {"step": "booking_confirmation", "type": "tool_call", "tool": "calendar_api", "parallel": False},
            {"step": "notification_send", "type": "tool_call", "tool": "sendgrid", "parallel": True},
            {"step": "reminder_schedule", "type": "tool_call", "tool": "scheduler", "parallel": True},
        ],
        has_human_approval=False, has_retry=True, estimated_latency_ms=1500),

    "research_pipeline": WorkflowTemplate(
        name="research_pipeline", display_name="Research Pipeline",
        description="Multi-source research and synthesis",
        domains=["research", "analytics", "legal"],
        required_capabilities=["web_search", "information_retrieval", "summarization"],
        dag=[
            {"step": "query_expansion", "type": "reasoning", "parallel": False},
            {"step": "web_search", "type": "tool_call", "tool": "tavily", "parallel": True},
            {"step": "document_retrieval", "type": "tool_call", "tool": "firecrawl", "parallel": True},
            {"step": "content_filtering", "type": "reasoning", "parallel": False},
            {"step": "synthesis", "type": "reasoning", "parallel": False},
            {"step": "citation_generation", "type": "action", "parallel": False},
            {"step": "report_generation", "type": "action", "parallel": False},
        ],
        has_retry=True, estimated_latency_ms=8000),

    "customer_support_triage": WorkflowTemplate(
        name="customer_support_triage", display_name="Customer Support Triage",
        description="Intelligent ticket routing and resolution",
        domains=["customer_support", "ecommerce"],
        required_capabilities=["customer_support", "knowledge_retrieval"],
        dag=[
            {"step": "intent_classification", "type": "classification", "parallel": False},
            {"step": "knowledge_lookup", "type": "memory_read", "parallel": False},
            {"step": "response_generation", "type": "reasoning", "parallel": False},
            {"step": "confidence_check", "type": "classification", "parallel": False},
            {"step": "escalation_or_resolve", "type": "conditional", "condition": "confidence < 0.8",
             "true_path": "human_escalation", "false_path": "auto_resolve", "parallel": False},
        ],
        has_human_approval=True, has_retry=True, estimated_latency_ms=3000),

    "trading_signal": WorkflowTemplate(
        name="trading_signal", display_name="Trading Signal Generation",
        description="Market analysis to trading signal pipeline",
        domains=["trading"],
        required_capabilities=["market_analysis", "signal_generation", "risk_management"],
        dag=[
            {"step": "market_data_fetch", "type": "tool_call", "tool": "yfinance", "parallel": True},
            {"step": "news_sentiment", "type": "tool_call", "tool": "tavily", "parallel": True},
            {"step": "technical_analysis", "type": "reasoning", "parallel": False},
            {"step": "fundamental_analysis", "type": "reasoning", "parallel": False},
            {"step": "risk_assessment", "type": "reasoning", "parallel": False},
            {"step": "signal_generation", "type": "reasoning", "parallel": False},
            {"step": "human_approval", "type": "human_approval", "parallel": False},
        ],
        has_human_approval=True, has_retry=True, estimated_latency_ms=5000),

    "code_review_pipeline": WorkflowTemplate(
        name="code_review_pipeline", display_name="Automated Code Review",
        description="Multi-layer code analysis pipeline",
        domains=["coding", "devops"],
        required_capabilities=["code_review", "security_scanning", "testing"],
        dag=[
            {"step": "code_fetch", "type": "tool_call", "tool": "github", "parallel": False},
            {"step": "static_analysis", "type": "tool_call", "tool": "semgrep", "parallel": True},
            {"step": "security_scan", "type": "tool_call", "tool": "bandit", "parallel": True},
            {"step": "ai_review", "type": "reasoning", "parallel": False},
            {"step": "test_generation", "type": "action", "parallel": False},
            {"step": "report_assembly", "type": "action", "parallel": False},
            {"step": "pr_comment", "type": "tool_call", "tool": "github", "parallel": False},
        ],
        has_retry=True, estimated_latency_ms=15000),

    "content_marketing": WorkflowTemplate(
        name="content_marketing", display_name="Content Marketing Pipeline",
        description="SEO research to content creation pipeline",
        domains=["marketing", "ecommerce"],
        required_capabilities=["seo_optimization", "content_generation", "web_search"],
        dag=[
            {"step": "keyword_research", "type": "tool_call", "tool": "serper", "parallel": False},
            {"step": "competitor_analysis", "type": "tool_call", "tool": "tavily", "parallel": True},
            {"step": "content_brief", "type": "reasoning", "parallel": False},
            {"step": "content_generation", "type": "action", "parallel": False},
            {"step": "seo_optimization", "type": "action", "parallel": False},
            {"step": "publish", "type": "tool_call", "tool": "http", "parallel": False},
        ],
        has_retry=True, estimated_latency_ms=10000),

    "data_analytics": WorkflowTemplate(
        name="data_analytics", display_name="Data Analytics Pipeline",
        description="Data ingestion to insight generation",
        domains=["analytics", "finance"],
        required_capabilities=["data_analysis", "data_visualization", "reporting"],
        dag=[
            {"step": "data_ingestion", "type": "tool_call", "tool": "database", "parallel": False},
            {"step": "data_cleaning", "type": "reasoning", "parallel": False},
            {"step": "statistical_analysis", "type": "reasoning", "parallel": True},
            {"step": "anomaly_detection", "type": "reasoning", "parallel": True},
            {"step": "visualization", "type": "action", "parallel": False},
            {"step": "insight_generation", "type": "reasoning", "parallel": False},
            {"step": "report_delivery", "type": "tool_call", "tool": "sendgrid", "parallel": False},
        ],
        has_retry=True, estimated_latency_ms=12000),
}


# ═══════════════════════════════════════════════════════════════════════════════
# VALIDATION RULES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ValidationRule:
    rule_id: str
    category: str       # cost | security | reliability | performance | architecture
    severity: str       # error | warning | info
    description: str
    check_fn_name: str  # name of the check function
    suggestion: str


VALIDATION_RULES: list[ValidationRule] = [
    ValidationRule("COST_001", "cost", "warning",
        "Using GPT-4o for all tasks is expensive — consider GPT-4o-mini for simple tasks",
        "check_expensive_model_overuse",
        "Replace classification/routing tasks with gpt-4o-mini (50x cheaper)"),
    ValidationRule("COST_002", "cost", "info",
        "No local model option specified — consider Ollama for non-critical tasks",
        "check_no_local_model",
        "Add gemma3:4b or qwen2.5:3b for local/offline capability"),
    ValidationRule("SEC_001", "security", "error",
        "Healthcare system without patient data encryption specification",
        "check_healthcare_encryption",
        "Add explicit data encryption and HIPAA compliance requirements"),
    ValidationRule("SEC_002", "security", "warning",
        "Financial system without audit trail memory",
        "check_finance_audit_trail",
        "Add decision_memory for regulatory compliance and audit logging"),
    ValidationRule("SEC_003", "security", "warning",
        "No human approval step in high-stakes automated workflow",
        "check_human_approval_missing",
        "Add human_approval node before executing irreversible actions"),
    ValidationRule("REL_001", "reliability", "warning",
        "No retry policy defined for external tool calls",
        "check_retry_missing",
        "Enable retry with exponential backoff for all external API calls"),
    ValidationRule("REL_002", "reliability", "warning",
        "Single model with no fallback specified",
        "check_no_model_fallback",
        "Add a fallback model (e.g., gpt-4o-mini) for resilience"),
    ValidationRule("REL_003", "reliability", "info",
        "No error notification channel specified",
        "check_no_error_notifications",
        "Add Slack or email notification for agent failures"),
    ValidationRule("ARCH_001", "architecture", "warning",
        "Workflow has no memory — agent cannot learn from past interactions",
        "check_stateless_agent",
        "Add at least workspace_memory for context persistence"),
    ValidationRule("ARCH_002", "architecture", "info",
        "More than 5 tools in a single agent — consider splitting into specialized agents",
        "check_tool_overload",
        "Split into focused agents: one per core responsibility"),
    ValidationRule("ARCH_003", "architecture", "error",
        "Required capability has no matching tool in registry",
        "check_missing_tool_for_capability",
        "Add the required tool or choose an alternative capability"),
    ValidationRule("PERF_001", "performance", "warning",
        "All workflow steps are sequential — consider parallelizing independent steps",
        "check_sequential_only",
        "Mark independent steps as parallel to reduce total latency"),
    ValidationRule("PERF_002", "performance", "info",
        "o1/o3 model used for real-time task — high latency expected",
        "check_slow_model_realtime",
        "Use gpt-4o-mini or claude-haiku for latency-sensitive tasks"),
]
