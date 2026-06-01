'use client'

import { use } from 'react'
import Link from 'next/link'
import {
  ChevronLeft, ExternalLink, RefreshCw, RotateCcw,
  Loader2, Terminal, BarChart3, History,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Skeleton } from '@/components/ui/skeleton'
import { Badge } from '@/components/ui/badge'
import { DeploymentStatusBadge } from '@/features/deployments/components/deployment-status-badge'
import { BuildLogViewer } from '@/features/deployments/components/build-log-viewer'
import {
  useDeploymentDetail, useDeploymentLogs, useDeploymentMetrics,
  useDeploymentVersions, useRedeploy, useRollback,
} from '@/hooks/use-deployments'
import { formatRelativeTime } from '@/lib/utils'

interface PageProps {
  params: Promise<{ id: string; deploymentId: string }>
}

export default function DeploymentDetailPage({ params }: PageProps) {
  const { id: projectId, deploymentId } = use(params)
  const { data: detail, isLoading } = useDeploymentDetail(deploymentId)
  const { data: logs } = useDeploymentLogs(deploymentId, 200)
  const { data: metrics } = useDeploymentMetrics(deploymentId)
  const { data: versions } = useDeploymentVersions(deploymentId)
  const { mutate: redeploy, isPending: isRedeploying } = useRedeploy()
  const { mutate: rollback, isPending: isRollingBack } = useRollback()

  if (isLoading) return (
    <div className="space-y-4">
      <Skeleton className="h-8 w-64" />
      <Skeleton className="h-48 w-full" />
    </div>
  )

  if (!detail) return null
  const { deployment } = detail
  const isActive = ['pending', 'building', 'deploying'].includes(deployment.status)
  const isRunning = deployment.status === 'running'

  return (
    <div className="space-y-6">
      <Link
        href={`/projects/${projectId}/deployments`}
        className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ChevronLeft className="h-4 w-4" />
        Deployments
      </Link>

      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-xl font-bold">{deployment.name}</h1>
            <DeploymentStatusBadge status={deployment.status} />
            {deployment.currentVersion && (
              <Badge variant="outline" className="font-mono text-xs">{deployment.currentVersion}</Badge>
            )}
          </div>
          {deployment.endpointUrl && isRunning && (
            <a
              href={deployment.endpointUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 text-sm text-primary hover:underline font-mono"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              {deployment.endpointUrl}
            </a>
          )}
          {deployment.errorMessage && (
            <p className="text-sm text-red-500">{deployment.errorMessage}</p>
          )}
        </div>

        <div className="flex gap-2 shrink-0">
          {isRunning && (
            <Button variant="outline" size="sm" onClick={() => redeploy(deploymentId)} disabled={isRedeploying}>
              {isRedeploying
                ? <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5" />
                : <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
              }
              Redeploy
            </Button>
          )}
        </div>
      </div>

      {/* Quick stats */}
      {isRunning && metrics && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: 'Requests', value: metrics.requestCount.toLocaleString() },
            { label: 'Errors', value: metrics.errorCount.toLocaleString() },
            { label: 'Avg Latency', value: `${Math.round(metrics.avgLatencyMs)}ms` },
            { label: 'Total Cost', value: `$${metrics.totalCostUsd.toFixed(4)}` },
          ].map(({ label, value }) => (
            <div key={label} className="rounded-lg border bg-card p-3 text-center">
              <p className="text-lg font-bold">{value}</p>
              <p className="text-xs text-muted-foreground">{label}</p>
            </div>
          ))}
        </div>
      )}

      {/* Tabs */}
      <Tabs defaultValue="logs">
        <TabsList>
          <TabsTrigger value="logs">
            <Terminal className="h-3.5 w-3.5 mr-1.5" />
            Logs
          </TabsTrigger>
          <TabsTrigger value="versions">
            <History className="h-3.5 w-3.5 mr-1.5" />
            Versions ({versions?.length ?? 0})
          </TabsTrigger>
          <TabsTrigger value="metrics">
            <BarChart3 className="h-3.5 w-3.5 mr-1.5" />
            Metrics
          </TabsTrigger>
        </TabsList>

        <TabsContent value="logs" className="mt-4">
          <BuildLogViewer
            logs={logs ?? []}
            isStreaming={isActive}
            maxHeight="500px"
          />
        </TabsContent>

        <TabsContent value="versions" className="mt-4">
          <div className="space-y-2">
            {versions?.map((v) => (
              <div key={v.id} className="flex items-center justify-between rounded-lg border bg-card p-3">
                <div className="flex items-center gap-3">
                  <span className="font-mono text-sm font-medium">{v.version}</span>
                  {v.isCurrent && (
                    <Badge className="text-[10px] bg-emerald-500/10 text-emerald-600 border-0">Current</Badge>
                  )}
                  <span className="text-xs text-muted-foreground">{formatRelativeTime(v.deployedAt)}</span>
                </div>
                {!v.isCurrent && v.isRollbackTarget && (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-7 text-xs"
                    onClick={() => rollback({ id: deploymentId, version: v.version })}
                    disabled={isRollingBack}
                  >
                    <RotateCcw className="h-3.5 w-3.5 mr-1" />
                    Rollback
                  </Button>
                )}
              </div>
            )) ?? (
              <p className="text-sm text-muted-foreground text-center py-6">No versions yet.</p>
            )}
          </div>
        </TabsContent>

        <TabsContent value="metrics" className="mt-4">
          {metrics ? (
            <div className="grid sm:grid-cols-2 gap-4">
              {[
                { label: 'Total Requests', value: metrics.requestCount.toLocaleString() },
                { label: 'Error Count', value: metrics.errorCount.toLocaleString() },
                { label: 'Avg Latency', value: `${Math.round(metrics.avgLatencyMs)}ms` },
                { label: 'p95 Latency', value: `${Math.round(metrics.p95LatencyMs)}ms` },
                { label: 'Total Tokens', value: metrics.totalTokensUsed.toLocaleString() },
                { label: 'Total Cost', value: `$${metrics.totalCostUsd.toFixed(6)}` },
              ].map(({ label, value }) => (
                <div key={label} className="rounded-lg border bg-card p-4">
                  <p className="text-xs text-muted-foreground">{label}</p>
                  <p className="text-2xl font-bold mt-1">{value}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground text-center py-8">No metrics yet.</p>
          )}
        </TabsContent>
      </Tabs>
    </div>
  )
}
