"use client"

import { useState } from "react"
import { Search, ChevronDown, ChevronUp, Bot, Wrench, Brain, GitBranch, RefreshCw, Users, Webhook, ArrowRight, StickyNote, Zap, X } from "lucide-react"
import { cn } from "@/lib/utils"
import { useStudioStore } from "@/store/studio.store"
import { useAgentLibrary, useToolLibrary } from "../hooks/use-studio-library"

interface LibraryNode {
  type: string
  label: string
  icon: React.ElementType
  color: string
  description: string
  data?: Record<string, unknown>
  config?: Record<string, unknown>
}

const STATIC_NODES: { category: string; icon: React.ElementType; color: string; nodes: LibraryNode[] }[] = [
  {
    category: "Flow Control",
    icon: GitBranch,
    color: "text-amber-400",
    nodes: [
      { type: "input", label: "Input", icon: ArrowRight, color: "text-green-400", description: "Workflow entry point" },
      { type: "output", label: "Output", icon: ArrowRight, color: "text-green-400", description: "Workflow exit point" },
      { type: "condition", label: "Condition", icon: GitBranch, color: "text-amber-400", description: "Branch on condition" },
      { type: "loop", label: "Loop", icon: RefreshCw, color: "text-purple-400", description: "Repeat up to N times", config: { maxIterations: 3 } },
      { type: "parallel", label: "Parallel", icon: Zap, color: "text-indigo-400", description: "Run branches in parallel" },
      { type: "merge", label: "Merge", icon: Zap, color: "text-indigo-400", description: "Wait for parallel branches" },
      { type: "humanApproval", label: "Human Approval", icon: Users, color: "text-orange-400", description: "Pause for human review" },
      { type: "webhook", label: "Webhook", icon: Webhook, color: "text-pink-400", description: "Trigger via HTTP webhook" },
      { type: "note", label: "Note", icon: StickyNote, color: "text-yellow-400", description: "Add a comment" },
    ],
  },
  {
    category: "Memory",
    icon: Brain,
    color: "text-cyan-400",
    nodes: [
      { type: "memory", label: "Workspace Memory", icon: Brain, color: "text-cyan-400", description: "Access shared workspace memory", data: { memoryType: "workspace" } },
      { type: "memory", label: "Knowledge Base", icon: Brain, color: "text-teal-400", description: "Query knowledge graph", data: { memoryType: "knowledge" } },
      { type: "memory", label: "Document Store", icon: Brain, color: "text-sky-400", description: "Read/write documents", data: { memoryType: "documents" } },
    ],
  },
]

function DraggableNode({ node }: { node: LibraryNode }) {
  const Icon = node.icon

  const handleDragStart = (e: React.DragEvent) => {
    e.dataTransfer.setData("application/aura-studio-node", JSON.stringify({
      type: node.type,
      label: node.label,
      config: node.config ?? {},
      data: node.data ?? {},
    }))
    e.dataTransfer.effectAllowed = "move"
  }

  return (
    <div
      draggable
      onDragStart={handleDragStart}
      className={cn(
        "flex items-center gap-2.5 rounded-lg px-2.5 py-2 border border-slate-700/60",
        "bg-slate-800/50 hover:bg-slate-700/60 cursor-grab active:cursor-grabbing",
        "transition-colors group select-none",
      )}
      title={node.description}
    >
      <div className={cn("flex h-6 w-6 items-center justify-center rounded-md bg-slate-700/60 shrink-0", node.color)}>
        <Icon className="h-3.5 w-3.5" />
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-slate-200 truncate">{node.label}</p>
        <p className="text-[10px] text-slate-500 truncate">{node.description}</p>
      </div>
    </div>
  )
}

function CollapsibleSection({ title, icon: Icon, iconClass, children }: {
  title: string; icon: React.ElementType; iconClass: string; children: React.ReactNode
}) {
  const [open, setOpen] = useState(true)
  return (
    <div>
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between px-2 py-1.5 rounded-lg hover:bg-slate-800/50 transition-colors"
      >
        <div className="flex items-center gap-2">
          <Icon className={cn("h-3.5 w-3.5", iconClass)} />
          <span className="text-xs font-semibold text-slate-300 uppercase tracking-wider">{title}</span>
        </div>
        {open ? <ChevronUp className="h-3 w-3 text-slate-500" /> : <ChevronDown className="h-3 w-3 text-slate-500" />}
      </button>
      {open && <div className="mt-1 space-y-1">{children}</div>}
    </div>
  )
}

export function NodeLibrary({ projectId }: { projectId?: string }) {
  const { toggleLibrary } = useStudioStore()
  const [search, setSearch] = useState("")
  const { agents } = useAgentLibrary(projectId)
  const { tools } = useToolLibrary()

  const filtered = (items: LibraryNode[]) =>
    search ? items.filter(n => n.label.toLowerCase().includes(search.toLowerCase()) || n.description.toLowerCase().includes(search.toLowerCase())) : items

  return (
    <div className="flex h-full flex-col w-64 bg-slate-900 border-r border-slate-700/50">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-700/50 shrink-0">
        <span className="text-sm font-semibold text-white">Node Library</span>
        <button onClick={toggleLibrary} className="text-slate-500 hover:text-slate-300 transition-colors">
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Search */}
      <div className="px-3 py-2 shrink-0">
        <div className="relative">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search nodes…"
            className="w-full bg-slate-800 border border-slate-700 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-violet-500/60"
          />
        </div>
      </div>

      {/* Sections */}
      <div className="flex-1 overflow-y-auto px-3 pb-4 space-y-4 scrollbar-thin scrollbar-track-transparent scrollbar-thumb-slate-700">

        {/* Agents */}
        {agents.length > 0 && (
          <CollapsibleSection title="Agents" icon={Bot} iconClass="text-violet-400">
            {filtered(agents.map(a => ({
              type: "agent",
              label: a.name,
              icon: Bot,
              color: "text-violet-400",
              description: a.capabilities.slice(0, 2).join(", ") || "Agent",
              data: { agentAddress: a.address, capabilities: a.capabilities, skills: a.skills, agentStatus: a.status },
            }))).map((n, i) => <DraggableNode key={i} node={n} />)}
          </CollapsibleSection>
        )}

        {/* Tools */}
        {tools.length > 0 && (
          <CollapsibleSection title="Tools" icon={Wrench} iconClass="text-blue-400">
            {filtered(tools.map(t => ({
              type: "tool",
              label: t.name,
              icon: Wrench,
              color: "text-blue-400",
              description: t.description,
              data: { toolId: t.id, toolName: t.name, capability: t.capability },
              config: { category: t.category },
            }))).map((n, i) => <DraggableNode key={i} node={n} />)}
          </CollapsibleSection>
        )}

        {/* Static categories */}
        {STATIC_NODES.map(({ category, icon, color, nodes }) => {
          const filteredNodes = filtered(nodes)
          if (!filteredNodes.length) return null
          return (
            <CollapsibleSection key={category} title={category} icon={icon} iconClass={color}>
              {filteredNodes.map((n, i) => <DraggableNode key={i} node={n} />)}
            </CollapsibleSection>
          )
        })}

        {/* Drag hint */}
        {!search && (
          <p className="text-[10px] text-slate-600 text-center px-2 pt-2">
            Drag nodes onto the canvas to build your workflow
          </p>
        )}
      </div>
    </div>
  )
}
