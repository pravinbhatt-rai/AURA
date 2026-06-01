'use client'

import { ReactFlowProvider } from '@xyflow/react'
import { GraphToolbar } from './GraphToolbar'
import { GraphStats } from './GraphStats'
import { GraphCanvas } from './GraphCanvas'
import { NodeInspector } from './NodeInspector'
import { GraphSearch } from './GraphSearch'
import { GraphLegend } from './GraphLegend'
import { EmptyGraph } from './EmptyGraph'
import { useGraphStore } from '@/store/graph.store'
import { useRepositoryGraph } from '@/hooks/use-graph'
import type { GraphMode } from '@/types/graph'

interface GraphLayoutProps {
  repositoryId: string | null
  mode: GraphMode
}

const EMPTY_DATA = {
  nodes: [],
  edges: [],
  repositoryId: '',
  mode: 'repository' as GraphMode,
}

export function GraphLayout({ repositoryId, mode }: GraphLayoutProps) {
  const { selectedNodeId } = useGraphStore()

  const { data, isLoading, isError } = useRepositoryGraph(repositoryId, mode)

  const graphData = data ?? EMPTY_DATA
  const isEmpty = !repositoryId || (!isLoading && (!data || data.nodes.length === 0))
  const showInspector = !!selectedNodeId && !isEmpty

  return (
    <ReactFlowProvider>
      <div className="flex h-full flex-col overflow-hidden bg-slate-950">
        <GraphToolbar />
        <GraphStats />

        <div className="relative flex flex-1 overflow-hidden">
          {/* Canvas area */}
          <div className="relative flex-1 overflow-hidden">
            {isEmpty && !isLoading ? (
              <EmptyGraph />
            ) : (
              <GraphCanvas data={graphData} loading={isLoading || !!isError} />
            )}

            {/* Floating overlays */}
            {!isEmpty && <GraphSearch />}
            {!isEmpty && <GraphLegend />}
          </div>

          {/* Node inspector panel */}
          {showInspector && (
            <NodeInspector data={graphData} />
          )}
        </div>
      </div>
    </ReactFlowProvider>
  )
}
