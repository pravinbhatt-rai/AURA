export type GraphMode = 'repository' | 'agents' | 'tools' | 'models' | 'prompts' | 'deployments'

export type NodeKind =
  | 'repository'
  | 'directory'
  | 'file'
  | 'class'
  | 'function'
  | 'module'
  | 'agent'
  | 'tool'
  | 'model'
  | 'prompt'
  | 'memory'
  | 'deployment'
  | 'cluster'

export type RiskLevel = 'critical' | 'high' | 'medium' | 'low' | 'none'

export type OverlayType = 'none' | 'risk' | 'complexity' | 'cost' | 'latency' | 'errors' | 'findings'

export type LayoutType = 'force' | 'hierarchical' | 'radial' | 'tree' | 'dag'

export interface GraphNode {
  id: string
  kind: NodeKind
  label: string
  path?: string
  language?: string
  linesOfCode?: number
  complexity?: number
  riskLevel?: RiskLevel
  findings?: GraphFinding[]
  metrics?: NodeMetrics
  children?: string[]
  isExpanded?: boolean
  isCluster?: boolean
  clusterSize?: number
  repositoryId?: string
  metadata?: Record<string, unknown>
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  kind: 'imports' | 'calls' | 'uses' | 'owns' | 'depends_on' | 'contains'
  weight?: number
  label?: string
}

export interface GraphFinding {
  id: string
  type: 'security' | 'cost' | 'reliability' | 'optimization' | 'hallucination'
  severity: 'critical' | 'high' | 'medium' | 'low'
  title: string
  description: string
}

export interface NodeMetrics {
  costUsd?: number
  latencyMs?: number
  errorRate?: number
  callCount?: number
  hallucinationRate?: number
  successRate?: number
}

export interface GraphStats {
  totalNodes: number
  totalEdges: number
  maxDepth: number
  avgDegree: number
  circularDepsCount: number
  complexityScore: number
  maintainabilityScore: number
  hotspots: string[]
  deadCode: string[]
}

export interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
  stats?: GraphStats
  repositoryId: string
  mode: GraphMode
}

export interface ArchMetrics {
  layerCount: number
  avgLayerSize: number
  couplingScore: number
  cohesionScore: number
}
