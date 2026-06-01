# Aura Learning Engine — Architecture

Continuous intelligence accumulation across every repository Aura processes.

---

## Philosophy

**Not machine learning. Statistical + structural learning.**

Every repository processed adds to Aura's global knowledge base:
- Which models work best for which tasks
- Which architectures scale vs. which fail
- Which prompt patterns cause hallucinations
- Which tool sequences are efficient

Over time, Aura's recommendations become evidence-based — backed by real data from N repositories, not just heuristics.

---

## System Overview

```
Repository Indexed
        │
        ▼
┌───────────────────────────────────────────────────────┐
│              Learning Pipeline (Celery)               │
│  1. AgentDNAEngine       → classify the agent        │
│  2. PatternMiningService → extract patterns          │
│  3. PromptIntelligence   → fingerprint prompts       │
│  4. ArchitectureIntel    → detect arch patterns      │
│  5. RecommendationEngine → generate recommendations  │
└──────────────────────┬────────────────────────────────┘
                       │ stores in
                       ▼
┌───────────────────────────────────────────────────────┐
│              PostgreSQL (learn_ tables)               │
│  learn_agent_dna             — per-repo fingerprint   │
│  learn_patterns              — discovered patterns    │
│  learn_model_intelligence    — model performance      │
│  learn_routing_rules         — task→model routing     │
│  learn_prompt_patterns       — prompt fingerprints    │
│  learn_architecture_patterns — arch pattern library   │
│  learn_repository_similarity — cross-repo graph       │
│  learn_recommendations       — generated recs         │
│  learn_training_datasets     — future fine-tuning     │
└───────────────────────────────────────────────────────┘
                       │ queried by
                       ▼
┌───────────────────────────────────────────────────────┐
│              Learning API (/learn/*)                  │
│  GET /learn/agent-dna/{repo}                         │
│  GET /learn/patterns                                  │
│  GET /learn/intelligence/models                       │
│  GET /learn/intelligence/routing                      │
│  GET /learn/recommendations/{repo}                    │
│  POST /learn/ask  ← natural language query           │
└───────────────────────────────────────────────────────┘
```

---

## Part 1 — Agent DNA

Every repository gets a structured fingerprint:

```json
{
  "agent_type": "research",
  "framework": "langgraph",
  "architecture_pattern": "graph",
  "memory_strategy": "rag",
  "tool_strategy": "sequential",
  "routing_strategy": "conditional_edge",
  "models": ["gpt-4o", "text-embedding-3-small"],
  "tools": ["web_search", "arxiv_search", "summarizer"],
  "complexity_score": 6.2,
  "risk_score": 1.5,
  "agent_count": 3,
  "tool_count": 8,
  "features": {
    "has_memory": true,
    "is_multi_agent": true,
    "uses_local_model": false,
    "has_tool_retry": false
  }
}
```

**Agent types detected:**
`research` | `coding` | `customer_support` | `rag` | `workflow` | `multi_agent` | `voice` | `seo` | `data_analysis` | `general`

**Classification:** Pure structural analysis from the knowledge graph. Zero LLM calls.

---

## Part 2 — Pattern Mining

Patterns are discovered and scored across all repositories:

| Pattern Category | Example | What's tracked |
|---|---|---|
| `architecture` | "Uses LangGraph" | occurrence_count, success_rate, frameworks |
| `tool` | "Multi-Tool Agent (5+ tools)" | efficiency, parallelization opportunities |
| `model_selection` | "Uses gpt-4o for classification" | cost_effectiveness, quality |
| `routing` | "Multi-Agent Coordination" | coordination overhead |
| `memory` | "RAG Memory Pattern" | retrieval quality |

**Confidence scoring:** `confidence = min(0.5 + occurrences * 0.05, 0.95)`
A pattern seen in 10 repos has 100% more confidence than one seen in 1 repo.

**Anti-patterns detected:**
- `god_agent` — single agent doing everything (15+ tools)
- `unbounded_tool_calls` — no iteration limit

---

## Part 3 — Model Intelligence

Track observed performance vs. registry specs:

| Model | Registry Cost | Observed Rate | Hallucination | Best For |
|---|---|---|---|---|
| `gpt-4o` | $2.50/1M | $2.48/1M | 12% | complex_reasoning |
| `gpt-4o-mini` | $0.15/1M | $0.15/1M | 18% | classification |
| `claude-3-5-sonnet` | $3.00/1M | $3.02/1M | 8% | coding |

