'use client'

import { useState } from 'react'
import { cn } from '@/lib/utils'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { OptimizationRecommendation, OptimizationCategory, EffortLevel } from '@/types/optimization'
import { ChevronDown, ChevronUp, Code2, DollarSign, Shield, Wrench, MessageSquare, TrendingUp, Cpu, Network } from 'lucide-react'

const CATEGORY_CONFIG: Record<OptimizationCategory, { icon: React.ElementType; color: string; label: string }> = {
  model:        { icon: Cpu,           color: 'text-amber-500',   label: 'Model' },
  prompt:       { icon: MessageSquare, color: 'text-violet-500',  label: 'Prompt' },
  routing:      { icon: Network,       color: 'text-blue-500',    label: 'Routing' },
  memory:       { icon: Cpu,           color: 'text-cyan-500',    label: 'Memory' },
  tool:         { icon: Wrench,        color: 'text-orange-500',  label: 'Tool' },
  architecture: { icon: Network,       color: 'text-indigo-500',  label: 'Architecture' },
  security:     { icon: Shield,        color: 'text-red-500',     label: 'Security' },
  reliability:  { icon: TrendingUp,    color: 'text-emerald-500', label: 'Reliability' },
  cost:         { icon: DollarSign,    color: 'text-green-500',   label: 'Cost' },
}

const EFFORT_BADGE: Record<EffortLevel, string> = {
  low:    'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400',
  medium: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400',
  high:   'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400',
}

interface RecommendationsPanelProps {
  recommendations: OptimizationRecommendation[]
}

export function RecommendationsPanel({ recommendations }: RecommendationsPanelProps) {
  const [categoryFilter, setCategoryFilter] = useState<string>('all')
  const [expandedId, setExpandedId] = useState<string | null>(null)

  const filtered = categoryFilter === 'all'
    ? recommendations
    : recommendations.filter(r => r.category === categoryFilter)

  const categories = [...new Set(recommendations.map(r => r.category))]

  return (
    <div className="space-y-4">
      {/* Filter */}
      <div className="flex items-center gap-2">
        <Select value={categoryFilter} onValueChange={setCategoryFilter}>
          <SelectTrigger className="w-40 h-8 text-xs">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All categories</SelectItem>
            {categories.map(c => (
              <SelectItem key={c} value={c}>{CATEGORY_CONFIG[c]?.label ?? c}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <span className="ml-auto text-xs text-muted-foreground">{filtered.length} recommendations</span>
      </div>

      {/* List */}
      <div className="space-y-2">
        {filtered.map((rec) => {
          const cfg = CATEGORY_CONFIG[rec.category] || CATEGORY_CONFIG.cost
          const Icon = cfg.icon
          const isExpanded = expandedId === rec.id
          const confidencePct = Math.round(rec.confidence * 100)

          return (
            <Card key={rec.id} className="overflow-hidden group hover:shadow-sm transition-shadow">
              <button className="w-full text-left" onClick={() => setExpandedId(isExpanded ? null : rec.id)}>
                <CardHeader className="p-4 pb-3">
                  <div className="flex items-start gap-3">
                    {/* Priority + Icon */}
                    <div className="flex flex-col items-center gap-1 shrink-0 mt-0.5">
                      <div className={cn('flex h-6 w-6 items-center justify-center rounded-full bg-muted text-xs font-bold')}>
                        {rec.priority}
                      </div>
                      <Icon className={cn('h-3.5 w-3.5', cfg.color)} />
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-sm">{rec.title}</span>
                        <span className={cn('text-[10px] font-medium px-1.5 py-0.5 rounded-full', EFFORT_BADGE[rec.effortLevel])}>
                          {rec.effortLevel} effort
                        </span>
                        <Badge variant="outline" className="text-[10px]">{rec.category}</Badge>
                      </div>
                      {rec.filePath && (
                        <p className="text-xs text-muted-foreground font-mono mt-0.5 truncate">{rec.filePath}</p>
                      )}
                    </div>

                    {/* Metrics */}
                    <div className="flex items-center gap-3 shrink-0 text-right">
                      {rec.projectedCostSavingsPercent != null && rec.projectedCostSavingsPercent > 0 && (
                        <div className="text-xs">
                          <p className="font-semibold text-emerald-500">-{Math.round(rec.projectedCostSavingsPercent)}%</p>
                          <p className="text-muted-foreground">cost</p>
                        </div>
                      )}
                      {isExpanded ? <ChevronUp className="h-4 w-4 text-muted-foreground" /> : <ChevronDown className="h-4 w-4 text-muted-foreground" />}
                    </div>
                  </div>
                </CardHeader>
              </button>

              {isExpanded && (
                <CardContent className="px-4 pb-4 pt-0 border-t space-y-3">
                  <p className="text-sm text-muted-foreground">{rec.description}</p>

                  <div className="grid sm:grid-cols-2 gap-3">
                    <div className="rounded-md bg-muted/50 p-2.5">
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground mb-1">Current State</p>
                      <p className="text-xs">{rec.currentState}</p>
                    </div>
                    <div className="rounded-md bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800 p-2.5">
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-blue-600 dark:text-blue-400 mb-1">Recommended Change</p>
                      <p className="text-xs text-blue-700 dark:text-blue-300">{rec.recommendedChange}</p>
                    </div>
                  </div>

                  <div className="rounded-md bg-muted/30 p-2.5">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground mb-1">Why This Change</p>
                    <p className="text-xs">{rec.rationale}</p>
                  </div>

                  {rec.codeHint && (
                    <div className="rounded-md bg-slate-950 border border-slate-800 p-2.5">
                      <div className="flex items-center gap-1.5 mb-2">
                        <Code2 className="h-3.5 w-3.5 text-slate-400" />
                        <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wide">Code Suggestion (not auto-applied)</span>
                      </div>
                      <pre className="text-xs font-mono text-slate-300 whitespace-pre-wrap break-all">{rec.codeHint}</pre>
                    </div>
                  )}

                  <div className="flex flex-wrap gap-3 pt-1 text-xs text-muted-foreground">
                    <span>Confidence: {confidencePct}%</span>
                    <span className="text-emerald-600 dark:text-emerald-400">{rec.expectedImpact}</span>
                  </div>
                </CardContent>
              )}
            </Card>
          )
        })}

        {filtered.length === 0 && (
          <p className="text-center text-sm text-muted-foreground py-8">
            No recommendations in this category.
          </p>
        )}
      </div>
    </div>
  )
}
