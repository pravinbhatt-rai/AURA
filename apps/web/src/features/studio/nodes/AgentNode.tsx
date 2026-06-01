"use client"

import { memo } from "react"
import { Handle, Position, type NodeProps } from "@xyflow/react"
import { Bot, CheckCircle, AlertCircle, Loader, Clock, DollarSign } from "lucide-react"
import { cn } from "@/lib/utils"
import type { AgentNodeData } from "@/types/studio"

const STATUS_COLORS: Record<string, string> = {
  running: "border-violet-500 shadow-violet-500/20",
  completed: "border-green-500 shadow-green-500/20",
  failed: "border-red-500 shadow-red-500/20",
  idle: "border-slate-600",
}

function StatusIcon({ status }: { status?: string }) {
  if (status === "running") return <Loader className="h-3 w-3 text-violet-400 animate-spin" />
  if (status === "completed") return <CheckCircle className="h-3 w-3 text-green-400" />
  if (status === "failed") return <AlertCircle className="h-3 w-3 text-red-400" />
  return null
}

export const AgentNode = memo(({ data, selected }: NodeProps) => {
  const d = data as unknown as AgentNodeData

  return (
    <div className={cn(
      "min-w-[180px] rounded-xl border-2 bg-slate-900 shadow-lg transition-all select-none",
      STATUS_COLORS[d.status ?? "idle"],
      selected && "ring-2 ring-violet-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />

      {/* Header */}
      <div className="flex items-center gap-2 px-3 py-2 border-b border-slate-700/60 rounded-t-xl bg-gradient-to-r from-violet-900/40 to-indigo-900/30">
        <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-violet-600/30 border border-violet-500/30 shrink-0">
          <Bot className="h-4 w-4 text-violet-300" />
        </div>
        <span className="text-sm font-semibold text-white truncate flex-1">{d.label}</span>
        <StatusIcon status={d.status} />
      </div>

      {/* Body */}
      <div className="px-3 py-2 space-y-1.5">
        {d.agentAddress && (
          <p className="text-[10px] text-slate-500 font-mono truncate">{d.agentAddress}</p>
        )}
        {d.capabilities && d.capabilities.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {d.capabilities.slice(0, 3).map((cap) => (
              <span key={cap} className="text-[9px] bg-violet-500/15 text-violet-300 rounded-full px-1.5 py-0.5 border border-violet-500/20">
                {cap.replace(/_/g, " ")}
              </span>
            ))}
            {d.capabilities.length > 3 && (
              <span className="text-[9px] text-slate-500">+{d.capabilities.length - 3}</span>
            )}
          </div>
        )}
        {d.model && (
          <p className="text-[10px] text-slate-500">
            <span className="text-slate-400">{d.model}</span>
          </p>
        )}

        {/* Runtime metrics */}
        {(d.latencyMs !== undefined || d.costUsd !== undefined) && (
          <div className="flex items-center gap-2 pt-1 border-t border-slate-700/40">
            {d.latencyMs !== undefined && (
              <span className="flex items-center gap-1 text-[9px] text-slate-400">
                <Clock className="h-2.5 w-2.5" />{d.latencyMs < 1000 ? `${d.latencyMs}ms` : `${(d.latencyMs/1000).toFixed(1)}s`}
              </span>
            )}
            {d.costUsd !== undefined && (
              <span className="flex items-center gap-1 text-[9px] text-slate-400">
                <DollarSign className="h-2.5 w-2.5" />${d.costUsd.toFixed(4)}
              </span>
            )}
          </div>
        )}

        {d.errorMessage && (
          <p className="text-[9px] text-red-400 truncate">{d.errorMessage}</p>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
    </div>
  )
})

AgentNode.displayName = "AgentNode"
