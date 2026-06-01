'use client'

import { useGraphStore } from '@/store/graph.store'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  GitBranch,
  Bot,
  Wrench,
  Cpu,
  FileText,
  Rocket,
  Layers,
  ArrowDownUp,
  Circle,
  TreePine,
  Network,
  Maximize2,
  Expand,
  Minimize2,
  ChevronDown,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import type { GraphMode, LayoutType, OverlayType } from '@/types/graph'

const modes: { value: GraphMode; label: string; icon: React.ElementType }[] = [
  { value: 'repository', label: 'Repository', icon: GitBranch },
  { value: 'agents', label: 'Agents', icon: Bot },
  { value: 'tools', label: 'Tools', icon: Wrench },
  { value: 'models', label: 'Models', icon: Cpu },
  { value: 'prompts', label: 'Prompts', icon: FileText },
  { value: 'deployments', label: 'Deployments', icon: Rocket },
]

const layouts: { value: LayoutType; label: string; icon: React.ElementType }[] = [
  { value: 'force', label: 'Force', icon: Circle },
  { value: 'hierarchical', label: 'Hierarchical', icon: ArrowDownUp },
  { value: 'radial', label: 'Radial', icon: Layers },
  { value: 'tree', label: 'Tree', icon: TreePine },
  { value: 'dag', label: 'DAG', icon: Network },
]

const overlays: { value: OverlayType; label: string }[] = [
  { value: 'none', label: 'None' },
  { value: 'risk', label: 'Risk' },
  { value: 'complexity', label: 'Complexity' },
  { value: 'cost', label: 'Cost' },
  { value: 'latency', label: 'Latency' },
  { value: 'errors', label: 'Errors' },
  { value: 'findings', label: 'Findings' },
]

export function GraphToolbar() {
  const { mode, layout, overlay, setMode, setLayout, setOverlay, toggleNodeExpand, expandedNodes } =
    useGraphStore()

  const currentOverlay = overlays.find((o) => o.value === overlay)

  return (
    <div className="flex h-12 items-center gap-2 border-b border-slate-700 bg-slate-900 px-4">
      {/* Mode tabs */}
      <div className="flex items-center gap-1">
        {modes.map((m) => {
          const Icon = m.icon
          return (
            <Button
              key={m.value}
              variant="ghost"
              size="sm"
              onClick={() => setMode(m.value)}
              className={cn(
                'h-8 gap-1.5 px-2.5 text-xs',
                mode === m.value
                  ? 'bg-violet-600/30 text-violet-300 hover:bg-violet-600/40'
                  : 'text-slate-400 hover:text-slate-200',
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">{m.label}</span>
            </Button>
          )
        })}
      </div>

      <div className="mx-2 h-6 w-px bg-slate-700" />

      {/* Layout selector */}
      <div className="flex items-center gap-1">
        {layouts.map((l) => {
          const Icon = l.icon
          return (
            <Button
              key={l.value}
              variant="ghost"
              size="icon"
              onClick={() => setLayout(l.value)}
              title={l.label}
              className={cn(
                'h-8 w-8',
                layout === l.value
                  ? 'bg-slate-700 text-slate-100'
                  : 'text-slate-400 hover:text-slate-200',
              )}
            >
              <Icon className="h-3.5 w-3.5" />
            </Button>
          )
        })}
      </div>

      <div className="mx-2 h-6 w-px bg-slate-700" />

      {/* Overlay dropdown */}
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="sm"
            className="h-8 gap-1.5 px-2.5 text-xs text-slate-400 hover:text-slate-200"
          >
            Overlay: {currentOverlay?.label ?? 'None'}
            <ChevronDown className="h-3 w-3" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="bg-slate-800 border-slate-700">
          {overlays.map((o) => (
            <DropdownMenuItem
              key={o.value}
              onClick={() => setOverlay(o.value)}
              className={cn(
                'text-xs cursor-pointer',
                overlay === o.value ? 'text-violet-300' : 'text-slate-300',
              )}
            >
              {o.label}
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>

      <div className="ml-auto flex items-center gap-1">
        {/* Expand/collapse all */}
        <Button
          variant="ghost"
          size="icon"
          title="Expand all"
          className="h-8 w-8 text-slate-400 hover:text-slate-200"
          onClick={() => {
            // Signal to expand — actual expansion is store-driven
            toggleNodeExpand('__all__')
          }}
        >
          <Expand className="h-3.5 w-3.5" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          title="Collapse all"
          className="h-8 w-8 text-slate-400 hover:text-slate-200"
          onClick={() => {
            // Collapse everything tracked
            Array.from(expandedNodes).forEach((id) => toggleNodeExpand(id))
          }}
        >
          <Minimize2 className="h-3.5 w-3.5" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          title="Fit view"
          className="h-8 w-8 text-slate-400 hover:text-slate-200"
          onClick={() => {
            // ReactFlow fitView is triggered from GraphCanvas on data change
            // This button will trigger via store signal — no-op if no imperative handle
          }}
        >
          <Maximize2 className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  )
}
