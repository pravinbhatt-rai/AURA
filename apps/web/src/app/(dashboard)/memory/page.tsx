'use client'

import { useState, useEffect, useCallback } from 'react'
import {
  Brain,
  Search,
  Plus,
  BookOpen,
  CheckSquare,
  Target,
  Scale,
  FileText,
  Star,
  Clock,
  Bot,
  X,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { Progress } from '@/components/ui/progress'
import { Label } from '@/components/ui/label'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { WorkspaceSelector } from '@/features/memory/WorkspaceSelector'
import {
  useMemoryObjects,
  useTasks,
  useGoals,
  useDecisions,
  useCreateMemory,
  useArchiveMemory,
} from '@/hooks/use-memory'
import type { MemoryObjectType, MemoryObject } from '@/types/memory-ui'
import { useRouter } from 'next/navigation'
import { cn } from '@/lib/utils'

// ── Helpers ──────────────────────────────────────────────────────────────────

const TYPE_COLORS: Record<MemoryObjectType, string> = {
  knowledge: 'border-violet-500/50 bg-violet-500/10 text-violet-300',
  task: 'border-blue-500/50 bg-blue-500/10 text-blue-300',
  decision: 'border-amber-500/50 bg-amber-500/10 text-amber-300',
  goal: 'border-green-500/50 bg-green-500/10 text-green-300',
  document: 'border-slate-500/50 bg-slate-500/10 text-slate-300',
  conversation: 'border-pink-500/50 bg-pink-500/10 text-pink-300',
  artifact: 'border-cyan-500/50 bg-cyan-500/10 text-cyan-300',
  agent_observation: 'border-orange-500/50 bg-orange-500/10 text-orange-300',
  entity: 'border-teal-500/50 bg-teal-500/10 text-teal-300',
  fact: 'border-indigo-500/50 bg-indigo-500/10 text-indigo-300',
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

// ── MemoryObjectCard ──────────────────────────────────────────────────────────

function MemoryObjectCard({
  obj,
  onArchive,
}: {
  obj: MemoryObject
  onArchive: (id: string, workspaceId: string) => void
}) {
  const router = useRouter()
  const typeColor = TYPE_COLORS[obj.memoryType] ?? TYPE_COLORS.knowledge

  return (
    <div
      className="group relative cursor-pointer rounded-xl border border-slate-700 bg-slate-800/40 p-4 transition-colors hover:bg-slate-800/60"
      onClick={() => router.push(`/memory/${obj.id}?workspace_id=${obj.workspaceId}`)}
    >
      <div className="mb-2 flex items-start justify-between gap-2">
        <Badge
          variant="outline"
          className={cn('shrink-0 text-[11px] font-medium', typeColor)}
        >
          {obj.memoryType.replace('_', ' ')}
        </Badge>
        <button
          onClick={(e) => {
            e.stopPropagation()
            onArchive(obj.id, obj.workspaceId)
          }}
          className="hidden rounded p-1 text-slate-500 hover:bg-slate-700 hover:text-slate-300 group-hover:flex"
          title="Archive"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      <h3 className="mb-1 line-clamp-2 text-sm font-medium text-slate-100">
        {obj.title}
      </h3>

      {obj.summary && (
        <p className="mb-2 line-clamp-2 text-xs text-slate-400">{obj.summary}</p>
      )}

      {obj.tags && obj.tags.length > 0 && (
        <div className="mb-3 flex flex-wrap gap-1">
          {obj.tags.slice(0, 3).map((tag) => (
            <span
              key={tag}
              className="rounded-full bg-slate-700/60 px-2 py-0.5 text-[10px] text-slate-400"
            >
              {tag}
            </span>
          ))}
          {obj.tags.length > 3 && (
            <span className="rounded-full bg-slate-700/60 px-2 py-0.5 text-[10px] text-slate-400">
              +{obj.tags.length - 3}
            </span>
          )}
        </div>
      )}

      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>Confidence</span>
          <span>{Math.round(obj.confidence * 100)}%</span>
        </div>
        <Progress value={obj.confidence * 100} className="h-1 bg-slate-700" />
      </div>

      <div className="mt-3 flex items-center justify-between">
        <div className="flex items-center gap-1">
          {Array.from({ length: 5 }).map((_, i) => (
            <Star
              key={i}
              className={cn(
                'h-3 w-3',
                i < Math.round(obj.importance / 2)
                  ? 'fill-amber-400 text-amber-400'
                  : 'text-slate-600',
              )}
            />
          ))}
        </div>
        <div className="flex items-center gap-1.5 text-xs text-slate-500">
          {obj.createdByAgent && (
            <>
              <Bot className="h-3 w-3" />
              <span className="max-w-[80px] truncate">{obj.createdByAgent}</span>
            </>
          )}
          <Clock className="h-3 w-3 ml-1" />
          <span>{formatDate(obj.createdAt)}</span>
        </div>
      </div>
    </div>
  )
}

// ── Task status badge ─────────────────────────────────────────────────────────

const TASK_STATUS_COLORS: Record<string, string> = {
  backlog: 'bg-slate-500/10 text-slate-400 border-slate-500/40',
  todo: 'bg-blue-500/10 text-blue-400 border-blue-500/40',
  in_progress: 'bg-amber-500/10 text-amber-400 border-amber-500/40',
  done: 'bg-green-500/10 text-green-400 border-green-500/40',
}

// ── Create memory form ────────────────────────────────────────────────────────

const MEMORY_TYPES: MemoryObjectType[] = [
  'knowledge',
  'task',
  'decision',
  'goal',
  'document',
  'conversation',
  'artifact',
  'agent_observation',
  'entity',
  'fact',
]

interface CreateMemoryFormProps {
  workspaceId: string
  onClose: () => void
}

function CreateMemoryForm({ workspaceId, onClose }: CreateMemoryFormProps) {
  const { createMemoryAsync, isPending } = useCreateMemory()
  const [form, setForm] = useState({
    title: '',
    memoryType: 'knowledge' as MemoryObjectType,
    body: '',
    tags: '',
    importance: '5',
  })

  async function handleSubmit() {
    if (!form.title) return
    await createMemoryAsync({
      workspaceId,
      title: form.title,
      memoryType: form.memoryType,
      content: form.body ? { text: form.body } : {},
      body: form.body || undefined,
      tags: form.tags
        ? form.tags
            .split(',')
            .map((t) => t.trim())
            .filter(Boolean)
        : undefined,
      importance: parseInt(form.importance, 10),
    })
    onClose()
  }

  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <Label className="text-slate-300">Title</Label>
        <Input
          value={form.title}
          onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
          placeholder="Memory title"
          className="border-slate-700 bg-slate-800 text-slate-100 placeholder:text-slate-500"
        />
      </div>
      <div className="space-y-1.5">
        <Label className="text-slate-300">Type</Label>
        <Select
          value={form.memoryType}
          onValueChange={(v) => setForm((f) => ({ ...f, memoryType: v as MemoryObjectType }))}
        >
          <SelectTrigger className="border-slate-700 bg-slate-800 text-slate-200">
            <SelectValue />
          </SelectTrigger>
          <SelectContent className="border-slate-700 bg-slate-800">
            {MEMORY_TYPES.map((t) => (
              <SelectItem key={t} value={t} className="text-slate-200 focus:bg-slate-700">
                {t.replace('_', ' ')}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label className="text-slate-300">Body</Label>
        <Textarea
          value={form.body}
          onChange={(e) => setForm((f) => ({ ...f, body: e.target.value }))}
          placeholder="Memory content…"
          rows={4}
          className="border-slate-700 bg-slate-800 text-slate-100 placeholder:text-slate-500"
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label className="text-slate-300">Tags (comma-separated)</Label>
          <Input
            value={form.tags}
            onChange={(e) => setForm((f) => ({ ...f, tags: e.target.value }))}
            placeholder="tag1, tag2"
            className="border-slate-700 bg-slate-800 text-slate-100 placeholder:text-slate-500"
          />
        </div>
        <div className="space-y-1.5">
          <Label className="text-slate-300">Importance (1–10)</Label>
          <Input
            type="number"
            min={1}
            max={10}
            value={form.importance}
            onChange={(e) => setForm((f) => ({ ...f, importance: e.target.value }))}
            className="border-slate-700 bg-slate-800 text-slate-100"
          />
        </div>
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <Button
          variant="ghost"
          onClick={onClose}
          className="text-slate-400 hover:text-slate-200"
        >
          Cancel
        </Button>
        <Button
          onClick={handleSubmit}
          disabled={!form.title || isPending}
          className="bg-violet-600 text-white hover:bg-violet-500"
        >
          {isPending ? 'Saving…' : 'Save memory'}
        </Button>
      </div>
    </div>
  )
}

// ── Empty state ───────────────────────────────────────────────────────────────

function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: React.ElementType
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-slate-800 border border-slate-700">
        <Icon className="h-6 w-6 text-slate-400" />
      </div>
      <h3 className="mb-1 text-sm font-medium text-slate-200">{title}</h3>
      <p className="mb-4 max-w-xs text-xs text-slate-400">{description}</p>
      {action}
    </div>
  )
}

// ── Tabs ──────────────────────────────────────────────────────────────────────

function AllTab({
  workspaceId,
  onArchive,
}: {
  workspaceId: string
  onArchive: (id: string, wsId: string) => void
}) {
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState<MemoryObjectType | undefined>()
  const [showCreate, setShowCreate] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 300)
    return () => clearTimeout(t)
  }, [search])

  const { data: objects = [], isLoading } = useMemoryObjects(
    workspaceId,
    typeFilter,
    debouncedSearch || undefined,
  )

  const typeFilters: Array<{ value: MemoryObjectType; label: string }> = [
    { value: 'knowledge', label: 'Knowledge' },
    { value: 'task', label: 'Tasks' },
    { value: 'decision', label: 'Decisions' },
    { value: 'goal', label: 'Goals' },
    { value: 'document', label: 'Documents' },
    { value: 'artifact', label: 'Artifacts' },
  ]

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search memory…"
            className="border-slate-700 bg-slate-800 pl-9 text-slate-100 placeholder:text-slate-500"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {typeFilters.map((f) => (
            <button
              key={f.value}
              onClick={() =>
                setTypeFilter((prev) => (prev === f.value ? undefined : f.value))
              }
              className={cn(
                'rounded-full border px-3 py-1 text-xs font-medium transition-colors',
                typeFilter === f.value
                  ? 'border-violet-500 bg-violet-500/20 text-violet-300'
                  : 'border-slate-700 bg-slate-800 text-slate-400 hover:border-slate-600 hover:text-slate-200',
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
        <Button
          size="sm"
          onClick={() => setShowCreate(true)}
          className="bg-violet-600 text-white hover:bg-violet-500 shrink-0"
        >
          <Plus className="mr-1.5 h-4 w-4" />
          Add Memory
        </Button>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-48 rounded-xl bg-slate-800" />
          ))}
        </div>
      ) : objects.length === 0 ? (
        <EmptyState
          icon={Brain}
          title="No memory objects"
          description={
            debouncedSearch
              ? 'No results match your search. Try different keywords.'
              : 'This workspace has no memories yet. Add your first memory to get started.'
          }
          action={
            !debouncedSearch ? (
              <Button
                size="sm"
                onClick={() => setShowCreate(true)}
                className="bg-violet-600 text-white hover:bg-violet-500"
              >
                <Plus className="mr-1.5 h-4 w-4" />
                Add first memory
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {objects.map((obj) => (
            <MemoryObjectCard key={obj.id} obj={obj} onArchive={onArchive} />
          ))}
        </div>
      )}

      <Dialog open={showCreate} onOpenChange={setShowCreate}>
        <DialogContent className="border-slate-700 bg-slate-900 text-slate-100 sm:max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-slate-100">Add memory</DialogTitle>
          </DialogHeader>
          <CreateMemoryForm workspaceId={workspaceId} onClose={() => setShowCreate(false)} />
        </DialogContent>
      </Dialog>
    </>
  )
}

