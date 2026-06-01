export type DeployStatus =
  | "pending" | "building" | "pushing" | "provisioning"
  | "running" | "paused" | "stopping" | "stopped" | "failed"
  | "terminated" | "archived"

export interface Deployment {
  id: string
  name: string
  slug?: string
  framework?: string
  status: DeployStatus
  port?: number
  replicasDesired: number
  replicasReady: number
  cpuRequest: number
  memoryRequestMb: number
  errorMessage?: string
  lastDeployedAt?: string
  createdAt: string
  publicUrl?: string
}

export interface CloudImage {
  id: string
  name: string
  tag: string
  framework?: string
  buildStatus: "pending" | "building" | "succeeded" | "failed" | "cancelled"
  sizeBytes?: number
  builtAt?: string
  createdAt: string
}

export interface CloudEvent {
  type: string
  severity: "info" | "warning" | "error" | "critical"
  message: string
  at: string
}

export interface CloudMetricPoint {
  name: string
  value: number
  unit?: string
  at: string
}

export interface CloudSecret {
  id: string
  name: string
  type: string
  hint: string
  description?: string
  deploymentId?: string
  createdAt: string
}

export interface CloudCluster {
  id: string
  name: string
  type: string
  status: string
  phase: string
  cpuUsed: number
  cpuTotal: number
  memoryUsedGb: number
  memoryTotalGb: number
}

export interface AutoscalingPolicy {
  enabled: boolean
  scaleToZero: boolean
  cpuTargetPct: number
  memoryTargetPct: number
  cooldownSeconds: number
  idleTimeoutSeconds: number
  lastDirection?: string
  lastScaleEventAt?: string
}

export interface DeployStreamEvent {
  type: "status" | "log" | "deployed" | "error"
  status?: DeployStatus
  deploymentId?: string
  url?: string
  port?: number
  containerId?: string
  simulated?: boolean
  message?: string
  line?: string
}
