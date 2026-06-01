'use client'

import { useState, useEffect } from 'react'
import { ChevronDown, Plus, Brain, Building2, Users, User, Rocket } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useWorkspaces, useCreateWorkspace } from '@/hooks/use-memory'
import type { MemoryWorkspace } from '@/types/memory-ui'
import { cn } from '@/lib/utils'

const WORKSPACE_TYPE_LABELS: Record<string, { label: string; icon: React.ElementType }> = {
  clinic: { label: 'Clinic', icon: Building2 },
  startup: { label: 'Startup', icon: Rocket },
  team: { label: 'Team', icon: Users },
  personal: { label: 'Personal', icon: User },
}

interface WorkspaceSelectorProps {
  workspaceId: string
  onWorkspaceChange: (id: string) => void
  projectId: string
}

export function WorkspaceSelector({
  workspaceId,
  onWorkspaceChange,
  projectId,
}: WorkspaceSelectorProps) {
  const { data: workspaces = [], isLoading } = useWorkspaces(projectId)
  const { createWorkspaceAsync, isPending } = useCreateWorkspace()
  const [open, setOpen] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({
    name: '',
    slug: '',
    workspaceType: 'team',
    description: '',
  })

  const activeWorkspace = workspaces.find((w) => w.id === workspaceId)

  // Auto-select first workspace if none selected
  useEffect(() => {
    if (!workspaceId && workspaces.length > 0 && workspaces[0]) {
      onWorkspaceChange(workspaces[0].id)
    }
  }, [workspaces, workspaceId, onWorkspaceChange])

  async function handleCreate() {
    if (!form.name || !form.slug) return
    const ws = await createWorkspaceAsync({
      name: form.name,
      slug: form.slug,
      workspaceType: form.workspaceType,
      description: form.description || undefined,
      projectId: projectId || undefined,
    })
    onWorkspaceChange(ws.id)
    localStorage.setItem('aura-active-workspace-id', ws.id)
    setShowCreate(false)
    setForm({ name: '', slug: '', workspaceType: 'team', description: '' })
  }

  function handleSelect(ws: MemoryWorkspace) {
    onWorkspaceChange(ws.id)
    localStorage.setItem('aura-active-workspace-id', ws.id)
    setOpen(false)
  }

  function slugify(value: string) {
    return value
      .toLowerCase()
      .replace(/\s+/g, '-')
      .replace(/[^a-z0-9-]/g, '')
  }

  if (isLoading) {
    return <Skeleton className="h-9 w-52" />
  }

  const TypeIcon = activeWorkspace?.workspaceType
    ? (WORKSPACE_TYPE_LABELS[activeWorkspace.workspaceType]?.icon ?? Brain)
    : Brain

  return (
    <>
      <div className="relative">
        <button
          onClick={() => setOpen(!open)}
          className={cn(
            'flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-slate-700/80 hover:border-slate-600',
            open && 'border-violet-500/50 bg-slate-700/80',
          )}
        >
          <TypeIcon className="h-4 w-4 text-violet-400 shrink-0" />
          <span className="max-w-[160px] truncate">
            {activeWorkspace?.name ?? 'Select workspace'}
          </span>
          <ChevronDown
            className={cn(
              'h-3.5 w-3.5 text-slate-400 transition-transform shrink-0',
              open && 'rotate-180',
            )}
          />
        </button>

        {open && (
          <div className="absolute left-0 top-full z-50 mt-1 w-64 rounded-xl border border-slate-700 bg-slate-800 shadow-xl shadow-black/30">
            <div className="p-1">
              {workspaces.length === 0 ? (
                <p className="px-3 py-2 text-xs text-slate-400">No workspaces yet</p>
              ) : (
                workspaces.map((ws) => {
                  const Icon = ws.workspaceType
                    ? (WORKSPACE_TYPE_LABELS[ws.workspaceType]?.icon ?? Brain)
                    : Brain
                  const typeLabel = ws.workspaceType
                    ? (WORKSPACE_TYPE_LABELS[ws.workspaceType]?.label ?? ws.workspaceType)
                    : null
                  return (
                    <button
                      key={ws.id}
                      onClick={() => handleSelect(ws)}
                      className={cn(
                        'flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-slate-700',
                        ws.id === workspaceId && 'bg-violet-500/10 text-violet-300',
                      )}
                    >
                      <Icon className="h-4 w-4 shrink-0 text-slate-400" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-medium text-slate-200">{ws.name}</p>
                        <p className="text-xs text-slate-500">
                          {ws.totalMemoryObjects} objects
                        </p>
                      </div>
                      {typeLabel && (
                        <Badge
                          variant="outline"
                          className="shrink-0 border-slate-600 text-[10px] text-slate-400"
                        >
                          {typeLabel}
                        </Badge>
                      )}
                    </button>
                  )
                })
              )}
            </div>
            <div className="border-t border-slate-700 p-1">
              <button
                onClick={() => {
                  setOpen(false)
                  setShowCreate(true)
                }}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-violet-400 transition-colors hover:bg-violet-500/10"
              >
                <Plus className="h-4 w-4" />
                Create workspace
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Click-away to close dropdown */}
      {open && (
        <div
          className="fixed inset-0 z-40"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Create workspace dialog */}
      <Dialog open={showCreate} onOpenChange={setShowCreate}>
        <DialogContent className="border-slate-700 bg-slate-900 text-slate-100 sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-slate-100">Create workspace</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 pt-2">
            <div className="space-y-1.5">
              <Label className="text-slate-300">Name</Label>
              <Input
                value={form.name}
                onChange={(e) => {
                  setForm((f) => ({
                    ...f,
                    name: e.target.value,
                    slug: slugify(e.target.value),
                  }))
                }}
                placeholder="My workspace"
                className="border-slate-700 bg-slate-800 text-slate-100 placeholder:text-slate-500"
              />
            </div>
            <div className="space-y-1.5">
              <Label className="text-slate-300">Slug</Label>
              <Input
                value={form.slug}
                onChange={(e) =>
                  setForm((f) => ({ ...f, slug: slugify(e.target.value) }))
                }
                placeholder="my-workspace"
                className="border-slate-700 bg-slate-800 font-mono text-slate-100 placeholder:text-slate-500"
              />
            </div>
            <div className="space-y-1.5">
              <Label className="text-slate-300">Type</Label>
              <Select
                value={form.workspaceType}
                onValueChange={(v) => setForm((f) => ({ ...f, workspaceType: v }))}
              >
                <SelectTrigger className="border-slate-700 bg-slate-800 text-slate-200">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="border-slate-700 bg-slate-800">
                  {Object.entries(WORKSPACE_TYPE_LABELS).map(([value, { label }]) => (
                    <SelectItem
                      key={value}
                      value={value}
                      className="text-slate-200 focus:bg-slate-700"
                    >
                      {label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label className="text-slate-300">Description (optional)</Label>
              <Input
                value={form.description}
                onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                placeholder="What's this workspace for?"
                className="border-slate-700 bg-slate-800 text-slate-100 placeholder:text-slate-500"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button
                variant="ghost"
                onClick={() => setShowCreate(false)}
                className="text-slate-400 hover:text-slate-200"
              >
                Cancel
              </Button>
              <Button
                onClick={handleCreate}
                disabled={!form.name || !form.slug || isPending}
                className="bg-violet-600 text-white hover:bg-violet-500"
              >
                {isPending ? 'Creating…' : 'Create'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}
