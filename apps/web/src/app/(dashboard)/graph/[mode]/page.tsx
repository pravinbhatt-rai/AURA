'use client'

import { use, useEffect } from 'react'
import { useGraphStore } from '@/store/graph.store'
import { GraphLayout } from '@/features/graph/components/GraphLayout'
import type { GraphMode } from '@/types/graph'

const VALID_MODES: GraphMode[] = [
  'agents',
  'tools',
  'models',
  'prompts',
  'deployments',
]

interface GraphModePageProps {
  params: Promise<{ mode: string }>
}

export default function GraphModePage({ params }: GraphModePageProps) {
  const { mode: modeParam } = use(params)
  const { activeRepositoryId, setMode } = useGraphStore()

  const mode: GraphMode = VALID_MODES.includes(modeParam as GraphMode)
    ? (modeParam as GraphMode)
    : 'repository'

  useEffect(() => {
    setMode(mode)
  }, [mode, setMode])

  return (
    <div className="h-full overflow-hidden">
      <GraphLayout repositoryId={activeRepositoryId} mode={mode} />
    </div>
  )
}
