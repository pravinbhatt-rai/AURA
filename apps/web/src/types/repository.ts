// ─── Repository Intelligence Types ────────────────────────────────────────────

export type IngestionStatus =
  | 'pending'
  | 'cloning'
  | 'scanning'
  | 'parsing'
  | 'embedding'
  | 'graph_building'
  | 'summarizing'
  | 'ready'
  | 'failed'

export interface Repository {
  id: string
  projectId: string
  name: string
  description: string | null
  githubUrl: string | null
  githubOwner: string | null
  githubRepo: string | null
  githubDefaultBranch: string | null
  ingestionStatus: IngestionStatus
  ingestionError: string | null
  ingestionStartedAt: string | null
  ingestionCompletedAt: string | null
  primaryLanguage: string | null
  detectedFrameworks: string[]
  fileCount: number
  totalLines: number
  lastCommitSha: string | null
  lastIndexedAt: string | null
  architectureSummary: string | null
  createdAt: string
  updatedAt: string
}

export interface RepositoryListItem {
  id: string
  name: string
  ingestionStatus: IngestionStatus
  primaryLanguage: string | null
  detectedFrameworks: string[]
  fileCount: number
  lastIndexedAt: string | null
  createdAt: string
}

export interface IngestionStatusResponse {
  repositoryId: string
  status: IngestionStatus
  progressPercent: number
  currentStep: string
  filesTotal: number
  filesScanned: number
  embeddingsTotal: number
  embeddingsCreated: number
  error: string | null
}

export interface ArchitectureResponse {
  repositoryId: string
  summary: string
  agents: AgentInfo[]
  models: ModelInfo[]
  tools: ToolInfo[]
  promptsCount: number
  graphStats: {
    nodes: number
    edges: number
    nodeTypes: Record<string, number>
  }
}

export interface AgentInfo {
  name: string
  agentType: string
  framework: string
  tools: string[]
  models: string[]
  promptsCount: number
}

export interface PromptInfo {
  id: string
  name: string | null
  promptType: string
  contentPreview: string
  filePath: string | null
  modelUsed: string | null
}

export interface ModelInfo {
  modelIdentifier: string
  provider: string
  contextWindow: number | null
  usageCount: number
  filesUsing: string[]
}

export interface ToolInfo {
  id: string
  name: string
  toolType: string
  description: string | null
  parametersCount: number
  framework: string | null
  filePath: string | null
}

export interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface GraphNode {
  nodeId: string
  nodeType: string
  label: string
  properties: Record<string, unknown>
}

export interface GraphEdge {
  sourceNodeId: string
  targetNodeId: string
  edgeType: string
}

export interface RepositoryImportRequest {
  githubUrl: string
  projectId: string
  branch?: string
}

export interface RepositoryQueryRequest {
  query: string
  maxResults?: number
  includeTypes?: string[]
}

export interface QueryResult {
  chunkType: string
  sourceId: string
  content: string
  similarityScore: number
  metadata: Record<string, unknown>
}

export interface RepositoryQueryResponse {
  query: string
  repositoryId: string
  results: QueryResult[]
}

export interface GitHubRepo {
  id: number
  name: string
  fullName: string
  description: string | null
  private: boolean
  htmlUrl: string
  defaultBranch: string
  language: string | null
  stargazersCount: number
}
