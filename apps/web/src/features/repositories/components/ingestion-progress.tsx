'use client'

import { cn } from '@/lib/utils'
import { useRepositoryStatus } from '@/hooks/use-repositories'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import {
  CheckCircle,
  XCircle,
  Loader2,
  Clock,
  GitBranch,
  Search,
  Code2,
  Cpu,
  Network,
  FileText,
} from 'lucide-react'

const STEP_ICONS: Record<string, React.ElementType> = {
  pending: Clock,
  cloning: GitBranch,
  scanning: Search,
  parsing: Code2,
  embedding: Cpu,
  graph_building: Network,
  summarizing: FileText,
  ready: CheckCircle,
  failed: XCircle,
}

const STEP_LABELS: Record<string, string> = {
  pending: 'Queued',
  cloning: 'Cloning repository',
  scanning: 'Scanning files',
  parsing: 'Parsing code',
  embedding: 'Generating embeddings',
  graph_building: 'Building knowledge graph',
  summarizing: 'Generating architecture summary',
  ready: 'Ready',
  failed: 'Failed',
}

interface IngestionProgressProps {
  repositoryId: string
  className?: string
}

export function IngestionProgress({ repositoryId, className }: IngestionProgressProps) {
  const { data: status, isLoading } = useRepositoryStatus(repositoryId)

  if (isLoading || !status) return null
  if (status.status === 'ready') return null

  const Icon = STEP_ICONS[status.status] || Loader2
  const isProcessing = !['ready', 'failed', 'pending'].includes(status.status)
  const isFailed = status.status === 'failed'

  return (
    <div className={cn('rounded-lg border bg-card p-4 space-y-3', className)}>
      <div className="flex items-center gap-3">
        <div className={cn(
          'flex h-8 w-8 items-center justify-center rounded-full shrink-0',
          isFailed ? 'bg-destructive/10' : 'bg-primary/10',
        )}>
          <Icon className={cn(
            'h-4 w-4',
            isProcessing && 'animate-spin',
            isFailed ? 'text-destructive' : 'text-primary',
          )} />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium">
            {STEP_LABELS[status.status] || status.currentStep}
          </p>
          {isFailed && status.error && (
            <p className="text-xs text-destructive mt-0.5 truncate">{status.error}</p>
          )}
        </div>
        <Badge variant={isFailed ? 'destructive' : 'secondary'} className="shrink-0 text-xs">
          {status.progressPercent}%
        </Badge>
      </div>

      {isProcessing && (
        <Progress value={status.progressPercent} className="h-1.5" />
      )}

      {isProcessing && (status.filesTotal > 0 || status.embeddingsTotal > 0) && (
        <div className="flex gap-4 text-xs text-muted-foreground">
          {status.filesTotal > 0 && (
            <span>{status.filesScanned} / {status.filesTotal} files</span>
          )}
          {status.embeddingsTotal > 0 && (
            <span>{status.embeddingsCreated} / {status.embeddingsTotal} embeddings</span>
          )}
        </div>
      )}
    </div>
  )
}
