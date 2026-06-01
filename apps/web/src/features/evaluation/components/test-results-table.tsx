'use client'

import { useState } from 'react'
import { cn } from '@/lib/utils'

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { EvaluationResult, EvaluationTestCase } from '@/types/evaluation'
import { CheckCircle, XCircle, AlertTriangle, Shield, Cpu, Wrench } from 'lucide-react'

const TEST_TYPE_CONFIG = {
  happy_path:   { label: 'Happy Path',    icon: CheckCircle, color: 'text-emerald-500' },
  edge_case:    { label: 'Edge Case',     icon: AlertTriangle, color: 'text-amber-500' },
  failure:      { label: 'Failure',       icon: XCircle, color: 'text-red-500' },
  tool_failure: { label: 'Tool Failure',  icon: Wrench, color: 'text-orange-500' },
  injection:    { label: 'Injection',     icon: Shield, color: 'text-purple-500' },
  security:     { label: 'Security',      icon: Shield, color: 'text-red-600' },
  load:         { label: 'Load',          icon: Cpu, color: 'text-blue-500' },
  memory:       { label: 'Memory',        icon: Cpu, color: 'text-cyan-500' },
}

interface TestResultsTableProps {
  testCases: EvaluationTestCase[]
  results: EvaluationResult[]
}

export function TestResultsTable({ testCases, results }: TestResultsTableProps) {
  const [filter, setFilter] = useState<'all' | 'passed' | 'failed'>('all')
  const [typeFilter, setTypeFilter] = useState<string>('all')

  const resultMap = Object.fromEntries(results.map(r => [r.testCaseId, r]))

  const filtered = testCases.filter(tc => {
    const r = resultMap[tc.id]
    if (filter === 'passed' && !r?.passed) return false
    if (filter === 'failed' && r?.passed) return false
    if (typeFilter !== 'all' && tc.testType !== typeFilter) return false
    return true
  })

  const passCount = results.filter(r => r.passed).length
  const failCount = results.filter(r => !r.passed).length

  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="flex items-center gap-4">
        <button
          onClick={() => setFilter('all')}
          className={cn('text-sm font-medium', filter === 'all' ? 'text-foreground' : 'text-muted-foreground hover:text-foreground')}
        >
          All ({testCases.length})
        </button>
        <button
          onClick={() => setFilter('passed')}
          className={cn('flex items-center gap-1 text-sm font-medium', filter === 'passed' ? 'text-emerald-500' : 'text-muted-foreground hover:text-emerald-500')}
        >
          <CheckCircle className="h-3.5 w-3.5" /> Passed ({passCount})
        </button>
        <button
          onClick={() => setFilter('failed')}
          className={cn('flex items-center gap-1 text-sm font-medium', filter === 'failed' ? 'text-red-500' : 'text-muted-foreground hover:text-red-500')}
        >
          <XCircle className="h-3.5 w-3.5" /> Failed ({failCount})
        </button>
        <Select value={typeFilter} onValueChange={setTypeFilter}>
          <SelectTrigger className="w-36 h-7 text-xs ml-auto">
            <SelectValue placeholder="Test type" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All types</SelectItem>
            {Object.entries(TEST_TYPE_CONFIG).map(([key, cfg]) => (
              <SelectItem key={key} value={key}>{cfg.label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Table */}
      <div className="rounded-lg border overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b bg-muted/50">
              <th className="py-2 px-3 text-left text-xs font-semibold text-muted-foreground">Test</th>
              <th className="py-2 px-3 text-center text-xs font-semibold text-muted-foreground w-20">Type</th>
              <th className="py-2 px-3 text-center text-xs font-semibold text-muted-foreground w-16">Result</th>
              <th className="py-2 px-3 text-center text-xs font-semibold text-muted-foreground w-24">Hallucination</th>
              <th className="py-2 px-3 text-center text-xs font-semibold text-muted-foreground w-20">Latency</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((tc) => {
              const r = resultMap[tc.id]
              const typeCfg = TEST_TYPE_CONFIG[tc.testType] || TEST_TYPE_CONFIG.happy_path
              const TypeIcon = typeCfg.icon

              return (
                <tr key={tc.id} className="border-b last:border-0 hover:bg-muted/30 transition-colors">
                  <td className="py-2 px-3">
                    <p className="font-medium text-xs truncate max-w-xs">{tc.name}</p>
                    {r?.failureDetails && (
                      <p className="text-[10px] text-red-400 mt-0.5 truncate">{r.failureDetails}</p>
                    )}
                  </td>
                  <td className="py-2 px-3 text-center">
                    <span className={cn('inline-flex items-center gap-0.5 text-[10px] font-medium', typeCfg.color)}>
                      <TypeIcon className="h-3 w-3" />
                      {typeCfg.label}
                    </span>
                  </td>
                  <td className="py-2 px-3 text-center">
                    {r ? (
                      r.passed
                        ? <CheckCircle className="h-4 w-4 text-emerald-500 mx-auto" />
                        : <XCircle className="h-4 w-4 text-red-500 mx-auto" />
                    ) : (
                      <span className="text-muted-foreground text-xs">—</span>
                    )}
                  </td>
                  <td className="py-2 px-3 text-center">
                    {r?.hallucinationScore != null ? (
                      <span className={cn('text-xs font-medium', r.hallucinationScore >= 80 ? 'text-emerald-500' : r.hallucinationScore >= 60 ? 'text-amber-500' : 'text-red-400')}>
                        {Math.round(r.hallucinationScore)}%
                      </span>
                    ) : <span className="text-xs text-muted-foreground">—</span>}
                  </td>
                  <td className="py-2 px-3 text-center">
                    <span className="text-xs text-muted-foreground">
                      {r?.latencyMs != null ? `${Math.round(r.latencyMs)}ms` : '—'}
                    </span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {filtered.length === 0 && (
          <div className="py-8 text-center text-sm text-muted-foreground">No tests match the current filters.</div>
        )}
      </div>
    </div>
  )
}
