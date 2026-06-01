export type MemoryObjectType =
  | 'knowledge'
  | 'task'
  | 'decision'
  | 'goal'
  | 'document'
  | 'conversation'
  | 'artifact'
  | 'agent_observation'
  | 'entity'
  | 'fact'

export interface MemoryObject {
  id: string
  workspaceId: string
  memoryType: MemoryObjectType
  title: string
  status: 'active' | 'archived' | 'draft' | 'superseded'
  content: Record<string, unknown>
  body?: string
  summary?: string
  tags?: string[]
  confidence: number
  importance: number
  version: number
  createdByAgent?: string
  sourceType?: string
  traceId?: string
  createdAt: string
  updatedAt: string
}

export interface MemoryWorkspace {
  id: string
  name: string
  slug: string
  description?: string
  workspaceType?: string
  industry?: string
  isActive: boolean
  totalMemoryObjects: number
  totalEntities: number
  totalRelationships: number
  createdAt: string
}

export interface MemoryTask {
  id: string
  title: string
  status: string
  priority: number
  assignedToAgent?: string
  createdByAgent?: string
  inputData?: Record<string, unknown>
  outputData?: Record<string, unknown>
  dueAt?: string
  completedAt?: string
  createdAt: string
}

export interface MemoryGoal {
  id: string
  title: string
  status: string
  goalType: string
  targetMetric?: string
  targetValue?: number
  currentValue?: number
  progressPercent?: number
  deadlineAt?: string
  createdAt: string
}

export interface MemoryDecision {
  id: string
  title: string
  decision: string
  reasoning?: string
  confidence: number
  decidedByAgent?: string
  decidedAt: string
}

export interface MemoryRelationship {
  id: string
  sourceId: string
  sourceType: string
  targetId: string
  targetType: string
  edgeType: string
  label?: string
  weight: number
  createdAt: string
}

export interface MemoryHistoryEntry {
  id: string
  memoryId: string
  version: number
  changeSummary?: string
  changedByAgent?: string
  snapshotData?: Record<string, unknown>
  createdAt: string
}

export interface CreateWorkspaceRequest {
  name: string
  slug: string
  workspaceType?: string
  description?: string
  projectId?: string
}

export interface WriteMemoryRequest {
  workspaceId: string
  memoryType: MemoryObjectType
  title: string
  content: Record<string, unknown>
  body?: string
  tags?: string[]
  importance?: number
  agentAddress?: string
}

export interface QueryMemoryRequest {
  workspaceId: string
  memoryType?: MemoryObjectType
  searchText?: string
  tags?: string[]
  limit?: number
  minImportance?: number
}
