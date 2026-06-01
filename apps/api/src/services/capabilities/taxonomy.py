"""
Capability Taxonomy — the static knowledge base.

No LLMs required. All detection is keyword/pattern matching against this taxonomy.
Each entry contains multiple signal types: keywords, tools, imports, function names,
class name fragments, prompt phrases, and directory names.

Structure:
  DOMAINS       top-level domains (Research, Trading, Healthcare ...)
  CAPABILITIES  specific capabilities within domains
  SKILLS        fine-grained abilities within capabilities

Confidence scoring:
  tool_signal match   → +0.35 (very strong)
  import_signal match → +0.25 (strong)
  class_signal match  → +0.20 (strong)
  function_signal     → +0.15 (medium)
  keyword_signal      → +0.10 (weak — common words)
  prompt_signal       → +0.12 (medium)
  dir_signal          → +0.10 (weak)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TaxonomyEntry:
    name: str
    display_name: str
    category: str                         # domain | capability | skill
    parent: Optional[str] = None          # parent capability/domain name
    description: str = ""
    keyword_signals: list[str] = field(default_factory=list)
    tool_signals: list[str] = field(default_factory=list)
    import_signals: list[str] = field(default_factory=list)
    function_signals: list[str] = field(default_factory=list)
    class_signals: list[str] = field(default_factory=list)
    prompt_signals: list[str] = field(default_factory=list)
    dir_signals: list[str] = field(default_factory=list)
    model_signals: list[str] = field(default_factory=list)
    confidence_base: float = 0.7


# ─── Signal weight constants ──────────────────────────────────────────────────

SIGNAL_WEIGHTS: dict[str, float] = {
    "tool":     0.35,
    "import":   0.25,
    "class":    0.20,
    "function": 0.15,
    "prompt":   0.12,
    "keyword":  0.10,
    "dir":      0.08,
    "model":    0.10,
}

MAX_CONFIDENCE = 0.98
MIN_CONFIDENCE = 0.05


# ─── Full Taxonomy ────────────────────────────────────────────────────────────

TAXONOMY: list[TaxonomyEntry] = [

    # ══════════════════════════════════════════════════════════════════════════
    # DOMAINS
    # ══════════════════════════════════════════════════════════════════════════

    TaxonomyEntry("research_domain", "Research", "domain",
        keyword_signals=["research", "study", "analysis", "investigation"],
        confidence_base=0.8),

    TaxonomyEntry("trading_domain", "Trading & Finance", "domain",
        keyword_signals=["trading", "finance", "market", "stock", "crypto", "portfolio"],
        confidence_base=0.9),

    TaxonomyEntry("healthcare_domain", "Healthcare", "domain",
        keyword_signals=["health", "medical", "patient", "clinical", "diagnosis", "doctor"],
        confidence_base=0.9),

    TaxonomyEntry("coding_domain", "Software Engineering", "domain",
        keyword_signals=["code", "software", "programming", "developer", "engineering"],
        confidence_base=0.7),

    TaxonomyEntry("marketing_domain", "Marketing & Sales", "domain",
        keyword_signals=["marketing", "sales", "campaign", "seo", "content", "lead"],
        confidence_base=0.8),

    TaxonomyEntry("data_domain", "Data & Analytics", "domain",
        keyword_signals=["data", "analytics", "pipeline", "etl", "warehouse", "metrics"],
        confidence_base=0.75),

    TaxonomyEntry("automation_domain", "Automation & DevOps", "domain",
        keyword_signals=["automation", "devops", "ci", "cd", "deployment", "pipeline"],
        confidence_base=0.8),

    TaxonomyEntry("customer_domain", "Customer Service", "domain",
        keyword_signals=["customer", "support", "helpdesk", "ticket", "service"],
        confidence_base=0.8),

    TaxonomyEntry("education_domain", "Education & Tutoring", "domain",
        keyword_signals=["education", "tutoring", "learning", "teaching", "course", "quiz"],
        confidence_base=0.8),

    # ══════════════════════════════════════════════════════════════════════════
    # CAPABILITIES
    # ══════════════════════════════════════════════════════════════════════════

    # ── Research & Information ─────────────────────────────────────────────────

    TaxonomyEntry("web_search", "Web Search", "capability", parent="research_domain",
        description="Search the web for information",
        keyword_signals=["search", "query", "find", "lookup", "browse", "google", "bing"],
        tool_signals=["tavily", "serper", "serpapi", "duckduckgo", "brave_search", "exa",
                      "googlesearchapi", "perplexity", "you_com", "searchapi", "bing_search",
                      "metaphor", "linkup"],
        import_signals=["tavily_python", "duckduckgo_search", "googlesearch", "serper",
                        "langchain_community.tools.tavily_search",
                        "langchain_community.utilities.serpapi",
                        "langchain.tools.google_search"],
        function_signals=["search_web", "web_search", "search_query", "fetch_search",
                          "search_internet", "google_search", "bing_search", "query_web"],
        class_signals=["WebSearch", "SearchTool", "Researcher", "WebCrawler",
                       "TavilySearch", "BraveSearch", "SearchAgent"],
        prompt_signals=["search for", "look up", "find information", "search the web",
                        "use the search tool", "query the web"],
        dir_signals=["search", "research", "retrieval", "crawler"],
        confidence_base=0.82),

    TaxonomyEntry("information_retrieval", "Information Retrieval", "capability", parent="research_domain",
        keyword_signals=["retrieve", "fetch", "get", "extract", "scrape", "crawl", "collect"],
        tool_signals=["jina", "firecrawl", "apify", "playwright_scraper", "selenium",
                      "requests_html", "scrapy"],
        import_signals=["requests", "httpx", "aiohttp", "firecrawl", "jina", "scrapy",
                        "playwright", "selenium", "beautifulsoup4", "bs4"],
        function_signals=["fetch_url", "scrape_page", "get_content", "extract_text",
                          "crawl_site", "retrieve_document", "fetch_webpage"],
        class_signals=["Scraper", "Crawler", "Fetcher", "ContentExtractor", "WebReader"],
        dir_signals=["scraper", "crawler", "fetcher", "retrieval"],
        confidence_base=0.78),

    TaxonomyEntry("summarization", "Summarization", "capability", parent="research_domain",
        keyword_signals=["summarize", "summary", "condense", "abstract", "digest", "tldr"],
        function_signals=["summarize", "summarize_text", "generate_summary", "create_abstract",
                          "condense_content", "make_summary"],
        class_signals=["Summarizer", "SummaryGenerator", "TextCondenser"],
        prompt_signals=["summarize", "write a summary", "create a brief", "condense this",
                        "key points", "main takeaways"],
        dir_signals=["summarizer", "summary"],
        confidence_base=0.75),

    TaxonomyEntry("document_processing", "Document Processing", "capability", parent="research_domain",
        keyword_signals=["document", "pdf", "docx", "parse", "extract", "ocr"],
        tool_signals=["pdfminer", "pypdf", "pymupdf", "docx2txt", "unstructured", "textract",
                      "camelot", "tabula", "pdfplumber"],
        import_signals=["pdfminer", "pypdf", "PyPDF2", "pymupdf", "fitz", "docx", "python_docx",
                        "unstructured", "textract"],
        function_signals=["read_pdf", "parse_document", "extract_text_from_pdf", "process_document",
                          "load_document", "parse_pdf", "ocr_image"],
        class_signals=["PDFReader", "DocumentProcessor", "TextExtractor", "FileParser"],
        dir_signals=["documents", "docs", "parser", "ocr"],
        confidence_base=0.80),

    TaxonomyEntry("citation_generation", "Citation Generation", "capability", parent="research_domain",
        keyword_signals=["citation", "cite", "reference", "bibliography", "source", "footnote"],
        function_signals=["generate_citation", "create_reference", "add_citation", "format_citation"],
        class_signals=["CitationGenerator", "ReferenceManager"],
        prompt_signals=["cite sources", "add references", "include citations", "reference this"],
        dir_signals=["citations", "references"],
        confidence_base=0.72),

    # ── Planning & Reasoning ───────────────────────────────────────────────────

    TaxonomyEntry("planning", "Planning", "capability", parent="research_domain",
        keyword_signals=["plan", "planning", "strategy", "goal", "objective", "task_decompose",
                         "breakdown", "step", "roadmap"],
        function_signals=["create_plan", "make_plan", "decompose_task", "plan_steps",
                          "generate_plan", "formulate_strategy", "plan_execution"],
        class_signals=["Planner", "TaskPlanner", "StrategyAgent", "PlanGenerator",
                       "TaskDecomposer", "GoalDecomposer"],
        prompt_signals=["create a plan", "break this down", "steps to accomplish",
                        "plan for", "strategy to", "how to achieve"],
        dir_signals=["planner", "planning", "strategy"],
        confidence_base=0.80),

    TaxonomyEntry("reasoning", "Reasoning", "capability", parent="research_domain",
        keyword_signals=["reason", "reasoning", "think", "chain_of_thought", "reflect",
                         "analyze", "conclude", "infer", "deduce", "logic"],
        function_signals=["reason", "analyze", "think_step_by_step", "reflect", "evaluate",
                          "chain_of_thought", "cot", "reason_about"],
        class_signals=["ReasoningAgent", "Reasoner", "ThinkingAgent", "Analyzer"],
        prompt_signals=["think step by step", "reason about", "chain of thought",
                        "let's think", "analyze this", "reason through"],
        model_signals=["o1", "o1-mini", "o3", "o3-mini", "deepseek-r1"],
        dir_signals=["reasoning", "reflection", "thinking"],
        confidence_base=0.78),

    TaxonomyEntry("question_answering", "Question Answering", "capability", parent="research_domain",
        keyword_signals=["answer", "qa", "question", "faq", "query_answer"],
        function_signals=["answer_question", "qa_chain", "get_answer", "answer_query",
                          "respond_to_question"],
        class_signals=["QAAgent", "AnswerBot", "QuestionAnswerer"],
        prompt_signals=["answer the question", "based on the context", "according to"],
        dir_signals=["qa", "faq", "answers"],
        confidence_base=0.72),

    # ── Code ──────────────────────────────────────────────────────────────────

    TaxonomyEntry("code_generation", "Code Generation", "capability", parent="coding_domain",
        keyword_signals=["generate code", "write code", "coding", "programming", "implement",
                         "scaffold", "boilerplate"],
        tool_signals=["github_copilot", "codeinterpreter", "e2b", "repl"],
        import_signals=["e2b", "e2b_code_interpreter"],
        function_signals=["generate_code", "write_code", "create_code", "code_completion",
                          "implement_function", "scaffold"],
        class_signals=["CodeGenerator", "CodeWriter", "ProgrammerAgent", "Coder"],
        prompt_signals=["write code", "generate a function", "implement", "code that",
                        "write a script", "create a program"],
        dir_signals=["codegen", "generator", "scaffolder"],
        confidence_base=0.82),

    TaxonomyEntry("code_review", "Code Review", "capability", parent="coding_domain",
        keyword_signals=["review", "code review", "lint", "quality", "audit", "check code"],
        tool_signals=["pylint", "flake8", "mypy", "bandit", "sonar"],
        import_signals=["pylint", "flake8", "mypy", "bandit"],
        function_signals=["review_code", "check_code", "lint_code", "audit_code",
                          "analyze_code", "evaluate_code"],
        class_signals=["CodeReviewer", "QualityChecker", "LintAgent"],
        dir_signals=["reviewer", "linter", "audit"],
        confidence_base=0.78),

    TaxonomyEntry("debugging", "Debugging", "capability", parent="coding_domain",
        keyword_signals=["debug", "fix bug", "error fix", "troubleshoot", "trace", "diagnose"],
        function_signals=["debug", "fix_bug", "find_error", "trace_error", "diagnose_issue"],
        class_signals=["Debugger", "BugFixer", "ErrorTracer"],
        prompt_signals=["fix the bug", "debug this", "find the error", "what's wrong"],
        dir_signals=["debug", "bugfix"],
        confidence_base=0.75),

    TaxonomyEntry("testing", "Testing", "capability", parent="coding_domain",
        keyword_signals=["test", "testing", "unit test", "integration test", "coverage"],
        tool_signals=["pytest", "unittest"],
        import_signals=["pytest", "unittest", "nose"],
        function_signals=["run_tests", "generate_tests", "write_tests", "test_code"],
        class_signals=["TestAgent", "TestGenerator", "QATester"],
        dir_signals=["tests", "testing", "test_gen"],
        confidence_base=0.78),

    # ── Trading & Finance ──────────────────────────────────────────────────────

    TaxonomyEntry("market_analysis", "Market Analysis", "capability", parent="trading_domain",
        keyword_signals=["market", "market analysis", "technical analysis", "fundamental",
                         "price action", "trend", "indicator"],
        tool_signals=["alpaca", "polygon_io", "yfinance", "ccxt", "binance", "coinbase",
                      "alpha_vantage", "quandl", "iex"],
        import_signals=["yfinance", "ccxt", "alpaca_trade_api", "polygon", "alpha_vantage",
                        "pandas_ta", "ta", "ta_lib"],
        function_signals=["analyze_market", "get_market_data", "technical_analysis",
                          "compute_indicators", "price_analysis", "market_scan"],
        class_signals=["MarketAnalyzer", "TechnicalAnalyst", "MarketAgent", "TradingAnalyst"],
        dir_signals=["market", "trading", "analysis", "indicators"],
        confidence_base=0.88),

    TaxonomyEntry("signal_generation", "Signal Generation", "capability", parent="trading_domain",
        keyword_signals=["signal", "buy signal", "sell signal", "trading signal", "alpha",
                         "entry", "exit", "strategy"],
        function_signals=["generate_signal", "compute_signal", "get_signal", "entry_signal",
                          "exit_signal", "alpha_signal"],
        class_signals=["SignalGenerator", "AlphaGenerator", "StrategyEngine"],
        dir_signals=["signals", "strategies", "alpha"],
        confidence_base=0.85),

    TaxonomyEntry("portfolio_management", "Portfolio Management", "capability", parent="trading_domain",
        keyword_signals=["portfolio", "allocation", "rebalance", "position", "risk", "hedge"],
        function_signals=["manage_portfolio", "rebalance", "allocate", "position_sizing",
                          "risk_management", "optimize_portfolio"],
        class_signals=["PortfolioManager", "RiskManager", "PositionManager"],
        dir_signals=["portfolio", "risk", "positions"],
        confidence_base=0.85),

    TaxonomyEntry("forecasting", "Forecasting", "capability", parent="trading_domain",
        keyword_signals=["forecast", "predict", "prediction", "projection", "estimate",
                         "time_series", "model"],
        import_signals=["prophet", "statsmodels", "sklearn", "xgboost", "lightgbm",
                        "torch", "tensorflow"],
        function_signals=["forecast", "predict", "generate_forecast", "train_model",
                          "make_prediction", "time_series_forecast"],
        class_signals=["Forecaster", "PredictionModel", "TimeSeriesAgent", "Predictor"],
        dir_signals=["forecast", "prediction", "model"],
        confidence_base=0.82),

    # ── Scheduling & Calendar ──────────────────────────────────────────────────

    TaxonomyEntry("scheduling", "Scheduling", "capability", parent="customer_domain",
        keyword_signals=["schedule", "appointment", "booking", "calendar", "slot",
                         "availability", "reservation"],
        tool_signals=["google_calendar", "cal_com", "calendly", "outlook_calendar"],
        import_signals=["google.oauth2", "googleapiclient", "caldav", "icalendar"],
        function_signals=["schedule_appointment", "book_slot", "check_availability",
                          "create_event", "manage_calendar", "find_slot"],
        class_signals=["Scheduler", "CalendarAgent", "AppointmentManager", "BookingAgent"],
        prompt_signals=["schedule an appointment", "book a meeting", "find a time",
                        "available slots", "calendar availability"],
        dir_signals=["scheduler", "calendar", "booking", "appointments"],
        confidence_base=0.88),

    TaxonomyEntry("reminder_generation", "Reminder Generation", "capability", parent="customer_domain",
        keyword_signals=["reminder", "notify", "notification", "alert", "remind"],
        function_signals=["send_reminder", "create_reminder", "schedule_notification",
                          "notify_user", "send_alert"],
        class_signals=["ReminderAgent", "NotificationManager"],
        prompt_signals=["send a reminder", "notify about", "set an alert"],
        dir_signals=["reminders", "notifications", "alerts"],
        confidence_base=0.80),

    # ── Customer Service ───────────────────────────────────────────────────────

    TaxonomyEntry("customer_support", "Customer Support", "capability", parent="customer_domain",
        keyword_signals=["customer", "support", "help", "ticket", "issue", "complaint",
                         "helpdesk", "service"],
        tool_signals=["zendesk", "freshdesk", "intercom", "hubspot", "salesforce"],
        import_signals=["zendesk", "freshdesk", "intercom_python"],
        function_signals=["handle_ticket", "resolve_issue", "respond_to_customer",
                          "process_complaint", "answer_support"],
        class_signals=["SupportAgent", "CustomerService", "HelpDeskAgent", "TicketHandler"],
        prompt_signals=["help the customer", "resolve the issue", "support ticket",
                        "customer problem", "assist the user"],
        dir_signals=["support", "helpdesk", "customer_service"],
        confidence_base=0.85),

    TaxonomyEntry("email_processing", "Email Processing", "capability", parent="customer_domain",
        keyword_signals=["email", "mail", "inbox", "compose", "reply", "draft"],
        tool_signals=["gmail", "outlook", "sendgrid", "mailgun", "smtp"],
        import_signals=["smtplib", "email", "sendgrid", "mailgun", "google.oauth2",
                        "exchangelib"],
        function_signals=["send_email", "read_email", "compose_email", "reply_to_email",
                          "process_email", "draft_email", "filter_inbox"],
        class_signals=["EmailAgent", "MailProcessor", "InboxManager"],
        dir_signals=["email", "mail", "inbox"],
        confidence_base=0.82),

    # ── Data & Analytics ───────────────────────────────────────────────────────

    TaxonomyEntry("data_analysis", "Data Analysis", "capability", parent="data_domain",
        keyword_signals=["analyze", "analysis", "statistics", "insights", "metrics",
                         "kpi", "dashboard"],
        import_signals=["pandas", "numpy", "scipy", "statsmodels", "polars"],
        function_signals=["analyze_data", "compute_statistics", "generate_insights",
                          "data_analysis", "explore_data", "compute_metrics"],
        class_signals=["DataAnalyst", "DataAgent", "AnalyticsEngine", "InsightGenerator"],
        dir_signals=["analytics", "analysis", "insights", "metrics"],
        confidence_base=0.80),

    TaxonomyEntry("data_visualization", "Data Visualization", "capability", parent="data_domain",
        keyword_signals=["visualize", "chart", "plot", "graph", "dashboard", "report"],
        import_signals=["matplotlib", "plotly", "seaborn", "bokeh", "altair", "streamlit"],
        function_signals=["create_chart", "plot_data", "visualize", "generate_report",
                          "make_graph", "render_chart"],
        class_signals=["Visualizer", "ChartGenerator", "ReportAgent"],
        dir_signals=["charts", "plots", "visualizations", "dashboard"],
        confidence_base=0.80),

    TaxonomyEntry("etl_pipeline", "ETL / Data Pipeline", "capability", parent="data_domain",
        keyword_signals=["etl", "pipeline", "transform", "load", "extract", "ingest"],
        import_signals=["airflow", "prefect", "dagster", "dbt", "great_expectations",
                        "sqlalchemy", "pyspark"],
        function_signals=["extract_data", "transform_data", "load_data", "run_pipeline",
                          "ingest", "process_batch"],
        class_signals=["ETLPipeline", "DataPipeline", "Transformer", "DataLoader"],
        dir_signals=["pipeline", "etl", "ingestion", "transform"],
        confidence_base=0.82),

    # ── SEO & Marketing ────────────────────────────────────────────────────────

    TaxonomyEntry("seo_optimization", "SEO Optimization", "capability", parent="marketing_domain",
        keyword_signals=["seo", "search engine", "ranking", "keyword", "backlink", "organic"],
        tool_signals=["semrush", "ahrefs", "moz", "google_search_console"],
        import_signals=["semrush", "ahrefs"],
        function_signals=["optimize_seo", "analyze_keywords", "check_rankings",
                          "generate_meta", "audit_seo", "keyword_research"],
        class_signals=["SEOAgent", "KeywordResearcher", "SEOOptimizer"],
        prompt_signals=["optimize for seo", "improve ranking", "keyword density",
                        "meta description", "seo audit"],
        dir_signals=["seo", "marketing", "keywords"],
        confidence_base=0.85),

    TaxonomyEntry("content_generation", "Content Generation", "capability", parent="marketing_domain",
        keyword_signals=["content", "write", "blog", "article", "copywriting", "post",
                         "newsletter", "social media"],
        function_signals=["generate_content", "write_article", "create_post",
                          "write_blog", "generate_copy", "draft_content"],
        class_signals=["ContentWriter", "ContentAgent", "Copywriter", "BlogWriter"],
        prompt_signals=["write a blog post", "create content", "draft an article",
                        "write copy for", "generate a post"],
        dir_signals=["content", "blog", "copywriting", "articles"],
        confidence_base=0.78),

    # ── Voice & Audio ──────────────────────────────────────────────────────────

    TaxonomyEntry("speech_to_text", "Speech-to-Text", "capability", parent="research_domain",
        keyword_signals=["speech", "transcribe", "transcript", "audio", "voice", "stt", "whisper"],
        tool_signals=["whisper", "deepgram", "assemblyai", "google_speech", "azure_speech"],
        import_signals=["whisper", "openai.audio", "deepgram", "assemblyai", "speech_recognition"],
        function_signals=["transcribe", "speech_to_text", "transcribe_audio", "convert_speech"],
        class_signals=["Transcriber", "SpeechAgent", "AudioProcessor"],
        dir_signals=["audio", "speech", "transcription", "voice"],
        confidence_base=0.88),

    TaxonomyEntry("text_to_speech", "Text-to-Speech", "capability", parent="research_domain",
        keyword_signals=["text to speech", "tts", "synthesize", "voice", "speak", "narrate"],
        tool_signals=["elevenlabs", "azure_tts", "google_tts", "openai_tts"],
        import_signals=["elevenlabs", "gtts", "pyttsx3"],
        function_signals=["text_to_speech", "synthesize_speech", "generate_audio", "speak"],
        class_signals=["TTSAgent", "VoiceSynthesizer", "Speaker"],
        dir_signals=["tts", "voice", "audio"],
        confidence_base=0.88),

    # ── Video ─────────────────────────────────────────────────────────────────

    TaxonomyEntry("video_processing", "Video Processing", "capability", parent="research_domain",
        keyword_signals=["video", "edit", "clip", "frame", "caption", "subtitle", "render"],
        tool_signals=["ffmpeg", "moviepy", "opencv"],
        import_signals=["cv2", "moviepy", "ffmpeg", "imageio"],
        function_signals=["process_video", "edit_video", "extract_frames", "add_captions",
                          "render_video", "clip_video"],
        class_signals=["VideoEditor", "VideoProcessor", "VideoAgent"],
        dir_signals=["video", "media", "editing"],
        confidence_base=0.88),

    # ── Security ──────────────────────────────────────────────────────────────

    TaxonomyEntry("security_scanning", "Security Scanning", "capability", parent="coding_domain",
        keyword_signals=["security", "vulnerability", "scan", "audit", "pentest", "cve",
                         "exploit", "injection"],
        tool_signals=["bandit", "safety", "snyk", "semgrep", "sonarqube", "owasp"],
        import_signals=["bandit", "safety", "semgrep"],
        function_signals=["scan_vulnerabilities", "security_audit", "check_security",
                          "find_vulnerabilities", "pentest"],
        class_signals=["SecurityScanner", "VulnerabilityDetector", "SecurityAgent"],
        dir_signals=["security", "scanning", "audit"],
        confidence_base=0.88),

    # ── Monitoring & Observability ─────────────────────────────────────────────

    TaxonomyEntry("monitoring", "Monitoring", "capability", parent="automation_domain",
        keyword_signals=["monitor", "observe", "alert", "metric", "log", "trace",
                         "health", "uptime", "sla"],
        tool_signals=["datadog", "prometheus", "grafana", "sentry", "cloudwatch",
                      "pagerduty", "newrelic"],
        import_signals=["datadog", "prometheus_client", "sentry_sdk", "opentelemetry"],
        function_signals=["monitor", "check_health", "send_alert", "track_metric",
                          "watch_service", "observe"],
        class_signals=["Monitor", "AlertSystem", "HealthChecker", "MonitoringAgent"],
        dir_signals=["monitoring", "observability", "alerts", "metrics"],
        confidence_base=0.85),

    # ── Deployment & Infrastructure ────────────────────────────────────────────

    TaxonomyEntry("deployment", "Deployment", "capability", parent="automation_domain",
        keyword_signals=["deploy", "deployment", "release", "rollout", "infrastructure",
                         "cloud", "kubernetes", "docker"],
        tool_signals=["docker", "kubernetes", "terraform", "ansible", "helm", "aws", "gcp"],
        import_signals=["docker", "kubernetes", "boto3", "paramiko"],
        function_signals=["deploy", "release", "rollout", "provision", "scale",
                          "deploy_service", "create_deployment"],
        class_signals=["DeploymentAgent", "InfraAgent", "DevOpsAgent"],
        dir_signals=["deploy", "infrastructure", "k8s", "docker"],
        confidence_base=0.82),

    TaxonomyEntry("ci_cd", "CI/CD Pipeline", "capability", parent="automation_domain",
        keyword_signals=["ci", "cd", "continuous integration", "continuous deployment",
                         "github actions", "jenkins", "gitlab ci"],
        import_signals=["github", "pygithub"],
        function_signals=["run_pipeline", "trigger_build", "deploy_to_staging",
                          "run_ci", "trigger_workflow"],
        class_signals=["CIAgent", "PipelineRunner", "BuildAgent"],
        dir_signals=["ci", "cd", "pipeline", ".github"],
        confidence_base=0.82),

    # ══════════════════════════════════════════════════════════════════════════
    # SKILLS (lower-level abilities, children of capabilities)
    # ══════════════════════════════════════════════════════════════════════════

    TaxonomyEntry("query_construction", "Query Construction", "skill", parent="web_search",
        keyword_signals=["query", "search query", "keyword extraction", "reformulate"],
        function_signals=["construct_query", "build_query", "format_query", "extract_keywords"],
        confidence_base=0.70),

    TaxonomyEntry("result_ranking", "Result Ranking", "skill", parent="web_search",
        keyword_signals=["rank", "score", "relevance", "rerank", "sort results"],
        function_signals=["rank_results", "score_relevance", "rerank", "filter_results"],
        confidence_base=0.68),

    TaxonomyEntry("source_validation", "Source Validation", "skill", parent="web_search",
        keyword_signals=["validate", "verify source", "fact check", "credibility"],
        function_signals=["validate_source", "verify_claim", "fact_check", "check_credibility"],
        confidence_base=0.72),

    TaxonomyEntry("entity_extraction", "Entity Extraction", "skill", parent="information_retrieval",
        keyword_signals=["entity", "ner", "named entity", "extract entity", "mention"],
        import_signals=["spacy", "nltk", "transformers"],
        function_signals=["extract_entities", "ner", "find_entities", "get_mentions"],
        confidence_base=0.75),

    TaxonomyEntry("text_chunking", "Text Chunking", "skill", parent="information_retrieval",
        keyword_signals=["chunk", "split text", "segment", "tokenize"],
        function_signals=["chunk_text", "split_document", "segment_text", "create_chunks"],
        import_signals=["langchain_text_splitters", "tiktoken"],
        confidence_base=0.72),

    TaxonomyEntry("sentiment_analysis", "Sentiment Analysis", "skill", parent="data_analysis",
        keyword_signals=["sentiment", "opinion", "positive", "negative", "emotion"],
        import_signals=["vadersentiment", "textblob"],
        function_signals=["analyze_sentiment", "sentiment_score", "classify_sentiment"],
        confidence_base=0.80),

    TaxonomyEntry("time_series_analysis", "Time Series Analysis", "skill", parent="forecasting",
        keyword_signals=["time series", "temporal", "sequence", "trend", "seasonality"],
        import_signals=["statsmodels", "prophet", "pandas"],
        function_signals=["analyze_time_series", "decompose_series", "compute_trend"],
        confidence_base=0.82),

    TaxonomyEntry("risk_management", "Risk Management", "skill", parent="portfolio_management",
        keyword_signals=["risk", "var", "sharpe", "drawdown", "exposure", "hedge"],
        function_signals=["compute_risk", "var_calculation", "sharpe_ratio", "max_drawdown"],
        confidence_base=0.82),

    TaxonomyEntry("decision_making", "Decision Making", "skill", parent="planning",
        keyword_signals=["decide", "decision", "choose", "select", "evaluate options"],
        function_signals=["make_decision", "evaluate_options", "select_action", "decide"],
        confidence_base=0.70),
]


# ── Pre-built lookup tables ───────────────────────────────────────────────────

def build_lookups() -> dict[str, dict]:
    """Build reverse-lookup maps for fast detection."""
    by_name: dict[str, TaxonomyEntry] = {}
    tool_to_capabilities: dict[str, list[str]] = {}
    import_to_capabilities: dict[str, list[str]] = {}
    keyword_to_capabilities: dict[str, list[str]] = {}
    function_to_capabilities: dict[str, list[str]] = {}
    class_to_capabilities: dict[str, list[str]] = {}

    for entry in TAXONOMY:
        by_name[entry.name] = entry

        for tool in entry.tool_signals:
            tool_to_capabilities.setdefault(tool.lower(), []).append(entry.name)

        for imp in entry.import_signals:
            import_to_capabilities.setdefault(imp.lower(), []).append(entry.name)

        for kw in entry.keyword_signals:
            keyword_to_capabilities.setdefault(kw.lower(), []).append(entry.name)

        for fn in entry.function_signals:
            function_to_capabilities.setdefault(fn.lower(), []).append(entry.name)

        for cls in entry.class_signals:
            class_to_capabilities.setdefault(cls.lower(), []).append(entry.name)

    return {
        "by_name": by_name,
        "tool": tool_to_capabilities,
        "import": import_to_capabilities,
        "keyword": keyword_to_capabilities,
        "function": function_to_capabilities,
        "class": class_to_capabilities,
    }


# ── Tool → capability map (for ToolMapper) ────────────────────────────────────

KNOWN_TOOLS: dict[str, dict] = {
    "tavily":            {"capability": "web_search",       "description": "Web search"},
    "serper":            {"capability": "web_search",       "description": "Google search API"},
    "duckduckgo":        {"capability": "web_search",       "description": "DuckDuckGo search"},
    "brave_search":      {"capability": "web_search",       "description": "Brave search"},
    "exa":               {"capability": "web_search",       "description": "Neural search"},
    "perplexity":        {"capability": "web_search",       "description": "Perplexity search"},
    "firecrawl":         {"capability": "information_retrieval", "description": "Web scraping"},
    "jina":              {"capability": "information_retrieval", "description": "Web reader"},
    "playwright":        {"capability": "information_retrieval", "description": "Browser automation"},
    "selenium":          {"capability": "information_retrieval", "description": "Browser automation"},
    "github":            {"capability": "code_generation",  "description": "GitHub API"},
    "e2b":               {"capability": "code_generation",  "description": "Code interpreter"},
    "codeinterpreter":   {"capability": "code_generation",  "description": "Code execution"},
    "gmail":             {"capability": "email_processing", "description": "Email"},
    "sendgrid":          {"capability": "email_processing", "description": "Email sending"},
    "google_calendar":   {"capability": "scheduling",       "description": "Calendar"},
    "calendly":          {"capability": "scheduling",       "description": "Scheduling"},
    "yfinance":          {"capability": "market_analysis",  "description": "Stock data"},
    "alpaca":            {"capability": "market_analysis",  "description": "Trading"},
    "polygon":           {"capability": "market_analysis",  "description": "Market data"},
    "ccxt":              {"capability": "market_analysis",  "description": "Crypto trading"},
    "whisper":           {"capability": "speech_to_text",   "description": "Speech recognition"},
    "deepgram":          {"capability": "speech_to_text",   "description": "Speech API"},
    "elevenlabs":        {"capability": "text_to_speech",   "description": "Voice synthesis"},
    "ffmpeg":            {"capability": "video_processing", "description": "Video processing"},
    "openai":            {"capability": "reasoning",        "description": "LLM"},
    "anthropic":         {"capability": "reasoning",        "description": "LLM"},
    "zendesk":           {"capability": "customer_support", "description": "Support ticketing"},
    "datadog":           {"capability": "monitoring",       "description": "Monitoring"},
    "prometheus":        {"capability": "monitoring",       "description": "Metrics"},
    "docker":            {"capability": "deployment",       "description": "Containerization"},
    "kubernetes":        {"capability": "deployment",       "description": "Orchestration"},
    "bandit":            {"capability": "security_scanning","description": "Security linter"},
    "pandas":            {"capability": "data_analysis",    "description": "Data analysis"},
    "matplotlib":        {"capability": "data_visualization","description": "Plotting"},
    "plotly":            {"capability": "data_visualization","description": "Interactive charts"},
}


# ── Model → capability map (for ModelMapper) ─────────────────────────────────

KNOWN_MODELS: dict[str, dict] = {
    "gpt-4":          {"capabilities": ["reasoning", "code_generation", "content_generation"]},
    "gpt-4o":         {"capabilities": ["reasoning", "code_generation", "data_analysis", "summarization"]},
    "gpt-4o-mini":    {"capabilities": ["reasoning", "summarization"]},
    "gpt-3.5-turbo":  {"capabilities": ["summarization", "customer_support"]},
    "o1":             {"capabilities": ["reasoning", "planning", "code_generation"]},
    "o1-mini":        {"capabilities": ["reasoning", "code_generation"]},
    "o3":             {"capabilities": ["reasoning", "planning"]},
    "claude-3":       {"capabilities": ["reasoning", "document_processing", "summarization"]},
    "claude-3-5":     {"capabilities": ["reasoning", "code_generation", "document_processing"]},
    "claude-3-opus":  {"capabilities": ["reasoning", "document_processing", "research_domain"]},
    "claude-3-haiku": {"capabilities": ["summarization", "customer_support"]},
    "gemini-1.5":     {"capabilities": ["reasoning", "video_processing", "data_analysis"]},
    "gemini-2":       {"capabilities": ["reasoning", "video_processing"]},
    "llama":          {"capabilities": ["reasoning", "code_generation"]},
    "mistral":        {"capabilities": ["reasoning", "summarization"]},
    "deepseek":       {"capabilities": ["code_generation", "reasoning"]},
    "qwen":           {"capabilities": ["code_generation", "reasoning"]},
    "whisper":        {"capabilities": ["speech_to_text"]},
}


# ── Memory systems ────────────────────────────────────────────────────────────

MEMORY_SIGNALS: dict[str, dict] = {
    "vector_memory": {
        "imports": ["chromadb", "pinecone", "weaviate", "qdrant_client", "milvus",
                    "pgvector", "faiss", "annoy", "langchain.vectorstores"],
        "classes": ["Chroma", "Pinecone", "Weaviate", "QdrantClient", "FAISS",
                    "VectorStore", "VectorMemory"],
        "keywords": ["vector", "embedding", "semantic", "similarity", "cosine"],
    },
    "graph_memory": {
        "imports": ["neo4j", "networkx", "py2neo", "arango", "redisgraph"],
        "classes": ["Neo4jGraph", "NetworkX", "GraphMemory", "KnowledgeGraph"],
        "keywords": ["knowledge graph", "graph memory", "node", "edge", "relationship"],
    },
    "redis_memory": {
        "imports": ["redis", "aioredis", "redis_om"],
        "classes": ["Redis", "RedisMemory", "RedisChatMessageHistory"],
        "keywords": ["redis", "cache", "session_store"],
    },
    "postgres_memory": {
        "imports": ["psycopg", "psycopg2", "asyncpg", "sqlalchemy"],
        "classes": ["PostgresMemory", "SQLChatMessageHistory"],
        "keywords": ["postgres", "postgresql", "sql_memory"],
    },
    "file_memory": {
        "imports": ["json", "pickle"],
        "classes": ["FileMemory", "JSONMemory", "FileStorage"],
        "keywords": ["file_memory", "persistent", "disk_cache"],
    },
    "in_memory": {
        "imports": [],
        "classes": ["InMemoryStore", "MemorySaver", "ConversationBufferMemory",
                    "InMemoryMemory", "DictMemory"],
        "keywords": ["in_memory", "in-memory", "buffer_memory", "conversation_memory"],
    },
    "workspace_memory": {
        "imports": ["workspace"],
        "classes": ["Workspace", "WorkspaceMemory", "AgentWorkspace"],
        "keywords": ["workspace", "working_memory", "scratchpad"],
    },
}


# ── Agent role signals ────────────────────────────────────────────────────────

ROLE_SIGNALS: dict[str, dict] = {
    "planner": {
        "keywords": ["plan", "planning", "planner", "strategy", "goal", "task_decompose",
                     "orchestrat"],
        "class_patterns": ["Planner", "PlanningAgent", "Orchestrator", "TaskPlanner",
                           "GoalAgent", "StrategyAgent"],
        "prompt_signals": ["create a plan", "plan the", "break down", "orchestrate"],
        "role_names": ["planner", "orchestrator", "task_manager", "coordinator"],
    },
    "researcher": {
        "keywords": ["research", "search", "information", "gather", "find", "investigate"],
        "class_patterns": ["Researcher", "ResearchAgent", "InfoGatherer", "SearchAgent",
                           "InvestigationAgent"],
        "prompt_signals": ["research", "find information", "gather data", "search for"],
        "role_names": ["researcher", "searcher", "investigator", "gatherer"],
    },
    "executor": {
        "keywords": ["execute", "run", "perform", "action", "implement", "do"],
        "class_patterns": ["Executor", "ActionAgent", "TaskExecutor", "Runner",
                           "ImplementationAgent"],
        "prompt_signals": ["execute", "perform the action", "run the task", "implement"],
        "role_names": ["executor", "doer", "implementer", "action_agent"],
    },
    "reviewer": {
        "keywords": ["review", "check", "verify", "validate", "quality", "approve"],
        "class_patterns": ["Reviewer", "QualityChecker", "Validator", "ApprovalAgent"],
        "prompt_signals": ["review this", "check the quality", "validate", "approve"],
        "role_names": ["reviewer", "checker", "validator", "quality_agent"],
    },
    "critic": {
        "keywords": ["critic", "critique", "feedback", "evaluate", "assess", "judge"],
        "class_patterns": ["Critic", "CriticAgent", "FeedbackAgent", "Evaluator"],
        "prompt_signals": ["critique", "provide feedback", "evaluate the", "assess"],
        "role_names": ["critic", "evaluator", "judge"],
    },
    "coordinator": {
        "keywords": ["coordinate", "manage", "supervise", "delegate", "assign"],
        "class_patterns": ["Coordinator", "Manager", "Supervisor", "Delegator"],
        "prompt_signals": ["coordinate", "manage the agents", "delegate to", "assign task"],
        "role_names": ["coordinator", "manager", "supervisor"],
    },
    "memory_agent": {
        "keywords": ["memory", "remember", "store", "recall", "retrieve", "knowledge"],
        "class_patterns": ["MemoryAgent", "KnowledgeAgent", "RecallAgent"],
        "prompt_signals": ["remember this", "store in memory", "recall from", "knowledge base"],
        "role_names": ["memory", "knowledge", "recall_agent"],
    },
    "analyst": {
        "keywords": ["analyze", "analysis", "data", "insights", "metrics", "statistics"],
        "class_patterns": ["Analyst", "DataAnalyst", "AnalysisAgent", "InsightAgent"],
        "prompt_signals": ["analyze this", "provide analysis", "data insights"],
        "role_names": ["analyst", "data_agent", "insights_agent"],
    },
    "generator": {
        "keywords": ["generate", "create", "write", "produce", "draft", "compose"],
        "class_patterns": ["Generator", "Writer", "ContentAgent", "CreativeAgent"],
        "prompt_signals": ["generate", "write a", "create content", "produce"],
        "role_names": ["generator", "writer", "creator", "composer"],
    },
}


# Singleton lookups (built once at module load)
_LOOKUPS: dict[str, dict] | None = None


def get_lookups() -> dict[str, dict]:
    global _LOOKUPS
    if _LOOKUPS is None:
        _LOOKUPS = build_lookups()
    return _LOOKUPS
