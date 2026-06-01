"use client"

import { memo } from "react"
import { Handle, Position, type NodeProps } from "@xyflow/react"
import { Brain, GitBranch, RefreshCw, Users, ArrowRight, ArrowLeft, StickyNote, Merge } from "lucide-react"
import { cn } from "@/lib/utils"
import type { MemoryNodeData, ConditionNodeData, BaseNodeData } from "@/types/studio"

// ── Memory Node ───────────────────────────────────────────────────────────────

export const MemoryNode = memo(({ data, selected }: NodeProps) => {
  const d = data as unknown as MemoryNodeData
  return (
    <div className={cn(
      "min-w-[160px] rounded-xl border-2 border-cyan-600 bg-slate-900 shadow-lg select-none",
      selected && "ring-2 ring-cyan-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <div className="flex items-center gap-2 px-3 py-2 border-b border-slate-700/60 rounded-t-xl bg-gradient-to-r from-cyan-900/40 to-teal-900/30">
        <div className="flex h-6 w-6 items-center justify-center rounded-md bg-cyan-600/30 border border-cyan-500/30 shrink-0">
          <Brain className="h-3.5 w-3.5 text-cyan-300" />
        </div>
        <span className="text-sm font-semibold text-white truncate flex-1">{d.label}</span>
      </div>
      <div className="px-3 py-2">
        {d.memoryType && <p className="text-[10px] text-slate-400">{d.memoryType}</p>}
        {d.operations && d.operations.length > 0 && (
          <div className="flex gap-1 mt-1">
            {d.operations.map((op) => (
              <span key={op} className="text-[9px] bg-cyan-500/15 text-cyan-300 rounded px-1 border border-cyan-500/20">{op}</span>
            ))}
          </div>
        )}
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
    </div>
  )
})
MemoryNode.displayName = "MemoryNode"

// ── Condition Node ────────────────────────────────────────────────────────────

export const ConditionNode = memo(({ data, selected }: NodeProps) => {
  const d = data as unknown as ConditionNodeData
  return (
    <div className={cn(
      "w-[160px] rounded-xl border-2 border-amber-600 bg-slate-900 shadow-lg select-none",
      selected && "ring-2 ring-amber-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <div className="flex items-center gap-2 px-3 py-2 border-b border-slate-700/60 rounded-t-xl bg-gradient-to-r from-amber-900/40 to-yellow-900/30">
        <GitBranch className="h-4 w-4 text-amber-300 shrink-0" />
        <span className="text-sm font-semibold text-white truncate">{d.label}</span>
      </div>
      <div className="px-3 py-2">
        {d.condition && <p className="text-[10px] text-slate-400 font-mono truncate">{d.condition}</p>}
        <div className="flex justify-between mt-1 text-[9px]">
          <span className="text-green-400">True ↙</span>
          <span className="text-red-400">↘ False</span>
        </div>
      </div>
      <Handle type="source" position={Position.Bottom} id="true" style={{ left: "30%" }} className="!w-3 !h-3 !bg-green-600 !border-green-500" />
      <Handle type="source" position={Position.Bottom} id="false" style={{ left: "70%" }} className="!w-3 !h-3 !bg-red-600 !border-red-500" />
    </div>
  )
})
ConditionNode.displayName = "ConditionNode"

// ── Loop Node ─────────────────────────────────────────────────────────────────

export const LoopNode = memo(({ data, selected }: NodeProps) => {
  const d = data as unknown as BaseNodeData
  const cfg = d.config as Record<string, unknown>
  return (
    <div className={cn(
      "w-[152px] rounded-xl border-2 border-purple-600 bg-slate-900 shadow-lg select-none",
      selected && "ring-2 ring-purple-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <div className="flex items-center gap-2 px-3 py-2 rounded-t-xl bg-gradient-to-r from-purple-900/40 to-violet-900/30 border-b border-slate-700/60">
        <RefreshCw className="h-4 w-4 text-purple-300 shrink-0" />
        <span className="text-sm font-semibold text-white truncate">{d.label}</span>
      </div>
      <div className="px-3 py-2 text-[10px] text-slate-400">
        Max: {(cfg?.maxIterations as number) ?? 3} iterations
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
    </div>
  )
})
LoopNode.displayName = "LoopNode"

// ── Parallel Node ─────────────────────────────────────────────────────────────

export const ParallelNode = memo(({ data, selected }: NodeProps) => {
  return (
    <div className={cn(
      "w-[140px] rounded-xl border-2 border-indigo-600 bg-slate-900 shadow-lg select-none",
      selected && "ring-2 ring-indigo-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <div className="flex items-center justify-center gap-2 px-3 py-3 rounded-xl bg-gradient-to-r from-indigo-900/40 to-blue-900/30">
        <ArrowRight className="h-4 w-4 text-indigo-300" />
        <span className="text-sm font-semibold text-white">{(data as unknown as BaseNodeData).label}</span>
        <ArrowRight className="h-4 w-4 text-indigo-300" />
      </div>
      <Handle type="source" position={Position.Bottom} id="a" style={{ left: "30%" }} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <Handle type="source" position={Position.Bottom} id="b" style={{ left: "70%" }} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
    </div>
  )
})
ParallelNode.displayName = "ParallelNode"

// ── Merge Node ────────────────────────────────────────────────────────────────

export const MergeNode = memo(({ data, selected }: NodeProps) => {
  return (
    <div className={cn(
      "w-[140px] rounded-xl border-2 border-indigo-600 bg-slate-900 shadow-lg select-none",
      selected && "ring-2 ring-indigo-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} id="a" style={{ left: "30%" }} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <Handle type="target" position={Position.Top} id="b" style={{ left: "70%" }} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <div className="flex items-center justify-center gap-2 px-3 py-3 rounded-xl bg-gradient-to-r from-indigo-900/40 to-blue-900/30">
        <Merge className="h-4 w-4 text-indigo-300" />
        <span className="text-sm font-semibold text-white">{(data as unknown as BaseNodeData).label}</span>
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
    </div>
  )
})
MergeNode.displayName = "MergeNode"

// ── Human Approval Node ───────────────────────────────────────────────────────

export const HumanApprovalNode = memo(({ data, selected }: NodeProps) => {
  const d = data as unknown as BaseNodeData
  return (
    <div className={cn(
      "min-w-[168px] rounded-xl border-2 border-orange-600 bg-slate-900 shadow-lg select-none",
      selected && "ring-2 ring-orange-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
      <div className="flex items-center gap-2 px-3 py-2 border-b border-slate-700/60 rounded-t-xl bg-gradient-to-r from-orange-900/40 to-red-900/30">
        <Users className="h-4 w-4 text-orange-300 shrink-0" />
        <span className="text-sm font-semibold text-white truncate">{d.label}</span>
      </div>
      <div className="px-3 py-2">
        <p className="text-[10px] text-orange-400">⏳ Awaits human approval</p>
        {Number((d.config as Record<string, unknown>)?.timeoutHours ?? 0) > 0 && (
          <p className="text-[9px] text-slate-500 mt-0.5">Timeout: {String((d.config as Record<string, unknown>).timeoutHours)}h</p>
        )}
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
    </div>
  )
})
HumanApprovalNode.displayName = "HumanApprovalNode"

// ── Input/Output Nodes ────────────────────────────────────────────────────────

export const InputNode = memo(({ data, selected }: NodeProps) => (
  <div className={cn("w-[140px] rounded-xl border-2 border-green-600 bg-slate-900 shadow-lg select-none",
    selected && "ring-2 ring-green-500 ring-offset-1 ring-offset-slate-950")}>
    <div className="flex items-center justify-center gap-2 px-3 py-3 rounded-xl bg-gradient-to-r from-green-900/40 to-emerald-900/30">
      <ArrowRight className="h-4 w-4 text-green-300" />
      <span className="text-sm font-semibold text-white">{(data as unknown as BaseNodeData).label || "Input"}</span>
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-green-600 !border-green-500" />
  </div>
))
InputNode.displayName = "InputNode"

export const OutputNode = memo(({ data, selected }: NodeProps) => (
  <div className={cn("w-[140px] rounded-xl border-2 border-green-600 bg-slate-900 shadow-lg select-none",
    selected && "ring-2 ring-green-500 ring-offset-1 ring-offset-slate-950")}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-green-600 !border-green-500" />
    <div className="flex items-center justify-center gap-2 px-3 py-3 rounded-xl bg-gradient-to-r from-emerald-900/40 to-green-900/30">
      <span className="text-sm font-semibold text-white">{(data as unknown as BaseNodeData).label || "Output"}</span>
      <ArrowLeft className="h-4 w-4 text-green-300" />
    </div>
  </div>
))
OutputNode.displayName = "OutputNode"

// ── Note Node ─────────────────────────────────────────────────────────────────

export const NoteNode = memo(({ data, selected }: NodeProps) => (
  <div className={cn("min-w-[160px] max-w-[240px] rounded-xl border-2 border-yellow-600/50 bg-yellow-950/30 shadow select-none",
    selected && "ring-2 ring-yellow-500/50 ring-offset-1 ring-offset-slate-950")}>
    <div className="flex items-start gap-2 px-3 py-3">
      <StickyNote className="h-4 w-4 text-yellow-400 shrink-0 mt-0.5" />
      <p className="text-sm text-yellow-200/80 whitespace-pre-wrap">{(data as unknown as BaseNodeData).label}</p>
    </div>
  </div>
))
NoteNode.displayName = "NoteNode"
