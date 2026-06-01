export type DeploymentStatus =
  | 'pending' | 'building' | 'deploying' | 'running'
  | 'failed' | 'stopped' | 'archived'

export type BuildStatus = 'pending' | 'running' | 'succeeded' | 'failed'

export type DeploymentTier = 'free' | 'standard' | 'pro'

export interface Deployment {
  id: string
  projectId: string
  repositoryId: string
  name: string
  slug: string
  description: string | null
  status: DeploymentStatus
  tier: DeploymentTier
  currentVersion: string | null
  endpointUrl: string | null
  replicas: number
  maxReplicas: number
  framework: string | null
  pythonVersion: string
  lastDeployedAt: string | null
  errorMessage: string | null
  createdAt: string
  updatedAt: string
  agentManifest: Record<string, unknown>
}

export interface DeploymentBuild {
  id: string
  deploymentId: string
  version: string
  status: BuildStatus
  commitSha: string | null
  commitMessage: string | null
  imageTag: string | null
  imageSizeMb: number | null
  buildDurationSeconds: number | null
  startedAt: string | null
  completedAt: string | null
  triggeredBy: string
  errorMessage: string | null
}

export interface DeploymentVersion {
  id: string
  version: string
  isCurrent: boolean
  isRollbackTarget: boolean
  deployedAt: string
}

export interface DeploymentLog {
  id: string
  level: 'info' | 'warning' | 'error' | 'debug'
  source: 'build' | 'runtime' | 'system'
  message: string
  createdAt: string
  metadata: Record<string, unknown>
}

export interface RuntimeMetric {
  requestCount: number
  errorCount: number
  avgLatencyMs: number
  p95LatencyMs: number
  totalTokensUsed: number
  totalCostUsd: number
  activeReplicas: number
  timestamp: string
}

export interface DeploymentSecret {
  id: string
  keyName: string
  description: string | null
  lastRotatedAt: string | null
}

export interface DeploymentDetail {
  deployment: Deployment
  currentBuild: DeploymentBuild | null
  recentLogs: DeploymentLog[]
  metricsSummary: RuntimeMetric | null
  versions: DeploymentVersion[]
}

export interface CreateDeploymentRequest {
  repositoryId: string
  projectId: string
  name: string
  description?: string
  tier?: DeploymentTier
  envVars?: Record<string, string>
}
