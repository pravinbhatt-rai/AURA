'use client'

import { use, useState } from 'react'
import Link from 'next/link'
import { ChevronLeft, PlayCircle, Loader2, Clock, CheckCircle, XCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Skeleton } from '@/components/ui/skeleton'
import { formatRelativeTime } from '@/lib/utils'
import { useAnalysisList, useAnalysisDetail, useStartAnalysis } from '@/hooks/use-analysis'
import { AuraScore } from '@/features/analysis/components/aura-score'
import { FindingsList } from '@/features/analysis/components/findings-list'
import { RecommendationsList } from '@/features/analysis/components/recommendations-list'
import { BeforeAfterView } from '@/features/analysis/components/before-after-view'
import type { AnalysisStatus } from '@/types/analysis'

interface PageProps {
  params: Promise<{ id: string; repoId: string }>
}

const STATUS_CONFIG: Record<AnalysisStatus, { icon: React.ElementType; label: string; pulse: boolean }> = {
  pending:   { icon: Clock, label: 'Queued', pulse: false },
  running:   { icon: Loader2, label: 'Running', pulse: true },
  completed: { icon: CheckCircle, label: 'Completed', pulse: false },
  failed:    { icon: XCircle, label: 'Failed', pulse: false },
}

export default function AnalysisPage({ params }: PageProps) {
  const { id: projectId, repoId } = use(params)
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null)
  const { mutate: startAnalysis, isPending: isStarting } = useStartAnalysis()
  const { data: runs, isLoading: loadingRuns } = useAnalysisList(repoId)

  const activeRunId = selectedRunId ?? (runs?.[0]?.id ?? null)
  const { data: detail, isLoading: loadingDetail } = useAnalysisDetail(activeRunId ?? '', !!activeRunId)

  const handleStart = () => {
    startAnalysis({ repositoryId: repoId, projectId }, {
      onSuccess: (run) => setSelectedRunId(run.id),
    })
  }

  const run = detail?.run
  const isRunning = run?.status === 'running' || run?.status === 'pending'
  const isComplete = run?.status === 'completed'

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <Link
        href={`/projects/${projectId}/repositories/${repoId}`}
        className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ChevronLeft className="h-4 w-4" />
        Repository
      </Link>

      {/* Header */}
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold">Agent Analysis</h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            AI-powered analysis of your agent architecture, cost, security, and reliability.
          </p>
        </div>
        <Button onClick={handleStart} disabled={isStarting || isRunning}>
          {isStarting || isRunning ? (
            <><Loader2 className="h-4 w-4 animate-spin mr-2" />Analyzing...</>
          ) : (
            <><PlayCircle className="h-4 w-4 mr-2" />Run Analysis</>
          )}
        </Button>
      </div>

      {/* Past runs */}
      {runs && runs.length > 0 && (
        <div className="flex gap-2 flex-wrap">
          {runs.slice(0, 5).map((r) => {
            const cfg = STATUS_CONFIG[r.status]
            const Icon = cfg.icon
            return (
              <button
                key={r.id}
                onClick={() => setSelectedRunId(r.id)}
                className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs transition-colors ${
                  activeRunId === r.id
                    ? 'bg-primary text-primary-foreground border-primary'
                    : 'hover:bg-muted'
                }`}
              >
                <Icon className={`h-3.5 w-3.5 ${cfg.pulse ? 'animate-spin' : ''}`} />
                {r.overallScore != null && <span className="font-semibold">{Math.round(r.overallScore)}</span>}
                <span className="text-muted-foreground">{formatRelativeTime(r.createdAt)}</span>
              </button>
            )
          })}
        </div>
      )}

      {/* No analyses yet */}
      {!loadingRuns && (!runs || runs.length === 0) && (
        <div className="rounded-xl border-2 border-dashed p-12 text-center space-y-4">
          <div className="flex h-14 w-14 mx-auto items-center justify-center rounded-xl bg-violet-100 dark:bg-violet-900/30">
            <PlayCircle className="h-7 w-7 text-violet-600 dark:text-violet-400" />
          </div>
          <div className="space-y-1">
            <h3 className="font-semibold">No analyses yet</h3>
            <p className="text-sm text-muted-foreground max-w-sm mx-auto">
              Run your first analysis to get specific findings, scores, and recommendations for your AI agents.
            </p>
          </div>
          <Button onClick={handleStart} disabled={isStarting}>
            <PlayCircle className="h-4 w-4 mr-2" />
            Run First Analysis
          </Button>
        </div>
      )}

      {/* Analysis results */}
      {activeRunId && (
        <>
          {loadingDetail || isRunning ? (
            <div className="grid lg:grid-cols-[280px,1fr] gap-6">
              <Skeleton className="h-64" />
              <Skeleton className="h-64" />
            </div>
          ) : isComplete && detail ? (
            <div className="grid lg:grid-cols-[280px,1fr] gap-6">
              {/* Score panel */}
              <div className="space-y-4">
                <div className="rounded-xl border bg-card p-6">
                  <AuraScore
                    score={run!.overallScore ?? 0}
                    scores={detail.scores}
                    size="md"
                  />
                </div>
                {detail.beforeAfter && (
                  <div className="rounded-xl border bg-card p-4 space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Before → After</h3>
                    <div className="space-y-2 text-sm">
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Cost/req</span>
                        <span className="font-medium text-emerald-500">
                          {detail.beforeAfter.projected.costPerRequestUsd != null
                            ? `$${detail.beforeAfter.projected.costPerRequestUsd.toFixed(5)}`
                            : '—'}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Savings</span>
                        <span className="font-medium text-emerald-500">
                          {detail.costReport?.potentialSavingsPercent != null
                            ? `~${Math.round(detail.costReport.potentialSavingsPercent)}%`
                            : '—'}
                        </span>
                      </div>
                    </div>
                  </div>
                )}
                {run?.summary && (
                  <p className="text-xs text-muted-foreground leading-relaxed">{run.summary}</p>
                )}
              </div>

              {/* Main content */}
              <div>
                <Tabs defaultValue="recommendations">
                  <TabsList className="mb-6">
                    <TabsTrigger value="recommendations">
                      Recommendations ({detail.recommendations.length})
                    </TabsTrigger>
                    <TabsTrigger value="findings">
                      Findings ({detail.findings.length})
                    </TabsTrigger>
                    <TabsTrigger value="before-after">Before / After</TabsTrigger>
                  </TabsList>

                  <TabsContent value="recommendations">
                    <RecommendationsList recommendations={detail.recommendations} />
                  </TabsContent>

                  <TabsContent value="findings">
                    <FindingsList findings={detail.findings} />
                  </TabsContent>

                  <TabsContent value="before-after">
                    {detail.beforeAfter ? (
                      <BeforeAfterView data={detail.beforeAfter} />
                    ) : (
                      <p className="text-sm text-muted-foreground">Before/After data not available.</p>
                    )}
                  </TabsContent>
                </Tabs>
              </div>
            </div>
          ) : run?.status === 'failed' ? (
            <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-6 text-center space-y-2">
              <XCircle className="h-8 w-8 text-destructive mx-auto" />
              <p className="font-medium">Analysis failed</p>
              <p className="text-sm text-muted-foreground">{run.error || 'Unknown error'}</p>
              <Button variant="outline" size="sm" onClick={handleStart}>Retry</Button>
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}
