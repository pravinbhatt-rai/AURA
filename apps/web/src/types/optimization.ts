export type OptimizationStatus = 'pending' | 'running' | 'completed' | 'failed'

export type OptimizationCategory =
  | 'model' | 'prompt' | 'routing' | 'memory'
  | 'tool' | 'architecture' | 'security' | 'reliability' | 'cost'

export type EffortLevel = 'low' | 'medium' | 'high'

export interface OptimizationRun {
  id: string
  repositoryId: string
  projectId: string
  status: OptimizationStatus
  overallOpportunityScore: number | null
  projectedCostSavingsPercent: number | null
  projectedLatencyReductionPercent: number | null
  projectedReliabilityGainPercent: number | null
  projectedHallucinationReductionPercent: number | null
  confidenceScore: number | null
  totalRecommendations: number
  highImpactCount: number
  estimatedMonthlySavingsUsd: number | null
  summary: string | null
  startedAt: string | null
  completedAt: string | null
  error: string | null
  createdAt: string
}

export interface OptimizationFinding {
  id: string
  category: OptimizationCategory
  severity: 'critical' | 'high' | 'medium' | 'low'
  title: string
  description: string
  evidence: string
  filePath: string | null
  lineNumber: number | null
  currentValue: string | null
  source: string
  metadata: Record<string, unknown>
}

export interface OptimizationRecommendation {
  id: string
  category: OptimizationCategory
  priority: number
  title: string
  description: string
  rationale: string
  currentState: string
  recommendedChange: string
  expectedImpact: string
  effortLevel: EffortLevel
  confidence: number
  projectedCostSavingsPercent: number | null
  projectedLatencyReductionMs: number | null
  projectedReliabilityGainPercent: number | null
  filePath: string | null
  codeHint: string | null
  metadata: Record<string, unknown>
}

export interface OptimizationSimulation {
  currentCostPerRequestUsd: number | null
  optimizedCostPerRequestUsd: number | null
  currentLatencyMs: number | null
  optimizedLatencyMs: number | null
  currentReliabilityPercent: number | null
  optimizedReliabilityPercent: number | null
  currentHallucinationPercent: number | null
  optimizedHallucinationPercent: number | null
  currentOverallScore: number | null
  optimizedOverallScore: number | null
  simulationDetails: Array<{
    dimension: string
    current: string
    optimized: string
    changeDescription: string
    confidence: number
  }>
  confidenceScore: number
}

export interface OptimizationScore {
  dimension: OptimizationCategory | 'overall'
  opportunityScore: number
  currentScore: number | null
  projectedScore: number | null
  numRecommendations: number
}

export interface OptimizationPatch {
  id: string
  patchType: string
  filePath: string
  description: string
  beforeCode: string
  afterCode: string
  estimatedLinesChanged: number
}

export interface BeforeAfterMetric {
  name: string
  currentValue: number
  optimizedValue: number
  unit: string
  improvementPercent: number
  confidence: number
}

export interface OptimizationBeforeAfter {
  metrics: BeforeAfterMetric[]
  narrative: string
  topWins: string[]
}

export interface OptimizationDetail {
  run: OptimizationRun
  findings: OptimizationFinding[]
  recommendations: OptimizationRecommendation[]
  simulation: OptimizationSimulation | null
  scores: OptimizationScore[]
  beforeAfter: OptimizationBeforeAfter | null
}
