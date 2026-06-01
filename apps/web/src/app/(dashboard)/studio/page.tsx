"use client"
import { useActiveProject } from "@/hooks/use-active-project";

import { useState } from "react"
import { useRouter } from "next/navigation"
import { Plus, Workflow, Play, Clock, Sparkles, Search, LayoutTemplate, Loader2 } from "lucide-react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"
import { studioService } from "@/services/studio.service"
import { useWorkflows, useTemplates } from "@/features/studio/hooks/use-studio-library"
import type { Workflow as WorkflowType } from "@/types/studio"

function WorkflowCard({ wf, onClick }: { wf: WorkflowType; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className={cn(
        "relative flex flex-col items-start gap-3 rounded-xl border p-5 text-left",
        "border-slate-700 bg-slate-800/40 hover:bg-slate-800 hover:border-slate-600",
        "transition-all group",
      )}
    >
      {/* Status dot */}
      <div className={cn(
        "absolute top-3 right-3 h-2 w-2 rounded-full",
        wf.status === "published" ? "bg-green-500" :
        wf.status === "draft" ? "bg-slate-600" : "bg-amber-500"
      )} />

      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-500/10 border border-violet-500/20">
        <Workflow className="h-5 w-5 text-violet-400" />
      </div>

      <div className="min-w-0 w-full">
        <p className="font-semibold text-white truncate">{wf.name}</p>
        {wf.description && (
          <p className="text-xs text-slate-400 mt-0.5 line-clamp-2">{wf.description}</p>
        )}
      </div>

      <div className="flex items-center gap-3 text-xs text-slate-500 w-full">
        <span className="flex items-center gap-1">
          <Workflow className="h-3 w-3" />{wf.nodeCount} nodes
        </span>
        <span className="flex items-center gap-1">
          <Play className="h-3 w-3" />{wf.runCount} runs
        </span>
        {wf.lastRunAt && (
          <span className="flex items-center gap-1 ml-auto">
            <Clock className="h-3 w-3" />{new Date(wf.lastRunAt).toLocaleDateString()}
          </span>
        )}
      </div>

      {wf.tags && wf.tags.length > 0 && (
        <div className="flex gap-1 flex-wrap">
          {wf.tags.slice(0, 3).map(t => (
            <span key={t} className="text-[10px] bg-slate-700 text-slate-400 rounded px-1.5 py-0.5">{t}</span>
          ))}
        </div>
      )}
    </button>
  )
}

export default function StudioHomePage() {
  const router = useRouter()
  // const { user } = useAuthStore()
  const queryClient = useQueryClient()

  // Use first project for now — in production, user selects project
  const { projectId } = useActiveProject()

  const { data: workflows, isLoading } = useWorkflows(projectId)
  const { data: templates } = useTemplates()
  const [search, setSearch] = useState("")
  const [showNewDialog, setShowNewDialog] = useState(false)
  const [newName, setNewName] = useState("")

  const createMutation = useMutation({
    mutationFn: (name: string) => studioService.createWorkflow({ projectId, name }),
    onSuccess: (wf) => {
      queryClient.invalidateQueries({ queryKey: ["studio", "workflows", projectId] })
      router.push(`/studio/${wf.id}`)
    },
  })

  const filtered = (workflows ?? []).filter(wf =>
    !search || wf.name.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Sparkles className="h-6 w-6 text-violet-400" />
            Agent Studio
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Build, connect, and deploy multi-agent workflows visually
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => router.push("/studio/templates")}
            className="border-slate-700 text-slate-400 hover:text-white gap-2">
            <LayoutTemplate className="h-4 w-4" /> Templates
          </Button>
          <Button size="sm" onClick={() => setShowNewDialog(true)}
            className="bg-violet-600 hover:bg-violet-500 gap-2">
            <Plus className="h-4 w-4" /> New Workflow
          </Button>
        </div>
      </div>

      {/* Create dialog */}
      {showNewDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl space-y-4">
            <h2 className="text-lg font-semibold text-white">New Workflow</h2>
            <Input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Workflow name…"
              className="bg-slate-800 border-slate-700 text-white"
              autoFocus
              onKeyDown={(e) => e.key === "Enter" && newName.trim() && createMutation.mutate(newName.trim())}
            />
            <div className="flex gap-2 justify-end">
              <Button variant="outline" size="sm" onClick={() => setShowNewDialog(false)}
                className="border-slate-700 text-slate-400">
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={() => newName.trim() && createMutation.mutate(newName.trim())}
                disabled={!newName.trim() || createMutation.isPending}
                className="bg-violet-600 hover:bg-violet-500 gap-2"
              >
                {createMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                Create
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Search */}
      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search workflows…"
          className="pl-9 bg-slate-800/50 border-slate-700 text-white placeholder-slate-500"
        />
      </div>

      {/* Workflows grid */}
      <div>
        <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider mb-4">
          Your Workflows {filtered.length > 0 && `(${filtered.length})`}
        </h2>
        {isLoading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {[1,2,3,4].map(i => <Skeleton key={i} className="h-40 bg-slate-800" />)}
          </div>
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-700 py-16 text-center gap-3">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-800">
              <Workflow className="h-7 w-7 text-slate-500" />
            </div>
            <div>
              <p className="font-medium text-slate-300">No workflows yet</p>
              <p className="text-sm text-slate-500 mt-0.5">Create your first workflow or start from a template</p>
            </div>
            <Button size="sm" onClick={() => setShowNewDialog(true)} className="bg-violet-600 hover:bg-violet-500 gap-2 mt-2">
              <Plus className="h-4 w-4" /> Create Workflow
            </Button>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {filtered.map(wf => (
              <WorkflowCard key={wf.id} wf={wf} onClick={() => router.push(`/studio/${wf.id}`)} />
            ))}
          </div>
        )}
      </div>

      {/* Featured templates */}
      {templates && templates.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">Templates</h2>
            <button onClick={() => router.push("/studio/templates")} className="text-xs text-violet-400 hover:text-violet-300">
              View all →
            </button>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {templates.slice(0, 3).map(t => (
              <button
                key={t.id}
                onClick={() => router.push(`/studio/templates`)}
                className="flex items-start gap-3 rounded-xl border border-slate-700 bg-slate-800/40 p-4 hover:bg-slate-800 transition-all text-left"
              >
                <LayoutTemplate className="h-5 w-5 text-violet-400 shrink-0 mt-0.5" />
                <div>
                  <p className="font-medium text-white text-sm">{t.name}</p>
                  <p className="text-xs text-slate-400 mt-0.5 line-clamp-2">{t.description}</p>
                  <p className="text-[10px] text-slate-600 mt-1">{t.nodeCount} nodes · used {t.useCount}×</p>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
