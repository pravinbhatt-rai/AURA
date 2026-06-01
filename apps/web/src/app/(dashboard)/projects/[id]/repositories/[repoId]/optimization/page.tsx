'use client'

import { use, useState } from 'react'
import Link from 'next/link'
import {
  ChevronLeft, PlayCircle, Loader2, CheckCircle, XCircle,
  Clock, Lightbulb, Code2,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Skeleton } from '@/components/ui/skeleton'
import { formatRelativeTime } from '@/lib/utils'
import { useOptimizationList, useOptimizationDetail, useStartOptimization, useOptimizationPatches } from '@/hooks/use-optimization'
import { OpportunityScore } from '@/features/optimization/components/opportunity-score'
import { RecommendationsPanel } from '@/features/optimization/components/recommendations-panel'
import { PatchViewer } from '@/features/optimization/components/patch-viewer'
import { BeforeAfterSimulation } from '@/features/optimization/components/before-after-simulation'
import type { OptimizationStatus } from '@/types/optimization'

interface PageProps {
  params: Promise<{ id: string; repoId: string }>
}

const STATUS_CONFIG: Record<OptimizationStatus, { label: string; icon: React.ElementType; pulse: boolean }> = {
  pending:   { label: 'Queued',    icon: Clock,        pulse: false },
  running:   { label: 'Analyzing', icon: Loader2,      pulse: true },
  completed: { label: 'Done',      icon: CheckCircle,  pulse: false },
  failed:    { label: 'Failed',    icon: XCircle,      pulse: false },
}

