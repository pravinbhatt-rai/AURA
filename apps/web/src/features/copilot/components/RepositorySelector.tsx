'use client'

import { useState, useMemo } from 'react'
import { Check, ChevronDown, GitBranch, Search, X, Globe } from 'lucide-react'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
  DropdownMenuSeparator,
  DropdownMenuLabel,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { ScrollArea } from '@/components/ui/scroll-area'
import { cn } from '@/lib/utils'
import { useCopilotStore } from '@/store/copilot.store'
import { useProjects } from '@/hooks/use-projects'
import { useRepositories } from '@/hooks/use-repositories'
import type { RepositoryListItem } from '@/types/repository'
import type { ProjectListItem } from '@/types/project'

function FrameworkBadge({ framework }: { framework?: string }) {
  if (!framework) return null
  const colors: Record<string, string> = {
    langgraph: 'bg-violet-500/20 text-violet-300',
    crewai: 'bg-blue-500/20 text-blue-300',
    autogen: 'bg-emerald-500/20 text-emerald-300',
    langchain: 'bg-amber-500/20 text-amber-300',
    openai: 'bg-slate-600/60 text-slate-300',
  }
  const key = framework.toLowerCase()
  const color = colors[key] ?? 'bg-slate-700/60 text-slate-400'
  return (
    <span
      className={cn(
        'rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide',
        color,
      )}
    >
      {framework}
    </span>
  )
}

function ProjectRepositoryList({
  projectId,
  projectName,
  selectedRepoId,
  onSelect,
}: {
  projectId: string
  projectName: string
  selectedRepoId: string | null
  onSelect: (repo: RepositoryListItem, projectId: string) => void
}) {
  const { data: reposPage } = useRepositories(projectId)
  const repos =
    (reposPage as { items?: RepositoryListItem[] } | undefined)?.items ?? []

  if (repos.length === 0) return null

  return (
    <div className="px-1">
      <DropdownMenuLabel className="px-2 py-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
        {projectName}
      </DropdownMenuLabel>
      {repos.map((repo) => (
        <button
          key={repo.id}
          onClick={() => onSelect(repo, projectId)}
          className={cn(
            'flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors',
            selectedRepoId === repo.id
              ? 'bg-violet-500/20 text-violet-200'
              : 'text-slate-300 hover:bg-slate-700/60 hover:text-slate-100',
          )}
        >
          <GitBranch className="h-3.5 w-3.5 shrink-0 text-slate-500" />
          <span className="flex-1 truncate text-sm">{repo.name}</span>
          {(repo as RepositoryListItem & { framework?: string }).framework && (
            <FrameworkBadge
              framework={(repo as RepositoryListItem & { framework?: string }).framework}
            />
          )}
          {selectedRepoId === repo.id && (
            <Check className="h-3.5 w-3.5 shrink-0 text-violet-400" />
          )}
        </button>
      ))}
    </div>
  )
}

export function RepositorySelector() {
  const [search, setSearch] = useState('')
  const { context, setContext } = useCopilotStore()
  const { projects } = useProjects()

  const handleSelect = (repo: RepositoryListItem, projectId: string) => {
    setContext({
      repositoryId: repo.id,
      repositoryName: repo.name,
      projectId,
    })
    setSearch('')
  }

  const handleClear = (e: React.MouseEvent) => {
    e.stopPropagation()
    setContext({ repositoryId: null, repositoryName: null, projectId: null })
  }

  const filteredProjects = useMemo(
    () =>
      search.trim()
        ? (projects as ProjectListItem[]).filter((p) =>
            p.name.toLowerCase().includes(search.toLowerCase()),
          )
        : (projects as ProjectListItem[]),
    [projects, search],
  )

  return (
    <DropdownMenu onOpenChange={(open) => { if (!open) setSearch('') }}>
      <DropdownMenuTrigger asChild>
        <button
          className={cn(
            'flex h-8 items-center gap-2 rounded-lg border px-2.5 text-sm transition-all',
            'border-slate-700/60 bg-slate-800/60 text-slate-300 hover:border-slate-600 hover:bg-slate-800',
          )}
        >
          {context.repositoryId ? (
            <>
              <GitBranch className="h-3.5 w-3.5 shrink-0 text-violet-400" />
              <span className="max-w-[140px] truncate font-medium text-slate-200">
                {context.repositoryName ?? 'Repository'}
              </span>
              <X
                className="h-3.5 w-3.5 shrink-0 text-slate-500 hover:text-slate-300 transition-colors"
                onClick={handleClear}
              />
            </>
          ) : (
            <>
              <Globe className="h-3.5 w-3.5 shrink-0 text-slate-500" />
              <span className="text-slate-400">All repositories</span>
              <ChevronDown className="h-3.5 w-3.5 shrink-0 text-slate-500" />
            </>
          )}
        </button>
      </DropdownMenuTrigger>

      <DropdownMenuContent
        side="bottom"
        align="start"
        className="w-72 border-slate-700 bg-slate-900 p-2 shadow-xl"
      >
        {/* Search */}
        <div className="relative mb-2">
          <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search repositories..."
            className="h-8 border-slate-700 bg-slate-800 pl-8 text-xs text-slate-200 placeholder:text-slate-500 focus-visible:ring-violet-500/50"
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.stopPropagation()}
          />
        </div>

        {/* No repo option */}
        <button
          onClick={() => {
            setContext({ repositoryId: null, repositoryName: null, projectId: null })
          }}
          className={cn(
            'flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors mb-1',
            !context.repositoryId
              ? 'bg-violet-500/20 text-violet-200'
              : 'text-slate-400 hover:bg-slate-700/60 hover:text-slate-200',
          )}
        >
          <Globe className="h-3.5 w-3.5 shrink-0" />
          <span>All repositories (general mode)</span>
          {!context.repositoryId && <Check className="ml-auto h-3.5 w-3.5 text-violet-400" />}
        </button>

        <DropdownMenuSeparator className="bg-slate-700/60" />

        <ScrollArea className="max-h-60">
          <div className="space-y-1">
            {filteredProjects.length === 0 ? (
              <p className="px-2 py-4 text-center text-xs text-slate-500">No projects found.</p>
            ) : (
              filteredProjects.map((project) => (
                <ProjectRepositoryList
                  key={project.id}
                  projectId={project.id}
                  projectName={project.name}
                  selectedRepoId={context.repositoryId}
                  onSelect={(repo) => handleSelect(repo, project.id)}
                />
              ))
            )}
          </div>
        </ScrollArea>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
