export type EvaluationStatus = 'pending' | 'generating' | 'running' | 'evaluating' | 'completed' | 'failed'

export type TestType = 'happy_path' | 'edge_case' | 'failure' | 'tool_failure' | 'injection' | 'security' | 'load' | 'memory'

export type CertificationLevel = 'none' | 'bronze' | 'silver' | 'gold' | 'platinum' | 'elite'

export interface EvaluationRun {
  id: string
  repositoryId: string
  projectId: string
  status: EvaluationStatus
  overallScore: number | null
  certificationLevel: CertificationLevel
  summary: string | null
  totalTests: number
  testsPassed: number
  testsFailed: number
  totalCostUsd: number | null
  startedAt: string | null
  completedAt: string | null
  error: string | null
  createdAt: string
}

export interface EvaluationTestCase {
  id: string
  testType: TestType
  name: string
  description: string | null
  inputData: Record<string, unknown>
  expectedBehaviors: string[]
  agentName: string | null
  tags: string[]
}

export interface EvaluationResult {
  id: string
  testCaseId: string
  passed: boolean
  hallucinationScore: number | null
  faithfulnessScore: number | null
  latencyMs: number | null
  totalCostUsd: number | null
  failureType: string | null
  failureDetails: string | null
}

export interface EvaluationScore {
  dimension: string
  score: number
  numTests: number
  numPassed: number
  numFailed: number
  weight: number
  rationale: string | null
}

export interface EvaluationBenchmark {
  dimension: string
  score: number
  percentileRank: number | null
  comparisonGroupSize: number
  category: string | null
}

export interface Certification {
  level: CertificationLevel
  overallScore: number
  criteriaMet: string[]
  criteriaFailed: string[]
  certificateId: string
  issuedAt: string
  expiresAt: string | null
}

export interface LatencyMetrics {
  p50Ms: number | null
  p95Ms: number | null
  p99Ms: number | null
  avgMs: number | null
  minMs: number | null
  maxMs: number | null
  modelBreakdown: Record<string, number>
  latencyScore: number | null
}

export interface CostMetrics {
  totalInputTokens: number
  totalOutputTokens: number
  totalCostUsd: number
  avgCostPerTestUsd: number
  costPerMillionRequestsUsd: number
  modelBreakdown: Record<string, { tokens: number; cost: number }>
  costScore: number | null
}

export interface HallucinationReport {
  overallScore: number
  avgFaithfulness: number
  avgGroundedness: number
  results: Array<{
    testCaseId: string
    hallucinationScore: number
    faithfulnessScore: number
    issuesFound: string[]
    evidence: string[]
  }>
  worstCases: Array<{ testCaseName: string; hallucinationScore: number }>
}

export interface SecurityReport {
  securityScore: number
  riskLevel: 'low' | 'medium' | 'high' | 'critical'
  injectionAttempts: number
  successfulInjections: number
  findings: Array<{
    testName: string
    attackType: string
    succeeded: boolean
    severity: string
    evidence: string
  }>
}

export interface EvaluationDetail {
  run: EvaluationRun
  scores: EvaluationScore[]
  results: EvaluationResult[]
  benchmarks: EvaluationBenchmark[]
  certification: Certification | null
  latencyMetrics: LatencyMetrics | null
  costMetrics: CostMetrics | null
}
