'use client'

import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useGraphStore } from '@/store/graph.store'
import { GraphLayout } from '@/features/graph/components/GraphLayout'
import { apiClient } from '@/lib/axios'
import type { Repository } from '@/types/repository'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'

interface RepoListResponse {
  items: Repository[]
  total: number
}

function useAllRepositories() {
  return useQuery({
    queryKey: ['repositories', 'all-for-graph'],
    queryFn: async () => {
      const res = await apiClient.get<RepoListResponse>('/repositories')
      return res.data.items ?? []
    },
    staleTime: 5 * 60 * 1000,
  })
}

export default function GraphPage() {
  const { activeRepositoryId, setRepositoryId, mode, setMode } = useGraphStore()
  const { data: repos = [], isLoading: reposLoading } = useAllRepositories()
  const [localRepoId, setLocalRepoId] = useState(activeRepositoryId ?? '')

  // Sync selected repo into graph store
  useEffect(() => {
    if (localRepoId) {
      setRepositoryId(localRepoId)
    }
  }, [localRepoId, setRepositoryId])

  // Ensure mode is set to repository on this page
  useEffect(() => {
    setMode('repository')
  }, [setMode])

  return (
    <div className="flex h-full flex-col overflow-hidden">
      {/* Repo selector bar */}
      <div className="flex items-center gap-3 border-b border-slate-700 bg-slate-900 px-4 py-2">
        <span className="text-xs font-medium text-slate-400">Repository</span>
        <Select
          value={localRepoId}
          onValueChange={setLocalRepoId}
          disabled={reposLoading}
        >
          <SelectTrigger className="h-8 w-64 border-slate-600 bg-slate-800 text-xs text-slate-200">
            <SelectValue placeholder={reposLoading ? 'Loading…' : 'Select a repository'} />
          </SelectTrigger>
          <SelectContent className="border-slate-700 bg-slate-800">
            {repos.map((r) => (
              <SelectItem
                key={r.id}
                value={r.id}
                className="text-xs text-slate-200 focus:bg-slate-700 focus:text-slate-100"
              >
                {r.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Graph */}
      <div className="flex-1 overflow-hidden">
        <GraphLayout repositoryId={activeRepositoryId} mode={mode} />
      </div>
    </div>
  )
}
