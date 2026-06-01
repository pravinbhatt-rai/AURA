'use client'

import { useState } from 'react'
import { Search, Loader2, Code2, MessageSquare, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { useQueryRepository } from '@/hooks/use-repositories'
import type { QueryResult } from '@/types/repository'

const EXAMPLE_QUERIES = [
  'How does the authentication flow work?',
  'Which tools does the research agent use?',
  'Where is GPT-4 configured?',
  'Show me the main agent orchestration logic',
]

const CHUNK_TYPE_ICONS: Record<string, React.ElementType> = {
  function: Code2,
  class: Code2,
  file: Code2,
  prompt: MessageSquare,
  summary: Sparkles,
}

interface RepositoryQueryProps {
  repositoryId: string
}

export function RepositoryQuery({ repositoryId }: RepositoryQueryProps) {
  const [queryText, setQueryText] = useState('')
  const { mutate: runQuery, data: results, isPending, reset } = useQueryRepository()

  const handleQuery = () => {
    if (!queryText.trim()) return
    runQuery({ id: repositoryId, query: queryText })
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleQuery()
    }
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask anything about this repository..."
            className="pl-9 pr-24"
            disabled={isPending}
          />
          <Button
            size="sm"
            className="absolute right-1 top-1/2 -translate-y-1/2 h-7"
            onClick={handleQuery}
            disabled={isPending || !queryText.trim()}
          >
            {isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Ask'}
          </Button>
        </div>

        {/* Example queries */}
        {!results && (
          <div className="flex flex-wrap gap-2">
            {EXAMPLE_QUERIES.map((q) => (
              <button
                key={q}
                onClick={() => setQueryText(q)}
                className="text-xs text-muted-foreground hover:text-foreground border rounded-full px-3 py-1 transition-colors hover:border-primary"
              >
                {q}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Results */}
      {results && results.results.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs text-muted-foreground">
              {results.results.length} results for &ldquo;{results.query}&rdquo;
            </p>
            <button onClick={reset} className="text-xs text-muted-foreground hover:text-foreground">
              Clear
            </button>
          </div>
          {results.results.map((result, i) => (
            <ResultCard key={i} result={result} />
          ))}
        </div>
      )}

      {results && results.results.length === 0 && (
        <div className="text-center py-8 text-muted-foreground">
          <Search className="h-8 w-8 mx-auto mb-2 opacity-50" />
          <p className="text-sm">No results found. Try a different query.</p>
        </div>
      )}
    </div>
  )
}

function ResultCard({ result }: { result: QueryResult }) {
  const [expanded, setExpanded] = useState(false)
  const Icon = CHUNK_TYPE_ICONS[result.chunkType] || Code2
  const score = Math.round(result.similarityScore * 100)

  return (
    <Card className="overflow-hidden">
      <CardContent className="p-4 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <Icon className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
            <Badge variant="outline" className="text-[10px]">{result.chunkType}</Badge>
            {result.metadata?.filePath != null && (
              <span className="text-xs text-muted-foreground truncate">
                {String(result.metadata.filePath)}
              </span>
            )}
          </div>
          <span className={cn(
            'text-xs font-medium shrink-0',
            score >= 80 ? 'text-emerald-500' : score >= 60 ? 'text-amber-500' : 'text-muted-foreground',
          )}>
            {score}%
          </span>
        </div>

        <div className={cn('text-xs font-mono bg-muted/50 rounded p-2 overflow-hidden', !expanded && 'max-h-24')}>
          <pre className="whitespace-pre-wrap break-all">{result.content}</pre>
        </div>

        {result.content.length > 300 && (
          <button
            onClick={() => setExpanded(!expanded)}
            className="text-xs text-primary hover:underline"
          >
            {expanded ? 'Show less' : 'Show more'}
          </button>
        )}
      </CardContent>
    </Card>
  )
}
