"""
Part 2: Workflow Template Registry

Proven workflow patterns for all supported domains.
Template matching uses capability signature overlap scoring.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .workflow_domain import NodeType, EdgeType, WorkflowNode, WorkflowEdge


@dataclass
class WorkflowTemplate:
    name: str
    display_name: str
    domain: str
    description: str
    capability_pattern: list[str]   # capabilities this template matches
    node_sequence: list[dict]       # ordered node definitions
    edge_sequence: list[dict]       # edge definitions
    parallel_groups: list[list[str]] = field(default_factory=list)
    has_human_approval: bool = False
    has_memory: bool = True
    estimated_latency_ms: float = 3000.0
    estimated_cost_per_run: float = 0.01
    tags: list[str] = field(default_factory=list)


# ─── Template definitions ─────────────────────────────────────────────────────

TEMPLATES: dict[str, WorkflowTemplate] = {

    # ── Healthcare ────────────────────────────────────────────────────────────

    "appointment_booking": WorkflowTemplate(
        name="appointment_booking",
        display_name="Appointment Booking",
        domain="healthcare",
        description="End-to-end patient appointment scheduling with reminders",
        capability_pattern=["scheduling", "notifications", "patient_management"],
        node_sequence=[
            {"node_type": "start", "label": "Patient Request", "description": "Patient initiates booking request"},
            {"node_type": "agent", "label": "Intent Detection", "capability": "question_answering",
             "description": "Classify request: new booking, reschedule, or cancel", "estimated_latency_ms": 800},
            {"node_type": "tool", "label": "Availability Lookup", "tool": "google_calendar",
             "description": "Query doctor calendar for open slots", "estimated_latency_ms": 600},
            {"node_type": "agent", "label": "Slot Presentation", "capability": "scheduling",
             "description": "Present 3 best available slots to patient", "estimated_latency_ms": 400},
            {"node_type": "human_approval", "label": "Patient Confirmation",
             "description": "Patient selects preferred slot", "estimated_latency_ms": 0},
            {"node_type": "tool", "label": "Calendar Booking", "tool": "google_calendar",
             "description": "Create calendar event and block the slot", "estimated_latency_ms": 500},
            {"node_type": "memory_write", "label": "Update Patient Records",
             "description": "Save appointment to workspace memory", "estimated_latency_ms": 100},
            {"node_type": "tool", "label": "Send Confirmation", "tool": "sendgrid",
             "description": "Email booking confirmation to patient", "estimated_latency_ms": 400},
            {"node_type": "tool", "label": "Schedule Reminder", "tool": "twilio",
             "description": "Schedule SMS reminder 24h before appointment", "estimated_latency_ms": 300},
            {"node_type": "end", "label": "Booking Complete", "description": "Appointment confirmed and reminder scheduled"},
        ],
        edge_sequence=[
            {"src": 0, "tgt": 1, "type": "task_flow"},
            {"src": 1, "tgt": 2, "type": "task_flow"},
            {"src": 2, "tgt": 3, "type": "task_flow"},
            {"src": 3, "tgt": 4, "type": "task_flow"},
            {"src": 4, "tgt": 5, "type": "task_flow", "label": "Confirmed"},
            {"src": 5, "tgt": 6, "type": "task_flow"},
            {"src": 6, "tgt": 7, "type": "task_flow"},
            {"src": 6, "tgt": 8, "type": "parallel", "label": "Parallel"},
            {"src": 7, "tgt": 9, "type": "merge"},
            {"src": 8, "tgt": 9, "type": "merge"},
        ],
        parallel_groups=[["send_confirmation", "schedule_reminder"]],
        has_human_approval=True, has_memory=True,
        estimated_latency_ms=3100, estimated_cost_per_run=0.008,
        tags=["healthcare", "scheduling", "calendar"],
    ),

    # ── Research ──────────────────────────────────────────────────────────────

    "research_pipeline": WorkflowTemplate(
        name="research_pipeline",
        display_name="Research Pipeline",
        domain="research",
        description="Multi-source research with synthesis and citations",
        capability_pattern=["web_search", "information_retrieval", "summarization", "citation_generation"],
        node_sequence=[
            {"node_type": "start", "label": "Research Request", "description": "User submits research query"},
            {"node_type": "agent", "label": "Query Expansion", "capability": "reasoning",
             "description": "Expand query into multiple targeted search queries", "estimated_latency_ms": 1000},
            {"node_type": "parallel_split", "label": "Parallel Search",
             "description": "Execute multiple searches simultaneously", "estimated_latency_ms": 0},
            {"node_type": "tool", "label": "Web Search", "tool": "tavily",
             "description": "Search the web for relevant information", "estimated_latency_ms": 1500, "is_parallel": True},
            {"node_type": "tool", "label": "Academic Search", "tool": "exa",
             "description": "Search academic and research databases", "estimated_latency_ms": 1200, "is_parallel": True},
            {"node_type": "memory_read", "label": "Knowledge Base Lookup",
             "description": "Search existing workspace knowledge", "estimated_latency_ms": 200, "is_parallel": True},
            {"node_type": "parallel_merge", "label": "Merge Results",
             "description": "Combine and deduplicate search results", "estimated_latency_ms": 200},
            {"node_type": "agent", "label": "Content Filtering", "capability": "information_retrieval",
             "description": "Filter and rank results by relevance", "estimated_latency_ms": 800},
            {"node_type": "agent", "label": "Synthesis", "capability": "summarization",
             "description": "Synthesize findings into coherent narrative", "estimated_latency_ms": 3000},
            {"node_type": "agent", "label": "Citation Generation", "capability": "citation_generation",
             "description": "Generate formatted citations for all sources", "estimated_latency_ms": 600},
            {"node_type": "memory_write", "label": "Save Research",
             "description": "Store findings in workspace memory", "estimated_latency_ms": 150},
            {"node_type": "end", "label": "Research Complete", "description": "Report with citations ready"},
        ],
        edge_sequence=[
            {"src": 0, "tgt": 1, "type": "task_flow"},
            {"src": 1, "tgt": 2, "type": "task_flow"},
            {"src": 2, "tgt": 3, "type": "parallel"},
            {"src": 2, "tgt": 4, "type": "parallel"},
            {"src": 2, "tgt": 5, "type": "parallel"},
            {"src": 3, "tgt": 6, "type": "merge"},
            {"src": 4, "tgt": 6, "type": "merge"},
            {"src": 5, "tgt": 6, "type": "merge"},
            {"src": 6, "tgt": 7, "type": "task_flow"},
            {"src": 7, "tgt": 8, "type": "task_flow"},
            {"src": 8, "tgt": 9, "type": "task_flow"},
            {"src": 9, "tgt": 10, "type": "task_flow"},
            {"src": 10, "tgt": 11, "type": "task_flow"},
        ],
        parallel_groups=[["web_search", "academic_search", "knowledge_base_lookup"]],
        has_human_approval=False, has_memory=True,
        estimated_latency_ms=8500, estimated_cost_per_run=0.025,
        tags=["research", "search", "synthesis"],
    ),

    # ── Trading ───────────────────────────────────────────────────────────────

    "trading_signal": WorkflowTemplate(
        name="trading_signal",
        display_name="Trading Signal Pipeline",
        domain="trading",
        description="Market analysis to trading signal with risk controls",
        capability_pattern=["market_analysis", "signal_generation", "risk_management", "forecasting"],
        node_sequence=[
            {"node_type": "start", "label": "Market Trigger", "description": "Time-based or event trigger"},
            {"node_type": "parallel_split", "label": "Data Collection",
             "description": "Fetch market data from multiple sources simultaneously"},
            {"node_type": "tool", "label": "Price Data", "tool": "polygon",
             "description": "Fetch OHLCV price data", "estimated_latency_ms": 500, "is_parallel": True},
            {"node_type": "tool", "label": "News Sentiment", "tool": "tavily",
             "description": "Fetch and analyze news sentiment", "estimated_latency_ms": 1500, "is_parallel": True},
            {"node_type": "memory_read", "label": "Historical Signals",
             "description": "Load recent signal history for context", "estimated_latency_ms": 100, "is_parallel": True},
            {"node_type": "parallel_merge", "label": "Data Merge",
             "description": "Combine all data sources"},
            {"node_type": "agent", "label": "Technical Analysis", "capability": "market_analysis",
             "description": "Compute indicators: RSI, MACD, Bollinger Bands", "estimated_latency_ms": 1500},
            {"node_type": "agent", "label": "Signal Generation", "capability": "signal_generation",
             "description": "Generate buy/sell/hold signal with confidence", "estimated_latency_ms": 2000},
            {"node_type": "agent", "label": "Risk Assessment", "capability": "risk_management",
             "description": "Evaluate position size and stop-loss levels", "estimated_latency_ms": 1000},
            {"node_type": "condition", "label": "Risk Check",
             "description": "Proceed only if risk within limits", "estimated_latency_ms": 50},
            {"node_type": "human_approval", "label": "Trade Approval",
             "description": "Human approves trade execution for large positions"},
            {"node_type": "memory_write", "label": "Log Signal",
             "description": "Record signal and reasoning for audit"},
            {"node_type": "end", "label": "Signal Ready"},
        ],
        edge_sequence=[
            {"src": 0, "tgt": 1}, {"src": 1, "tgt": 2, "type": "parallel"},
            {"src": 1, "tgt": 3, "type": "parallel"}, {"src": 1, "tgt": 4, "type": "parallel"},
            {"src": 2, "tgt": 5, "type": "merge"}, {"src": 3, "tgt": 5, "type": "merge"},
            {"src": 4, "tgt": 5, "type": "merge"}, {"src": 5, "tgt": 6},
            {"src": 6, "tgt": 7}, {"src": 7, "tgt": 8}, {"src": 8, "tgt": 9},
            {"src": 9, "tgt": 10, "type": "condition_true", "label": "Risk OK"},
            {"src": 9, "tgt": 11, "type": "condition_false", "label": "Risk Too High", "skip_to": 11},
            {"src": 10, "tgt": 11}, {"src": 11, "tgt": 12},
        ],
        parallel_groups=[["price_data", "news_sentiment", "historical_signals"]],
        has_human_approval=True, has_memory=True,
        estimated_latency_ms=7000, estimated_cost_per_run=0.030,
        tags=["trading", "finance", "signals"],
    ),

    # ── Customer Support ──────────────────────────────────────────────────────

    "customer_support_triage": WorkflowTemplate(
        name="customer_support_triage",
        display_name="Customer Support Triage",
        domain="customer_support",
        description="Intelligent ticket routing with KB lookup and escalation",
        capability_pattern=["customer_support", "knowledge_retrieval", "notifications"],
        node_sequence=[
            {"node_type": "start", "label": "Customer Message"},
            {"node_type": "agent", "label": "Intent Classification", "capability": "question_answering",
             "description": "Classify: billing, technical, complaint, general", "estimated_latency_ms": 600},
            {"node_type": "memory_read", "label": "Customer History",
             "description": "Load previous interactions from workspace memory", "estimated_latency_ms": 150},
            {"node_type": "tool", "label": "Knowledge Base Search", "tool": "database",
             "description": "Search FAQ and docs for matching solution", "estimated_latency_ms": 400},
            {"node_type": "agent", "label": "Response Generation", "capability": "customer_support",
             "description": "Generate personalized response from KB + history", "estimated_latency_ms": 1800},
            {"node_type": "condition", "label": "Confidence Check",
             "description": "Is AI confidence above threshold (0.85)?"},
            {"node_type": "human_approval", "label": "Human Escalation",
             "description": "Route to human agent if low confidence or angry customer"},
            {"node_type": "memory_write", "label": "Update Customer Record",
             "description": "Log interaction to workspace memory"},
            {"node_type": "tool", "label": "Send Response", "tool": "sendgrid",
             "description": "Deliver response via preferred channel"},
            {"node_type": "end", "label": "Ticket Resolved"},
        ],
        edge_sequence=[
            {"src": 0, "tgt": 1}, {"src": 1, "tgt": 2}, {"src": 2, "tgt": 3},
            {"src": 3, "tgt": 4}, {"src": 4, "tgt": 5},
            {"src": 5, "tgt": 7, "type": "condition_true", "label": "High confidence"},
            {"src": 5, "tgt": 6, "type": "condition_false", "label": "Low confidence / escalate"},
            {"src": 6, "tgt": 7}, {"src": 7, "tgt": 8}, {"src": 8, "tgt": 9},
        ],
        has_human_approval=True, has_memory=True,
        estimated_latency_ms=3500, estimated_cost_per_run=0.012,
        tags=["support", "customer", "triage"],
    ),

    # ── DevOps ────────────────────────────────────────────────────────────────

    "code_review_pipeline": WorkflowTemplate(
        name="code_review_pipeline",
        display_name="Automated Code Review",
        domain="devops",
        description="Multi-layer code quality analysis with PR comment",
        capability_pattern=["code_review", "security_scanning", "testing"],
        node_sequence=[
            {"node_type": "start", "label": "PR Opened"},
            {"node_type": "tool", "label": "Fetch Code", "tool": "github",
             "description": "Fetch diff and changed files", "estimated_latency_ms": 800},
            {"node_type": "parallel_split", "label": "Analysis"},
            {"node_type": "tool", "label": "Static Analysis", "tool": "semgrep",
             "description": "Find code smells and patterns", "estimated_latency_ms": 2000, "is_parallel": True},
            {"node_type": "tool", "label": "Security Scan", "tool": "bandit",
             "description": "Scan for vulnerabilities", "estimated_latency_ms": 1500, "is_parallel": True},
            {"node_type": "agent", "label": "AI Review", "capability": "code_review",
             "description": "AI reads diff and provides review comments", "estimated_latency_ms": 4000, "is_parallel": True},
            {"node_type": "parallel_merge", "label": "Merge Findings"},
            {"node_type": "agent", "label": "Report Generation", "capability": "summarization",
             "description": "Compile all findings into review summary", "estimated_latency_ms": 1500},
            {"node_type": "condition", "label": "Blocking Issues?",
             "description": "Are there critical/error level findings?"},
            {"node_type": "tool", "label": "Post PR Comment", "tool": "github",
             "description": "Post review comment on PR", "estimated_latency_ms": 500},
            {"node_type": "end", "label": "Review Complete"},
        ],
        edge_sequence=[
            {"src": 0, "tgt": 1}, {"src": 1, "tgt": 2},
            {"src": 2, "tgt": 3, "type": "parallel"}, {"src": 2, "tgt": 4, "type": "parallel"},
            {"src": 2, "tgt": 5, "type": "parallel"},
            {"src": 3, "tgt": 6, "type": "merge"}, {"src": 4, "tgt": 6, "type": "merge"},
            {"src": 5, "tgt": 6, "type": "merge"}, {"src": 6, "tgt": 7}, {"src": 7, "tgt": 8},
            {"src": 8, "tgt": 9, "type": "condition_true", "label": "Approve"},
            {"src": 8, "tgt": 9, "type": "condition_false", "label": "Request Changes"},
            {"src": 9, "tgt": 10},
        ],
        parallel_groups=[["static_analysis", "security_scan", "ai_review"]],
        has_human_approval=False, has_memory=False,
        estimated_latency_ms=8000, estimated_cost_per_run=0.015,
        tags=["devops", "code", "review"],
    ),

    # ── Marketing ─────────────────────────────────────────────────────────────

    "content_marketing": WorkflowTemplate(
        name="content_marketing",
        display_name="Content Marketing Pipeline",
        domain="marketing",
        description="SEO-optimised content from keyword to publication",
        capability_pattern=["seo_optimization", "content_generation", "web_search"],
        node_sequence=[
            {"node_type": "start", "label": "Content Brief"},
            {"node_type": "tool", "label": "Keyword Research", "tool": "serper",
             "description": "Find target keywords and search volume", "estimated_latency_ms": 1200},
            {"node_type": "tool", "label": "Competitor Analysis", "tool": "tavily",
             "description": "Analyse top-ranking competitor content", "estimated_latency_ms": 2000},
            {"node_type": "agent", "label": "Content Strategy", "capability": "seo_optimization",
             "description": "Create content outline with H1/H2 structure", "estimated_latency_ms": 2000},
            {"node_type": "agent", "label": "Content Generation", "capability": "content_generation",
             "description": "Write full article with target keywords", "estimated_latency_ms": 5000},
            {"node_type": "agent", "label": "SEO Optimisation", "capability": "seo_optimization",
             "description": "Optimise meta description, title, keyword density", "estimated_latency_ms": 1500},
            {"node_type": "human_approval", "label": "Editorial Review",
             "description": "Human editor reviews and approves content"},
            {"node_type": "tool", "label": "Publish", "tool": "http",
             "description": "Publish via CMS API", "estimated_latency_ms": 500},
            {"node_type": "end", "label": "Published"},
        ],
        edge_sequence=[
            {"src": 0, "tgt": 1}, {"src": 1, "tgt": 2}, {"src": 2, "tgt": 3},
            {"src": 3, "tgt": 4}, {"src": 4, "tgt": 5}, {"src": 5, "tgt": 6},
            {"src": 6, "tgt": 7, "type": "condition_true", "label": "Approved"},
            {"src": 7, "tgt": 8},
        ],
        has_human_approval=True, has_memory=False,
        estimated_latency_ms=12000, estimated_cost_per_run=0.035,
        tags=["marketing", "seo", "content"],
    ),
}


# ─── Template Matcher ─────────────────────────────────────────────────────────

class TemplateMatcher:
    """
    Finds the best matching template for a given capability set.

    Scoring:
      overlap_score = |cap_set ∩ template.capability_pattern| / |template.capability_pattern|
      domain_bonus = 0.3 if domain matches
      final = overlap_score * 0.7 + domain_bonus
    """

    def find_best(
        self,
        domain: str,
        capabilities: list[str],
        top_k: int = 3,
    ) -> list[tuple[str, WorkflowTemplate, float]]:
        cap_set = set(capabilities)
        scored: list[tuple[str, WorkflowTemplate, float]] = []

        for name, tpl in TEMPLATES.items():
            pat_set = set(tpl.capability_pattern)
            if not pat_set:
                continue

            overlap = len(cap_set & pat_set) / len(pat_set)
            domain_bonus = 0.30 if tpl.domain == domain else 0.0
            score = overlap * 0.70 + domain_bonus

            if score > 0.15:  # minimum threshold
                scored.append((name, tpl, round(score, 3)))

        scored.sort(key=lambda x: x[2], reverse=True)
        return scored[:top_k]

    def get_template(self, name: str) -> Optional[WorkflowTemplate]:
        return TEMPLATES.get(name)
