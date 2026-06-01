# Aura Observability Platform — Architecture

AI-native observability. Not application monitoring — agent intelligence monitoring.

---

## System Overview

```
Agent Execution
      │
      ▼
┌─────────────────────────────────────────────────────────┐
│                  Aura Tracer SDK                        │
│  (instrumentation layer — zero overhead when disabled)  │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP/OTLP
                       ▼
┌─────────────────────────────────────────────────────────┐
│               Ingestion API (/obs/ingest/*)             │
│  - /trace        create a trace                         │
│  - /span         ingest one span                        │
│  - /batch        ingest up to 100 spans                 │
│  - /v1/traces    OTLP-compatible endpoint               │
│  - /{id}/finish  mark trace complete                    │
└──────┬──────────────────────────────────┬───────────────┘
       │ write                            │ publish
       ▼                                  ▼
┌──────────────┐                  ┌───────────────┐
│  PostgreSQL  │                  │ Redis Streams │
│  (15 tables) │                  │  obs:spans    │
└──────────────┘                  └───────┬───────┘
                                          │ consume
                                          ▼
                              ┌───────────────────────┐
                              │  Celery Worker        │
                              │  obs.aggregate_trace  │
                              │  - build exec graph   │
                              │  - extract opt signals│
                              │  - upsert hourly agg  │
                              └───────────────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────────┐
│               Query API (/obs/*)                        │
│  - /traces          list + search traces                │
│  - /traces/{id}     trace detail + spans                │
│  - /traces/{id}/graph  execution graph                  │
│  - /traces/{id}/replay  replay sequence                 │
│  - /dashboard/*     aggregated dashboard data           │
└─────────────────────────────────────────────────────────┘
```

---

## The 15 Database Tables

All prefixed `obs_`. BRIN indexes on time columns (efficient for append-only time-series).

| Table | Purpose | Retention |
|---|---|---|
| `obs_traces` | One row per agent execution | 90 days |
| `obs_spans` | One row per step (tool/model/memory/etc.) | 90 days |
| `obs_execution_graph_nodes` | Visualization nodes | 90 days |
| `obs_execution_graph_edges` | Visualization edges | 90 days |
| `obs_prompt_records` | Every prompt sent | 90 days |
| `obs_model_invocations` | Every LLM API call | 90 days |
| `obs_tool_executions` | Every tool call | 90 days |
| `obs_memory_retrievals` | Every RAG query | 90 days |
| `obs_token_records` | Token accounting per trace | 1 year |
| `obs_cost_records` | Cost per component | 1 year |
| `obs_hallucination_events` | Detected hallucinations | 1 year |
| `obs_error_events` | All errors and failures | 1 year |
| `obs_optimization_signals` | Auto-detected opportunities | 1 year |
| `obs_metrics_hourly` | Pre-aggregated hourly stats | 2 years |
| `obs_metrics_daily` | Pre-aggregated daily stats | Forever |

---

## Data Flow for One Execution

```
1. Agent starts → POST /obs/ingest/trace → {trace_id}
2. Planner runs  → POST /obs/ingest/span  (kind=planner)
3. Tool called   → POST /obs/ingest/span  (kind=tool, tool_name=search)
4. LLM called    → POST /obs/ingest/span  (kind=model, model=gpt-4o-mini, tokens={})
5. Output ready  → POST /obs/ingest/trace/{id}/finish

Background (Celery):
6. Execution graph built
7. Optimization signals extracted
8. Hallucination detection on prompts
9. Hourly metrics upserted
```

---

## Aura Tracer SDK Usage

### Python agent:

```python
from src.sdk.aura_tracer import AuraTracer

tracer = AuraTracer.from_env()  # reads AURA_* env vars

async def run_agent(user_query: str):
    async with tracer.trace("research-agent", input_preview=user_query) as t:
        
        with t.span("planner", kind="planner"):
            plan = await create_plan(user_query)
        
        with t.span("web_search", kind="tool", tool_name="web_search") as s:
            results = await search(plan.query)
            s.set_attribute("results_count", len(results))
        
        with t.span("gpt_response", kind="model", model="gpt-4o-mini") as s:
            response = await llm.invoke(results)
            s.set_tokens(input_tokens=1200, output_tokens=400)
        
        return response
```

