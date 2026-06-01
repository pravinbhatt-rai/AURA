'use client'

import Link from 'next/link'
import { ExternalLink, GitBranch, RefreshCw, Loader2 } from 'lucide-react'
import { formatRelativeTime } from '@/lib/utils'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { DeploymentStatusBadge } from './deployment-status-badge'
import { useRedeploy } from '@/hooks/use-deployments'
import type { Deployment } from '@/types/deployment'

interface DeploymentCardProps {
  deployment: Deployment
  projectId: string
}

export function DeploymentCard({ deployment, projectId }: DeploymentCardProps) {
  const { mutate: redeploy, isPending } = useRedeploy()

  return (
    <Card className="group hover:shadow-md transition-shadow">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-100 dark:bg-indigo-900/30">
              <GitBranch className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            </div>
            <div className="min-w-0">
              <Link
                href={`/projects/${projectId}/deployments/${deployment.id}`}
                className="font-semibold text-sm hover:text-primary transition-colors truncate block"
              >
                {deployment.name}
              </Link>
              {deployment.framework && (
                <p className="text-xs text-muted-foreground">{deployment.framework}</p>
              )}
            </div>
          </div>
          <DeploymentStatusBadge status={deployment.status} />
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {/* Endpoint URL */}
        {deployment.endpointUrl && deployment.status === 'running' && (
          <a
            href={deployment.endpointUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 text-xs text-primary hover:underline font-mono truncate"
          >
            <ExternalLink className="h-3 w-3 shrink-0" />
            {deployment.endpointUrl}
          </a>
        )}

        {/* Error */}
        {deployment.errorMessage && (
          <p className="text-xs text-red-500 truncate">{deployment.errorMessage}</p>
        )}

        {/* Footer */}
        <div className="flex items-center justify-between">
          <div className="text-xs text-muted-foreground space-y-0.5">
            {deployment.currentVersion && (
              <p className="font-mono">{deployment.currentVersion}</p>
            )}
            {deployment.lastDeployedAt && (
              <p>Deployed {formatRelativeTime(deployment.lastDeployedAt)}</p>
            )}
          </div>
          {deployment.status === 'running' && (
            <Button
              variant="ghost"
              size="sm"
              className="h-7 text-xs"
              onClick={() => redeploy(deployment.id)}
              disabled={isPending}
            >
              {isPending
                ? <Loader2 className="h-3.5 w-3.5 animate-spin" />
                : <RefreshCw className="h-3.5 w-3.5" />
              }
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
