'use client'

import { cn } from '@/lib/utils'
import type { BeforeAfter } from '@/types/analysis'
import { TrendingDown, ArrowRight, CheckCircle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

interface BeforeAfterViewProps {
  data: BeforeAfter
}

export function BeforeAfterView({ data }: BeforeAfterViewProps) {
  const { current, projected, improvements } = data

  const fmt = (v: number | null, suffix = '') =>
    v != null ? `${v.toLocaleString()}${suffix}` : '—'

  const fmtCost = (v: number | null) =>
    v != null ? `$${v.toFixed(4)}` : '—'

  return (
    <div className="space-y-6">
      {/* Summary comparison */}
      <div className="grid sm:grid-cols-2 gap-4">
        {/* Current */}
        <Card className="border-destructive/30 bg-destructive/5">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold text-destructive">Current State</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <MetricRow label="Aura Score" value={fmt(current.overallScore, '/100')} bad />
            <MetricRow label="Est. Cost/req" value={fmtCost(current.costPerRequestUsd)} bad />
            <MetricRow label="Reliability" value={fmt(current.reliabilityScore, '%')} bad />
            <MetricRow label="Latency" value={fmt(current.latencyMs, 'ms')} bad />
          </CardContent>
        </Card>

        {/* Projected */}
        <Card className="border-emerald-500/30 bg-emerald-500/5">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold text-emerald-600 dark:text-emerald-400">After Optimizations</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <MetricRow label="Aura Score" value={fmt(projected.overallScore, '/100')} />
            <MetricRow label="Est. Cost/req" value={fmtCost(projected.costPerRequestUsd)} />
            <MetricRow label="Reliability" value={fmt(projected.reliabilityScore, '%')} />
            <MetricRow label="Latency" value={fmt(projected.latencyMs, 'ms')} />
          </CardContent>
        </Card>
      </div>

      {/* Improvement breakdown */}
      {improvements.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold">Expected Improvements</h3>
          {improvements.map((imp, i) => (
            <div key={i} className="flex items-center gap-3 rounded-lg border p-3">
              <CheckCircle className="h-4 w-4 text-emerald-500 shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium capitalize">{imp.dimension}</p>
                <p className="text-xs text-muted-foreground">{imp.keyChange}</p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className="text-xs text-muted-foreground">{imp.currentValue ?? '—'}</span>
                <ArrowRight className="h-3 w-3 text-muted-foreground" />
                <span className="text-xs font-medium text-emerald-600 dark:text-emerald-400">{imp.projectedValue ?? '—'}</span>
                {imp.improvementPercent > 0 && (
                  <span className="flex items-center gap-0.5 text-xs font-semibold text-emerald-500">
                    <TrendingDown className="h-3 w-3" />
                    {Math.round(imp.improvementPercent)}%
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function MetricRow({ label, value, bad }: { label: string; value: string; bad?: boolean }) {
  return (
    <div className="flex justify-between items-center">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={cn('text-sm font-semibold', bad ? 'text-destructive' : 'text-emerald-600 dark:text-emerald-400')}>
        {value}
      </span>
    </div>
  )
}
