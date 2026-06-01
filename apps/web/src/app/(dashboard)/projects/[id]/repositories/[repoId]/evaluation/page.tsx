'use client'

import { use, useState } from 'react'
import Link from 'next/link'
import {
  ChevronLeft, PlayCircle, Loader2, CheckCircle, XCircle,
  Clock, FlaskConical, BarChart3,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Skeleton } from '@/components/ui/skeleton'
import { formatRelativeTime } from '@/lib/utils'
import { useEvaluationList, useEvaluationDetail, useStartEvaluation } from '@/hooks/use-evaluation'
import { AuraScore } from '@/features/analysis/components/aura-score'
import { CertificationBadge } from '@/features/evaluation/components/certification-badge'
import { BenchmarkTable } from '@/features/evaluation/components/benchmark-radar'
import { TestResultsTable } from '@/features/evaluation/components/test-results-table'
import type { EvaluationStatus } from '@/types/evaluation'

interface PageProps {
  params: Promise<{ id: string; repoId: string }>
}

const STATUS_CONFIG: Record<EvaluationStatus, { label: string; icon: React.ElementType; pulse: boolean }> = {
  pending:    { label: 'Queued',      icon: Clock,        pulse: false },
  generating: { label: 'Generating',  icon: FlaskConical, pulse: true },
  running:    { label: 'Running',     icon: Loader2,      pulse: true },
  evaluating: { label: 'Evaluating',  icon: BarChart3,    pulse: true },
  completed:  { label: 'Completed',   icon: CheckCircle,  pulse: false },
  failed:     { label: 'Failed',      icon: XCircle,      pulse: false },
}

const ACTIVE = ['pending', 'generating', 'running', 'evaluating']

