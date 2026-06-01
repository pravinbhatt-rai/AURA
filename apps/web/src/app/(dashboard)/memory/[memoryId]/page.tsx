'use client'

import { useState } from 'react'
import { useParams, useRouter, useSearchParams } from 'next/navigation'
import {
  ArrowLeft,
  Star,
  Clock,
  Bot,
  Tag,
  Info,
  History,
  Share2,
  FileText,
  ChevronDown,
  ChevronRight,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import {
  useMemoryObject,
  useMemoryHistory,
  useMemoryGraph,
} from '@/hooks/use-memory'
import type { MemoryObjectType } from '@/types/memory-ui'
import { cn } from '@/lib/utils'

// ── Helpers ───────────────────────────────────────────────────────────────────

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

const STATUS_COLORS: Record<string, string> = {
  active: 'bg-green-500/10 text-green-400 border-green-500/40',
  archived: 'bg-slate-500/10 text-slate-400 border-slate-500/40',
  draft: 'bg-amber-500/10 text-amber-400 border-amber-500/40',
  superseded: 'bg-red-500/10 text-red-400 border-red-500/40',
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

// ── JSON Tree viewer ──────────────────────────────────────────────────────────

function JsonNode({ data, depth = 0 }: { data: unknown; depth?: number }) {
  const [collapsed, setCollapsed] = useState(depth > 1)

  if (data === null) return <span className="text-slate-500">null</span>
  if (typeof data === 'boolean')
    return <span className="text-blue-400">{String(data)}</span>
  if (typeof data === 'number') return <span className="text-green-400">{data}</span>
  if (typeof data === 'string')
    return <span className="text-amber-300">&quot;{data}&quot;</span>

  if (Array.isArray(data)) {
    if (data.length === 0) return <span className="text-slate-400">[]</span>
    return (
      <span>
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="mr-1 text-slate-400 hover:text-slate-200"
        >
          {collapsed ? (
            <ChevronRight className="inline h-3 w-3" />
          ) : (
            <ChevronDown className="inline h-3 w-3" />
          )}
        </button>
        <span className="text-slate-400">[{data.length}]</span>
        {!collapsed && (
          <div className="ml-4 border-l border-slate-700 pl-3">
            {data.map((item, i) => (
              <div key={i} className="my-0.5 text-xs">
                <span className="mr-2 text-slate-500">{i}:</span>
                <JsonNode data={item} depth={depth + 1} />
              </div>
            ))}
          </div>
        )}
      </span>
    )
  }

  if (typeof data === 'object') {
    const entries = Object.entries(data as Record<string, unknown>)
    if (entries.length === 0) return <span className="text-slate-400">{'{}'}</span>
    return (
      <span>
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="mr-1 text-slate-400 hover:text-slate-200"
        >
          {collapsed ? (
            <ChevronRight className="inline h-3 w-3" />
          ) : (
            <ChevronDown className="inline h-3 w-3" />
          )}
        </button>
        <span className="text-slate-400">{'{'}…{'}'}</span>
        {!collapsed && (
          <div className="ml-4 border-l border-slate-700 pl-3">
            {entries.map(([key, value]) => (
              <div key={key} className="my-0.5 text-xs">
                <span className="mr-2 text-violet-300">&quot;{key}&quot;</span>
                <span className="mr-2 text-slate-500">:</span>
                <JsonNode data={value} depth={depth + 1} />
              </div>
            ))}
          </div>
        )}
      </span>
    )
  }

  return <span className="text-slate-300">{String(data)}</span>
}

// ── Content Tab ───────────────────────────────────────────────────────────────

function ContentTab({
  body,
  content,
  summary,
  tags,
}: {
  body?: string
  content: Record<string, unknown>
  summary?: string
  tags?: string[]
}) {
  return (
    <div className="space-y-5">
      {summary && (
        <div className="rounded-xl border border-slate-700 bg-slate-800/40 p-4">
          <p className="mb-1.5 text-xs font-medium text-slate-400">Summary</p>
          <p className="text-sm text-slate-200">{summary}</p>
        </div>
      )}

      {body && (
        <div className="rounded-xl border border-slate-700 bg-slate-800/40 p-4">
          <p className="mb-1.5 text-xs font-medium text-slate-400">Body</p>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">
            {body}
          </p>
        </div>
      )}

      <div className="rounded-xl border border-slate-700 bg-slate-800/40 p-4">
        <p className="mb-2 text-xs font-medium text-slate-400">Content</p>
        <div className="font-mono text-xs text-slate-300">
          <JsonNode data={content} />
        </div>
      </div>

      {tags && tags.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <Tag className="h-3.5 w-3.5 text-slate-400" />
          {tags.map((tag) => (
            <span
              key={tag}
              className="rounded-full bg-slate-800 border border-slate-700 px-2.5 py-0.5 text-xs text-slate-300"
            >
              {tag}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

// ── History Tab ───────────────────────────────────────────────────────────────

function HistoryTab({ id, workspaceId }: { id: string; workspaceId: string }) {
  const { data: history = [], isLoading } = useMemoryHistory(id, workspaceId)

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-20 rounded-xl bg-slate-800" />
        ))}
      </div>
    )
  }

  if (history.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-center">
        <History className="mb-3 h-8 w-8 text-slate-500" />
        <p className="text-sm text-slate-400">No version history yet</p>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {history.map((entry) => (
        <div
          key={entry.id}
          className="rounded-xl border border-slate-700 bg-slate-800/40 p-4"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <Badge
                variant="outline"
                className="border-violet-500/50 bg-violet-500/10 text-violet-300 text-xs"
              >
                v{entry.version}
              </Badge>
              {entry.changeSummary && (
                <p className="text-sm text-slate-200">{entry.changeSummary}</p>
              )}
            </div>
            <span className="shrink-0 text-xs text-slate-500">
              {formatDate(entry.createdAt)}
            </span>
          </div>
          {entry.changedByAgent && (
            <div className="mt-2 flex items-center gap-1 text-xs text-slate-500">
              <Bot className="h-3 w-3" />
              <span>{entry.changedByAgent}</span>
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

// ── Graph Tab ─────────────────────────────────────────────────────────────────

function GraphTab({ id, workspaceId }: { id: string; workspaceId: string }) {
  const { data: neighbours = [], isLoading } = useMemoryGraph(id, workspaceId)
  const router = useRouter()

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-16 rounded-xl bg-slate-800" />
        ))}
      </div>
    )
  }

  if (neighbours.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-center">
        <Share2 className="mb-3 h-8 w-8 text-slate-500" />
        <p className="text-sm text-slate-400">No graph neighbours</p>
        <p className="mt-1 text-xs text-slate-500">
          This memory has no known relationships yet.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {neighbours.map((rel) => {
        const isSource = rel.sourceId === id
        const relatedId = isSource ? rel.targetId : rel.sourceId
        const relatedType = isSource ? rel.targetType : rel.sourceType

        return (
          <button
            key={rel.id}
            onClick={() =>
              router.push(`/memory/${relatedId}?workspace_id=${workspaceId}`)
            }
            className="flex w-full items-center gap-3 rounded-xl border border-slate-700 bg-slate-800/40 px-4 py-3 text-left transition-colors hover:bg-slate-800/60"
          >
            <div className="flex-1 min-w-0">
              <p className="truncate text-sm font-medium text-slate-200">{relatedId}</p>
              <p className="text-xs text-slate-500">{relatedType}</p>
            </div>
            <Badge
              variant="outline"
              className="shrink-0 border-amber-500/40 bg-amber-500/10 text-amber-300 text-[11px]"
            >
              {rel.edgeType}
            </Badge>
            {rel.label && (
              <span className="shrink-0 text-xs text-slate-400">{rel.label}</span>
            )}
          </button>
        )
      })}
    </div>
  )
}

// ── Metadata Tab ──────────────────────────────────────────────────────────────

function MetadataItem({ label, value }: { label: string; value: string | undefined }) {
  if (!value) return null
  return (
    <div className="flex items-start gap-4 py-2.5 border-b border-slate-700/50 last:border-b-0">
      <span className="w-40 shrink-0 text-xs text-slate-400">{label}</span>
      <span className="min-w-0 break-all text-xs font-mono text-slate-200">{value}</span>
    </div>
  )
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function MemoryDetailPage() {
  const params = useParams<{ memoryId: string }>()
  const searchParams = useSearchParams()
  const router = useRouter()
  const workspaceId = searchParams.get('workspace_id') ?? ''

  const { data: memory, isLoading, isError } = useMemoryObject(params.memoryId, workspaceId)

  if (isLoading) {
    return (
      <div className="flex h-full flex-col bg-slate-950 p-6">
        <div className="mb-6 flex items-center gap-3">
          <Skeleton className="h-8 w-8 rounded bg-slate-800" />
          <Skeleton className="h-6 w-48 rounded bg-slate-800" />
        </div>
        <Skeleton className="h-24 w-full rounded-xl bg-slate-800" />
        <div className="mt-4 space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-16 rounded-xl bg-slate-800" />
          ))}
        </div>
      </div>
    )
  }

  if (isError || !memory) {
    return (
      <div className="flex h-full flex-col items-center justify-center bg-slate-950">
        <FileText className="mb-3 h-10 w-10 text-slate-500" />
        <p className="text-sm text-slate-300">Memory object not found</p>
        <Button
          variant="ghost"
          size="sm"
          className="mt-3 text-slate-400"
          onClick={() => router.push('/memory')}
        >
          <ArrowLeft className="mr-1.5 h-4 w-4" />
          Back to Memory
        </Button>
      </div>
    )
  }

  const typeColor =
    TYPE_COLORS[memory.memoryType] ?? TYPE_COLORS.knowledge
  const statusColor = STATUS_COLORS[memory.status] ?? STATUS_COLORS.active

  return (
    <div className="flex h-full flex-col bg-slate-950">
      {/* Header */}
      <div className="border-b border-slate-700 bg-slate-900/50 px-6 py-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push('/memory')}
          className="mb-3 -ml-2 text-slate-400 hover:text-slate-200"
        >
          <ArrowLeft className="mr-1.5 h-4 w-4" />
          Memory
        </Button>

        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant="outline"
              className={cn('text-xs font-medium', typeColor)}
            >
              {memory.memoryType.replace('_', ' ')}
            </Badge>
            <Badge
              variant="outline"
              className={cn('text-xs', statusColor)}
            >
              {memory.status}
            </Badge>
            <Badge
              variant="outline"
              className="border-slate-600 text-xs text-slate-400"
            >
              v{memory.version}
            </Badge>
          </div>

          <div className="flex items-center gap-3 text-xs text-slate-400">
            {memory.createdByAgent && (
              <div className="flex items-center gap-1">
                <Bot className="h-3.5 w-3.5" />
                <span>{memory.createdByAgent}</span>
              </div>
            )}
            <div className="flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" />
              <span>{formatDate(memory.createdAt)}</span>
            </div>
          </div>
        </div>

        <h1 className="mt-2 text-xl font-semibold text-slate-100">{memory.title}</h1>

        {/* Confidence + Importance */}
        <div className="mt-3 flex flex-wrap items-center gap-6">
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400">Confidence</span>
            <Progress value={memory.confidence * 100} className="h-2 w-24 bg-slate-700" />
            <span className="text-xs text-slate-300">
              {Math.round(memory.confidence * 100)}%
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400">Importance</span>
            <div className="flex items-center gap-0.5">
              {Array.from({ length: 10 }).map((_, i) => (
                <div
                  key={i}
                  className={cn(
                    'h-2 w-2 rounded-full',
                    i < memory.importance ? 'bg-amber-400' : 'bg-slate-700',
                  )}
                />
              ))}
            </div>
            <span className="text-xs text-slate-400">{memory.importance}/10</span>
          </div>
          {memory.tags && memory.tags.length > 0 && (
            <div className="flex items-center gap-1.5">
              <Star className="h-3.5 w-3.5 text-slate-500" />
              {memory.tags.slice(0, 4).map((tag) => (
                <span
                  key={tag}
                  className="rounded-full bg-slate-800 border border-slate-700 px-2 py-0.5 text-[10px] text-slate-400"
                >
                  {tag}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex-1 overflow-auto px-6 py-5">
        <Tabs defaultValue="content">
          <TabsList className="mb-5 border-b border-slate-700 bg-transparent p-0">
            {[
              { value: 'content', label: 'Content', icon: FileText },
              { value: 'history', label: 'Version History', icon: History },
              { value: 'graph', label: 'Graph Neighbours', icon: Share2 },
              { value: 'metadata', label: 'Metadata', icon: Info },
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

          <TabsContent value="content">
            <ContentTab
              body={memory.body}
              content={memory.content}
              summary={memory.summary}
              tags={memory.tags}
            />
          </TabsContent>

          <TabsContent value="history">
            <HistoryTab id={memory.id} workspaceId={workspaceId} />
          </TabsContent>

          <TabsContent value="graph">
            <GraphTab id={memory.id} workspaceId={workspaceId} />
          </TabsContent>

          <TabsContent value="metadata">
            <div className="rounded-xl border border-slate-700 bg-slate-800/40 px-4 py-2">
              <MetadataItem label="Memory ID" value={memory.id} />
              <MetadataItem label="Workspace ID" value={memory.workspaceId} />
              <MetadataItem label="Source Type" value={memory.sourceType} />
              <MetadataItem label="Trace ID" value={memory.traceId} />
              <MetadataItem label="Created By Agent" value={memory.createdByAgent} />
              <MetadataItem label="Created At" value={formatDate(memory.createdAt)} />
              <MetadataItem label="Updated At" value={formatDate(memory.updatedAt)} />
            </div>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  )
}
