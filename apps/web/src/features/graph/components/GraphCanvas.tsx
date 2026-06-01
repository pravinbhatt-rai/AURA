'use client'

import { useMemo, useCallback } from 'react'
import {
  ReactFlow,
  Background,
  BackgroundVariant,
  MiniMap,
  Controls,
  type Node,
  type Edge,
  type NodeTypes,
  MarkerType,
  useReactFlow,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import { useGraphStore } from '@/store/graph.store'
import { computeLayout } from '../utils/layout'
import { RepositoryNode } from '../nodes/RepositoryNode'
import { AgentNode } from '../nodes/AgentNode'
import { ToolNode } from '../nodes/ToolNode'
import { ModelNode } from '../nodes/ModelNode'
import { ClusterNode } from '../nodes/ClusterNode'
import type { GraphData, GraphNode, NodeKind, RiskLevel, OverlayType } from '@/types/graph'
import { Skeleton } from '@/components/ui/skeleton'

const nodeTypes: NodeTypes = {
  repository: RepositoryNode,
  directory: RepositoryNode,
  file: RepositoryNode,
  class: RepositoryNode,
  function: RepositoryNode,
  module: RepositoryNode,
  agent: AgentNode,
  tool: ToolNode,
  model: ModelNode,
  prompt: RepositoryNode,
  memory: RepositoryNode,
  deployment: RepositoryNode,
  cluster: ClusterNode,
}

const edgeColors: Record<string, string> = {
  imports: '#6366f1',
  calls: '#8b5cf6',
  uses: '#06b6d4',
  owns: '#10b981',
  depends_on: '#f59e0b',
  contains: '#64748b',
}

const CLUSTER_THRESHOLD = 500

function getOverlayColor(node: GraphNode, overlay: OverlayType): string | undefined {
  if (overlay === 'none') return undefined

  if (overlay === 'risk') {
    const colors: Record<RiskLevel, string> = {
      critical: '#ef4444',
      high: '#f97316',
      medium: '#eab308',
      low: '#22c55e',
      none: '#475569',
    }
    return colors[node.riskLevel ?? 'none']
  }

  if (overlay === 'complexity') {
    const c = node.complexity ?? 0
    if (c > 20) return '#ef4444'
    if (c > 10) return '#f97316'
    if (c > 5) return '#eab308'
    return '#22c55e'
  }

  if (overlay === 'cost') {
    const cost = node.metrics?.costUsd ?? 0
    if (cost > 0.1) return '#ef4444'
    if (cost > 0.01) return '#f97316'
    if (cost > 0.001) return '#eab308'
    return '#22c55e'
  }

  if (overlay === 'latency') {
    const lat = node.metrics?.latencyMs ?? 0
    if (lat > 5000) return '#ef4444'
    if (lat > 2000) return '#f97316'
    if (lat > 500) return '#eab308'
    return '#22c55e'
  }

  if (overlay === 'errors') {
    const err = node.metrics?.errorRate ?? 0
    if (err > 0.1) return '#ef4444'
    if (err > 0.05) return '#f97316'
    if (err > 0.01) return '#eab308'
    return '#22c55e'
  }

  if (overlay === 'findings') {
    const count = node.findings?.length ?? 0
    if (count > 5) return '#ef4444'
    if (count > 2) return '#f97316'
    if (count > 0) return '#eab308'
    return '#22c55e'
  }

  return undefined
}

function clusterNodes(graphNodes: GraphNode[]): GraphNode[] {
  if (graphNodes.length <= CLUSTER_THRESHOLD) return graphNodes

  const byKind = new Map<NodeKind, GraphNode[]>()
  graphNodes.forEach((n) => {
    const k = n.kind
    if (!byKind.has(k)) byKind.set(k, [])
    byKind.get(k)!.push(n)
  })

  const clustered: GraphNode[] = []
  byKind.forEach((nodes, kind) => {
    if (nodes.length > 20) {
      clustered.push({
        id: `cluster-${kind}`,
        kind: 'cluster',
        label: kind,
        isCluster: true,
        clusterSize: nodes.length,
        children: nodes.map((n) => n.id),
      })
    } else {
      clustered.push(...nodes)
    }
  })

  return clustered
}

interface GraphCanvasProps {
  data: GraphData
  loading: boolean
}

function GraphCanvasInner({ data, loading }: GraphCanvasProps) {
  const {
    selectedNodeId,
    hoveredNodeId,
    layout,
    overlay,
    searchResults,
    setSelectedNode,
    setHoveredNode,
    toggleNodeExpand,
  } = useGraphStore()

  const { fitView } = useReactFlow()

  const displayNodes = useMemo(() => {
    return clusterNodes(data.nodes)
  }, [data.nodes])

  const positions = useMemo(() => {
    return computeLayout(displayNodes, data.edges, layout)
  }, [displayNodes, data.edges, layout])

  const rfNodes = useMemo<Node[]>(() => {
    return displayNodes.map((node) => {
      const pos = positions.get(node.id) ?? { x: 0, y: 0 }
      const overlayColor = getOverlayColor(node, overlay)
      const isSearchResult = searchResults.includes(node.id)

      return {
        id: node.id,
        type: node.kind,
        position: pos,
        data: {
          ...node,
          isSearchResult,
        } as Record<string, unknown>,
        selected: selectedNodeId === node.id,
        style: overlayColor
          ? { outline: `2px solid ${overlayColor}`, outlineOffset: '2px', borderRadius: '8px' }
          : undefined,
        className: hoveredNodeId === node.id ? 'opacity-100' : undefined,
      }
    })
  }, [displayNodes, positions, overlay, searchResults, selectedNodeId, hoveredNodeId])

  const rfEdges = useMemo<Edge[]>(() => {
    const nodeIds = new Set(displayNodes.map((n) => n.id))
    return data.edges
      .filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))
      .map((edge) => ({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        label: edge.label,
        animated: edge.kind === 'calls' || edge.kind === 'imports',
        style: { stroke: edgeColors[edge.kind] ?? '#64748b', strokeWidth: 1.5 },
        markerEnd: { type: MarkerType.ArrowClosed, color: edgeColors[edge.kind] ?? '#64748b' },
        data: { kind: edge.kind },
      }))
  }, [data.edges, displayNodes])

  const handleNodeClick = useCallback(
    (_: React.MouseEvent, node: Node) => {
      setSelectedNode(node.id)
    },
    [setSelectedNode],
  )

  const handleNodeDoubleClick = useCallback(
    (_: React.MouseEvent, node: Node) => {
      toggleNodeExpand(node.id)
    },
    [toggleNodeExpand],
  )

  const handlePaneClick = useCallback(() => {
    setSelectedNode(null)
  }, [setSelectedNode])

  const handleNodeMouseEnter = useCallback(
    (_: React.MouseEvent, node: Node) => {
      setHoveredNode(node.id)
    },
    [setHoveredNode],
  )

  const handleNodeMouseLeave = useCallback(() => {
    setHoveredNode(null)
  }, [setHoveredNode])

  if (loading) {
    return (
      <div className="flex h-full w-full items-center justify-center bg-slate-950">
        <div className="flex flex-col items-center gap-4">
          <Skeleton className="h-64 w-96 rounded-lg" />
          <Skeleton className="h-4 w-48" />
          <Skeleton className="h-4 w-32" />
        </div>
      </div>
    )
  }

  return (
    <ReactFlow
      nodes={rfNodes}
      edges={rfEdges}
      nodeTypes={nodeTypes}
      onNodeClick={handleNodeClick}
      onNodeDoubleClick={handleNodeDoubleClick}
      onPaneClick={handlePaneClick}
      onNodeMouseEnter={handleNodeMouseEnter}
      onNodeMouseLeave={handleNodeMouseLeave}
      onInit={() => fitView({ padding: 0.15, duration: 400 })}
      fitView
      fitViewOptions={{ padding: 0.15 }}
      onlyRenderVisibleElements
      minZoom={0.05}
      maxZoom={2}
      style={{ background: '#0f172a' }}
      proOptions={{ hideAttribution: true }}
    >
      <Background
        variant={BackgroundVariant.Dots}
        color="#1e293b"
        gap={20}
        size={1}
      />
      <Controls
        style={{ background: '#1e293b', border: '1px solid #334155' }}
        showInteractive={false}
      />
      <MiniMap
        style={{ background: '#1e293b', border: '1px solid #334155' }}
        nodeColor={(node) => {
          const kind = (node.data as Record<string, unknown>)?.kind as string
          if (kind === 'agent') return '#7c3aed'
          if (kind === 'tool') return '#2563eb'
          if (kind === 'model') return '#0891b2'
          if (kind === 'cluster') return '#475569'
          return '#334155'
        }}
        maskColor="rgba(15, 23, 42, 0.7)"
      />
    </ReactFlow>
  )
}

export function GraphCanvas({ data, loading }: GraphCanvasProps) {
  return <GraphCanvasInner data={data} loading={loading} />
}
