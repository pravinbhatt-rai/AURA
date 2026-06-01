import type { Node, Edge, Viewport } from "@xyflow/react"

// ─── Node types ───────────────────────────────────────────────────────────────

export type StudioNodeType =
  | "agent" | "tool" | "memory" | "condition" | "loop" | "parallel"
  | "merge" | "humanApproval" | "scheduler" | "webhook" | "http"
  | "input" | "output" | "note" | "group"

export type EdgeFlowType = "task_flow" | "message_flow" | "memory_flow" | "dependency_flow" | "conditional"

export type NodeStatus = "idle" | "running" | "completed" | "failed" | "skipped"

// ─── Node data shapes ─────────────────────────────────────────────────────────

export interface BaseNodeData {
  label: string
  nodeType: StudioNodeType
  description?: string
  config: Record<string, unknown>
  // Runtime state
  status?: NodeStatus
  latencyMs?: number
  costUsd?: number
  errorMessage?: string
  selected?: boolean
}

export interface AgentNodeData extends BaseNodeData {
  nodeType: "agent"
  agentAddress?: string
  capabilities?: string[]
  skills?: string[]
  model?: string
  agentStatus?: string
}

export interface ToolNodeData extends BaseNodeData {
  nodeType: "tool"
  toolId?: string
  toolName?: string
  capability?: string
}

export interface MemoryNodeData extends BaseNodeData {
  nodeType: "memory"
  memoryType?: string
  operations?: ("read" | "write" | "search")[]
}

export interface ConditionNodeData extends BaseNodeData {
  nodeType: "condition"
  condition?: string
  truePath?: string
  falsePath?: string
}

export interface LoopNodeData extends BaseNodeData {
  nodeType: "loop"
  maxIterations?: number
  untilCondition?: string
}

export interface HumanApprovalNodeData extends BaseNodeData {
  nodeType: "humanApproval"
  approvers?: string[]
  timeoutHours?: number
  prompt?: string
}

export type AnyNodeData =
  | AgentNodeData | ToolNodeData | MemoryNodeData
  | ConditionNodeData | LoopNodeData | HumanApprovalNodeData
  | BaseNodeData

// ─── Canvas types ─────────────────────────────────────────────────────────────

export type StudioNode = Node<Record<string, unknown>, StudioNodeType>
export type StudioEdge = Edge & { data?: { label?: string; edgeType?: EdgeFlowType; condition?: string } }

export interface CanvasState {
  nodes: StudioNode[]
  edges: StudioEdge[]
  viewport: Viewport
}

// ─── Workflow ─────────────────────────────────────────────────────────────────

export interface Workflow {
  id: string
  projectId: string
  workspaceId?: string
  name: string
  description?: string
  status: "draft" | "active" | "archived" | "published"
  tags?: string[]
  icon?: string
  color?: string
  canvasState: CanvasState
  nodeCount: number
  edgeCount: number
  runCount: number
  lastRunAt?: string
  createdAt: string
  updatedAt: string
}

export interface WorkflowVersion {
  id: string
  workflowId: string
  version: number
  name?: string
  changelog?: string
  isPublished: boolean
  nodeCount: number
  edgeCount: number
  createdAt: string
}

export interface WorkflowExecution {
  id: string
  workflowId: string
  status: "pending" | "running" | "completed" | "failed" | "cancelled" | "simulated"
  inputData?: Record<string, unknown>
  outputData?: Record<string, unknown>
  nodeStates?: Record<string, NodeExecutionState>
  totalCostUsd: number
  totalLatencyMs?: number
  isSimulation: boolean
  errorMessage?: string
  traceId?: string
  startedAt?: string
  completedAt?: string
  createdAt: string
}

export interface NodeExecutionState {
  status: NodeStatus
  result?: unknown
  latencyMs?: number
  costUsd?: number
  error?: string
}

export interface WorkflowTemplate {
  id: string
  name: string
  description?: string
  category?: string
  tags?: string[]
  isFeatured: boolean
  useCount: number
  nodeCount: number
  previewData?: Record<string, unknown>
  createdAt: string
}

// ─── Simulation ───────────────────────────────────────────────────────────────

export interface SimulationResult {
  simulationId: string
  estimatedCostUsd: number
  estimatedLatencyMs: number
  executionPath: SimulationStep[]
  toolCalls: SimulationToolCall[]
  memoryAccesses: SimulationMemoryAccess[]
  modelCalls: SimulationModelCall[]
  warnings: string[]
  status: string
}

export interface SimulationStep {
  nodeId: string
  nodeType: string
  label: string
  estimatedCostUsd: number
  estimatedLatencyMs: number
}

export interface SimulationToolCall {
  tool: string
  count: number
  avgLatencyMs: number
}

export interface SimulationMemoryAccess {
  memoryType: string
  operation: string
}

export interface SimulationModelCall {
  model: string
  estimatedTokens: number
  estimatedCost: number
}

// ─── Library items ────────────────────────────────────────────────────────────

export interface AgentLibraryItem {
  id: string
  address: string
  name: string
  capabilities: string[]
  skills: string[]
  tags: string[]
  status: string
}

export interface ToolLibraryItem {
  id: string
  name: string
  icon: string
  category: string
  description: string
  capability: string
}

export interface MemoryLibraryItem {
  id: string
  name: string
  icon: string
  description: string
}
