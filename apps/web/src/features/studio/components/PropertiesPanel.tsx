"use client"

import { useState } from "react"
import { X, Bot, Wrench, Brain, Settings, Link2 } from "lucide-react"
import { cn } from "@/lib/utils"
import { useStudioStore } from "@/store/studio.store"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import type { AnyNodeData, StudioNodeType } from "@/types/studio"

const TYPE_ICONS: Partial<Record<StudioNodeType, React.ElementType>> = {
  agent: Bot, tool: Wrench, memory: Brain,
}

const TYPE_LABELS: Partial<Record<StudioNodeType, string>> = {
  agent: "Agent Node", tool: "Tool Node", memory: "Memory Node",
  condition: "Condition", loop: "Loop", parallel: "Parallel",
  humanApproval: "Human Approval", input: "Input", output: "Output", note: "Note",
}

export function PropertiesPanel() {
  const { selectedNodeId, canvasState, setNodes, toggleProperties } = useStudioStore()
  const [activeTab, setActiveTab] = useState<"config" | "connections" | "runtime">("config")

  const node = canvasState.nodes.find(n => n.id === selectedNodeId)
  const data = node?.data as unknown as AnyNodeData | undefined

  if (!node || !data) {
    return (
      <div className="flex h-full w-72 flex-col bg-slate-900 border-l border-slate-700/50">
        <div className="flex items-center justify-between px-4 py-3 border-b border-slate-700/50">
          <span className="text-sm font-semibold text-white">Properties</span>
          <button onClick={toggleProperties} className="text-slate-500 hover:text-slate-300"><X className="h-4 w-4" /></button>
        </div>
        <div className="flex flex-1 items-center justify-center">
          <p className="text-xs text-slate-600 text-center px-4">Click a node on the canvas to see its properties</p>
        </div>
      </div>
    )
  }

  const Icon = TYPE_ICONS[data.nodeType] ?? Settings

  const updateNodeData = (updates: Partial<AnyNodeData>) => {
    const newNodes = canvasState.nodes.map(n =>
      n.id === selectedNodeId
        ? { ...n, data: { ...n.data, ...updates } }
        : n
    )
    setNodes(newNodes)
  }

  const updateConfig = (key: string, value: unknown) => {
    updateNodeData({ config: { ...(data.config ?? {}), [key]: value } })
  }

  const connections = {
    incoming: canvasState.edges.filter(e => e.target === node.id),
    outgoing: canvasState.edges.filter(e => e.source === node.id),
  }

  return (
    <div className="flex h-full w-72 flex-col bg-slate-900 border-l border-slate-700/50 shrink-0">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-700/50 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <Icon className="h-4 w-4 text-violet-400 shrink-0" />
          <span className="text-sm font-semibold text-white truncate">{TYPE_LABELS[data.nodeType] ?? data.nodeType}</span>
        </div>
        <button onClick={toggleProperties} className="text-slate-500 hover:text-slate-300"><X className="h-4 w-4" /></button>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-700/50 shrink-0">
        {(["config", "connections", "runtime"] as const).map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={cn(
              "flex-1 py-2 text-xs font-medium capitalize transition-colors",
              activeTab === tab ? "text-violet-300 border-b-2 border-violet-500" : "text-slate-500 hover:text-slate-300",
            )}
          >
            {tab}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {activeTab === "config" && (
          <>
            {/* Label */}
            <div className="space-y-1.5">
              <Label className="text-xs text-slate-400">Label</Label>
              <Input
                value={data.label}
                onChange={(e) => updateNodeData({ label: e.target.value })}
                className="h-8 text-xs bg-slate-800 border-slate-700 text-white"
              />
            </div>

            {/* Description */}
            <div className="space-y-1.5">
              <Label className="text-xs text-slate-400">Description</Label>
              <textarea
                value={data.description ?? ""}
                onChange={(e) => updateNodeData({ description: e.target.value })}
                rows={2}
                className="w-full bg-slate-800 border border-slate-700 rounded-md px-3 py-1.5 text-xs text-white resize-none focus:outline-none focus:border-violet-500/60"
                placeholder="Optional description…"
              />
            </div>

            {/* Agent-specific */}
            {data.nodeType === "agent" && (
              <>
                <div className="space-y-1.5">
                  <Label className="text-xs text-slate-400">Agent Address</Label>
                  <Input
                    value={(data as { agentAddress?: string }).agentAddress ?? ""}
                    onChange={(e) => updateNodeData({ agentAddress: e.target.value } as Partial<AnyNodeData>)}
                    className="h-8 text-xs bg-slate-800 border-slate-700 text-white font-mono"
                    placeholder="agent://workspace/name"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label className="text-xs text-slate-400">Model</Label>
                  <select
                    value={(data as { model?: string }).model ?? ""}
                    onChange={(e) => updateNodeData({ model: e.target.value } as Partial<AnyNodeData>)}
                    className="w-full bg-slate-800 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-white focus:outline-none focus:border-violet-500/60"
                  >
                    <option value="">Auto (use agent default)</option>
                    <option value="gemma3:4b">gemma3:4b (local)</option>
                    <option value="qwen2.5:3b">qwen2.5:3b (local)</option>
                    <option value="gpt-4o-mini">gpt-4o-mini</option>
                    <option value="gpt-4o">gpt-4o</option>
                    <option value="claude-3-5-sonnet">claude-3-5-sonnet</option>
                  </select>
                </div>
              </>
            )}

            {/* Tool-specific */}
            {data.nodeType === "tool" && (
              <div className="space-y-1.5">
                <Label className="text-xs text-slate-400">Tool Name</Label>
                <Input
                  value={(data as { toolName?: string }).toolName ?? ""}
                  onChange={(e) => updateNodeData({ toolName: e.target.value } as Partial<AnyNodeData>)}
                  className="h-8 text-xs bg-slate-800 border-slate-700 text-white"
                />
              </div>
            )}

            {/* Memory-specific */}
            {data.nodeType === "memory" && (
              <div className="space-y-1.5">
                <Label className="text-xs text-slate-400">Memory Type</Label>
                <select
                  value={(data as { memoryType?: string }).memoryType ?? "workspace"}
                  onChange={(e) => updateNodeData({ memoryType: e.target.value } as Partial<AnyNodeData>)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-white focus:outline-none focus:border-violet-500/60"
                >
                  <option value="workspace">Workspace Memory</option>
                  <option value="knowledge">Knowledge Base</option>
                  <option value="documents">Document Store</option>
                  <option value="conversation">Conversation Memory</option>
                </select>
              </div>
            )}

            {/* Condition */}
            {data.nodeType === "condition" && (
              <div className="space-y-1.5">
                <Label className="text-xs text-slate-400">Condition Expression</Label>
                <textarea
                  value={(data as { condition?: string }).condition ?? ""}
                  onChange={(e) => updateNodeData({ condition: e.target.value } as Partial<AnyNodeData>)}
                  rows={3}
                  className="w-full bg-slate-800 border border-slate-700 rounded-md px-3 py-1.5 text-xs text-white font-mono resize-none focus:outline-none focus:border-violet-500/60"
                  placeholder="result.confidence > 0.8"
                />
              </div>
            )}

            {/* Loop */}
            {data.nodeType === "loop" && (
              <div className="space-y-1.5">
                <Label className="text-xs text-slate-400">Max Iterations</Label>
                <Input
                  type="number"
                  value={(data.config?.maxIterations as number) ?? 3}
                  onChange={(e) => updateConfig("maxIterations", parseInt(e.target.value, 10))}
                  className="h-8 text-xs bg-slate-800 border-slate-700 text-white"
                  min={1} max={100}
                />
              </div>
            )}

            {/* Node ID (read-only) */}
            <div className="pt-2 border-t border-slate-700/50">
              <p className="text-[10px] text-slate-600">Node ID: <span className="font-mono">{node.id}</span></p>
            </div>
          </>
        )}

        {activeTab === "connections" && (
          <div className="space-y-4">
            <div>
              <p className="text-xs font-medium text-slate-400 mb-2 flex items-center gap-1.5">
                <Link2 className="h-3.5 w-3.5" /> Incoming ({connections.incoming.length})
              </p>
              {connections.incoming.length === 0 ? (
                <p className="text-[10px] text-slate-600">No incoming connections</p>
              ) : (
                <div className="space-y-1">
                  {connections.incoming.map(e => (
                    <div key={e.id} className="text-[10px] text-slate-400 bg-slate-800 rounded px-2 py-1">
                      ← <span className="font-mono text-slate-300">{e.source}</span>
                      {e.data?.edgeType && <span className="ml-1 text-slate-600">({e.data.edgeType})</span>}
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div>
              <p className="text-xs font-medium text-slate-400 mb-2 flex items-center gap-1.5">
                <Link2 className="h-3.5 w-3.5" /> Outgoing ({connections.outgoing.length})
              </p>
              {connections.outgoing.length === 0 ? (
                <p className="text-[10px] text-slate-600">No outgoing connections</p>
              ) : (
                <div className="space-y-1">
                  {connections.outgoing.map(e => (
                    <div key={e.id} className="text-[10px] text-slate-400 bg-slate-800 rounded px-2 py-1">
                      → <span className="font-mono text-slate-300">{e.target}</span>
                      {e.data?.edgeType && <span className="ml-1 text-slate-600">({e.data.edgeType})</span>}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === "runtime" && (
          <div className="space-y-3">
            {data.status ? (
              <>
                <div className="flex items-center gap-2">
                  <span className={cn(
                    "text-xs font-medium rounded-full px-2 py-0.5",
                    data.status === "completed" ? "bg-green-500/20 text-green-400" :
                    data.status === "running" ? "bg-violet-500/20 text-violet-400" :
                    data.status === "failed" ? "bg-red-500/20 text-red-400" :
                    "bg-slate-700 text-slate-400"
                  )}>
                    {data.status}
                  </span>
                </div>
                {data.latencyMs !== undefined && (
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-500">Latency</span>
                    <span className="text-slate-300">{data.latencyMs < 1000 ? `${data.latencyMs}ms` : `${(data.latencyMs/1000).toFixed(2)}s`}</span>
                  </div>
                )}
                {data.costUsd !== undefined && (
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-500">Cost</span>
                    <span className="text-slate-300">${data.costUsd.toFixed(5)}</span>
                  </div>
                )}
                {data.errorMessage && (
                  <div className="rounded-lg bg-red-500/10 border border-red-500/20 p-2">
                    <p className="text-[10px] text-red-400">{data.errorMessage}</p>
                  </div>
                )}
              </>
            ) : (
              <p className="text-xs text-slate-600">Run or simulate the workflow to see runtime metrics</p>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
