"""
Parts 2-8: All Discovery Engines for the Universal Agent Importer.

Every engine is static-analysis only — never executes unknown code.
All findings are evidence-based and traceable.

Engines:
  Part 2 — Framework Detector (extends existing runtime framework_detector)
  Part 4 — Tool Discoverer
  Part 5 — Model Discoverer
  Part 6 — Memory Discoverer
  Part 7 — Runtime Requirements Analyzer
  Part 8 — Secrets Requirements Detector
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# SHARED: Collected evidence atom
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Evidence:
    source_file: str
    source_line: int
    signal_type: str   # import | pattern | config | package | comment
    signal_value: str
    confidence: float  # 0-1


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: FRAMEWORK DETECTION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class FrameworkDetectionResult:
    primary_framework: str
    confidence: float
    all_frameworks: list[dict]   # [{framework, confidence, evidence_count}]
    evidence: list[Evidence]
    is_multi_framework: bool


# Extended framework signatures (extends existing runtime FrameworkDetector)
_FRAMEWORK_SIGNATURES: dict[str, dict] = {
    "langgraph": {
        "packages": ["langgraph", "langgraph-checkpoint"],
        "imports": ["langgraph", "StateGraph", "CompiledStateGraph", "MessageGraph"],
        "patterns": [r"StateGraph\s*\(", r"\.add_node\s*\(", r"\.compile\s*\(", r"END\b", r"START\b"],
        "config_files": ["langgraph.json"],
        "weight": 1.0,
    },
    "crewai": {
        "packages": ["crewai", "crewai-tools"],
        "imports": ["crewai", "Crew", "Agent", "Task", "Process"],
        "patterns": [r"Crew\s*\(", r"@agent\b", r"@task\b", r"kickoff\s*\(", r"CrewBase"],
        "config_files": ["crew.yaml", ".crewai"],
        "weight": 1.0,
    },
    "openai_agents": {
        "packages": ["openai-agents", "agents"],
        "imports": ["agents", "openai_agents", "Runner", "Swarm"],
        "patterns": [r"Agent\s*\(.*model=", r"Runner\.run\s*\(", r"@agent\.tool", r"handoff\s*\("],
        "config_files": [],
        "weight": 1.0,
    },
    "pydantic_ai": {
        "packages": ["pydantic-ai", "pydantic_ai"],
        "imports": ["pydantic_ai"],
        "patterns": [r"Agent\s*\(", r"@agent\.tool", r"RunContext", r"\.run_sync\s*\("],
        "config_files": [],
        "weight": 1.0,
    },
    "autogen": {
        "packages": ["pyautogen", "autogen-agentchat", "autogen"],
        "imports": ["autogen"],
        "patterns": [r"ConversableAgent\s*\(", r"AssistantAgent\s*\(", r"UserProxyAgent\s*\(", r"initiate_chat\s*\("],
        "config_files": ["OAI_CONFIG_LIST"],
        "weight": 1.0,
    },
    "semantic_kernel": {
        "packages": ["semantic-kernel"],
        "imports": ["semantic_kernel"],
        "patterns": [r"Kernel\s*\(", r"@kernel_function", r"sk\.Kernel", r"KernelPlugin"],
        "config_files": [],
        "weight": 1.0,
    },
    "haystack": {
        "packages": ["haystack-ai", "farm-haystack"],
        "imports": ["haystack"],
        "patterns": [r"Pipeline\s*\(", r"\.add_component\s*\(", r"component\s*=", r"OpenAIGenerator"],
        "config_files": [],
        "weight": 1.0,
    },
    "llama_index": {
        "packages": ["llama-index", "llama_index", "llama-index-core"],
        "imports": ["llama_index", "llama-index"],
        "patterns": [r"VectorStoreIndex\s*\(", r"QueryEngine", r"ReActAgent", r"LlamaIndex"],
        "config_files": [],
        "weight": 0.9,
    },
    "langchain": {
        "packages": ["langchain", "langchain-core", "langchain-community"],
        "imports": ["langchain"],
        "patterns": [r"AgentExecutor\s*\(", r"create_.*_agent\s*\(", r"LLMChain\s*\(", r"ChatOpenAI\s*\("],
        "config_files": [],
        "weight": 0.9,
    },
    "dspy": {
        "packages": ["dspy-ai", "dspy"],
        "imports": ["dspy"],
        "patterns": [r"dspy\.Signature", r"dspy\.Module", r"ChainOfThought", r"dspy\.Predict"],
        "config_files": [],
        "weight": 0.9,
    },
    "fastapi": {
        "packages": ["fastapi"],
        "imports": ["fastapi"],
        "patterns": [r"app\s*=\s*FastAPI\s*\(", r"@app\.(post|get|put)\s*\(", r"APIRouter"],
        "config_files": [],
        "weight": 0.7,
    },
}

_SIGNAL_WEIGHTS = {
    "config_files": 0.40, "packages": 0.30, "imports": 0.20, "patterns": 0.10,
}


class FrameworkDetector:
    def detect(self, source_text: str, file_list: list[str],
               requirements: list[str], config_files: set[str]) -> FrameworkDetectionResult:
        scores: dict[str, float] = {}
        evidence_map: dict[str, list[Evidence]] = {}

        for fw, sig in _FRAMEWORK_SIGNATURES.items():
            score = 0.0
            evs: list[Evidence] = []

            # Config file signals (strongest)
            for cf in sig["config_files"]:
                if cf in config_files:
                    score += _SIGNAL_WEIGHTS["config_files"] * sig["weight"]
                    evs.append(Evidence("config", 0, "config", cf, 0.95))

            # Package signals
            for pkg in sig["packages"]:
                if any(pkg.lower() in req.lower() for req in requirements):
                    score += _SIGNAL_WEIGHTS["packages"] * sig["weight"]
                    evs.append(Evidence("requirements.txt", 0, "package", pkg, 0.90))

            # Import signals
            for imp in sig["imports"]:
                count = len(re.findall(rf'\bimport\s+{re.escape(imp)}\b|\bfrom\s+{re.escape(imp)}\b', source_text))
                if count > 0:
                    score += _SIGNAL_WEIGHTS["imports"] * sig["weight"] * min(count * 0.3, 1.0)
                    evs.append(Evidence("source", 0, "import", f"import {imp}", min(0.85, 0.50 + count * 0.05)))

            # Code pattern signals
            for pattern in sig["patterns"]:
                matches = re.findall(pattern, source_text)
                if matches:
                    score += _SIGNAL_WEIGHTS["patterns"] * sig["weight"] * min(len(matches) * 0.5, 1.0)
                    evs.append(Evidence("source", 0, "pattern", pattern[:40], 0.80))

            if score > 0:
                scores[fw] = min(score, 1.0)
                evidence_map[fw] = evs

        if not scores:
            return FrameworkDetectionResult(
                primary_framework="custom", confidence=0.30,
                all_frameworks=[{"framework": "custom", "confidence": 30, "evidence_count": 0}],
                evidence=[], is_multi_framework=False,
            )

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        primary, primary_score = ranked[0]
        confidence = min(primary_score * 100, 99)

        all_fw = [
            {"framework": fw, "confidence": round(sc * 100, 1), "evidence_count": len(evidence_map.get(fw, []))}
            for fw, sc in ranked if sc > 0.05
        ]

        is_multi = len([f for f in all_fw if f["confidence"] > 30]) > 1

        return FrameworkDetectionResult(
            primary_framework=primary,
            confidence=round(confidence, 1),
            all_frameworks=all_fw,
            evidence=evidence_map.get(primary, []),
            is_multi_framework=is_multi,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: TOOL DISCOVERY ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DiscoveredTool:
    name: str
    category: str
    confidence: float
    evidence: list[str]
    description: str
    requires_api_key: bool


# Tool signature library
_TOOL_SIGNATURES: dict[str, dict] = {
    "tavily": {"cat": "search", "pkgs": ["tavily-python", "tavily"], "imports": ["tavily"], "patterns": [r"TavilyClient\b", r"tavily\.search"], "key": True, "desc": "AI-optimised web search"},
    "serper": {"cat": "search", "pkgs": ["serper"], "imports": ["serper"], "patterns": [r"serper", r"SerperSearch"], "key": True, "desc": "Google Search API"},
    "google_search": {"cat": "search", "pkgs": ["googlesearch"], "imports": ["googlesearch"], "patterns": [r"google\.search\b", r"GoogleSearch"], "key": False, "desc": "Google Search"},
    "exa": {"cat": "search", "pkgs": ["exa-py"], "imports": ["exa_py", "Exa"], "patterns": [r"Exa\s*\(", r"exa\.search"], "key": True, "desc": "Neural search"},
    "openai": {"cat": "model", "pkgs": ["openai"], "imports": ["openai"], "patterns": [r"OpenAI\s*\(", r"openai\.ChatCompletion", r"AsyncOpenAI"], "key": True, "desc": "OpenAI API"},
    "anthropic": {"cat": "model", "pkgs": ["anthropic"], "imports": ["anthropic"], "patterns": [r"Anthropic\s*\(", r"anthropic\.messages"], "key": True, "desc": "Anthropic Claude API"},
    "twilio": {"cat": "communication", "pkgs": ["twilio"], "imports": ["twilio"], "patterns": [r"TwilioRestClient\b", r"twilio\.rest", r"Client\s*\(\s*account_sid"], "key": True, "desc": "SMS/Voice"},
    "sendgrid": {"cat": "email", "pkgs": ["sendgrid"], "imports": ["sendgrid"], "patterns": [r"SendGridAPIClient\b", r"sendgrid\.helpers"], "key": True, "desc": "Email delivery"},
    "stripe": {"cat": "payments", "pkgs": ["stripe"], "imports": ["stripe"], "patterns": [r"stripe\.", r"stripe\.PaymentIntent", r"stripe\.Charge"], "key": True, "desc": "Payment processing"},
    "github": {"cat": "development", "pkgs": ["PyGithub", "github"], "imports": ["github"], "patterns": [r"Github\s*\(", r"PyGithub"], "key": True, "desc": "GitHub API"},
    "slack": {"cat": "communication", "pkgs": ["slack-sdk", "slack_sdk"], "imports": ["slack_sdk"], "patterns": [r"WebClient\s*\(", r"slack_sdk\.web"], "key": True, "desc": "Slack messaging"},
    "discord": {"cat": "communication", "pkgs": ["discord.py", "discord"], "imports": ["discord"], "patterns": [r"discord\.Client\b", r"discord\.Bot\b"], "key": True, "desc": "Discord bot"},
    "binance": {"cat": "trading", "pkgs": ["python-binance", "binance"], "imports": ["binance"], "patterns": [r"Client\s*\(.*binance", r"BinanceSocketManager"], "key": True, "desc": "Binance trading"},
    "ccxt": {"cat": "trading", "pkgs": ["ccxt"], "imports": ["ccxt"], "patterns": [r"ccxt\.", r"ccxt\.binance\b", r"ccxt\.coinbase\b"], "key": True, "desc": "Crypto exchanges"},
    "yfinance": {"cat": "finance", "pkgs": ["yfinance"], "imports": ["yfinance"], "patterns": [r"yf\.download\b", r"yfinance\.Ticker\b"], "key": False, "desc": "Yahoo Finance data"},
    "alpaca": {"cat": "trading", "pkgs": ["alpaca-py", "alpaca-trade-api"], "imports": ["alpaca"], "patterns": [r"alpaca\.TradingClient\b", r"alpaca_trade_api"], "key": True, "desc": "Alpaca trading"},
    "playwright": {"cat": "browser", "pkgs": ["playwright"], "imports": ["playwright"], "patterns": [r"playwright\.chromium", r"async_playwright", r"Browser\s*\("], "key": False, "desc": "Browser automation"},
    "selenium": {"cat": "browser", "pkgs": ["selenium"], "imports": ["selenium"], "patterns": [r"webdriver\.", r"ChromeDriver", r"FirefoxOptions"], "key": False, "desc": "Browser automation"},
    "requests": {"cat": "http", "pkgs": ["requests"], "imports": ["requests"], "patterns": [r"requests\.get\b", r"requests\.post\b", r"requests\.Session"], "key": False, "desc": "HTTP client"},
    "httpx": {"cat": "http", "pkgs": ["httpx"], "imports": ["httpx"], "patterns": [r"httpx\.AsyncClient\b", r"httpx\.get\b"], "key": False, "desc": "Async HTTP client"},
    "postgres": {"cat": "database", "pkgs": ["psycopg2", "asyncpg", "psycopg"], "imports": ["psycopg2", "asyncpg"], "patterns": [r"psycopg2\.connect\b", r"asyncpg\.create_pool\b"], "key": True, "desc": "PostgreSQL"},
    "redis": {"cat": "cache", "pkgs": ["redis"], "imports": ["redis"], "patterns": [r"redis\.Redis\b", r"Redis\s*\(\s*host"], "key": False, "desc": "Redis cache"},
    "firecrawl": {"cat": "scraping", "pkgs": ["firecrawl-py"], "imports": ["firecrawl"], "patterns": [r"FirecrawlApp\b", r"firecrawl\.scrape"], "key": True, "desc": "Web scraping"},
    "whisper": {"cat": "speech", "pkgs": ["openai-whisper", "whisper"], "imports": ["whisper"], "patterns": [r"whisper\.load_model\b", r"openai\.audio\.transcriptions"], "key": False, "desc": "Speech recognition"},
    "elevenlabs": {"cat": "speech", "pkgs": ["elevenlabs"], "imports": ["elevenlabs"], "patterns": [r"ElevenLabs\s*\(", r"generate\s*\(.*voice"], "key": True, "desc": "Text-to-speech"},
    "calendar": {"cat": "productivity", "pkgs": ["google-api-python-client"], "imports": ["googleapiclient"], "patterns": [r"calendar_service\b", r"service\.events\(\)"], "key": True, "desc": "Google Calendar"},
    "notion": {"cat": "productivity", "pkgs": ["notion-client"], "imports": ["notion_client"], "patterns": [r"NotionClient\b", r"notion\.databases"], "key": True, "desc": "Notion API"},
    "jira": {"cat": "project", "pkgs": ["jira"], "imports": ["jira"], "patterns": [r"JIRA\s*\(", r"jira\.issue\b"], "key": True, "desc": "Jira project management"},
    "docker_sdk": {"cat": "infrastructure", "pkgs": ["docker"], "imports": ["docker"], "patterns": [r"docker\.from_env\b", r"client\.containers"], "key": False, "desc": "Docker SDK"},
}


class ToolDiscoverer:
    def discover(self, source_text: str, requirements: list[str]) -> list[DiscoveredTool]:
        tools: list[DiscoveredTool] = []
        seen: set[str] = set()

        for tool_id, sig in _TOOL_SIGNATURES.items():
            if tool_id in seen:
                continue
            confidence = 0.0
            evidence: list[str] = []

            # Package match (strong signal)
            for pkg in sig.get("pkgs", []):
                if any(pkg.lower() in r.lower() for r in requirements):
                    confidence += 0.50
                    evidence.append(f"package: {pkg}")

            # Import match
            for imp in sig.get("imports", []):
                if re.search(rf'\b{re.escape(imp)}\b', source_text):
                    confidence += 0.30
                    evidence.append(f"import: {imp}")

            # Pattern match
            for pattern in sig.get("patterns", []):
                if re.search(pattern, source_text):
                    confidence += 0.20
                    evidence.append(f"pattern: {pattern[:40]}")

            if confidence >= 0.30:
                seen.add(tool_id)
                tools.append(DiscoveredTool(
                    name=tool_id,
                    category=sig["cat"],
                    confidence=min(confidence, 1.0),
                    evidence=evidence[:3],
                    description=sig.get("desc", ""),
                    requires_api_key=sig.get("key", False),
                ))

        # Sort by confidence
        tools.sort(key=lambda t: t.confidence, reverse=True)
        return tools


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: MODEL DISCOVERY ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DiscoveredModel:
    model_id: str
    provider: str
    confidence: float
    evidence: list[str]
    is_local: bool
    context_window: Optional[int]
    estimated_cost_tier: str  # free | low | medium | high


_MODEL_PATTERNS: list[tuple[str, str, str, bool, Optional[int], str]] = [
    # (pattern, model_id, provider, is_local, context, cost_tier)
    (r"gpt-4o\b", "gpt-4o", "openai", False, 128000, "high"),
    (r"gpt-4o-mini\b", "gpt-4o-mini", "openai", False, 128000, "low"),
    (r"gpt-4-turbo\b", "gpt-4-turbo", "openai", False, 128000, "high"),
    (r"gpt-3\.5-turbo\b", "gpt-3.5-turbo", "openai", False, 16000, "low"),
    (r"o1-mini\b", "o1-mini", "openai", False, 128000, "medium"),
    (r"o1\b(?!-mini)", "o1", "openai", False, 128000, "high"),
    (r"claude-3-5-sonnet\b|claude-3\.5-sonnet\b", "claude-3-5-sonnet", "anthropic", False, 200000, "high"),
    (r"claude-3-opus\b", "claude-3-opus", "anthropic", False, 200000, "high"),
    (r"claude-3-haiku\b", "claude-3-haiku", "anthropic", False, 200000, "low"),
    (r"claude-3-sonnet\b", "claude-3-sonnet", "anthropic", False, 200000, "medium"),
    (r"gemini-1\.5-pro\b", "gemini-1.5-pro", "google", False, 1000000, "medium"),
    (r"gemini-2\b", "gemini-2", "google", False, 1000000, "medium"),
    (r"llama[-_]?3\b", "llama-3", "meta", True, 8192, "free"),
    (r"mistral\b", "mistral", "mistral", False, 32000, "low"),
    (r"deepseek\b", "deepseek", "deepseek", False, 128000, "low"),
    (r"qwen\b", "qwen", "alibaba", True, 32768, "free"),
    (r"gemma\b", "gemma", "google", True, 8192, "free"),
    (r"ollama\b", "ollama", "ollama", True, None, "free"),
]

_PROVIDER_PATTERNS: dict[str, list[str]] = {
    "openai": [r"OpenAI\s*\(", r"AsyncOpenAI\s*\(", r"OPENAI_API_KEY"],
    "anthropic": [r"Anthropic\s*\(", r"ANTHROPIC_API_KEY", r"anthropic\.messages"],
    "google": [r"genai\.configure\b", r"GOOGLE_API_KEY", r"GenerativeModel"],
    "ollama": [r"ollama\b", r"localhost:11434"],
}


class ModelDiscoverer:
    def discover(self, source_text: str, requirements: list[str]) -> list[DiscoveredModel]:
        models: list[DiscoveredModel] = []
        seen: set[str] = set()

        # Direct model string detection
        for pattern, model_id, provider, is_local, ctx, cost in _MODEL_PATTERNS:
            if re.search(pattern, source_text, re.IGNORECASE):
                if model_id not in seen:
                    seen.add(model_id)
                    models.append(DiscoveredModel(
                        model_id=model_id, provider=provider,
                        confidence=0.90, evidence=[f"pattern: {pattern[:40]}"],
                        is_local=is_local, context_window=ctx, estimated_cost_tier=cost,
                    ))

        # Provider-level detection (when specific model not mentioned)
        for provider, patterns in _PROVIDER_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, source_text):
                    # Check if we already have a model for this provider
                    if not any(m.provider == provider for m in models):
                        models.append(DiscoveredModel(
                            model_id=f"{provider}_unspecified", provider=provider,
                            confidence=0.60, evidence=[f"provider_pattern: {pat[:40]}"],
                            is_local=provider == "ollama",
                            context_window=None, estimated_cost_tier="unknown",
                        ))
                    break

        models.sort(key=lambda m: m.confidence, reverse=True)
        return models


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: MEMORY DISCOVERY ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DiscoveredMemory:
    system: str
    memory_type: str  # vector | relational | kv | graph | workspace
    confidence: float
    evidence: list[str]
    description: str


_MEMORY_SIGNATURES: dict[str, dict] = {
    "qdrant": {"type": "vector", "pkgs": ["qdrant-client"], "imports": ["qdrant_client"], "patterns": [r"QdrantClient\b", r"qdrant_client\.models"], "desc": "Qdrant vector DB"},
    "chroma": {"type": "vector", "pkgs": ["chromadb"], "imports": ["chromadb"], "patterns": [r"chromadb\.Client\b", r"PersistentClient\b", r"chromadb\.Collection"], "desc": "ChromaDB vector store"},
    "pinecone": {"type": "vector", "pkgs": ["pinecone-client", "pinecone"], "imports": ["pinecone"], "patterns": [r"pinecone\.init\b", r"Pinecone\s*\(", r"pinecone\.Index"], "desc": "Pinecone vector DB"},
    "faiss": {"type": "vector", "pkgs": ["faiss-cpu", "faiss-gpu"], "imports": ["faiss"], "patterns": [r"faiss\.IndexFlatL2\b", r"faiss\.read_index\b"], "desc": "FAISS vector search"},
    "weaviate": {"type": "vector", "pkgs": ["weaviate-client"], "imports": ["weaviate"], "patterns": [r"weaviate\.connect\b", r"WeaviateClient\b"], "desc": "Weaviate vector DB"},
    "redis": {"type": "kv", "pkgs": ["redis"], "imports": ["redis"], "patterns": [r"redis\.Redis\b", r"redis\.StrictRedis\b", r"Redis\s*\(.*host"], "desc": "Redis key-value store"},
    "postgres": {"type": "relational", "pkgs": ["psycopg2", "asyncpg"], "imports": ["psycopg2", "asyncpg"], "patterns": [r"psycopg2\.connect\b", r"asyncpg\.connect\b"], "desc": "PostgreSQL database"},
    "sqlite": {"type": "relational", "pkgs": ["sqlite3"], "imports": ["sqlite3"], "patterns": [r"sqlite3\.connect\b", r"\.db\b.*sqlite"], "desc": "SQLite database"},
    "mongodb": {"type": "document", "pkgs": ["pymongo", "motor"], "imports": ["pymongo", "motor"], "patterns": [r"MongoClient\s*\(", r"motor\.motor_asyncio"], "desc": "MongoDB document store"},
    "neo4j": {"type": "graph", "pkgs": ["neo4j"], "imports": ["neo4j"], "patterns": [r"Neo4j\s*\(", r"GraphDatabase\.driver\b"], "desc": "Neo4j graph database"},
    "langgraph_checkpointer": {"type": "workspace", "pkgs": ["langgraph-checkpoint"], "imports": ["langgraph.checkpoint"], "patterns": [r"MemorySaver\b", r"SqliteSaver\b", r"checkpointer\s*="], "desc": "LangGraph checkpoint memory"},
    "in_memory": {"type": "workspace", "pkgs": [], "imports": [], "patterns": [r"InMemoryStore\b", r"ConversationBufferMemory\b", r"dict\s*\(\s*\)", r"messages\s*=\s*\[\]"], "desc": "In-memory storage"},
    "mem0": {"type": "semantic", "pkgs": ["mem0ai"], "imports": ["mem0"], "patterns": [r"Memory\s*\(\s*\)", r"m\.add\b", r"m\.search\b"], "desc": "Mem0 semantic memory"},
    "zep": {"type": "semantic", "pkgs": ["zep-python"], "imports": ["zep_python"], "patterns": [r"ZepClient\b", r"zep_client\.memory"], "desc": "Zep memory layer"},
}


class MemoryDiscoverer:
    def discover(self, source_text: str, requirements: list[str]) -> list[DiscoveredMemory]:
        found: list[DiscoveredMemory] = []
        seen: set[str] = set()

        for sys_name, sig in _MEMORY_SIGNATURES.items():
            confidence = 0.0
            evidence: list[str] = []

            for pkg in sig.get("pkgs", []):
                if any(pkg.lower() in r.lower() for r in requirements):
                    confidence += 0.50
                    evidence.append(f"package: {pkg}")

            for imp in sig.get("imports", []):
                if imp and re.search(rf'\b{re.escape(imp)}\b', source_text):
                    confidence += 0.30
                    evidence.append(f"import: {imp}")

            for pat in sig.get("patterns", []):
                if re.search(pat, source_text):
                    confidence += 0.20
                    evidence.append(f"pattern: {pat[:40]}")

            if confidence >= 0.20 and sys_name not in seen:
                seen.add(sys_name)
                found.append(DiscoveredMemory(
                    system=sys_name, memory_type=sig["type"],
                    confidence=min(confidence, 1.0),
                    evidence=evidence[:3], description=sig.get("desc", ""),
                ))

        found.sort(key=lambda m: m.confidence, reverse=True)
        return found


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 7 & 8: RUNTIME + SECRETS REQUIREMENTS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RuntimeProfile:
    python_version: Optional[str]
    node_version: Optional[str]
    requires_docker: bool
    requires_gpu: bool
    requires_external_db: bool
    key_dependencies: list[str]
    env_vars_referenced: list[str]
    estimated_memory_mb: int
    estimated_cpu_cores: float


@dataclass
class SecretRequirement:
    name: str           # e.g., OPENAI_API_KEY
    secret_type: str    # api_key | database_url | oauth_token | webhook_secret | custom
    required: bool
    description: str
    evidence: str       # where it was found


_SECRET_PATTERNS: list[tuple[str, str, str, str]] = [
    (r'os\.environ\.get\s*\(\s*["\']([A-Z_]{5,})["\']', "env_get", "custom", "os.environ.get"),
    (r'os\.getenv\s*\(\s*["\']([A-Z_]{5,})["\']', "env_get", "custom", "os.getenv"),
    (r'getenv\s*\(\s*["\']([A-Z_]{5,})["\']', "env_get", "custom", "getenv"),
    (r'process\.env\.([A-Z_]{5,})', "env_access", "custom", "process.env"),
    (r'"([A-Z_]*API_KEY[A-Z_]*)"', "api_key_literal", "api_key", "API_KEY string"),
    (r'"([A-Z_]*SECRET[A-Z_]*)"', "secret_literal", "webhook_secret", "SECRET string"),
    (r'"([A-Z_]*TOKEN[A-Z_]*)"', "token_literal", "oauth_token", "TOKEN string"),
    (r'"([A-Z_]*DATABASE_URL[A-Z_]*)"', "db_url_literal", "database_url", "DATABASE_URL"),
    (r'"([A-Z_]*DB_URL[A-Z_]*)"', "db_url_literal", "database_url", "DB_URL"),
]

_SECRET_TYPE_MAP: dict[str, str] = {
    "OPENAI_API_KEY": "api_key", "ANTHROPIC_API_KEY": "api_key", "GOOGLE_API_KEY": "api_key",
    "STRIPE_SECRET_KEY": "api_key", "TWILIO_AUTH_TOKEN": "oauth_token",
    "GITHUB_TOKEN": "oauth_token", "SLACK_BOT_TOKEN": "oauth_token",
    "DATABASE_URL": "database_url", "REDIS_URL": "database_url",
    "WEBHOOK_SECRET": "webhook_secret", "JWT_SECRET": "webhook_secret",
}

_WELL_KNOWN_SECRETS = {
    "OPENAI_API_KEY": "OpenAI API key for LLM access",
    "ANTHROPIC_API_KEY": "Anthropic Claude API key",
    "GOOGLE_API_KEY": "Google AI/Maps/Services API key",
    "SERPER_API_KEY": "Serper Google Search API key",
    "TAVILY_API_KEY": "Tavily search API key",
    "STRIPE_SECRET_KEY": "Stripe payment processing key",
    "TWILIO_AUTH_TOKEN": "Twilio SMS/voice authentication token",
    "TWILIO_ACCOUNT_SID": "Twilio account identifier",
    "GITHUB_TOKEN": "GitHub personal access token",
    "SLACK_BOT_TOKEN": "Slack bot OAuth token",
    "DATABASE_URL": "Primary database connection string",
    "REDIS_URL": "Redis connection URL",
    "POLYGON_API_KEY": "Polygon.io market data API key",
    "BINANCE_API_KEY": "Binance exchange API key",
    "BINANCE_SECRET_KEY": "Binance exchange secret key",
    "ALPACA_API_KEY": "Alpaca trading API key",
    "ALPACA_SECRET_KEY": "Alpaca trading secret key",
    "SENDGRID_API_KEY": "SendGrid email API key",
    "ELEVENLABS_API_KEY": "ElevenLabs TTS API key",
    "DEEPGRAM_API_KEY": "Deepgram speech API key",
    "FIRECRAWL_API_KEY": "Firecrawl web scraping key",
}


class RuntimeAnalyzer:
    def analyze(self, source_text: str, requirements: list[str],
                file_list: list[str]) -> RuntimeProfile:
        # Python version
        py_ver = None
        for req in requirements:
            m = re.search(r'python_requires\s*=\s*["\']>=?\s*(\d+\.\d+)', req)
            if m: py_ver = m.group(1); break
        for f in file_list:
            if ".python-version" in f or "Pipfile" in f: break
        if not py_ver:
            if "3.12" in source_text: py_ver = "3.12"
            elif "3.11" in source_text: py_ver = "3.11"
            elif "3.10" in source_text: py_ver = "3.10"
            else: py_ver = "3.11"

        # Docker / GPU
        requires_docker = any("Dockerfile" in f or "docker-compose" in f for f in file_list)
        requires_gpu = bool(re.search(r'\btorch\.cuda\b|\bGPU\b|\bcuda\b|\bvllm\b', source_text))
        requires_db = bool(re.search(r'psycopg2|asyncpg|sqlalchemy|motor\.motor', source_text))

        # Key dependencies (most important)
        key_deps = [r.split("==")[0].split(">=")[0].strip() for r in requirements
                    if r and not r.startswith("#") and len(r.strip()) > 2][:20]

        # Memory estimate
        mem_mb = 512
        if requires_gpu: mem_mb = 8192
        elif any("torch" in d.lower() or "tensorflow" in d.lower() for d in key_deps): mem_mb = 2048
        elif len(key_deps) > 30: mem_mb = 1024

        # CPU
        cpu = 2.0 if requires_gpu else 1.0

        return RuntimeProfile(
            python_version=py_ver, node_version=None,
            requires_docker=requires_docker, requires_gpu=requires_gpu,
            requires_external_db=requires_db,
            key_dependencies=key_deps[:10],
            env_vars_referenced=[],  # filled by SecretDetector
            estimated_memory_mb=mem_mb,
            estimated_cpu_cores=cpu,
        )


class SecretDetector:
    """
    Detects required secrets by name only — NEVER reads values.
    """

    def detect(self, source_text: str, file_contents: dict[str, str]) -> list[SecretRequirement]:
        found: dict[str, SecretRequirement] = {}

        for text_content in [source_text] + list(file_contents.values()):
            for pattern, _, _, location in _SECRET_PATTERNS:
                for m in re.finditer(pattern, text_content):
                    name = m.group(1).upper()
                    if len(name) < 5 or name in found:
                        continue
                    # Skip obviously non-secret names
                    if re.match(r'^[A-Z]{1,3}$|^TEST_|^DEBUG_|^LOG_', name):
                        continue

                    secret_type = _SECRET_TYPE_MAP.get(name, "api_key" if "KEY" in name else
                                                         "database_url" if "URL" in name or "DB" in name else
                                                         "oauth_token" if "TOKEN" in name else "custom")
                    description = _WELL_KNOWN_SECRETS.get(name, f"Required environment variable: {name}")

                    found[name] = SecretRequirement(
                        name=name,
                        secret_type=secret_type,
                        required=True,
                        description=description,
                        evidence=location,
                    )

        # Sort: known secrets first, then alphabetically
        result = sorted(found.values(), key=lambda s: (0 if s.name in _WELL_KNOWN_SECRETS else 1, s.name))
        return result[:30]  # cap at 30