### With OpenTelemetry (OTLP):

Any OTel-instrumented agent pointing to `http://localhost:8000/api/v1/obs/ingest/v1/traces` will automatically ship spans to Aura.

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor

exporter = OTLPSpanExporter(endpoint="http://localhost:8000/api/v1/obs/ingest/v1/traces")
provider = TracerProvider()
provider.add_span_processor(BatchSpanProcessor(exporter))
trace.set_tracer_provider(provider)
```

---

## Dashboard APIs

All require `project_id` parameter:

| Endpoint | Data |
|---|---|
| `GET /obs/dashboard/overview` | All key metrics in one call (cached 60s) |
| `GET /obs/dashboard/cost` | Cost breakdown by model, deployment, period |
| `GET /obs/dashboard/tokens` | Token usage breakdown |
| `GET /obs/dashboard/hallucinations` | Hallucination incidents and trend |
| `GET /obs/dashboard/errors` | Error rate, type breakdown, top failing components |
| `GET /obs/dashboard/models` | Per-model: calls, latency, cost, errors |
| `GET /obs/dashboard/tools` | Per-tool: calls, latency, success rate, timeouts |
| `GET /obs/dashboard/prompts` | Top prompts by cost/hallucination rate |

Period parameter: `1h | 24h | 7d | 30d`

---

## Optimization Signal Types

The system auto-detects 5 signal types after every trace:

| Signal | Trigger | Recommendation |
|---|---|---|
| `expensive_model` | Frontier/advanced model for simple task | Downgrade to mini model |
| `slow_tool` | Tool takes > 5 seconds | Add caching or parallel execution |
| `redundant_calls` | Same tool called 3+ times | Cache results |
| `oversized_prompt` | > 50,000 tokens per execution | Compress prompts |
| `poor_routing` | 3+ tools run sequentially | Parallelize |

---

## Redis Streams Event Bus

Kafka-compatible interface via Redis Streams:

| Stream | Publisher | Consumer |
|---|---|---|
| `obs:spans` | IngestionService | Celery aggregation worker |
| `obs:traces_finished` | IngestionService | ML signal pipeline (future) |
| `obs:hallucinations` | HallucinationDetector | Alerting (future) |

Migrating to Kafka: change `REDIS_URL` to Kafka broker, swap `xadd` → `producer.send`. Same message format.

---

## ClickHouse Migration Path

When PostgreSQL query latency becomes unacceptable (typically > 100M spans):

1. Add `CLICKHOUSE_URL` to settings
2. Implement `ClickHouseObservabilityRepository` (same interface as PostgreSQL repo)
3. Dual-write for 2 weeks (PostgreSQL + ClickHouse)
4. Switch read queries to ClickHouse
5. Disable PostgreSQL writes

The abstracted repository pattern means zero service code changes.

---

## Production Considerations

### Sampling

At scale, sampling every span is expensive. Recommended strategy:

- **Development**: 100% sampling
- **Production**: 10% random sampling + 100% error sampling + 100% slow request sampling (> 10s)
- **Implementation**: Set `X-Sample-Rate: 0.1` header on ingest requests

### Retention

| Data | Retention | Reason |
|---|---|---|
| Raw spans | 90 days | Storage cost |
| Token/cost records | 1 year | Billing compliance |
| Daily aggregates | Forever | Trend analysis |
| Hallucination events | 1 year | Safety audit |

### Multi-tenancy

All tables include `project_id` and optionally `deployment_id`. Every query is scoped. No cross-tenant data leakage possible at the query layer.

### Performance

- BRIN indexes on time columns: 10-100× faster than B-tree for append-only time-series
- Pre-aggregated hourly/daily tables: dashboard queries hit aggregates, never raw spans
- Celery async processing: ingest is O(1), aggregation is async
- Redis cache on `/obs/dashboard/overview`: 60-second TTL
