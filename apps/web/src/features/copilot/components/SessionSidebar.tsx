'use client'

import { useState, useEffect, useCallback } from 'react'
import { useRouter, useParams } from 'next/navigation'
import {
  Plus,
  Search,
  MessageSquare,
  Trash2,
  Pencil,
  ChevronLeft,
  ChevronRight,
  MoreHorizontal,
  Check,
  X,
} from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { ScrollArea } from '@/components/ui/scroll-area'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'
import { useCopilotStore } from '@/store/copilot.store'
import { useCopilotSessions, useDeleteSession, useRenameSession } from '@/hooks/use-copilot-sessions'
import type { CopilotSession } from '@/types/copilot'

export function SessionSidebar() {
  const router = useRouter()
  const params = useParams()
  const currentSessionId = params?.sessionId as string | undefined

  const [collapsed, setCollapsed] = useState(false)
  const [search, setSearch] = useState('')
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [renameValue, setRenameValue] = useState('')

  const { sessions } = useCopilotStore()
  const { isLoading } = useCopilotSessions()
  const { mutate: deleteSession } = useDeleteSession()
  const { mutate: renameSession } = useRenameSession()

  // Cmd+K for new chat
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        router.push('/copilot')
      }
      if ((e.metaKey || e.ctrlKey) && e.key === 'b') {
        e.preventDefault()
        setCollapsed((c) => !c)
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [router])

  const filteredSessions = sessions.filter((s) =>
    s.title.toLowerCase().includes(search.toLowerCase()),
  )

  const handleStartRename = useCallback((session: CopilotSession, e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setRenamingId(session.id)
    setRenameValue(session.title)
  }, [])

  const handleConfirmRename = useCallback(
    (sessionId: string) => {
      if (renameValue.trim()) {
        renameSession({ sessionId, title: renameValue.trim() })
      }
      setRenamingId(null)
    },
    [renameValue, renameSession],
  )

  const handleDelete = useCallback(
    (sessionId: string, e: React.MouseEvent) => {
      e.preventDefault()
      e.stopPropagation()
      deleteSession(sessionId)
      if (currentSessionId === sessionId) {
        router.push('/copilot')
      }
    },
    [deleteSession, currentSessionId, router],
  )

  if (collapsed) {
    return (
      <TooltipProvider delayDuration={0}>
        <aside className="flex w-12 flex-col items-center gap-2 border-r border-slate-700/60 bg-slate-900 py-3">
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 text-slate-400 hover:text-white"
                onClick={() => router.push('/copilot')}
              >
                <Plus className="h-4 w-4" />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="right">New Chat (⌘K)</TooltipContent>
          </Tooltip>

          <div className="flex-1" />

          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 text-slate-500 hover:text-white"
                onClick={() => setCollapsed(false)}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="right">Expand sidebar (⌘B)</TooltipContent>
          </Tooltip>
        </aside>
      </TooltipProvider>
    )
  }

  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-700/60 bg-slate-900">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-700/60 px-3 py-3">
        <span className="text-sm font-semibold text-slate-200">Conversations</span>
        <div className="flex items-center gap-1">
          <TooltipProvider delayDuration={0}>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-slate-400 hover:text-white"
                  onClick={() => router.push('/copilot')}
                >
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </TooltipTrigger>
              <TooltipContent side="bottom">New Chat (⌘K)</TooltipContent>
            </Tooltip>

            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-slate-500 hover:text-white"
                  onClick={() => setCollapsed(true)}
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                </Button>
              </TooltipTrigger>
              <TooltipContent side="bottom">Collapse (⌘B)</TooltipContent>
            </Tooltip>
          </TooltipProvider>
        </div>
      </div>

      {/* Search */}
      <div className="px-3 py-2">
        <div className="relative">
          <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search conversations..."
            className="h-8 border-slate-700/60 bg-slate-800/60 pl-8 text-xs text-slate-200 placeholder:text-slate-500 focus-visible:ring-violet-500/50"
          />
        </div>
      </div>

      {/* Session list */}
      <ScrollArea className="flex-1 px-2 pb-2">
        {isLoading ? (
          <div className="space-y-1.5 px-1 pt-1">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full rounded-md bg-slate-800" />
            ))}
          </div>
        ) : filteredSessions.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
            <MessageSquare className="h-8 w-8 text-slate-600 mb-3" />
            <p className="text-sm font-medium text-slate-400">
              {search ? 'No results found' : 'No conversations yet'}
            </p>
            {!search && (
              <p className="mt-1 text-xs text-slate-500">
                Start a new chat to begin.
              </p>
            )}
          </div>
        ) : (
          <div className="space-y-0.5 pt-1">
            {filteredSessions.map((session) => (
              <SessionItem
                key={session.id}
                session={session}
                isActive={session.id === currentSessionId}
                isRenaming={renamingId === session.id}
                renameValue={renameValue}
                onRenameChange={setRenameValue}
                onStartRename={handleStartRename}
                onConfirmRename={handleConfirmRename}
                onCancelRename={() => setRenamingId(null)}
                onDelete={handleDelete}
                onClick={() => router.push(`/copilot/${session.id}`)}
              />
            ))}
          </div>
        )}
      </ScrollArea>
    </aside>
  )
}