As Aura processes more repositories with real execution data (from observability), these numbers become increasingly accurate.

---

## Part 4 — Routing Intelligence

Learned task→model routing rules:

```
classification    → gpt-4o-mini   (80% confidence, 93% savings vs gpt-4o)
summarization     → gemini-flash  (78% confidence, 96% savings)
extraction        → gpt-4o-mini   (82% confidence, 93% savings)
research          → claude-sonnet (75% confidence, 20% savings)
coding            → claude-sonnet (85% confidence, 20% savings)
complex_reasoning → o3-mini       (72% confidence, 56% savings)
```

**Seeded on first run** from MODEL_REGISTRY knowledge. **Refined over time** from:
- Evaluation results (which model passed more tests)
- Observability data (which model had lower error rates)
- Analysis findings (which model was flagged as overpowered)

---

## Part 5 — Intelligence Query API

Natural language questions answered from accumulated data:

```
POST /learn/ask
{
  "question": "What is the best model for research agents?"
}

→ {
  "answer": "Based on 47 routing rules: research → claude-3-5-sonnet (75% confidence, 20% savings vs GPT-4o). Alternatives: gpt-4o, gemini-pro",
  "supporting_data": [...],
  "confidence": 0.75
}
```

**Query types handled:**
- Model recommendations ("best model for X")
- Cost routing ("how to reduce costs")
- Prompt safety ("hallucination risks")
- Architecture advice ("best architecture for scale")
- Tool patterns ("best tool strategy")

---

## Repository Knowledge Network

Cross-repository similarity graph using shared patterns:

```
Repository A (LangGraph + RAG + web_search)
     │ similarity: 0.87
     ▼
Repository B (LangGraph + RAG + arxiv_search)
     │ similarity: 0.72
     ▼
Repository C (CrewAI + RAG + web_search)
```

Similarity > 0.3 is stored and queryable. Used for:
- "Show me repositories similar to mine"
- "Which repos use the same architecture?"
- Transfer recommendations across similar repos

---

## Future Training Dataset

Every processed repository contributes training data:

| Source | Data Type | Usage |
|---|---|---|
| Execution traces | (prompt, response) pairs | LLM fine-tuning |
| Evaluation results | (test, pass/fail) pairs | Quality model training |
| Optimization results | (issue, fix) pairs | Recommendation model |
| Agent DNA | architecture classifications | Agent classifier training |

**Dataset versioning:** Each dataset has a `version` field and `dataset_name` grouping.
**Quality filtering:** Only samples above `quality_score >= 0.7` are collected.

---

## Incremental Learning Flow

```
New Repository Indexed
    ↓
Celery: learn.compute_agent_dna
    ↓ (async, after Repository Intelligence)
1. AgentDNAEngine.compute_and_store()
   → classify agent type, architecture, risk
   → store in learn_agent_dna

2. PatternMiningService.mine_from_repository()
   → extract framework/tool/model patterns
   → upsert into learn_patterns (increment occurrence_count)
   → recompute confidence scores

3. PromptIntelligenceService.fingerprint_and_store()
   → hash all prompts
   → detect risk flags
   → store in learn_prompt_patterns

4. ArchitectureIntelligenceService.analyze_and_store()
   → detect primary architecture pattern
   → detect anti-patterns
   → store in learn_architecture_patterns

5. LearningRecommendationEngine.generate_for_repository()
   → query accumulated patterns
   → generate evidence-based recommendations
   → store in learn_recommendations
```

**Total time per repository:** ~2-5 seconds (all computation is structural, no API calls)

---

## Production Considerations

### Confidence Thresholds
- Recommendations shown only when confidence > 0.5
- Intelligence API returns confidence with every answer
- Low-confidence answers include caveat: "based on limited data"

### Multi-tenancy
- All tables can filter by `project_id` for tenant-scoped intelligence
- Global patterns (no project_id) are shared insights across all tenants
- Per-project patterns override global when confidence is higher

### Incremental vs. Batch
- Learning runs incrementally after each repository is indexed
- No batch retraining required — patterns accumulate in-place
- `upsert_pattern()` increments occurrence_count atomically

### Future: Fine-tuning Pipeline
When `learn_training_datasets` reaches 10,000+ validated entries:
1. Export by `dataset_name`
2. Format for target model fine-tuning (OpenAI, Anthropic)
3. Train specialized Aura models for agent classification, routing, recommendation
