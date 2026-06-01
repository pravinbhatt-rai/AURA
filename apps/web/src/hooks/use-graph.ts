'use client'

import { useQuery } from '@tanstack/react-query'
import { useState, useEffect } from 'react'
import type { GraphMode } from '@/types/graph'
import {
  getRepositoryGraph,
  getSubgraph,
  searchNodes,
  getStats,
} from '@/services/graph.service'

export function useRepositoryGraph(
  repoId: string | null,
  mode: GraphMode,
) {
  return useQuery({
    queryKey: ['graph', 'repository', repoId, mode],
    queryFn: () => getRepositoryGraph(repoId!, mode),
    enabled: !!repoId,
    staleTime: 5 * 60 * 1000,
    retry: 1,
  })
}

export function useSubgraph(repoId: string | null, nodeId: string | null) {
  return useQuery({
    queryKey: ['graph', 'subgraph', repoId, nodeId],
    queryFn: () => getSubgraph(repoId!, nodeId!),
    enabled: !!repoId && !!nodeId,
    staleTime: 2 * 60 * 1000,
    retry: 1,
  })
}

export function useGraphSearch(repoId: string | null, query: string) {
  const [debouncedQuery, setDebouncedQuery] = useState(query)

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 300)
    return () => clearTimeout(timer)
  }, [query])

  return useQuery({
    queryKey: ['graph', 'search', repoId, debouncedQuery],
    queryFn: () => searchNodes(repoId!, debouncedQuery),
    enabled: !!repoId && debouncedQuery.length > 1,
    staleTime: 30 * 1000,
    retry: 1,
  })
}

export function useGraphStats(repoId: string | null) {
  return useQuery({
    queryKey: ['graph', 'stats', repoId],
    queryFn: () => getStats(repoId!),
    enabled: !!repoId,
    staleTime: 5 * 60 * 1000,
    retry: 1,
  })
}
