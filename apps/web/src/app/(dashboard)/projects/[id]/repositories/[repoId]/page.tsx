'use client'

import { use } from 'react'
import Link from 'next/link'
import { ChevronLeft, RefreshCw, Loader2, GitBranch, ExternalLink } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useRepository, useReindexRepository } from '@/hooks/use-repositories'
import { IngestionProgress } from '@/features/repositories/components/ingestion-progress'
import { ArchitectureOverview } from '@/features/repositories/components/architecture-overview'
import { RepositoryQuery } from '@/features/repositories/components/repository-query'

interface PageProps {
  params: Promise<{ id: string; repoId: string }>
}

export default function RepositoryDetailPage({ params }: PageProps) {
  const { id: projectId, repoId } = use(params)
  const { data: repo, isLoading } = useRepository(repoId)
  const { mutate: reindex, isPending: isReindexing } = useReindexRepository()

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-4 w-48" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }

  if (!repo) return null

  const isReady = repo.ingestionStatus === 'ready'
  const isProcessing = !['ready', 'failed'].includes(repo.ingestionStatus)

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <Link
        href={`/projects/${projectId}/repositories`}
        className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ChevronLeft className="h-4 w-4" />
        Repositories
      </Link>

      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-violet-100 dark:bg-violet-900/30">
              <GitBranch className="h-5 w-5 text-violet-600 dark:text-violet-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold">{repo.name}</h1>
              {repo.primaryLanguage && (
                <p className="text-sm text-muted-foreground">{repo.primaryLanguage}</p>
              )}
            </div>
          </div>

          {repo.githubUrl && (
            <a
              href={repo.githubUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-primary transition-colors"
            >
              {repo.githubUrl}
              <ExternalLink className="h-3 w-3" />
            </a>
          )}

          {repo.detectedFrameworks.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {repo.detectedFrameworks.map((fw) => (
                <Badge key={fw} variant="outline" className="text-xs">{fw}</Badge>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {isReady && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => reindex(repoId)}
              disabled={isReindexing}
            >
              {isReindexing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
              )}
              Reindex
            </Button>
          )}
        </div>
      </div>

      {/* Ingestion progress (hidden when ready) */}
      {isProcessing && (
        <IngestionProgress repositoryId={repoId} />
      )}

      {/* Stats */}
      {isReady && (
        <div className="flex gap-6 text-sm text-muted-foreground border-b pb-4">
          <span>{repo.fileCount.toLocaleString()} files</span>
          <span>{(repo.totalLines / 1000).toFixed(1)}K lines</span>
          {repo.lastIndexedAt && (
            <span>Last indexed {new Date(repo.lastIndexedAt).toLocaleDateString()}</span>
          )}
        </div>
      )}

      {/* Tabs */}
      <Tabs defaultValue="architecture">
        <TabsList>
          <TabsTrigger value="architecture" disabled={!isReady}>Architecture</TabsTrigger>
          <TabsTrigger value="query" disabled={!isReady}>
            Ask Aura
          </TabsTrigger>
          <TabsTrigger value="prompts" disabled={!isReady}>Prompts</TabsTrigger>
        </TabsList>

        <TabsContent value="architecture" className="mt-6">
          {isReady ? (
            <ArchitectureOverview repositoryId={repoId} />
          ) : (
            <div className="text-center py-12 text-muted-foreground">
              <p className="text-sm">
                {isProcessing
                  ? 'Architecture will be available once ingestion completes.'
                  : 'Ingestion failed. Please try reindexing.'}
              </p>
            </div>
          )}
        </TabsContent>

        <TabsContent value="query" className="mt-6">
          {isReady ? (
            <RepositoryQuery repositoryId={repoId} />
          ) : (
            <div className="text-center py-12 text-muted-foreground">
              <p className="text-sm">Semantic search will be available once ingestion completes.</p>
            </div>
          )}
        </TabsContent>

        <TabsContent value="prompts" className="mt-6">
          {isReady ? (
            <div className="text-center py-12 text-muted-foreground">
              <p className="text-sm">Prompt explorer coming soon.</p>
            </div>
          ) : null}
        </TabsContent>
      </Tabs>
    </div>
  )
}
