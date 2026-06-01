"use client"

import { useState } from "react"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, Server, Activity, FileText, Bell, Settings, RefreshCw, Square, Loader2, ExternalLink, CheckCircle, XCircle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"
import { useDeployment, useDeploymentLogs, useDeploymentEvents, useDeploymentMetrics, useStopDeployment, useRestartDeployment, useScaleDeployment } from "@/features/platform/hooks/use-platform"
import { toast } from "sonner"

type Tab = "overview" | "logs" | "metrics" | "events" | "settings"

export default function DeploymentDetailPage() {
  const params = useParams()
  const router = useRouter()
  const id = params.deploymentId as string
  const [tab, setTab] = useState<Tab>("overview")

  const { data: dep, isLoading } = useDeployment(id)
  const { data: logs } = useDeploymentLogs(id)
  const { data: events } = useDeploymentEvents(id)
  const { data: metrics } = useDeploymentMetrics(id)
  const stop = useStopDeployment()
  const restart = useRestartDeployment()
  const scale = useScaleDeployment()

  if (isLoading) return (
    <div className="space-y-6">
      <Skeleton className="h-8 w-64 bg-slate-800" />
      <Skeleton className="h-48 w-full bg-slate-800" />
    </div>
  )

  if (!dep) return (
    <div className="text-center py-16 text-slate-400">
      Deployment not found.
      <Button variant="link" onClick={() => router.push("/platform")}>Back to Platform</Button>
    </div>
  )

  const isRunning = dep.status === "running"
  const cpuMetrics = metrics?.filter(m => m.name === "cpu_pct") ?? []
  const memMetrics = metrics?.filter(m => m.name === "memory_mb") ?? []
  const avgCpu = cpuMetrics.length ? cpuMetrics.reduce((s, m) => s + m.value, 0) / cpuMetrics.length : null
  const avgMem = memMetrics.length ? memMetrics.reduce((s, m) => s + m.value, 0) / memMetrics.length : null

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div>
        <Button variant="ghost" size="sm" onClick={() => router.push("/platform")} className="text-slate-400 -ml-2 mb-3">
          <ArrowLeft className="h-4 w-4 mr-1" /> Platform
        </Button>
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-violet-500/10 border border-violet-500/20 shrink-0">
              <Server className="h-6 w-6 text-violet-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">{dep.name}</h1>
              <div className="flex items-center gap-2 mt-1">
                <span className={cn(
                  "text-xs font-medium rounded-full px-2.5 py-0.5",
                  dep.status === "running" ? "bg-green-500/15 text-green-400" :
                  dep.status === "failed" ? "bg-red-500/15 text-red-400" :
                  dep.status === "building" ? "bg-blue-500/15 text-blue-400" :
                  "bg-slate-700 text-slate-400"
                )}>
                  {dep.status}
                </span>
                {dep.framework && <span className="text-xs text-slate-500">{dep.framework}</span>}
                {dep.publicUrl && (
                  <a href={dep.publicUrl} target="_blank" rel="noopener noreferrer"
                    className="flex items-center gap-1 text-xs text-violet-400 hover:text-violet-300">
                    <ExternalLink className="h-3.5 w-3.5" />
                    {dep.publicUrl}
                  </a>
                )}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {isRunning && (
              <Button size="sm" variant="outline" className="border-slate-700 text-slate-400 gap-1.5"
                onClick={() => { stop.mutate(id); toast.success("Stopping...") }}>
                {stop.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Square className="h-3.5 w-3.5" />}
                Stop
              </Button>
            )}
            {dep.status === "stopped" && (
              <Button size="sm" variant="outline" className="border-slate-700 text-slate-400 gap-1.5"
                onClick={() => { restart.mutate(id); toast.success("Restarting...") }}>
                <RefreshCw className="h-3.5 w-3.5" /> Restart
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-700/50 gap-0">
        {([
          { id: "overview", label: "Overview", icon: Activity },
          { id: "logs", label: "Logs", icon: FileText },
          { id: "metrics", label: "Metrics", icon: Activity },
          { id: "events", label: "Events", icon: Bell },
          { id: "settings", label: "Settings", icon: Settings },
        ] as { id: Tab; label: string; icon: typeof Activity }[]).map(({ id: tid, label, icon: Icon }) => (
          <button key={tid} onClick={() => setTab(tid)}
            className={cn(
              "flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium transition-colors border-b-2",
              tab === tid ? "text-violet-300 border-violet-500" : "text-slate-400 border-transparent hover:text-slate-200 hover:border-slate-600"
            )}>
            <Icon className="h-3.5 w-3.5" />{label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {tab === "overview" && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Replicas", value: `${dep.replicasReady}/${dep.replicasDesired}`, sub: "ready/desired" },
            { label: "CPU", value: avgCpu !== null ? `${avgCpu.toFixed(1)}%` : "—", sub: `${dep.cpuRequest} vCPU requested` },
            { label: "Memory", value: avgMem !== null ? `${avgMem.toFixed(0)}MB` : "—", sub: `${dep.memoryRequestMb}MB requested` },
            { label: "Port", value: dep.port ? String(dep.port) : "—", sub: "host port" },
          ].map(({ label, value, sub }) => (
            <div key={label} className="rounded-xl border border-slate-700 bg-slate-800/40 p-4">
              <p className="text-xs text-slate-500 mb-1">{label}</p>
              <p className="text-2xl font-bold text-white">{value}</p>
              <p className="text-[10px] text-slate-600 mt-0.5">{sub}</p>
            </div>
          ))}

          {dep.errorMessage && (
            <div className="sm:col-span-2 lg:col-span-4 rounded-xl border border-red-500/30 bg-red-500/10 p-4 flex items-start gap-3">
              <XCircle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-medium text-red-300">Error</p>
                <p className="text-xs text-red-400 mt-0.5">{dep.errorMessage}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "logs" && (
        <div className="rounded-xl border border-slate-700 bg-slate-950 overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b border-slate-800">
            <span className="text-sm font-medium text-white">Container Logs</span>
            <span className="text-xs text-slate-500">{logs?.length ?? 0} lines</span>
          </div>
          <div className="p-4 font-mono text-xs text-slate-400 max-h-[60vh] overflow-y-auto space-y-0.5">
            {!logs?.length ? (
              <p className="text-slate-600">No logs available</p>
            ) : logs.map((line, i) => (
              <div key={i} className={cn(
                "leading-5",
                line.includes("ERROR") || line.includes("[SIM]") ? "text-amber-400" :
                line.includes("INFO") ? "text-slate-300" :
                line.includes("WARN") ? "text-yellow-400" :
                "text-slate-500"
              )}>{line}</div>
            ))}
          </div>
        </div>
      )}

      {tab === "metrics" && (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-slate-700 bg-slate-800/40 p-4">
              <p className="text-sm font-medium text-white mb-3">CPU Usage</p>
              {cpuMetrics.length === 0 ? (
                <p className="text-xs text-slate-600">No metrics yet</p>
              ) : (
                <div className="space-y-1">
                  {cpuMetrics.slice(-10).map((m, i) => (
                    <div key={i} className="flex items-center gap-2 text-xs">
                      <div className="h-1.5 flex-1 bg-slate-700 rounded-full">
                        <div className={cn("h-1.5 rounded-full", m.value > 80 ? "bg-red-500" : m.value > 50 ? "bg-amber-500" : "bg-green-500")}
                          style={{ width: `${Math.min(m.value, 100)}%` }} />
                      </div>
                      <span className="text-slate-400 w-12 text-right">{m.value.toFixed(1)}%</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="rounded-xl border border-slate-700 bg-slate-800/40 p-4">
              <p className="text-sm font-medium text-white mb-3">Memory Usage</p>
              {memMetrics.length === 0 ? (
                <p className="text-xs text-slate-600">No metrics yet</p>
              ) : (
                <div className="space-y-1">
                  {memMetrics.slice(-10).map((m, i) => (
                    <div key={i} className="flex items-center gap-2 text-xs">
                      <div className="h-1.5 flex-1 bg-slate-700 rounded-full">
                        <div className="h-1.5 rounded-full bg-blue-500"
                          style={{ width: `${Math.min((m.value / dep.memoryRequestMb) * 50, 100)}%` }} />
                      </div>
                      <span className="text-slate-400 w-16 text-right">{m.value.toFixed(0)}MB</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "events" && (
        <div className="space-y-2">
          {!events?.length ? (
            <p className="text-sm text-slate-600 text-center py-8">No events</p>
          ) : events.map((ev, i) => (
            <div key={i} className={cn(
              "flex items-start gap-3 rounded-lg border px-4 py-3",
              ev.severity === "error" ? "border-red-500/30 bg-red-500/5" :
              ev.severity === "warning" ? "border-amber-500/30 bg-amber-500/5" :
              "border-slate-700 bg-slate-800/30"
            )}>
              {ev.severity === "error" ? <XCircle className="h-4 w-4 text-red-400 shrink-0 mt-0.5" /> :
               ev.severity === "warning" ? <Bell className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" /> :
               <CheckCircle className="h-4 w-4 text-green-400 shrink-0 mt-0.5" />}
              <div className="flex-1 min-w-0">
                <p className="text-sm text-slate-200">{ev.message}</p>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className="text-[10px] text-slate-600">{new Date(ev.at).toLocaleString()}</span>
                  <span className="text-[10px] text-slate-600 bg-slate-700 rounded px-1">{ev.type}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === "settings" && (
        <div className="max-w-lg space-y-6">
          <div className="rounded-xl border border-slate-700 bg-slate-800/40 p-5">
            <h3 className="text-sm font-semibold text-white mb-4">Scaling</h3>
            <div className="space-y-3">
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-400">Desired replicas</span>
                <div className="flex items-center gap-2">
                  <button onClick={() => scale.mutate({ id, replicas: Math.max(0, dep.replicasDesired - 1) })}
                    className="w-7 h-7 flex items-center justify-center rounded border border-slate-700 text-slate-400 hover:bg-slate-700">−</button>
                  <span className="text-white w-4 text-center">{dep.replicasDesired}</span>
                  <button onClick={() => scale.mutate({ id, replicas: dep.replicasDesired + 1 })}
                    className="w-7 h-7 flex items-center justify-center rounded border border-slate-700 text-slate-400 hover:bg-slate-700">+</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
