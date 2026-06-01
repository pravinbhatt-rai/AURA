// ─── Time & Filters ──────────────────────────────────────────────────────────

export type TimePeriod = '1h' | '24h' | '7d' | '30d'

export type DateRange = { from: string; to: string } | null

export interface ObsFilters {
  status?: ObsTrace['status']
  agentName?: string
  model?: string
  tool?: string
  deploymentId?: string
  repositoryId?: string
  environment?: 'production' | 'staging' | 'development' | string
  dateRange?: DateRange
  search?: string
}

/** @deprecated use ObsFilters */
export interface TraceFilters {
  status?: ObsTrace['status']
  agentName?: string
  model?: string
  tool?: string
}

// ─── Core entities ───────────────────────────────────────────────────────────

export interface ObsOverview {
  totalTraces: number
  totalCostUsd: number
  totalInputTokens: number
  totalOutputTokens: number
  avgDurationMs: number
  totalToolCalls: number
  totalModelCalls: number
  totalErrors: number
  errorRate: number
}

export interface ObsTrace {
  id: string
  traceId: string
  agentName: string
  framework: string | null
  status: 'running' | 'success' | 'error' | 'timeout'
  startedAt: string
  durationMs: number | null
  totalInputTokens: number
  totalOutputTokens: number
  totalCostUsd: number
  totalToolCalls: number
  totalModelCalls: number
  errorMessage: string | null
  tags: Record<string, string>
}

export interface ObsSpan {
  id: string
  spanId: string
  parentSpanId: string | null
  name: string
  kind: 'agent' | 'planner' | 'tool' | 'model' | 'memory' | 'validator' | 'output'
  status: 'running' | 'success' | 'error' | 'timeout'
  startedAt: string
  durationMs: number | null
  inputTokens: number
  outputTokens: number
  costUsd: number
  model: string | null
  toolName: string | null
  errorMessage: string | null
}

// ─── Aggregate stats ─────────────────────────────────────────────────────────

export interface ModelStat {
  model: string
  callCount: number
  avgLatencyMs: number
  totalCostUsd: number
  errorCount: number
  successRate?: number
  hallucinationRate?: number
  p95LatencyMs?: number
}

export interface ToolStat {
  toolName: string
  callCount: number
  avgLatencyMs: number
  successRate: number
  timeoutCount: number
  retryRate?: number
  failureReasons?: string[]
}

export interface AgentStat {
  agentName: string
  callCount: number
  avgLatencyMs: number
  p95LatencyMs: number
  totalCostUsd: number
  errorRate: number
  hallucinationRate: number
  successRate: number
  totalToolCalls: number
  totalTokens: number
}

export interface DeploymentMetric {
  deploymentId: string
  deploymentName: string
  agentName: string
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown'
  cpuPercent: number | null
  memoryMb: number | null
  requestCount: number
  avgLatencyMs: number
  errorRate: number
  restarts: number
  healthScore: number
  uptime: number
  lastDeployedAt: string | null
  version: string | null
}

// ─── Analytics ───────────────────────────────────────────────────────────────

export interface CostData {
  totalCostUsd: number
  avgCostPerRequest: number
  modelBreakdown: { model: string; cost: number }[]
  dailySeries?: { date: string; costUsd: number }[]
}

export interface CostAnalyticsExtended extends CostData {
  weeklyTrend: { week: string; costUsd: number }[]
  monthlyTrend: { month: string; costUsd: number }[]
  byTool: { toolName: string; costUsd: number; callCount: number }[]
  byDeployment: { deploymentName: string; costUsd: number }[]
  byAgent: { agentName: string; costUsd: number; callCount: number }[]
  savingsOpportunities: SavingsOpportunity[]
}

export interface TokenData {
  totalInputTokens: number
  totalOutputTokens: number
  avgTokensPerRequest: number
  dailySeries?: { date: string; inputTokens: number; outputTokens: number }[]
}

export interface TokenAnalytics {
  totalInputTokens: number
  totalOutputTokens: number
  totalTokens: number
  avgInputPerRequest: number
  avgOutputPerRequest: number
  wastedTokens: number
  dailySeries: { date: string; inputTokens: number; outputTokens: number; wastedTokens: number }[]
  byModel: { model: string; inputTokens: number; outputTokens: number; costUsd: number }[]
  byTool: { toolName: string; totalTokens: number; costUsd: number }[]
  byAgent: { agentName: string; totalTokens: number; costUsd: number }[]
  topConsumers: { name: string; type: 'agent' | 'tool' | 'model'; totalTokens: number; costUsd: number }[]
  projectedMonthlyTokens: number
  projectedMonthlyCostUsd: number
}

export interface HallucinationData {
  totalIncidents: number
  overallRate: number
  bySeverity: Record<string, number>
  incidents?: HallucinationIncident[]
}

export interface HallucinationIncident {
  id: string
  traceId: string
  severity: 'critical' | 'high' | 'medium' | 'low'
  type: string
  confidence: number
  affectedModel: string
  createdAt: string
}

export interface ErrorStats {
  totalErrors: number
  byType: Record<string, number>
  dailySeries?: { date: string; errorRate: number }[]
}

// ─── Anomaly & WHY layer ──────────────────────────────────────────────────────

export interface SavingsOpportunity {
  type: 'model_downgrade' | 'prompt_optimization' | 'caching' | 'batching'
  title: string
  description: string
  currentCostUsd: number
  projectedSavingsUsd: number
  savingsPercent: number
  affectedModel?: string
  recommendedModel?: string
  confidence: number
}

export interface AnomalyExplanation {
  anomalyType: 'cost_spike' | 'latency_spike' | 'error_spike' | 'hallucination_spike' | 'token_waste'
  severity: 'critical' | 'high' | 'medium' | 'low'
  detectedAt: string
  summary: string
  rootCause: string
  linkedTraceIds: string[]
  linkedToolNames: string[]
  linkedModelNames: string[]
  linkedFileRefs: string[]
  suggestedFix: string
}