interface SessionItemProps {
  session: CopilotSession
  isActive: boolean
  isRenaming: boolean
  renameValue: string
  onRenameChange: (val: string) => void
  onStartRename: (session: CopilotSession, e: React.MouseEvent) => void
  onConfirmRename: (id: string) => void
  onCancelRename: () => void
  onDelete: (id: string, e: React.MouseEvent) => void
  onClick: () => void
}

function SessionItem({
  session,
  isActive,
  isRenaming,
  renameValue,
  onRenameChange,
  onStartRename,
  onConfirmRename,
  onCancelRename,
  onDelete,
  onClick,
}: SessionItemProps) {
  return (
    <div
      className={cn(
        'group relative flex items-center rounded-lg px-2 py-2 cursor-pointer',
        'transition-colors duration-100',
        isActive
          ? 'bg-violet-500/20 text-violet-100'
          : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200',
      )}
      onClick={onClick}
    >
      {isRenaming ? (
        <div className="flex flex-1 items-center gap-1">
          <Input
            value={renameValue}
            onChange={(e) => onRenameChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') onConfirmRename(session.id)
              if (e.key === 'Escape') onCancelRename()
            }}
            className="h-6 flex-1 border-slate-600 bg-slate-700 px-1.5 text-xs text-slate-100 focus-visible:ring-violet-500/50"
            autoFocus
            onClick={(e) => e.stopPropagation()}
          />
          <button
            onClick={(e) => {
              e.stopPropagation()
              onConfirmRename(session.id)
            }}
            className="text-emerald-400 hover:text-emerald-300"
          >
            <Check className="h-3.5 w-3.5" />
          </button>
          <button
            onClick={(e) => {
              e.stopPropagation()
              onCancelRename()
            }}
            className="text-slate-500 hover:text-slate-300"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      ) : (
        <>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-medium leading-snug">{session.title}</p>
            <div className="mt-0.5 flex items-center gap-1.5">
              <span className="text-[10px] text-slate-500">
                {session.messageCount} msg{session.messageCount !== 1 ? 's' : ''}
              </span>
              <span className="text-[10px] text-slate-600">·</span>
              <span className="text-[10px] text-slate-500">
                {session.lastMessageAt
                  ? formatDistanceToNow(new Date(session.lastMessageAt), { addSuffix: true })
                  : 'Just now'}
              </span>
            </div>
          </div>

          {/* Actions (hover) */}
          <div className="ml-1 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity">
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-6 w-6 text-slate-500 hover:text-slate-200"
                  onClick={(e) => e.stopPropagation()}
                >
                  <MoreHorizontal className="h-3.5 w-3.5" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                align="end"
                className="w-36 border-slate-700 bg-slate-900"
                onClick={(e) => e.stopPropagation()}
              >
                <DropdownMenuItem
                  className="gap-2 text-xs text-slate-300 hover:text-white focus:text-white"
                  onClick={(e) => onStartRename(session, e)}
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Rename
                </DropdownMenuItem>
                <DropdownMenuItem
                  className="gap-2 text-xs text-red-400 hover:text-red-300 focus:text-red-300"
                  onClick={(e) => onDelete(session.id, e)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </>
      )}
    </div>
  )
}