export default function OptimizationPage({ params }: PageProps) {
  const { id: projectId, repoId } = use(params)
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null)
  const { mutate: startOpt, isPending: isStarting } = useStartOptimization()
  const { data: runs, isLoading: loadingRuns } = useOptimizationList(repoId)

  const activeRunId = selectedRunId ?? runs?.[0]?.id ?? null
  const { data: detail, isLoading: loadingDetail } = useOptimizationDetail(activeRunId ?? '', !!activeRunId)
  const { data: patches } = useOptimizationPatches(activeRunId ?? '')

  const handleStart = () => {
    startOpt({ repositoryId: repoId, projectId }, {
      onSuccess: (run) => setSelectedRunId(run.id),
    })
  }

  const run = detail?.run
  const isActive = run?.status === 'pending' || run?.status === 'running'
  const isComplete = run?.status === 'completed'

  return (
    <div className="space-y-6">
      <Link
        href={`/projects/${projectId}/repositories/${repoId}`}
        className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ChevronLeft className="h-4 w-4" />
        Repository
      </Link>

      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Lightbulb className="h-5 w-5 text-amber-500" />
            Optimization Engine
          </h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Evidence-based, measurable recommendations to improve cost, latency, and reliability.
          </p>
        </div>
        <Button onClick={handleStart} disabled={isStarting || !!isActive}>
          {isStarting || isActive ? (
            <><Loader2 className="h-4 w-4 animate-spin mr-2" />Analyzing...</>
          ) : (
            <><PlayCircle className="h-4 w-4 mr-2" />Run Optimization</>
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
                  activeRunId === r.id ? 'bg-primary text-primary-foreground border-primary' : 'hover:bg-muted'
                }`}
              >
                <Icon className={`h-3.5 w-3.5 ${cfg.pulse ? 'animate-spin' : ''}`} />
                {r.overallOpportunityScore != null && (
                  <span className="font-bold">{Math.round(r.overallOpportunityScore)}</span>
                )}
                {r.totalRecommendations > 0 && (
                  <span className="text-muted-foreground">{r.totalRecommendations} recs</span>
                )}
                <span className="text-muted-foreground">{formatRelativeTime(r.createdAt)}</span>
              </button>
            )
          })}
        </div>
      )}

      {/* Empty state */}
      {!loadingRuns && (!runs || runs.length === 0) && (
        <div className="rounded-xl border-2 border-dashed p-12 text-center space-y-4">
          <div className="flex h-14 w-14 mx-auto items-center justify-center rounded-xl bg-amber-100 dark:bg-amber-900/30">
            <Lightbulb className="h-7 w-7 text-amber-600 dark:text-amber-400" />
          </div>
          <div>
            <h3 className="font-semibold">No optimizations yet</h3>
            <p className="text-sm text-muted-foreground mt-1 max-w-sm mx-auto">
              Run the Optimization Engine to get specific, evidence-based recommendations for reducing cost, improving latency, and hardening reliability.
            </p>
          </div>
          <Button onClick={handleStart} disabled={isStarting}>
            <PlayCircle className="h-4 w-4 mr-2" />
            Run First Optimization
          </Button>
        </div>
      )}

      {/* Results */}
      {activeRunId && (
        <>
          {loadingDetail || isActive ? (
            <div className="space-y-4">
              {isActive && (
                <div className="rounded-xl border bg-card p-8 text-center space-y-3">
                  <Loader2 className="h-8 w-8 animate-spin text-amber-500 mx-auto" />
                  <p className="font-medium">Analyzing repository for optimization opportunities...</p>
                  <p className="text-sm text-muted-foreground">This takes 10-30 seconds.</p>
                </div>
              )}
              {loadingDetail && !isActive && (
                <div className="grid lg:grid-cols-[260px,1fr] gap-6">
                  <Skeleton className="h-80" />
                  <Skeleton className="h-80" />
                </div>
              )}
            </div>
          ) : isComplete && detail ? (
            <div className="grid lg:grid-cols-[260px,1fr] gap-6">
              {/* Opportunity Score sidebar */}
              <div className="rounded-xl border bg-card p-6">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground mb-4">Optimization Potential</h3>
                <OpportunityScore
                  score={run!.overallOpportunityScore ?? 0}
                  projectedCostSavings={run!.projectedCostSavingsPercent}
                  projectedLatencyReduction={run!.projectedLatencyReductionPercent}
                  projectedReliabilityGain={run!.projectedReliabilityGainPercent}
                  estimatedMonthlySavings={run!.estimatedMonthlySavingsUsd}
                />
                {run!.summary && (
                  <p className="text-xs text-muted-foreground mt-4 leading-relaxed">{run!.summary}</p>
                )}
              </div>

              {/* Main content */}
              <div>
                <Tabs defaultValue="recommendations">
                  <TabsList className="mb-6">
                    <TabsTrigger value="recommendations">
                      Recommendations ({detail.recommendations.length})
                    </TabsTrigger>
                    <TabsTrigger value="before-after">Before / After</TabsTrigger>
                    <TabsTrigger value="patches">
                      <Code2 className="h-3.5 w-3.5 mr-1.5" />
                      Code Suggestions ({patches?.length ?? 0})
                    </TabsTrigger>
                  </TabsList>

                  <TabsContent value="recommendations">
                    <RecommendationsPanel recommendations={detail.recommendations} />
                  </TabsContent>

                  <TabsContent value="before-after">
                    {detail.beforeAfter ? (
                      <BeforeAfterSimulation
                        beforeAfter={detail.beforeAfter}
                        simulation={detail.simulation}
                      />
                    ) : (
                      <p className="text-sm text-muted-foreground py-8 text-center">
                        Before/After data not available.
                      </p>
                    )}
                  </TabsContent>

                  <TabsContent value="patches">
                    <PatchViewer patches={patches ?? []} />
                  </TabsContent>
                </Tabs>
              </div>
            </div>
          ) : run?.status === 'failed' ? (
            <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-6 text-center space-y-2">
              <XCircle className="h-8 w-8 text-destructive mx-auto" />
              <p className="font-medium">Optimization failed</p>
              <p className="text-sm text-muted-foreground">{run.error}</p>
              <Button variant="outline" size="sm" onClick={handleStart}>Retry</Button>
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}
