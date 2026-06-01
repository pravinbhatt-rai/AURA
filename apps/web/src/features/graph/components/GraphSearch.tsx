'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { Search, X } from 'lucide-react'
import { useGraphStore } from '@/store/graph.store'
import { useGraphSearch } from '@/hooks/use-graph'
import { cn } from '@/lib/utils'

export function GraphSearch() {
  const { activeRepositoryId, searchQuery, searchResults, setSearch, setSelectedNode } =
    useGraphStore()
  const [localQuery, setLocalQuery] = useState(searchQuery)
  const [matchIndex, setMatchIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  const { data: searchData } = useGraphSearch(activeRepositoryId, localQuery)

  // Debounce and sync to store
  useEffect(() => {
    const timer = setTimeout(() => {
      const ids = searchData?.map((n) => n.id) ?? []
      setSearch(localQuery, ids)
      setMatchIndex(0)
    }, 300)
    return () => clearTimeout(timer)
  }, [localQuery, searchData, setSearch])

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLInputElement>) => {
      if (e.key === 'Escape') {
        setLocalQuery('')
        setSearch('', [])
        setMatchIndex(0)
        inputRef.current?.blur()
        return
      }
      if (e.key === 'Enter' && searchResults.length > 0) {
        const next = (matchIndex + 1) % searchResults.length
        setMatchIndex(next)
        setSelectedNode(searchResults[next] ?? null)
      }
    },
    [matchIndex, searchResults, setSearch, setSelectedNode],
  )

  const handleClear = useCallback(() => {
    setLocalQuery('')
    setSearch('', [])
    setMatchIndex(0)
    inputRef.current?.focus()
  }, [setSearch])

  const hasResults = searchResults.length > 0
  const hasQuery = localQuery.length > 0

  return (
    <div className="absolute right-4 top-4 z-10 w-72">
      <div
        className={cn(
          'flex items-center gap-2 rounded-lg border px-3 py-2 shadow-lg transition-all',
          'bg-slate-800/95 backdrop-blur-sm',
          hasResults
            ? 'border-violet-500/60'
            : hasQuery
              ? 'border-slate-500'
              : 'border-slate-600',
        )}
      >
        <Search className="h-4 w-4 shrink-0 text-slate-400" />
        <input
          ref={inputRef}
          value={localQuery}
          onChange={(e) => setLocalQuery(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Search nodes…"
          className="flex-1 bg-transparent text-sm text-slate-200 placeholder-slate-500 outline-none"
        />
        {hasQuery && (
          <>
            {hasResults && (
              <span className="text-[11px] text-slate-400 whitespace-nowrap">
                {matchIndex + 1} of {searchResults.length}
              </span>
            )}
            <button
              onClick={handleClear}
              className="text-slate-500 hover:text-slate-300 transition-colors"
              aria-label="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </>
        )}
      </div>
    </div>
  )
}
