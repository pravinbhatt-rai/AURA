'use client'

import { useMemo } from 'react'
import Link from 'next/link'
import { X, ArrowRight, ArrowLeft, Sparkles } from 'lucide-react'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { useGraphStore } from '@/store/graph.store'
import type { GraphData, GraphNode, GraphFinding } from '@/types/graph'
import { cn } from '@/lib/utils'

const severityColors: Record<GraphFinding['severity'], string> = {
  critical: 'bg-red-900/60 text-red-300 border-red-700',
  high: 'bg-orange-900/60 text-orange-300 border-orange-700',
  medium: 'bg-yellow-900/60 text-yellow-300 border-yellow-700',
  low: 'bg-green-900/60 text-green-300 border-green-700',
}

const riskColors = {
  critical: 'text-red-400',
  high: 'text-orange-400',
  medium: 'text-yellow-400',
  low: 'text-green-400',
  none: 'text-slate-400',
}

interface NodeInspectorProps {
  data: GraphData
}

export function NodeInspector({ data }: NodeInspectorProps) {
  const { selectedNodeId, setSelectedNode } = useGraphStore()

  const node = useMemo(
    () => data.nodes.find((n) => n.id === selectedNodeId) ?? null,
    [data.nodes, selectedNodeId],
  )

  const inbound = useMemo(
    () => data.edges.filter((e) => e.target === selectedNodeId),
    [data.edges, selectedNodeId],
  )

  const outbound = useMemo(
    () => data.edges.filter((e) => e.source === selectedNodeId),
    [data.edges, selectedNodeId],
  )

  const connectedNodes = useMemo(() => {
    const ids = new Set([
      ...inbound.map((e) => e.source),
      ...outbound.map((e) => e.target),
    ])
    return data.nodes.filter((n) => ids.has(n.id))
  }, [data.nodes, inbound, outbound])

  const getNode = (id: string): GraphNode | undefined =>
    connectedNodes.find((n) => n.id === id)

  if (!node) return null

  return (
    <div className="flex h-full w-80 flex-col border-l border-slate-700 bg-slate-900">
      {/* Header */}
      <div className="flex items-start justify-between gap-2 border-b border-slate-700 px-4 py-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <p className="truncate font-semibold text-slate-100" title={node.label}>
              {node.label}
            </p>
          </div>
          <Badge
            variant="outline"
            className="mt-1 border-slate-600 bg-slate-800 text-[10px] text-slate-400"
          >
            {node.kind}
          </Badge>
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="h-7 w-7 shrink-0 text-slate-400 hover:text-slate-200"
          onClick={() => setSelectedNode(null)}
        >
          <X className="h-4 w-4" />
        </Button>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="overview" className="flex flex-1 flex-col overflow-hidden">
        <TabsList className="mx-4 mt-3 grid grid-cols-4 bg-slate-800">
          <TabsTrigger value="overview" className="text-[11px]">Overview</TabsTrigger>
          <TabsTrigger value="findings" className="text-[11px]">
            Findings
            {(node.findings?.length ?? 0) > 0 && (
              <span className="ml-1 rounded-full bg-red-800 px-1 text-[10px]">
                {node.findings!.length}
              </span>
            )}
          </TabsTrigger>
          <TabsTrigger value="metrics" className="text-[11px]">Metrics</TabsTrigger>
          <TabsTrigger value="connections" className="text-[11px]">Links</TabsTrigger>
        </TabsList>

        <ScrollArea className="flex-1">
          {/* Overview */}
          <TabsContent value="overview" className="mt-0 px-4 py-3">
            <dl className="space-y-3 text-sm">
              {node.path && (
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                    Path
                  </dt>
                  <dd className="mt-0.5 break-all font-mono text-xs text-slate-300">
                    {node.path}
                  </dd>
                </div>
              )}
              {node.language && (
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                    Language
                  </dt>
                  <dd className="mt-0.5 text-slate-300">{node.language}</dd>
                </div>
              )}
              {node.linesOfCode !== undefined && (
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                    Lines of Code
                  </dt>
                  <dd className="mt-0.5 text-slate-300">{node.linesOfCode.toLocaleString()}</dd>
                </div>
              )}
              {node.complexity !== undefined && (
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                    Complexity
                  </dt>
                  <dd
                    className={cn(
                      'mt-0.5 font-semibold',
                      node.complexity > 20
                        ? 'text-red-400'
                        : node.complexity > 10
                          ? 'text-orange-400'
                          : 'text-green-400',
                    )}
                  >
                    {node.complexity}
                  </dd>
                </div>
              )}
              {node.riskLevel && (
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                    Risk Level
                  </dt>
                  <dd
                    className={cn(
                      'mt-0.5 font-semibold capitalize',
                      riskColors[node.riskLevel],
                    )}
                  >
                    {node.riskLevel}
                  </dd>
                </div>
              )}
            </dl>
          </TabsContent>

          {/* Findings */}
          <TabsContent value="findings" className="mt-0 px-4 py-3">
            {(node.findings?.length ?? 0) === 0 ? (
              <p className="text-sm text-slate-500">No findings for this node.</p>
            ) : (
              <div className="space-y-2">
                {node.findings!.map((f) => (
                  <div
                    key={f.id}
                    className={cn(
                      'rounded-lg border p-3 text-xs',
                      severityColors[f.severity],
                    )}
                  >
                    <p className="font-semibold">{f.title}</p>
                    <p className="mt-0.5 opacity-80">{f.description}</p>
                    <div className="mt-1.5 flex gap-2">
                      <Badge variant="outline" className="border-current text-[10px]">
                        {f.severity}
                      </Badge>
                      <Badge variant="outline" className="border-current text-[10px]">
                        {f.type}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </TabsContent>

          {/* Metrics */}
          <TabsContent value="metrics" className="mt-0 px-4 py-3">
            {!node.metrics ? (
              <p className="text-sm text-slate-500">No metrics available.</p>
            ) : (
              <dl className="space-y-3 text-sm">
                {node.metrics.costUsd !== undefined && (
                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Cost</dt>
                    <dd className="mt-0.5 text-slate-300">${node.metrics.costUsd.toFixed(6)}</dd>
                  </div>
                )}
                {node.metrics.latencyMs !== undefined && (
                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Latency</dt>
                    <dd className="mt-0.5 text-slate-300">{node.metrics.latencyMs}ms</dd>
                  </div>
                )}
                {node.metrics.errorRate !== undefined && (
                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Error Rate</dt>
                    <dd
                      className={cn(
                        'mt-0.5 font-semibold',
                        node.metrics.errorRate > 0.05 ? 'text-red-400' : 'text-green-400',
                      )}
                    >
                      {(node.metrics.errorRate * 100).toFixed(2)}%
                    </dd>
                  </div>
                )}
                {node.metrics.callCount !== undefined && (
                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Call Count</dt>
                    <dd className="mt-0.5 text-slate-300">{node.metrics.callCount.toLocaleString()}</dd>
                  </div>
                )}
                {node.metrics.successRate !== undefined && (
                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Success Rate</dt>
                    <dd
                      className={cn(
                        'mt-0.5 font-semibold',
                        node.metrics.successRate >= 0.9 ? 'text-green-400' : 'text-orange-400',
                      )}
                    >
                      {(node.metrics.successRate * 100).toFixed(1)}%
                    </dd>
                  </div>
                )}
                {node.metrics.hallucinationRate !== undefined && (
                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Hallucination Rate</dt>
                    <dd className="mt-0.5 text-slate-300">
                      {(node.metrics.hallucinationRate * 100).toFixed(2)}%
                    </dd>
                  </div>
                )}
              </dl>
            )}
          </TabsContent>

          {/* Connections */}
          <TabsContent value="connections" className="mt-0 px-4 py-3">
            {inbound.length === 0 && outbound.length === 0 ? (
              <p className="text-sm text-slate-500">No connections.</p>
            ) : (
              <div className="space-y-4">
                {inbound.length > 0 && (
                  <div>
                    <p className="mb-2 flex items-center gap-1 text-[11px] font-medium uppercase tracking-wide text-slate-500">
                      <ArrowLeft className="h-3 w-3" /> Inbound ({inbound.length})
                    </p>
                    <div className="space-y-1">
                      {inbound.map((e) => {
                        const n = getNode(e.source)
                        return (
                          <button
                            key={e.id}
                            onClick={() => {
                              useGraphStore.getState().setSelectedNode(e.source)
                            }}
                            className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs text-slate-300 hover:bg-slate-800 hover:text-slate-100 transition-colors"
                          >
                            <span className="truncate">{n?.label ?? e.source}</span>
                            <Badge variant="outline" className="ml-auto shrink-0 border-slate-600 text-[10px] text-slate-500">
                              {e.kind}
                            </Badge>
                          </button>
                        )
                      })}
                    </div>
                  </div>
                )}
                {outbound.length > 0 && (
                  <div>
                    <p className="mb-2 flex items-center gap-1 text-[11px] font-medium uppercase tracking-wide text-slate-500">
                      <ArrowRight className="h-3 w-3" /> Outbound ({outbound.length})
                    </p>
                    <div className="space-y-1">
                      {outbound.map((e) => {
                        const n = getNode(e.target)
                        return (
                          <button
                            key={e.id}
                            onClick={() => {
                              useGraphStore.getState().setSelectedNode(e.target)
                            }}
                            className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs text-slate-300 hover:bg-slate-800 hover:text-slate-100 transition-colors"
                          >
                            <span className="truncate">{n?.label ?? e.target}</span>
                            <Badge variant="outline" className="ml-auto shrink-0 border-slate-600 text-[10px] text-slate-500">
                              {e.kind}
                            </Badge>
                          </button>
                        )
                      })}
                    </div>
                  </div>
                )}
              </div>
            )}
          </TabsContent>
        </ScrollArea>

        {/* Ask Copilot button */}
        <div className="border-t border-slate-700 p-4">
          <Link
            href={`/copilot?q=Tell me about the ${node.kind} "${node.label}" in the codebase`}
          >
            <Button
              variant="outline"
              size="sm"
              className="w-full gap-2 border-violet-600/60 bg-violet-900/20 text-violet-300 hover:bg-violet-900/40 hover:text-violet-200 text-xs"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Ask Copilot about this
            </Button>
          </Link>
        </div>
      </Tabs>
    </div>
  )
}
