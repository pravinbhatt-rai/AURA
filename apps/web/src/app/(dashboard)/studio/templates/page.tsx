"use client"
import { useActiveProject } from "@/hooks/use-active-project";

import { useState } from "react"
import { useRouter } from "next/navigation"
import { LayoutTemplate, Search, Loader2, Workflow } from "lucide-react"
import { useMutation } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { studioService } from "@/services/studio.service"
import { useTemplates } from "@/features/studio/hooks/use-studio-library"
import { toast } from "sonner"

const CATEGORIES = ["All", "Research", "Data Analysis", "Automation", "Customer Service", "Code", "Finance"]

export default function TemplatesPage() {
  const router = useRouter()
  const [category, setCategory] = useState<string | undefined>(undefined)
  const [search, setSearch] = useState("")
  const { data: templates, isLoading } = useTemplates(category)

  const { projectId } = useActiveProject()

  const useMut = useMutation({
    mutationFn: (templateId: string) => studioService.useTemplate(templateId, projectId),
    onSuccess: (wf) => {
      toast.success("Workflow created from template")
      router.push(`/studio/${wf.id}`)
    },
    onError: () => toast.error("Failed to use template"),
  })

  const filtered = (templates ?? []).filter(t =>
    !search || t.name.toLowerCase().includes(search.toLowerCase()) ||
    (t.description ?? "").toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center gap-3">
        <LayoutTemplate className="h-6 w-6 text-violet-400" />
        <div>
          <h1 className="text-2xl font-bold text-white">Workflow Templates</h1>
          <p className="text-sm text-slate-400">Start from a pre-built workflow and customize</p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="Search templates…"
            className="pl-9 bg-slate-800/50 border-slate-700 text-white placeholder-slate-500" />
        </div>
        <div className="flex gap-2 flex-wrap">
          {CATEGORIES.map(cat => (
            <button key={cat}
              onClick={() => setCategory(cat === "All" ? undefined : cat)}
              className={`rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                (cat === "All" && !category) || category === cat
                  ? "bg-violet-600 text-white"
                  : "bg-slate-800 text-slate-400 hover:bg-slate-700"
              }`}>
              {cat}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1,2,3,4,5,6].map(i => <Skeleton key={i} className="h-48 bg-slate-800" />)}
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center gap-3">
          <LayoutTemplate className="h-12 w-12 text-slate-600" />
          <div>
            <p className="font-medium text-slate-300">No templates found</p>
            <p className="text-sm text-slate-500 mt-0.5">Try a different category or search term</p>
          </div>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map(t => (
            <div key={t.id}
              className="rounded-xl border border-slate-700 bg-slate-800/40 p-5 flex flex-col gap-4 hover:border-slate-600 transition-all">
              {/* Icon + tag */}
              <div className="flex items-start justify-between">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-500/10 border border-violet-500/20">
                  <Workflow className="h-5 w-5 text-violet-400" />
                </div>
                {t.isFeatured && (
                  <span className="text-[10px] bg-amber-500/20 text-amber-400 border border-amber-500/30 rounded-full px-2 py-0.5 font-medium">
                    Featured
                  </span>
                )}
              </div>

              <div className="flex-1">
                <p className="font-semibold text-white">{t.name}</p>
                {t.description && (
                  <p className="text-xs text-slate-400 mt-1 line-clamp-3">{t.description}</p>
                )}
                <div className="flex items-center gap-3 mt-3 text-[10px] text-slate-500">
                  <span>{t.nodeCount} nodes</span>
                  <span>Used {t.useCount}×</span>
                  {t.category && <span className="bg-slate-700 rounded px-1.5 py-0.5">{t.category}</span>}
                </div>
              </div>

              <Button
                size="sm"
                onClick={() => useMut.mutate(t.id)}
                disabled={useMut.isPending}
                className="w-full bg-violet-600 hover:bg-violet-500 gap-2"
              >
                {useMut.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                Use Template
              </Button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
