"use client";

import { useEffect, useRef, useState } from "react";
import { FolderOpen, ChevronDown, Check, Plus, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { useProjectStore } from "@/store/project.store";
import { useProjects } from "@/hooks/use-projects";

export function ProjectSelector({ className }: { className?: string }) {
  const router = useRouter();
  const { activeProjectId, activeProjectName, setActiveProject } = useProjectStore();
  const { projects, isLoading } = useProjects({ limit: 50 } as Parameters<typeof useProjects>[0]);
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  // Auto-select first project on mount
  useEffect(() => {
    if (!activeProjectId && projects.length > 0 && projects[0]) {
      setActiveProject(projects[0].id, projects[0].name);
    }
  }, [activeProjectId, projects, setActiveProject]);

  // Close on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const displayName = activeProjectName || (projects.find((p) => p.id === activeProjectId)?.name) || "Select project";

  if (isLoading) {
    return (
      <div className={cn("flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-800/60 border border-slate-700 text-sm text-slate-400", className)}>
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        <span className="truncate max-w-[140px]">Loading...</span>
      </div>
    );
  }

  return (
    <div ref={ref} className={cn("relative", className)}>
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-800/60 border border-slate-700 hover:border-slate-600 hover:bg-slate-800 text-sm text-slate-200 transition-colors max-w-[220px]"
      >
        <FolderOpen className="h-3.5 w-3.5 text-violet-400 shrink-0" />
        <span className="truncate flex-1 text-left">{displayName}</span>
        <ChevronDown className={cn("h-3 w-3 text-slate-500 shrink-0 transition-transform", open && "rotate-180")} />
      </button>

      {open && (
        <div className="absolute top-full left-0 mt-1 w-64 rounded-xl border border-slate-700 bg-slate-900 shadow-2xl z-50 overflow-hidden">
          {projects.length === 0 ? (
            <div className="p-4 text-center">
              <p className="text-xs text-slate-500 mb-3">No projects yet</p>
              <button
                onClick={() => { router.push("/projects"); setOpen(false); }}
                className="flex items-center gap-1.5 text-xs text-violet-400 hover:text-violet-300 mx-auto"
              >
                <Plus className="h-3.5 w-3.5" /> Create your first project
              </button>
            </div>
          ) : (
            <>
              <div className="max-h-56 overflow-y-auto">
                {projects.map((p) => (
                  <button
                    key={p.id}
                    onClick={() => { setActiveProject(p.id, p.name); setOpen(false); }}
                    className="flex w-full items-center gap-2.5 px-3 py-2.5 hover:bg-slate-800 transition-colors"
                  >
                    <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-violet-500/10 border border-violet-500/20">
                      <FolderOpen className="h-3.5 w-3.5 text-violet-400" />
                    </div>
                    <div className="flex-1 min-w-0 text-left">
                      <p className="text-sm text-slate-200 truncate">{p.name}</p>
                      <p className="text-[10px] text-slate-500 truncate">{p.status}</p>
                    </div>
                    {p.id === activeProjectId && (
                      <Check className="h-3.5 w-3.5 text-violet-400 shrink-0" />
                    )}
                  </button>
                ))}
              </div>
              <div className="border-t border-slate-700/60 p-2">
                <button
                  onClick={() => { router.push("/projects"); setOpen(false); }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs text-slate-400 hover:bg-slate-800 hover:text-slate-200 transition-colors"
                >
                  <Plus className="h-3.5 w-3.5" /> New project
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
