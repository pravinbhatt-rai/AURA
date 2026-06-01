'use client'

import { useState } from 'react'
import { cn } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { AnalysisFinding, FindingSeverity, FindingCategory } from '@/types/analysis'
import { AlertTriangle, ShieldAlert, Cpu, DollarSign, Wrench, MessageSquare, ChevronDown, ChevronUp } from 'lucide-react'

const SEVERITY_CONFIG: Record<FindingSeverity, { label: string; className: string }> = {
  critical: { label: 'Critical', className: 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400' },
  high:     { label: 'High',     className: 'bg-orange-100 text-orange-700 dark:bg-orange-900/30 dark:text-orange-400' },
  medium:   { label: 'Medium',   className: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400' },
  low:      { label: 'Low',      className: 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400' },
  info:     { label: 'Info',     className: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400' },
}

const CATEGORY_ICONS: Record<FindingCategory, React.ElementType> = {
  security:     ShieldAlert,
  cost:         DollarSign,
  model:        Cpu,
  tool:         Wrench,
  prompt:       MessageSquare,
  reliability:  AlertTriangle,
  performance:  AlertTriangle,
  architecture: AlertTriangle,
  memory:       AlertTriangle,
  routing:      AlertTriangle,
}

interface FindingsListProps {
  findings: AnalysisFinding[]
}

export function FindingsList({ findings }: FindingsListProps) {
  const [severityFilter, setSeverityFilter] = useState<string>('all')
  const [categoryFilter, setCategoryFilter] = useState<string>('all')
  const [expandedId, setExpandedId] = useState<string | null>(null)

  const filtered = findings.filter(f => {
    if (severityFilter !== 'all' && f.severity !== severityFilter) return false
    if (categoryFilter !== 'all' && f.category !== categoryFilter) return false
    return true
  })

  const counts: Record<FindingSeverity, number> = { critical: 0, high: 0, medium: 0, low: 0, info: 0 }
  for (const f of findings) counts[f.severity] = (counts[f.severity] || 0) + 1

  return (
    <div className="space-y-4">
      {/* Summary badges */}
      <div className="flex flex-wrap gap-2">
        {(Object.entries(counts) as [FindingSeverity, number][])
          .filter(([, count]) => count > 0)
          .map(([sev, count]) => (
            <button
              key={sev}
              onClick={() => setSeverityFilter(sev === severityFilter ? 'all' : sev)}
              className={cn(
                'inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-medium transition-all',
                SEVERITY_CONFIG[sev].className,
                severityFilter === sev ? 'ring-2 ring-offset-1 ring-current' : 'opacity-80 hover:opacity-100',
              )}
            >
              {count} {SEVERITY_CONFIG[sev].label}
            </button>
          ))}
      </div>

      {/* Filters */}
      <div className="flex gap-2">
        <Select value={severityFilter} onValueChange={setSeverityFilter}>
          <SelectTrigger className="w-36 h-8 text-xs">
            <SelectValue placeholder="Severity" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All severities</SelectItem>
            <SelectItem value="critical">Critical</SelectItem>
            <SelectItem value="high">High</SelectItem>
            <SelectItem value="medium">Medium</SelectItem>
            <SelectItem value="low">Low</SelectItem>
          </SelectContent>
        </Select>
        <Select value={categoryFilter} onValueChange={setCategoryFilter}>
          <SelectTrigger className="w-36 h-8 text-xs">
            <SelectValue placeholder="Category" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All categories</SelectItem>
            <SelectItem value="security">Security</SelectItem>
            <SelectItem value="cost">Cost</SelectItem>
            <SelectItem value="model">Model</SelectItem>
            <SelectItem value="prompt">Prompt</SelectItem>
            <SelectItem value="tool">Tool</SelectItem>
            <SelectItem value="reliability">Reliability</SelectItem>
          </SelectContent>
        </Select>
        <span className="ml-auto self-center text-xs text-muted-foreground">
          {filtered.length} of {findings.length}
        </span>
      </div>

      {/* Findings */}
      <div className="space-y-2">
        {filtered.map((finding) => {
          const sevConfig = SEVERITY_CONFIG[finding.severity]
          const Icon = CATEGORY_ICONS[finding.category] || AlertTriangle
          const isExpanded = expandedId === finding.id

          return (
            <Card key={finding.id} className="overflow-hidden">
              <button
                className="w-full text-left"
                onClick={() => setExpandedId(isExpanded ? null : finding.id)}
              >
                <CardHeader className="p-4 pb-3">
                  <div className="flex items-start gap-3">
                    <div className={cn('mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded', sevConfig.className)}>
                      <Icon className="h-3.5 w-3.5" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-medium text-sm">{finding.title}</span>
                        <span className={cn('text-[10px] font-medium px-1.5 py-0.5 rounded-full', sevConfig.className)}>
                          {sevConfig.label}
                        </span>
                        <Badge variant="outline" className="text-[10px]">{finding.category}</Badge>
                      </div>
                      {finding.filePath && (
                        <p className="text-xs text-muted-foreground mt-0.5 font-mono truncate">{finding.filePath}</p>
                      )}
                    </div>
                    {isExpanded
                      ? <ChevronUp className="h-4 w-4 text-muted-foreground shrink-0" />
                      : <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
                    }
                  </div>
                </CardHeader>
              </button>

              {isExpanded && (
                <CardContent className="px-4 pb-4 pt-0 space-y-3 border-t">
                  <p className="text-sm text-muted-foreground">{finding.description}</p>
                  {finding.evidence && (
                    <div className="rounded bg-muted/50 p-2">
                      <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wide mb-1">Evidence</p>
                      <pre className="text-xs font-mono whitespace-pre-wrap break-all">{finding.evidence}</pre>
                    </div>
                  )}
                  {finding.recommendation && (
                    <div className="rounded bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800 p-3">
                      <p className="text-[10px] font-medium text-blue-600 dark:text-blue-400 uppercase tracking-wide mb-1">Recommendation</p>
                      <p className="text-xs text-blue-700 dark:text-blue-300">{finding.recommendation}</p>
                    </div>
                  )}
                  {finding.expectedImprovement && (
                    <p className="text-xs text-emerald-600 dark:text-emerald-400">
                      ✓ {finding.expectedImprovement}
                    </p>
                  )}
                </CardContent>
              )}
            </Card>
          )
        })}

        {filtered.length === 0 && (
          <div className="text-center py-8 text-muted-foreground text-sm">
            No findings match the current filters.
          </div>
        )}
      </div>
    </div>
  )
}
