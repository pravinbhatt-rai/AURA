'use client'

import { useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import type { OptimizationPatch } from '@/types/optimization'
import { Code2, AlertCircle } from 'lucide-react'

const PATCH_TYPE_LABELS: Record<string, string> = {
  model_swap:            'Model swap',
  prompt_refactor:       'Prompt refactor',
  add_retry:             'Add retry',
  add_timeout:           'Add timeout',
  add_fallback:          'Add fallback',
  add_caching:           'Add caching',
  restructure_routing:   'Routing change',
}

interface PatchViewerProps {
  patches: OptimizationPatch[]
}

export function PatchViewer({ patches }: PatchViewerProps) {
  const [expandedId, setExpandedId] = useState<string | null>(null)

  if (patches.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground text-sm">
        No code suggestions for this optimization run.
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <div className="flex items-start gap-2 rounded-md border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/30 p-3">
        <AlertCircle className="h-4 w-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
        <p className="text-xs text-amber-700 dark:text-amber-300">
          These are suggestions only. Aura does not automatically apply code changes.
          Review each suggestion carefully and apply manually after testing.
        </p>
      </div>

      {patches.map((patch) => {
        const isExpanded = expandedId === patch.id
        const typeLabel = PATCH_TYPE_LABELS[patch.patchType] || patch.patchType

        return (
          <Card key={patch.id} className="overflow-hidden">
            <button
              className="w-full text-left"
              onClick={() => setExpandedId(isExpanded ? null : patch.id)}
            >
              <CardHeader className="p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2 min-w-0">
                    <Code2 className="h-4 w-4 text-muted-foreground shrink-0" />
                    <div className="min-w-0">
                      <p className="font-medium text-sm truncate">{patch.description}</p>
                      <p className="text-xs text-muted-foreground font-mono mt-0.5 truncate">{patch.filePath}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Badge variant="outline" className="text-[10px]">{typeLabel}</Badge>
                    <span className="text-[10px] text-muted-foreground">~{patch.estimatedLinesChanged} line{patch.estimatedLinesChanged !== 1 ? 's' : ''}</span>
                  </div>
                </div>
              </CardHeader>
            </button>

            {isExpanded && (
              <CardContent className="pt-0 px-4 pb-4 border-t space-y-3">
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-red-500 mb-1.5">Before</p>
                    <pre className="rounded-md bg-red-950/20 border border-red-900/30 p-3 text-xs font-mono text-red-300 whitespace-pre-wrap overflow-x-auto">
                      {patch.beforeCode}
                    </pre>
                  </div>
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-emerald-500 mb-1.5">After (suggested)</p>
                    <pre className="rounded-md bg-emerald-950/20 border border-emerald-900/30 p-3 text-xs font-mono text-emerald-300 whitespace-pre-wrap overflow-x-auto">
                      {patch.afterCode}
                    </pre>
                  </div>
                </div>
              </CardContent>
            )}
          </Card>
        )
      })}
    </div>
  )
}