function TasksTab({ workspaceId }: { workspaceId: string }) {
  const [statusFilter, setStatusFilter] = useState<string | undefined>()
  const { data: tasks = [], isLoading } = useTasks(workspaceId, statusFilter)

  const statuses = ['backlog', 'todo', 'in_progress', 'done']

  return (
    <div>
      <div className="mb-4 flex items-center gap-2">
        <span className="text-xs font-medium text-slate-400">Status:</span>
        {statuses.map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter((prev) => (prev === s ? undefined : s))}
            className={cn(
              'rounded-full border px-3 py-1 text-xs font-medium transition-colors',
              statusFilter === s
                ? 'border-violet-500 bg-violet-500/20 text-violet-300'
                : 'border-slate-700 bg-slate-800 text-slate-400 hover:border-slate-600 hover:text-slate-200',
            )}
          >
            {s.replace('_', ' ')}
          </button>
        ))}
      </div>

      {isLoading ? (
        <Skeleton className="h-64 rounded-xl bg-slate-800" />
      ) : tasks.length === 0 ? (
        <EmptyState
          icon={CheckSquare}
          title="No tasks"
          description="No tasks have been added to this workspace yet."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-700">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-700 bg-slate-800/60">
                <th className="px-4 py-3 text-left text-xs font-medium text-slate-400">
                  Title
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-slate-400">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-slate-400">
                  Priority
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-slate-400">
                  Assigned To
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-slate-400">
                  Due Date
                </th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task, i) => (
                <tr
                  key={task.id}
                  className={cn(
                    'border-b border-slate-700/50 transition-colors hover:bg-slate-800/40',
                    i === tasks.length - 1 && 'border-b-0',
                  )}
                >
                  <td className="px-4 py-3 font-medium text-slate-200">{task.title}</td>
                  <td className="px-4 py-3">
                    <Badge
                      variant="outline"
                      className={cn(
                        'text-[11px]',
                        TASK_STATUS_COLORS[task.status] ?? TASK_STATUS_COLORS.todo,
                      )}
                    >
                      {task.status.replace('_', ' ')}
                    </Badge>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <Progress
                        value={task.priority * 10}
                        className="h-1.5 w-16 bg-slate-700"
                      />
                      <span className="text-xs text-slate-400">{task.priority}/10</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-400">
                    {task.assignedToAgent ? (
                      <div className="flex items-center gap-1">
                        <Bot className="h-3 w-3" />
                        <span className="max-w-[100px] truncate">{task.assignedToAgent}</span>
                      </div>
                    ) : (
                      <span className="text-slate-600">—</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-400">
                    {task.dueAt ? formatDate(task.dueAt) : <span className="text-slate-600">—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function GoalsTab({ workspaceId }: { workspaceId: string }) {
  const { data: goals = [], isLoading } = useGoals(workspaceId)

  const STATUS_COLORS: Record<string, string> = {
    active: 'border-green-500/50 bg-green-500/10 text-green-300',
    completed: 'border-blue-500/50 bg-blue-500/10 text-blue-300',
    paused: 'border-amber-500/50 bg-amber-500/10 text-amber-300',
    failed: 'border-red-500/50 bg-red-500/10 text-red-300',
  }

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-40 rounded-xl bg-slate-800" />
        ))}
      </div>
    )
  }

  if (goals.length === 0) {
    return (
      <EmptyState
        icon={Target}
        title="No goals"
        description="No goals have been set for this workspace yet."
      />
    )
  }

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {goals.map((goal) => (
        <div
          key={goal.id}
          className="rounded-xl border border-slate-700 bg-slate-800/40 p-4"
        >
          <div className="mb-2 flex items-start justify-between gap-2">
            <h3 className="text-sm font-medium text-slate-100">{goal.title}</h3>
            <Badge
              variant="outline"
              className={cn(
                'shrink-0 text-[11px]',
                STATUS_COLORS[goal.status] ?? STATUS_COLORS.active,
              )}
            >
              {goal.status}
            </Badge>
          </div>

          {goal.targetMetric && (
            <p className="mb-2 text-xs text-slate-400">
              <span className="text-slate-500">Metric:</span> {goal.targetMetric}
            </p>
          )}

          {goal.progressPercent !== undefined && (
            <div className="mb-3 space-y-1">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span>Progress</span>
                <span>{Math.round(goal.progressPercent)}%</span>
              </div>
              <Progress value={goal.progressPercent} className="h-2 bg-slate-700" />
            </div>
          )}

          {goal.targetValue !== undefined && (
            <div className="mb-2 flex gap-3 text-xs text-slate-400">
              <span>
                Current: <span className="text-slate-200">{goal.currentValue ?? 0}</span>
              </span>
              <span>
                Target: <span className="text-slate-200">{goal.targetValue}</span>
              </span>
            </div>
          )}

          {goal.deadlineAt && (
            <div className="flex items-center gap-1 text-xs text-slate-500">
              <Clock className="h-3 w-3" />
              <span>Due {formatDate(goal.deadlineAt)}</span>
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

function DecisionsTab({ workspaceId }: { workspaceId: string }) {
  const { data: decisions = [], isLoading } = useDecisions(workspaceId)
  const [expanded, setExpanded] = useState<string | null>(null)

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-24 rounded-xl bg-slate-800" />
        ))}
      </div>
    )
  }

  if (decisions.length === 0) {
    return (
      <EmptyState
        icon={Scale}
        title="No decisions"
        description="No decisions have been recorded in this workspace yet."
      />
    )
  }

  return (
    <div className="space-y-2">
      {decisions.map((d) => {
        const isExpanded = expanded === d.id
        return (
          <div
            key={d.id}
            className="rounded-xl border border-slate-700 bg-slate-800/40 overflow-hidden"
          >
            <button
              onClick={() => setExpanded(isExpanded ? null : d.id)}
              className="flex w-full items-start gap-3 p-4 text-left transition-colors hover:bg-slate-800/60"
            >
              <div className="mt-0.5 h-2 w-2 shrink-0 rounded-full bg-amber-500" />
              <div className="min-w-0 flex-1">
                <div className="mb-0.5 flex items-center justify-between gap-2">
                  <h3 className="text-sm font-medium text-slate-100">{d.title}</h3>
                  <span className="shrink-0 text-xs text-slate-500">
                    {formatDate(d.decidedAt)}
                  </span>
                </div>
                <p
                  className={cn(
                    'text-xs text-slate-300',
                    !isExpanded && 'line-clamp-1',
                  )}
                >
                  {d.decision}
                </p>
              </div>
            </button>

            {isExpanded && (
              <div className="border-t border-slate-700/60 px-4 pb-4 pt-3 space-y-3">
                <div>
                  <p className="mb-1 text-xs font-medium text-slate-400">Decision</p>
                  <p className="text-sm text-slate-200">{d.decision}</p>
                </div>
                {d.reasoning && (
                  <div>
                    <p className="mb-1 text-xs font-medium text-slate-400">Reasoning</p>
                    <p className="text-xs text-slate-300">{d.reasoning}</p>
                  </div>
                )}
                <div className="flex items-center gap-3 text-xs text-slate-500">
                  {d.decidedByAgent && (
                    <div className="flex items-center gap-1">
                      <Bot className="h-3 w-3" />
                      <span>{d.decidedByAgent}</span>
                    </div>
                  )}
                  <div className="flex items-center gap-1">
                    <span>Confidence: {Math.round(d.confidence * 100)}%</span>
                  </div>
                </div>
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

function DocumentsTab({ workspaceId }: { workspaceId: string }) {
  const { data: objects = [], isLoading } = useMemoryObjects(workspaceId, 'document')
  const router = useRouter()

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-16 rounded-xl bg-slate-800" />
        ))}
      </div>
    )
  }

  if (objects.length === 0) {
    return (
      <EmptyState
        icon={FileText}
        title="No documents"
        description="No documents have been stored in this workspace yet."
      />
    )
  }

  return (
    <div className="space-y-2">
      {objects.map((doc) => {
        const docType = (doc.content as Record<string, unknown>)?.doc_type as
          | string
          | undefined
        return (
          <button
            key={doc.id}
            onClick={() =>
              router.push(`/memory/${doc.id}?workspace_id=${doc.workspaceId}`)
            }
            className="flex w-full items-center gap-3 rounded-xl border border-slate-700 bg-slate-800/40 px-4 py-3 text-left transition-colors hover:bg-slate-800/60"
          >
            <FileText className="h-5 w-5 shrink-0 text-slate-400" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-slate-200">{doc.title}</p>
              {doc.summary && (
                <p className="truncate text-xs text-slate-400">{doc.summary}</p>
              )}
            </div>
            {docType && (
              <Badge
                variant="outline"
                className="shrink-0 border-slate-600 text-[10px] text-slate-400"
              >
                {docType}
              </Badge>
            )}
            <span className="shrink-0 text-xs text-slate-500">
              {formatDate(doc.createdAt)}
            </span>
          </button>
        )
      })}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function MemoryPage() {
  const [projectId] = useState<string>(() => {
    if (typeof window === 'undefined') return ''
    return localStorage.getItem('aura-active-project-id') ?? ''
  })

  const [workspaceId, setWorkspaceId] = useState<string>(() => {
    if (typeof window === 'undefined') return ''
    return localStorage.getItem('aura-active-workspace-id') ?? ''
  })

  const { archiveMemory } = useArchiveMemory()

  const handleWorkspaceChange = useCallback((id: string) => {
    setWorkspaceId(id)
    localStorage.setItem('aura-active-workspace-id', id)
  }, [])

  const handleArchive = useCallback(
    (id: string, wsId: string) => archiveMemory({ id, workspaceId: wsId }),
    [archiveMemory],
  )

  return (
    <div className="flex h-full flex-col bg-slate-950">
      {/* Header bar */}
      <div className="flex items-center justify-between gap-4 border-b border-slate-700 bg-slate-900/50 px-6 py-3">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/20">
            <Brain className="h-4 w-4 text-violet-400" />
          </div>
          <div>
            <h1 className="text-sm font-semibold text-slate-100">Workspace Memory</h1>
            <p className="text-xs text-slate-400">Agent knowledge & decisions</p>
          </div>
        </div>
        <WorkspaceSelector
          workspaceId={workspaceId}
          onWorkspaceChange={handleWorkspaceChange}
          projectId={projectId}
        />
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto px-6 py-5">
        {!workspaceId ? (
          <EmptyState
            icon={Brain}
            title="No workspace selected"
            description="Create or select a workspace to start storing and querying agent memory."
          />
        ) : (
          <Tabs defaultValue="all">
            <TabsList className="mb-5 border-b border-slate-700 bg-transparent p-0">
              {[
                { value: 'all', label: 'All', icon: Brain },
                { value: 'knowledge', label: 'Knowledge', icon: BookOpen },
                { value: 'tasks', label: 'Tasks', icon: CheckSquare },
                { value: 'goals', label: 'Goals', icon: Target },
                { value: 'decisions', label: 'Decisions', icon: Scale },
                { value: 'documents', label: 'Documents', icon: FileText },
              ].map(({ value, label, icon: Icon }) => (
                <TabsTrigger
                  key={value}
                  value={value}
                  className="flex items-center gap-1.5 rounded-none border-b-2 border-transparent bg-transparent px-4 py-2.5 text-sm text-slate-400 data-[state=active]:border-violet-500 data-[state=active]:text-violet-300 data-[state=active]:shadow-none"
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </TabsTrigger>
              ))}
            </TabsList>

            <TabsContent value="all">
              <AllTab workspaceId={workspaceId} onArchive={handleArchive} />
            </TabsContent>

            <TabsContent value="knowledge">
              <KnowledgeTab workspaceId={workspaceId} onArchive={handleArchive} />
            </TabsContent>

            <TabsContent value="tasks">
              <TasksTab workspaceId={workspaceId} />
            </TabsContent>

            <TabsContent value="goals">
              <GoalsTab workspaceId={workspaceId} />
            </TabsContent>

            <TabsContent value="decisions">
              <DecisionsTab workspaceId={workspaceId} />
            </TabsContent>

            <TabsContent value="documents">
              <DocumentsTab workspaceId={workspaceId} />
            </TabsContent>
          </Tabs>
        )}
      </div>
    </div>
  )
}

function KnowledgeTab({
  workspaceId,
  onArchive,
}: {
  workspaceId: string
  onArchive: (id: string, wsId: string) => void
}) {
  const { data: objects = [], isLoading } = useMemoryObjects(workspaceId, 'knowledge')

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-48 rounded-xl bg-slate-800" />
        ))}
      </div>
    )
  }

  if (objects.length === 0) {
    return (
      <EmptyState
        icon={BookOpen}
        title="No knowledge objects"
        description="No knowledge has been stored in this workspace yet."
      />
    )
  }

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {objects.map((obj) => (
        <MemoryObjectCard key={obj.id} obj={obj} onArchive={onArchive} />
      ))}
    </div>
  )
}
