export type AnalysisStatus = 'pending' | 'running' | 'completed' | 'failed'

export type FindingSeverity = 'info' | 'low' | 'medium' | 'high' | 'critical'

export type FindingCategory =
  | 'architecture' | 'cost' | 'performance' | 'security'
  | 'reliability' | 'prompt' | 'model' | 'tool' | 'memory' | 'routing'

export interface AnalysisRun {
  id: string
  repositoryId: string
  projectId: string
  status: AnalysisStatus
  startedAt: string | null
  completedAt: string | null
  error: string | null
  overallScore: number | null
  summary: string | null
  createdAt: string
  updatedAt: string
}

export interface AnalysisFinding {
  id: string
  analysisRunId: string
  category: FindingCategory
  severity: FindingSeverity
  title: string
  description: string
  evidence: string
  filePath: string | null
  lineNumber: number | null
  recommendation: string
  expectedImprovement: string | null
  metadata: Record<string, unknown>
}

export interface AnalysisScore {
  dimension: string
  score: number
  maxScore: number
  weight: number
  rationale: string | null
}

export interface AnalysisRecommendation {
  id: string
  priority: number
  category: FindingCategory
  title: string
  description: string
  actionSteps: string[]
  expectedImprovement: string
  effortLevel: 'low' | 'medium' | 'high'
  impactLevel: 'low' | 'medium' | 'high'
  estimatedCostSavingsPercent: number | null
  estimatedLatencyReductionMs: number | null
}

export interface CostReport {
  estimatedCostPerRequestUsd: number
  estimatedCostPerDayUsd: number
  estimatedCostPerMonthUsd: number
  estimatedCostPerMillionRequestsUsd: number
  inputTokensPerRequest: number
  outputTokensPerRequest: number
  totalTokensPerRequest: number
  tokenBreakdown: Record<string, number>
  modelBreakdown: { model: string; costPerRequest: number; percentage: number }[]
  optimizedCostPerRequestUsd: number
  potentialSavingsPercent: number
}

export interface SecurityReport {
  injectionRisks: { filePath: string; pattern: string }[]
  apiKeyExposureRisks: unknown[]
  unsafeToolAccess: { filePath: string; pattern: string }[]
  sensitiveDataInPrompts: { filePath: string; riskType: string }[]
  privilegeEscalationRisks: unknown[]
  overallRiskLevel: 'low' | 'medium' | 'high' | 'critical' | 'unknown'
}

export interface ReliabilityReport {
  missingRetries: string[]
  missingTimeouts: string[]
  missingFallbacks: string[]
  singlePointsOfFailure: string[]
  unprotectedToolCalls: string[]
  reliabilityScore: number | null
}

export interface PromptReport {
  totalPromptsFound: number
  avgPromptLengthTokens: number
  maxPromptLengthTokens: number
  duplicatePromptsCount: number
  injectionRiskCount: number
  missingConstraintsCount: number
  healthScore: number | null
}

export interface ModelReport {
  modelsDetected: { model: string; provider: string; usageCount: number; tier: string; estimatedMonthlyCostUsd: number }[]
  overpoweredUsages: { location: string[]; currentModel: string; recommendedModel: string; taskType: string; savingsPercent: number }[]
  totalEstimatedMonthlyCostUsd: number
  optimizedEstimatedMonthlyCostUsd: number
}

export interface BeforeAfter {
  current: { latencyMs: number | null; costPerRequestUsd: number | null; reliabilityScore: number | null; overallScore: number | null }
  projected: { latencyMs: number | null; costPerRequestUsd: number | null; reliabilityScore: number | null; overallScore: number | null }
  improvements: { dimension: string; currentValue: number | null; projectedValue: number | null; improvementPercent: number; keyChange: string }[]
}

export interface AnalysisDetail {
  run: AnalysisRun
  scores: AnalysisScore[]
  findings: AnalysisFinding[]
  recommendations: AnalysisRecommendation[]
  costReport: CostReport | null
  securityReport: SecurityReport | null
  beforeAfter: BeforeAfter | null
}
