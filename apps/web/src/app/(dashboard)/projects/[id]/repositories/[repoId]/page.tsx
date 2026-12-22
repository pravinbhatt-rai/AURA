'use client'

import { use } from 'react'
import Link from 'next/link'
import { ChevronLeft, RefreshCw, Loader2, GitBranch, ExternalLink, AlertTriangle, Info, Terminal } from 'lucide-react'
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
  const isPending = repo.ingestionStatus === 'pending'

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

      {/* Stuck in pending — needs Reindex */}
      {isPending && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 flex items-start gap-3">
          <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-amber-300">Processing not started</p>
            <p className="text-xs text-amber-200/70 mt-1">
              The repository was queued but the background worker wasn't running when it was imported.
              Click <strong>Reindex</strong> to start processing now.
            </p>
            <div className="mt-3 flex items-center gap-3 flex-wrap">
              <Button size="sm" onClick={() => reindex(repoId)} disabled={isReindexing}
                className="bg-amber-600 hover:bg-amber-700 h-7 text-xs">
                {isReindexing ? <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5" /> : <RefreshCw className="h-3.5 w-3.5 mr-1.5" />}
                Start Processing
              </Button>
              <p className="text-[10px] text-amber-300/60">No LLM or external service required — just git + Python</p>
            </div>
          </div>
        </div>
      )}

      {/* What processing needs */}
      {(isPending || isProcessing) && (
        <div className="rounded-lg border border-slate-700 bg-slate-900/60 p-3 flex items-start gap-3">
          <Info className="h-4 w-4 text-blue-400 shrink-0 mt-0.5" />
          <div className="text-xs text-slate-400 space-y-1">
            <p className="font-medium text-slate-300">What happens during processing:</p>
            <div className="grid grid-cols-2 gap-x-4 gap-y-0.5 mt-1">
              <p>✅ Git clone — requires internet</p>
              <p>✅ Code parsing — no LLM needed</p>
              <p>✅ Framework detection — no LLM</p>
              <p>✅ Capability extraction — no LLM</p>
              <p>✅ Knowledge graph — no LLM</p>
              <p className="text-slate-500">⚙️ Embeddings — needs <code className="text-blue-400">OPENAI_API_KEY</code> (skipped if not set)</p>
            </div>
            <p className="text-slate-500 mt-1 flex items-center gap-1">
              <Terminal className="h-3 w-3" />
              Embeddings skip gracefully — repo will be <strong className="text-slate-300">Ready</strong> without them.
              To enable: add <code className="text-blue-400">OPENAI_API_KEY=sk-...</code> to <code className="text-slate-400">apps/api/.env</code>
            </p>
          </div>
        </div>
      )}

      {/* Ingestion progress (hidden when ready) */}
      {isProcessing && !isPending && (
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
