'use client'

import { useRepositoryArchitecture } from '@/hooks/use-repositories'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { Bot, Wrench, Cpu, FileText, Network, AlertTriangle } from 'lucide-react'

interface ArchitectureOverviewProps {
  repositoryId: string
}

export function ArchitectureOverview({ repositoryId }: ArchitectureOverviewProps) {
  const { data: arch, isLoading, error } = useRepositoryArchitecture(repositoryId)

  if (isLoading) return <ArchitectureSkeleton />

  if (error || !arch) {
    return (
      <div className="flex items-center gap-2 text-muted-foreground text-sm p-4">
        <AlertTriangle className="h-4 w-4" />
        Architecture not yet available
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Summary */}
      {arch.summary && (
        <div className="rounded-lg border bg-muted/30 p-4">
          <p className="text-sm leading-relaxed whitespace-pre-wrap">{arch.summary}</p>
        </div>
      )}

      {/* Stats row */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <StatChip icon={Bot} label="Agents" value={arch.agents.length} color="violet" />
        <StatChip icon={Wrench} label="Tools" value={arch.tools.length} color="blue" />
        <StatChip icon={Cpu} label="Models" value={arch.models.length} color="amber" />
        <StatChip icon={FileText} label="Prompts" value={arch.promptsCount} color="emerald" />
      </div>

      {/* Agents */}
      {arch.agents.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <Bot className="h-4 w-4 text-violet-500" />
            Detected Agents
          </h3>
          <div className="space-y-2">
            {arch.agents.map((agent, i) => (
              <div key={i} className="rounded-md border bg-card p-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-sm">{agent.name}</span>
                  <Badge variant="outline" className="text-xs">{agent.framework}</Badge>
                </div>
                <div className="flex flex-wrap gap-1">
                  {agent.tools.slice(0, 5).map((tool) => (
                    <span key={tool} className="inline-flex items-center rounded px-1.5 py-0.5 text-[10px] bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300">
                      {tool}
                    </span>
                  ))}
                  {agent.tools.length > 5 && (
                    <span className="text-[10px] text-muted-foreground">+{agent.tools.length - 5} more</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Models */}
      {arch.models.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <Cpu className="h-4 w-4 text-amber-500" />
            Models Used
          </h3>
          <div className="space-y-1.5">
            {arch.models.map((m, i) => (
              <div key={i} className="flex items-center justify-between text-sm">
                <span className="font-medium">{m.modelIdentifier}</span>
                <div className="flex items-center gap-2 text-muted-foreground text-xs">
                  <span>{m.provider}</span>
                  {m.contextWindow && <span>{(m.contextWindow / 1000).toFixed(0)}K ctx</span>}
                  <span>{m.usageCount}×</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Graph stats */}
      {arch.graphStats && (
        <div className="rounded-md border p-3 space-y-2">
          <h3 className="text-xs font-semibold flex items-center gap-1.5 text-muted-foreground uppercase tracking-wide">
            <Network className="h-3.5 w-3.5" />
            Knowledge Graph
          </h3>
          <div className="flex gap-4 text-sm">
            <span>{arch.graphStats.nodes} nodes</span>
            <span>{arch.graphStats.edges} edges</span>
          </div>
          {arch.graphStats.nodeTypes && (
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(arch.graphStats.nodeTypes).map(([type, count]) => (
                <span key={type} className="text-[10px] text-muted-foreground">
                  {count} {type}
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function StatChip({ icon: Icon, label, value, color }: {
  icon: React.ElementType
  label: string
  value: number
  color: string
}) {
  const colorMap: Record<string, string> = {
    violet: 'bg-violet-100 text-violet-600 dark:bg-violet-900/30 dark:text-violet-400',
    blue: 'bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:text-blue-400',
    amber: 'bg-amber-100 text-amber-600 dark:bg-amber-900/30 dark:text-amber-400',
    emerald: 'bg-emerald-100 text-emerald-600 dark:bg-emerald-900/30 dark:text-emerald-400',
  }

  return (
    <div className="flex flex-col items-center gap-1.5 rounded-lg border bg-card p-3">
      <div className={`flex h-7 w-7 items-center justify-center rounded-md ${colorMap[color]}`}>
        <Icon className="h-4 w-4" />
      </div>
      <span className="text-xl font-bold">{value}</span>
      <span className="text-xs text-muted-foreground">{label}</span>
    </div>
  )
}

function ArchitectureSkeleton() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-20 w-full" />
      <div className="grid grid-cols-4 gap-4">
        {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-20" />)}
      </div>
      <Skeleton className="h-32 w-full" />
    </div>
  )
}
