export interface CopilotSession {
  id: string
  title: string
  repositoryId: string | null
  projectId: string | null
  modelUsed: string
  messageCount: number
  lastMessageAt: string | null
  createdAt: string
}

export interface EvidenceItem {
  source: string // "analysis_finding" | "optimization_recommendation" | "repository_memory" | "agent_dna" | etc.
  title: string
  content: string
  citation: string
  relevanceScore: number
  filePath?: string
  metadata?: Record<string, unknown>
}

export interface CopilotMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  intent?: string
  evidence?: EvidenceItem[]
  recommendations?: { title: string; action: string; impact: string; confidence: number }[]
  confidence?: number
  latencyMs?: number
  modelUsed?: string
  sourcesUsed?: string[]
  createdAt: string
  isStreaming?: boolean // local-only flag during streaming
}

export interface CopilotContext {
  projectId: string | null
  repositoryId: string | null
  repositoryName: string | null
  sessionId: string | null
}

export type ConfidenceLevel = 'high' | 'medium' | 'low' | 'none'

export interface ChatResponse {
  message: CopilotMessage
  sessionId: string
  evidence: EvidenceItem[]
  confidence: number
  intent: string
  latencyMs: number
  modelUsed: string
  sourcesUsed: string[]
}

export interface StreamChunk {
  type: 'token' | 'evidence' | 'done' | 'error'
  content?: string
  items?: EvidenceItem[]
  metadata?: {
    sessionId?: string
    confidence?: number
    intent?: string
    latencyMs?: number
    modelUsed?: string
    sourcesUsed?: string[]
    messageId?: string
  }
  error?: string
}

export interface ModelsResponse {
  models: string[]
  default: string
  ollamaRunning: boolean
}

export interface ReportSection {
  title: string
  content: string
}

export interface ReportFinding {
  severity: 'critical' | 'high' | 'medium' | 'low' | 'info'
  title: string
  description: string
  category: string
}

export interface ReportMetric {
  label: string
  value: string | number
  unit?: string
  trend?: 'up' | 'down' | 'stable'
}

export interface ReportRecommendation {
  rank: number
  title: string
  action: string
  impact: string
  effort: 'low' | 'medium' | 'high'
}

export interface CopilotReport {
  repositoryId: string
  repositoryName: string
  reportType: ReportType
  generatedAt: string
  executiveSummary: string
  findings: ReportFinding[]
  metrics: ReportMetric[]
  recommendations: ReportRecommendation[]
  sections?: ReportSection[]
}

export type ReportType = 'full' | 'architecture' | 'cost' | 'deployment' | 'ai_health'
