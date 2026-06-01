'use client'

import { useState } from 'react'
import {
  RefreshCw,
  Download,
  ChevronDown,
  ChevronUp,
  AlertTriangle,
  AlertCircle,
  Info,
  CheckCircle,
  TrendingUp,
  TrendingDown,
  Minus,
  FileText,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import { useCopilotReport, useGenerateReport } from '@/hooks/use-copilot-sessions'
import type { ReportFinding, ReportMetric, ReportRecommendation, ReportType } from '@/types/copilot'

const REPORT_TYPES: { value: ReportType; label: string }[] = [
  { value: 'full', label: 'Full Report' },
  { value: 'architecture', label: 'Architecture' },
  { value: 'cost', label: 'Cost Analysis' },
  { value: 'deployment', label: 'Deployment' },
  { value: 'ai_health', label: 'AI Health' },
]

const SEVERITY_CONFIG = {
  critical: { Icon: AlertTriangle, color: 'text-red-400', bg: 'bg-red-500/10 border-red-500/20' },
  high: { Icon: AlertCircle, color: 'text-orange-400', bg: 'bg-orange-500/10 border-orange-500/20' },
  medium: { Icon: AlertCircle, color: 'text-amber-400', bg: 'bg-amber-500/10 border-amber-500/20' },
  low: { Icon: Info, color: 'text-blue-400', bg: 'bg-blue-500/10 border-blue-500/20' },
  info: { Icon: CheckCircle, color: 'text-emerald-400', bg: 'bg-emerald-500/10 border-emerald-500/20' },
}

function FindingRow({ finding }: { finding: ReportFinding }) {
  const [expanded, setExpanded] = useState(false)
  const config = SEVERITY_CONFIG[finding.severity]
  const Icon = config.Icon

  return (
    <div className={cn('rounded-lg border p-3', config.bg)}>
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-start gap-2.5 text-left"
      >
        <Icon className={cn('h-4 w-4 shrink-0 mt-0.5', config.color)} />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs font-medium text-slate-200">{finding.title}</span>
            <span className={cn('text-[10px] font-semibold uppercase', config.color)}>
              {finding.severity}
            </span>
            <span className="text-[10px] text-slate-500">{finding.category}</span>
          </div>
          {expanded && (
            <p className="mt-1.5 text-xs text-slate-400 leading-relaxed">{finding.description}</p>
          )}
        </div>
        {expanded ? (
          <ChevronUp className="h-3.5 w-3.5 text-slate-500 shrink-0" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-slate-500 shrink-0" />
        )}
      </button>
    </div>
  )
}

function MetricCard({ metric }: { metric: ReportMetric }) {
  const TrendIcon =
    metric.trend === 'up'
      ? TrendingUp
      : metric.trend === 'down'
        ? TrendingDown
        : Minus
  const trendColor =
    metric.trend === 'up'
      ? 'text-emerald-400'
      : metric.trend === 'down'
        ? 'text-red-400'
        : 'text-slate-500'

  return (
    <div className="rounded-lg border border-slate-700/60 bg-slate-800/40 p-3">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[11px] text-slate-400 leading-tight">{metric.label}</p>
        {metric.trend && (
          <TrendIcon className={cn('h-3.5 w-3.5 shrink-0', trendColor)} />
        )}
      </div>
      <p className="mt-1.5 text-xl font-bold text-white">
        {metric.value}
        {metric.unit && <span className="ml-1 text-sm font-normal text-slate-400">{metric.unit}</span>}
      </p>
    </div>
  )
}

function RecommendationRow({ rec }: { rec: ReportRecommendation }) {
  const effortColor =
    rec.effort === 'low'
      ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20'
      : rec.effort === 'medium'
        ? 'text-amber-400 bg-amber-500/10 border-amber-500/20'
        : 'text-red-400 bg-red-500/10 border-red-500/20'

  return (
    <div className="flex items-start gap-3 rounded-lg border border-slate-700/60 bg-slate-800/30 p-3">
      <div className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-violet-500/20 text-[10px] font-bold text-violet-400">
        {rec.rank}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2 flex-wrap mb-1">
          <span className="text-xs font-medium text-slate-200">{rec.title}</span>
          <span className={cn('rounded-full border px-1.5 py-0.5 text-[9px] font-semibold uppercase', effortColor)}>
            {rec.effort} effort
          </span>
        </div>
        <p className="text-[11px] text-slate-500 leading-relaxed">{rec.action}</p>
        {rec.impact && (
          <p className="mt-1 text-[11px] text-slate-400">
            <span className="font-medium">Impact:</span> {rec.impact}
          </p>
        )}
      </div>
    </div>
  )
}

interface ReportViewerProps {
  repositoryId: string
  repositoryName?: string
  className?: string
}

export function ReportViewer({ repositoryId, repositoryName, className }: ReportViewerProps) {
  const [reportType, setReportType] = useState<ReportType>('full')

  const { data: report, isLoading, isError } = useCopilotReport(repositoryId, reportType)
  const { mutate: generateReport, isPending: isGenerating } = useGenerateReport()

  const handleGenerate = () => {
    generateReport({ repositoryId, reportType })
  }

  const isWorking = isLoading || isGenerating

  return (
    <div className={cn('flex flex-col h-full', className)}>
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-700/60 px-4 py-3">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-slate-400" />
          <span className="text-sm font-semibold text-slate-200">
            {repositoryName ? `${repositoryName} — Report` : 'Repository Report'}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <Select
            value={reportType}
            onValueChange={(v) => setReportType(v as ReportType)}
          >
            <SelectTrigger className="h-8 w-40 border-slate-700 bg-slate-800 text-xs text-slate-200">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="border-slate-700 bg-slate-900">
              {REPORT_TYPES.map((t) => (
                <SelectItem key={t.value} value={t.value} className="text-xs text-slate-300">
                  {t.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <Button
            size="sm"
            variant="outline"
            className="h-8 border-slate-700 bg-slate-800 text-xs text-slate-300 hover:text-white"
            onClick={handleGenerate}
            disabled={isWorking}
          >
            <RefreshCw className={cn('mr-1.5 h-3.5 w-3.5', isWorking && 'animate-spin')} />
            {isGenerating ? 'Generating…' : 'Generate'}
          </Button>

          <TooltipProvider delayDuration={200}>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  size="sm"
                  variant="outline"
                  className="h-8 border-slate-700 bg-slate-800/50 text-xs text-slate-500 cursor-not-allowed"
                  disabled
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" />
                  Export
                </Button>
              </TooltipTrigger>
              <TooltipContent side="bottom">Coming soon</TooltipContent>
            </Tooltip>
          </TooltipProvider>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-6">
        {isWorking ? (
          <div className="space-y-4">
            <div className="flex items-center gap-2 mb-2">
              <RefreshCw className="h-4 w-4 animate-spin text-violet-400" />
              <span className="text-sm text-slate-400">
                {isGenerating ? 'Generating report…' : 'Loading report…'}
              </span>
            </div>
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-16 w-full bg-slate-800" />
            ))}
          </div>
        ) : isError || !report ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <FileText className="h-10 w-10 text-slate-600 mb-3" />
            <p className="text-sm font-medium text-slate-400">No report available</p>
            <p className="mt-1 text-xs text-slate-500 max-w-xs">
              Click &quot;Generate&quot; to create a new report for this repository.
            </p>
          </div>
        ) : (
          <>
            {/* Executive Summary */}
            <section>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
                Executive Summary
              </h3>
              <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-4">
                <p className="text-sm text-slate-200 leading-relaxed">{report.executiveSummary}</p>
              </div>
            </section>

            {/* Key Findings */}
            {report.findings.length > 0 && (
              <section>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
                  Key Findings ({report.findings.length})
                </h3>
                <div className="space-y-2">
                  {report.findings.map((f, i) => (
                    <FindingRow key={i} finding={f} />
                  ))}
                </div>
              </section>
            )}

            {/* Metrics */}
            {report.metrics.length > 0 && (
              <section>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
                  Metrics
                </h3>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {report.metrics.map((m, i) => (
                    <MetricCard key={i} metric={m} />
                  ))}
                </div>
              </section>
            )}

            {/* Top Recommendations */}
            {report.recommendations.length > 0 && (
              <section>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
                  Top Recommendations
                </h3>
                <div className="space-y-2">
                  {report.recommendations.map((r) => (
                    <RecommendationRow key={r.rank} rec={r} />
                  ))}
                </div>
              </section>
            )}

            {/* Generated at */}
            <p className="text-[10px] text-slate-600 text-right">
              Generated {new Date(report.generatedAt).toLocaleString()}
            </p>
          </>
        )}
      </div>
    </div>
  )
}
