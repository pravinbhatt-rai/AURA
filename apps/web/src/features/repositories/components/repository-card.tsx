'use client'

import Link from 'next/link'
import { formatRelativeTime } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import type { RepositoryListItem, IngestionStatus } from '@/types/repository'
import {
  GitBranch,
  FileCode2,
  Clock,
  CheckCircle,
  XCircle,
  Loader2,
  Layers,
} from 'lucide-react'

const STATUS_CONFIG: Record<IngestionStatus, {
  label: string
  variant: 'default' | 'secondary' | 'destructive' | 'outline'
  icon: React.ElementType
  pulse?: boolean
}> = {
  pending: { label: 'Queued', variant: 'secondary', icon: Clock },
  cloning: { label: 'Cloning', variant: 'default', icon: GitBranch, pulse: true },
  scanning: { label: 'Scanning', variant: 'default', icon: Loader2, pulse: true },
  parsing: { label: 'Parsing', variant: 'default', icon: FileCode2, pulse: true },
  embedding: { label: 'Embedding', variant: 'default', icon: Loader2, pulse: true },
  graph_building: { label: 'Building graph', variant: 'default', icon: Layers, pulse: true },
  summarizing: { label: 'Summarizing', variant: 'default', icon: Loader2, pulse: true },
  ready: { label: 'Ready', variant: 'default', icon: CheckCircle },
  failed: { label: 'Failed', variant: 'destructive', icon: XCircle },
}

const FRAMEWORK_COLORS: Record<string, string> = {
  langgraph: 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300',
  crewai: 'bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-300',
  openai_agents: 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300',
  pydantic_ai: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  default: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
}

interface RepositoryCardProps {
  repository: RepositoryListItem
  projectId: string
}

export function RepositoryCard({ repository, projectId }: RepositoryCardProps) {
  const statusConfig = STATUS_CONFIG[repository.ingestionStatus] || STATUS_CONFIG.pending
  const StatusIcon = statusConfig.icon

  return (
    <Card className="group hover:shadow-md transition-shadow">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-violet-100 dark:bg-violet-900/30">
              <GitBranch className="h-4 w-4 text-violet-600 dark:text-violet-400" />
            </div>
            <div className="min-w-0">
              <Link
                href={`/projects/${projectId}/repositories/${repository.id}`}
                className="font-semibold text-sm hover:text-primary transition-colors truncate block"
              >
                {repository.name}
              </Link>
              {repository.primaryLanguage && (
                <p className="text-xs text-muted-foreground">{repository.primaryLanguage}</p>
              )}
            </div>
          </div>
          <Badge
            variant={statusConfig.variant}
            className="shrink-0 text-xs gap-1"
          >
            <StatusIcon className={`h-3 w-3 ${statusConfig.pulse ? 'animate-spin' : ''}`} />
            {statusConfig.label}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {/* Frameworks */}
        {repository.detectedFrameworks.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {repository.detectedFrameworks.map((fw) => (
              <span
                key={fw}
                className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium ${
                  FRAMEWORK_COLORS[fw] || FRAMEWORK_COLORS.default
                }`}
              >
                {fw}
              </span>
            ))}
          </div>
        )}

        {/* Stats */}
        {repository.ingestionStatus === 'ready' && (
          <div className="flex gap-4 text-xs text-muted-foreground">
            <span className="flex items-center gap-1">
              <FileCode2 className="h-3 w-3" />
              {repository.fileCount.toLocaleString()} files
            </span>
            {repository.lastIndexedAt && (
              <span className="flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {formatRelativeTime(repository.lastIndexedAt)}
              </span>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
