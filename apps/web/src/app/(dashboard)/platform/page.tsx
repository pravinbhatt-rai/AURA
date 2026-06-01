"use client"
import { useActiveProject } from "@/hooks/use-active-project";

import { useState, useRef } from "react"
import { useRouter } from "next/navigation"
import { Rocket, Plus, Activity, Server, CheckCircle, XCircle, Loader2, Search, ExternalLink, Square, RefreshCw, Lock } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"
import { useDeployments, useStopDeployment, useRestartDeployment } from "@/features/platform/hooks/use-platform"
import { platformService } from "@/services/platform.service"
import { toast } from "sonner"
import type { Deployment, DeployStatus, DeployStreamEvent } from "@/types/platform"

const STATUS_STYLES: Record<string, { dot: string; badge: string }> = {
  running:      { dot: "bg-green-500", badge: "bg-green-500/15 text-green-400" },
  building:     { dot: "bg-blue-500 animate-pulse", badge: "bg-blue-500/15 text-blue-400" },
  provisioning: { dot: "bg-violet-500 animate-pulse", badge: "bg-violet-500/15 text-violet-400" },
  stopped:      { dot: "bg-slate-500", badge: "bg-slate-700 text-slate-400" },
  failed:       { dot: "bg-red-500", badge: "bg-red-500/15 text-red-400" },
  pending:      { dot: "bg-amber-500 animate-pulse", badge: "bg-amber-500/15 text-amber-400" },
}

function StatusDot({ status }: { status: DeployStatus }) {
  const s = STATUS_STYLES[status] ?? { dot: "bg-slate-500", badge: "" }
  return <span className={cn("h-2 w-2 rounded-full inline-block shrink-0", s.dot)} />
}

function DeploymentCard({ dep }: { dep: Deployment }) {
  const router = useRouter()
  const stop = useStopDeployment()
  const restart = useRestartDeployment()
  const s = STATUS_STYLES[dep.status] ?? { dot: "bg-slate-500", badge: "bg-slate-700 text-slate-400" }

  return (
    <div className="rounded-xl border border-slate-700 bg-slate-800/40 hover:bg-slate-800/60 transition-all">
      <div className="flex items-start justify-between p-4 pb-3">
        <div className="flex items-start gap-3 min-w-0">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-500/10 border border-violet-500/20 mt-0.5">
            <Server className="h-5 w-5 text-violet-400" />
          </div>
          <div className="min-w-0">
            <button
              onClick={() => router.push(`/platform/${dep.id}`)}
              className="font-semibold text-white hover:text-violet-300 transition-colors truncate block max-w-[200px]"
            >
              {dep.name}
            </button>
            <div className="flex items-center gap-2 mt-0.5">
              <StatusDot status={dep.status} />
              <span className={cn("text-xs rounded-full px-2 py-0.5 font-medium", s.badge)}>
                {dep.status}
              </span>
              {dep.framework && (
                <span className="text-[10px] bg-slate-700 text-slate-400 rounded px-1.5 py-0.5">{dep.framework}</span>
              )}
            </div>
          </div>
        </div>
        {dep.publicUrl && dep.status === "running" && (
          <a href={dep.publicUrl} target="_blank" rel="noopener noreferrer"
            className="flex items-center gap-1 text-xs text-violet-400 hover:text-violet-300 shrink-0">
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        )}
      </div>

      <div className="px-4 pb-3 space-y-2">
        {dep.publicUrl && (
          <p className="text-[10px] text-slate-500 font-mono truncate">{dep.publicUrl}</p>
        )}
        <div className="flex items-center gap-4 text-[10px] text-slate-500">
          <span>{dep.cpuRequest} vCPU</span>
          <span>{dep.memoryRequestMb}MB</span>
          <span>{dep.replicasReady}/{dep.replicasDesired} replicas</span>
        </div>
        {dep.errorMessage && (
          <p className="text-[10px] text-red-400 truncate">{dep.errorMessage}</p>
        )}
      </div>

      <div className="flex items-center gap-1 px-3 py-2 border-t border-slate-700/50">
        <button
          onClick={() => router.push(`/platform/${dep.id}`)}
          className="flex-1 text-xs text-slate-400 hover:text-slate-200 text-center py-1 rounded hover:bg-slate-700/50 transition-colors"
        >
          Details
        </button>
        {dep.status === "running" && (
          <button
            onClick={() => { stop.mutate(dep.id); toast.success("Stopping...") }}
            className="px-2 py-1 rounded hover:bg-slate-700/50 transition-colors"
            title="Stop"
          >
            <Square className="h-3.5 w-3.5 text-slate-400" />
          </button>
        )}
        {dep.status === "stopped" && (
          <button
            onClick={() => { restart.mutate(dep.id); toast.success("Restarting...") }}
            className="px-2 py-1 rounded hover:bg-slate-700/50 transition-colors"
            title="Restart"
          >
            <RefreshCw className="h-3.5 w-3.5 text-slate-400" />
          </button>
        )}
      </div>
    </div>
  )
}

