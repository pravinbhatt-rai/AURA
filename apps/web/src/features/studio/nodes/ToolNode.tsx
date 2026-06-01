"use client"

import { memo } from "react"
import { Handle, Position, type NodeProps } from "@xyflow/react"
import { Search, Github, Globe, Mail, Calendar, MessageSquare, Database, Zap, Plug } from "lucide-react"
import { cn } from "@/lib/utils"
import type { ToolNodeData } from "@/types/studio"

const TOOL_ICONS: Record<string, React.ElementType> = {
  "tavily-search": Search, "github": Github, "browser": Globe,
  "email": Mail, "calendar": Calendar, "slack": MessageSquare,
  "database": Database, "http": Zap, "custom-api": Plug,
}


export const ToolNode = memo(({ data, selected }: NodeProps) => {
  const d = data as unknown as ToolNodeData
  const Icon = TOOL_ICONS[d.toolId ?? ""] ?? Plug

  return (
    <div className={cn(
      "min-w-[160px] rounded-xl border-2 bg-slate-900 shadow-lg transition-all select-none",
      "border-slate-600",
      selected && "ring-2 ring-blue-500 ring-offset-1 ring-offset-slate-950",
    )}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />

      <div className="flex items-center gap-2 px-3 py-2 border-b border-slate-700/60 rounded-t-xl bg-gradient-to-r from-slate-800/50 to-slate-900/30">
        <div className="flex h-6 w-6 items-center justify-center rounded-md bg-blue-600/30 border border-blue-500/30 shrink-0">
          <Icon className="h-3.5 w-3.5 text-blue-300" />
        </div>
        <span className="text-sm font-semibold text-white truncate flex-1">{d.label}</span>
      </div>

      <div className="px-3 py-2">
        {d.toolName && <p className="text-[10px] text-slate-500">{d.toolName}</p>}
        {d.capability && (
          <span className="text-[9px] bg-blue-500/15 text-blue-300 rounded-full px-1.5 py-0.5 border border-blue-500/20">
            {d.capability.replace(/_/g, " ")}
          </span>
        )}
        {(d.latencyMs !== undefined) && (
          <p className="text-[9px] text-slate-500 mt-1">{d.latencyMs}ms avg</p>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-slate-600 !border-slate-500" />
    </div>
  )
})

ToolNode.displayName = "ToolNode"