export default function EvaluationPage({ params }: PageProps) {
  const { id: projectId, repoId } = use(params)
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null)
  const { mutate: startEval, isPending: isStarting } = useStartEvaluation()
  const { data: runs, isLoading: loadingRuns } = useEvaluationList(repoId)

  const activeRunId = selectedRunId ?? runs?.[0]?.id ?? null
  const { data: detail, isLoading: loadingDetail } = useEvaluationDetail(activeRunId ?? '', !!activeRunId)

  const handleStart = () => {
    startEval({ repositoryId: repoId, projectId }, {
      onSuccess: (run) => setSelectedRunId(run.id),
    })
  }

  const run = detail?.run
  const isActive = run && ACTIVE.includes(run.status)
  const isComplete = run?.status === 'completed'

  // Map scores for AuraScore component
  const scoresList = (detail?.scores ?? []).map(s => ({ dimension: s.dimension, score: s.score }))
  const overallScore = detail?.scores.find(s => s.dimension === 'overall')?.score ?? null

  // Convert results to test cases for table (using detail if available)
  const testCases = (detail?.results ?? []).map((r, i) => ({
    id: r.testCaseId,
    testType: 'happy_path' as const,
    name: `Test #${i + 1}`,
    description: null,
    inputData: {},
    expectedBehaviors: [],
    agentName: null,
    tags: [],
  }))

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
          <h1 className="text-xl font-bold flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-violet-500" />
            Agent Evaluation
          </h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Test your AI agents for reliability, security, hallucination, and cost efficiency.
          </p>
        </div>
        <Button onClick={handleStart} disabled={isStarting || !!isActive}>
          {isStarting || isActive ? (
            <><Loader2 className="h-4 w-4 animate-spin mr-2" />Evaluating...</>
          ) : (
            <><PlayCircle className="h-4 w-4 mr-2" />Run Evaluation</>
          )}
        </Button>
      </div>

      {/* Past runs selector */}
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
                {r.overallScore != null && <span className="font-bold">{Math.round(r.overallScore)}</span>}
                {r.certificationLevel !== 'none' && (
                  <span className="uppercase text-[10px] font-semibold">
                    {r.certificationLevel === 'elite' ? '🏆' : r.certificationLevel === 'platinum' ? '💎' : r.certificationLevel === 'gold' ? '🥇' : r.certificationLevel === 'silver' ? '🥈' : '🥉'}
                  </span>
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
          <div className="flex h-14 w-14 mx-auto items-center justify-center rounded-xl bg-violet-100 dark:bg-violet-900/30">
            <FlaskConical className="h-7 w-7 text-violet-600 dark:text-violet-400" />
          </div>
          <div>
            <h3 className="font-semibold">No evaluations yet</h3>
            <p className="text-sm text-muted-foreground mt-1 max-w-sm mx-auto">
              Run your first evaluation to get a hallucination score, reliability rating, security test results, and an Aura certification.
            </p>
          </div>
          <Button onClick={handleStart} disabled={isStarting}>
            <PlayCircle className="h-4 w-4 mr-2" />
            Run First Evaluation
          </Button>
        </div>
      )}

      {/* Evaluation results */}
      {activeRunId && (
        <>
          {loadingDetail || isActive ? (
            <div className="space-y-4">
              {isActive && (
                <div className="rounded-xl border bg-card p-6 text-center space-y-3">
                  <Loader2 className="h-8 w-8 animate-spin text-violet-500 mx-auto" />
                  <p className="font-medium">
                    {run?.status === 'generating' ? 'Generating test cases...' :
                     run?.status === 'running' ? `Running ${run.totalTests} tests...` :
                     run?.status === 'evaluating' ? 'Scoring results...' :
                     'Preparing evaluation...'}
                  </p>
                  {run?.totalTests > 0 && (
                    <p className="text-sm text-muted-foreground">
                      {run.testsPassed + run.testsFailed} / {run.totalTests} tests completed
                    </p>
                  )}
                </div>
              )}
              {(loadingDetail && !isActive) && <Skeleton className="h-64 w-full" />}
            </div>
          ) : isComplete && detail ? (
            <div className="space-y-6">
              {/* Score + Certification row */}
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {/* Aura Score */}
                <div className="rounded-xl border bg-card p-6">
                  <AuraScore
                    score={overallScore ?? 0}
                    scores={scoresList}
                    size="md"
                  />
                </div>

                {/* Certification */}
                {detail.certification && (
                  <div className="sm:col-span-1">
                    <CertificationBadge
                      level={detail.certification.level}
                      certificateId={detail.certification.certificateId}
                      overallScore={detail.certification.overallScore}
                      size="md"
                      className="h-full"
                    />
                  </div>
                )}

                {/* Quick stats */}
                <div className="rounded-xl border bg-card p-4 space-y-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Quick Stats</h3>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Tests Passed</span>
                      <span className="font-medium text-emerald-500">{run!.testsPassed}/{run!.totalTests}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Pass Rate</span>
                      <span className="font-medium">{run!.totalTests > 0 ? Math.round((run!.testsPassed / run!.totalTests) * 100) : 0}%</span>
                    </div>
                    {detail.latencyMetrics?.p95Ms && (
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">p95 Latency</span>
                        <span className="font-medium">{Math.round(detail.latencyMetrics.p95Ms)}ms</span>
                      </div>
                    )}
                    {detail.costMetrics && (
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Cost/req</span>
                        <span className="font-medium">${detail.costMetrics.avgCostPerTestUsd.toFixed(5)}</span>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Tabs */}
              <Tabs defaultValue="tests">
                <TabsList>
                  <TabsTrigger value="tests">Test Results ({run!.totalTests})</TabsTrigger>
                  <TabsTrigger value="benchmarks">Benchmarks</TabsTrigger>
                  <TabsTrigger value="certification">Certification</TabsTrigger>
                </TabsList>

                <TabsContent value="tests" className="mt-6">
                  <TestResultsTable testCases={testCases} results={detail.results} />
                </TabsContent>

                <TabsContent value="benchmarks" className="mt-6">
                  {detail.benchmarks.length > 0 ? (
                    <div className="space-y-4">
                      <p className="text-sm text-muted-foreground">
                        Comparing against {detail.benchmarks[0]?.comparisonGroupSize ?? 0} repositories.
                      </p>
                      <BenchmarkTable benchmarks={detail.benchmarks} scores={scoresList} />
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground text-center py-8">
                      Benchmarks will be available after more repositories have been evaluated.
                    </p>
                  )}
                </TabsContent>

                <TabsContent value="certification" className="mt-6">
                  {detail.certification ? (
                    <div className="max-w-md mx-auto space-y-4">
                      <CertificationBadge
                        level={detail.certification.level}
                        certificateId={detail.certification.certificateId}
                        overallScore={detail.certification.overallScore}
                        size="lg"
                      />
                      {detail.certification.criteriaMet.length > 0 && (
                        <div className="rounded-lg border bg-emerald-500/5 border-emerald-500/20 p-4 space-y-2">
                          <p className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">Criteria Met</p>
                          {detail.certification.criteriaMet.map((c, i) => (
                            <div key={i} className="flex items-start gap-2">
                              <CheckCircle className="h-3.5 w-3.5 text-emerald-500 shrink-0 mt-0.5" />
                              <p className="text-xs">{c}</p>
                            </div>
                          ))}
                        </div>
                      )}
                      {detail.certification.criteriaFailed.length > 0 && (
                        <div className="rounded-lg border bg-red-500/5 border-red-500/20 p-4 space-y-2">
                          <p className="text-xs font-semibold text-red-500">Areas for Improvement</p>
                          {detail.certification.criteriaFailed.map((c, i) => (
                            <div key={i} className="flex items-start gap-2">
                              <XCircle className="h-3.5 w-3.5 text-red-500 shrink-0 mt-0.5" />
                              <p className="text-xs">{c}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ) : (
                    <p className="text-center text-sm text-muted-foreground py-8">Certification data unavailable.</p>
                  )}
                </TabsContent>
              </Tabs>
            </div>
          ) : run?.status === 'failed' ? (
            <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-6 text-center space-y-2">
              <XCircle className="h-8 w-8 text-destructive mx-auto" />
              <p className="font-medium">Evaluation failed</p>
              <p className="text-sm text-muted-foreground">{run.error || 'An unexpected error occurred'}</p>
              <Button variant="outline" size="sm" onClick={handleStart}>Retry</Button>
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}