function DeployWizard({ projectId, onDone }: { projectId: string; onDone: () => void }) {
  const [name, setName] = useState("")
  const [sourceType, setSourceType] = useState<"github" | "local">("github")
  const [githubUrl, setGithubUrl] = useState("")
  const [repoPath, setRepoPath] = useState("")
  const [framework, setFramework] = useState("")
  const [logs, setLogs] = useState<string[]>([])
  const [isDeploying, setIsDeploying] = useState(false)
  const [deployed, setDeployed] = useState<DeployStreamEvent | null>(null)
  const logsEndRef = useRef<HTMLDivElement>(null)

  // Auto-derive name from GitHub URL
  const handleGithubUrlChange = (url: string) => {
    setGithubUrl(url)
    if (!name && url) {
      const repoName = url.split("/").pop()?.replace(/\.git$/, "") ?? ""
      if (repoName) setName(repoName)
    }
  }

  const canDeploy = name.trim() && (sourceType === "github" ? githubUrl.trim() : repoPath.trim())

  const handleDeploy = async () => {
    if (!canDeploy) return
    setIsDeploying(true)
    setLogs([])

    try {
      for await (const event of platformService.deploy({
        projectId,
        name: name.trim(),
        githubUrl: sourceType === "github" ? githubUrl.trim() : undefined,
        repoPath: sourceType === "local" ? repoPath.trim() : undefined,
        framework: framework || undefined,
      })) {
        if (event.type === "log") {
          setLogs(prev => [...prev, event.line ?? ""])
          logsEndRef.current?.scrollIntoView({ behavior: "smooth" })
        } else if (event.type === "status") {
          setLogs(prev => [...prev, `▸ ${event.message}`])
        } else if (event.type === "deployed") {
          setDeployed(event)
          setLogs(prev => [...prev, `✓ ${event.message}`])
          toast.success("Agent deployed!")
        } else if (event.type === "error") {
          setLogs(prev => [...prev, `✗ Error: ${event.message}`])
          toast.error(event.message ?? "Deployment failed")
        }
      }
    } catch {
      toast.error("Deployment failed")
    } finally {
      setIsDeploying(false)
    }
  }

  if (deployed) {
    return (
      <div className="p-6 space-y-4 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-green-500/10 border border-green-500/20 mx-auto">
          <CheckCircle className="h-7 w-7 text-green-400" />
        </div>
        <div>
          <p className="text-lg font-semibold text-white">Agent Deployed!</p>
          <p className="text-sm text-slate-400 mt-1">{deployed.simulated ? "Running in simulation mode (Docker not available)" : "Running in Docker"}</p>
        </div>
        {deployed.url && (
          <div className="rounded-lg bg-slate-800 border border-slate-700 px-4 py-3">
            <p className="text-xs text-slate-500 mb-1">Endpoint</p>
            <a href={deployed.url} target="_blank" rel="noopener noreferrer"
              className="text-violet-400 hover:text-violet-300 font-mono text-sm break-all">
              {deployed.url}
            </a>
          </div>
        )}
        <div className="flex gap-2 justify-center">
          <Button size="sm" variant="outline" className="border-slate-700 text-slate-400" onClick={onDone}>
            Close
          </Button>
          <Button size="sm" className="bg-violet-600 hover:bg-violet-500" onClick={onDone}>
            View Dashboard
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="p-6 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">Deploy Agent</h2>
        {/* Source type toggle */}
        <div className="flex rounded-lg bg-slate-800 border border-slate-700 p-0.5 text-xs">
          <button
            onClick={() => setSourceType("github")}
            className={cn("flex items-center gap-1.5 px-3 py-1.5 rounded-md transition-all",
              sourceType === "github" ? "bg-violet-600 text-white" : "text-slate-400 hover:text-slate-200")}
            disabled={isDeploying}
          >
            <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 2A10 10 0 0 0 2 12c0 4.42 2.87 8.17 6.84 9.5.5.08.66-.23.66-.5v-1.69c-2.77.6-3.36-1.34-3.36-1.34-.46-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.87 1.52 2.34 1.07 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.92 0-1.11.38-2 1.03-2.71-.1-.25-.45-1.29.1-2.64 0 0 .84-.27 2.75 1.02.79-.22 1.65-.33 2.5-.33.85 0 1.71.11 2.5.33 1.91-1.29 2.75-1.02 2.75-1.02.55 1.35.2 2.39.1 2.64.65.71 1.03 1.6 1.03 2.71 0 3.82-2.34 4.66-4.57 4.91.36.31.69.92.69 1.85V21c0 .27.16.59.67.5C19.14 20.16 22 16.42 22 12A10 10 0 0 0 12 2Z"/>
            </svg>
            GitHub
          </button>
          <button
            onClick={() => setSourceType("local")}
            className={cn("flex items-center gap-1.5 px-3 py-1.5 rounded-md transition-all",
              sourceType === "local" ? "bg-violet-600 text-white" : "text-slate-400 hover:text-slate-200")}
            disabled={isDeploying}
          >
            <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M3 3h18v14H3zM12 17v4M8 21h8"/>
            </svg>
            Local Path
          </button>
        </div>
      </div>

      <div className="space-y-3">
        {/* Source input */}
        {sourceType === "github" ? (
          <div className="space-y-1.5">
            <Label className="text-xs text-slate-400">GitHub Repository URL *</Label>
            <Input value={githubUrl} onChange={e => handleGithubUrlChange(e.target.value)}
              placeholder="https://github.com/user/my-agent-repo"
              className="bg-slate-800 border-slate-700 text-white font-mono text-sm" disabled={isDeploying} />
            <p className="text-[10px] text-slate-500">Aura will clone the repository automatically</p>
          </div>
        ) : (
          <div className="space-y-1.5">
            <Label className="text-xs text-slate-400">Local Repository Path *</Label>
            <Input value={repoPath} onChange={e => setRepoPath(e.target.value)}
              placeholder="/Users/you/my-agent-repo"
              className="bg-slate-800 border-slate-700 text-white font-mono text-sm" disabled={isDeploying} />
            <p className="text-[10px] text-slate-500">Absolute path to the local repository directory</p>
          </div>
        )}

        <div className="space-y-1.5">
          <Label className="text-xs text-slate-400">Agent Name *</Label>
          <Input value={name} onChange={e => setName(e.target.value)} placeholder="my-research-agent"
            className="bg-slate-800 border-slate-700 text-white" disabled={isDeploying} />
          <p className="text-[10px] text-slate-500">Used as the deployment name and endpoint slug</p>
        </div>

        <div className="space-y-1.5">
          <Label className="text-xs text-slate-400">Framework</Label>
          <select value={framework} onChange={e => setFramework(e.target.value)}
            className="w-full bg-slate-800 border border-slate-700 rounded-md px-3 py-2 text-sm text-white"
            disabled={isDeploying}>
            <option value="">Auto-detect from code</option>
            <option value="langgraph">LangGraph</option>
            <option value="crewai">CrewAI</option>
            <option value="pydantic_ai">PydanticAI</option>
            <option value="openai_agents">OpenAI Agents SDK</option>
            <option value="fastapi">FastAPI Agent</option>
            <option value="custom">Custom Python</option>
          </select>
        </div>
      </div>

      {logs.length > 0 && (
        <div className="rounded-lg bg-slate-950 border border-slate-800 p-3 max-h-48 overflow-y-auto font-mono text-xs">
          {logs.map((line, i) => (
            <div key={i} className={cn("leading-5",
              line.startsWith("✓") ? "text-green-400" :
              line.startsWith("✗") ? "text-red-400" :
              line.startsWith("▸") ? "text-violet-400" :
              "text-slate-400"
            )}>
              {line}
            </div>
          ))}
          <div ref={logsEndRef} />
        </div>
      )}

      <div className="flex gap-2 justify-end">
        <Button size="sm" variant="outline" className="border-slate-700 text-slate-400" onClick={onDone} disabled={isDeploying}>
          Cancel
        </Button>
        <Button size="sm" onClick={handleDeploy}
          disabled={!name.trim() || !repoPath.trim() || isDeploying}
          className="bg-violet-600 hover:bg-violet-500 gap-2">
          {isDeploying ? <Loader2 className="h-4 w-4 animate-spin" /> : <Rocket className="h-4 w-4" />}
          {isDeploying ? "Deploying..." : "Deploy"}
        </Button>
      </div>
    </div>
  )
}

export default function PlatformPage() {
  const { projectId } = useActiveProject()
  const [showDeploy, setShowDeploy] = useState(false)
  const [search, setSearch] = useState("")
  const { data: deployments, isLoading } = useDeployments(projectId)

  const filtered = (deployments ?? []).filter(d =>
    !search || d.name.toLowerCase().includes(search.toLowerCase())
  )
  const running = filtered.filter(d => d.status === "running").length
  const failed = filtered.filter(d => d.status === "failed").length

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Rocket className="h-6 w-6 text-violet-400" />
            Platform
          </h1>
          <p className="text-sm text-slate-400 mt-1">Deploy, scale, and monitor AI agents in production</p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" className="border-slate-700 text-slate-400 gap-2"
            onClick={() => window.location.href = "/platform/secrets"}>
            <Lock className="h-4 w-4" /> Secrets
          </Button>
          <Button size="sm" onClick={() => setShowDeploy(true)} className="bg-violet-600 hover:bg-violet-500 gap-2">
            <Plus className="h-4 w-4" /> Deploy Agent
          </Button>
        </div>
      </div>

      {/* Deploy wizard modal */}
      {showDeploy && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-slate-700 bg-slate-900 shadow-2xl">
            <DeployWizard projectId={projectId} onDone={() => { setShowDeploy(false) }} />
          </div>
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          { label: "Total", value: filtered.length, icon: Server, color: "text-violet-400" },
          { label: "Running", value: running, icon: Activity, color: "text-green-400" },
          { label: "Failed", value: failed, icon: XCircle, color: "text-red-400" },
          { label: "Stopped", value: filtered.filter(d => d.status === "stopped").length, icon: Square, color: "text-slate-400" },
        ].map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="rounded-xl border border-slate-700 bg-slate-800/40 p-4">
            <div className={cn("flex items-center gap-2 text-sm mb-1", color)}>
              <Icon className="h-4 w-4" />{label}
            </div>
            <p className="text-2xl font-bold text-white">{value}</p>
          </div>
        ))}
      </div>

      {/* Search */}
      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
        <Input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search deployments…"
          className="pl-9 bg-slate-800/50 border-slate-700 text-white placeholder-slate-500" />
      </div>

      {/* Deployments grid */}
      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {[1,2,3].map(i => <Skeleton key={i} className="h-44 bg-slate-800" />)}
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-700 py-16 text-center gap-3">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-800">
            <Rocket className="h-7 w-7 text-slate-500" />
          </div>
          <div>
            <p className="font-medium text-slate-300">No agents deployed yet</p>
            <p className="text-sm text-slate-500 mt-0.5">Deploy your first agent to get started</p>
          </div>
          <Button size="sm" onClick={() => setShowDeploy(true)} className="bg-violet-600 hover:bg-violet-500 gap-2 mt-2">
            <Plus className="h-4 w-4" /> Deploy Agent
          </Button>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {filtered.map(dep => <DeploymentCard key={dep.id} dep={dep} />)}
        </div>
      )}
    </div>
  )
}
