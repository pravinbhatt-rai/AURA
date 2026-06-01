'use client'

import Link from 'next/link'
import { Network } from 'lucide-react'
import { Button } from '@/components/ui/button'

export function EmptyGraph() {
  return (
    <div className="flex h-full w-full flex-col items-center justify-center gap-6 bg-slate-950 text-center">
      <div className="flex h-20 w-20 items-center justify-center rounded-full bg-slate-800 ring-1 ring-slate-700">
        <Network className="h-10 w-10 text-slate-500" />
      </div>
      <div className="space-y-2">
        <h3 className="text-lg font-semibold text-slate-200">No graph data</h3>
        <p className="max-w-xs text-sm text-slate-500">
          Select a repository to explore its architecture as an interactive knowledge graph.
        </p>
      </div>
      <Link href="/projects">
        <Button variant="outline" className="border-violet-600/60 bg-violet-900/20 text-violet-300 hover:bg-violet-900/40">
          Go to Projects
        </Button>
      </Link>
    </div>
  )
}
