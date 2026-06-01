'use client'

import { useEffect, useRef } from 'react'
import { cn } from '@/lib/utils'
import { Loader2, Terminal } from 'lucide-react'
import type { DeploymentLog } from '@/types/deployment'

interface BuildLogViewerProps {
  logs: DeploymentLog[]
  isStreaming?: boolean
  className?: string
  maxHeight?: string
}

const LEVEL_COLORS = {
  info:    'text-slate-300',
  warning: 'text-amber-400',
  error:   'text-red-400',
  debug:   'text-slate-500',
}

export function BuildLogViewer({
  logs, isStreaming = false, className, maxHeight = '400px',
}: BuildLogViewerProps) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs.length])

  return (
    <div className={cn('rounded-lg border border-slate-800 bg-slate-950 overflow-hidden', className)}>
      <div className="flex items-center gap-2 px-4 py-2 border-b border-slate-800 bg-slate-900">
        <Terminal className="h-3.5 w-3.5 text-slate-400" />
        <span className="text-xs font-medium text-slate-400">Build Log</span>
        {isStreaming && (
          <div className="flex items-center gap-1.5 ml-auto">
            <Loader2 className="h-3 w-3 animate-spin text-emerald-400" />
            <span className="text-[10px] text-emerald-400">Live</span>
          </div>
        )}
      </div>
      <div
        className="overflow-y-auto p-4 font-mono text-xs leading-relaxed"
        style={{ maxHeight }}
      >
        {logs.length === 0 ? (
          <p className="text-slate-600">Waiting for log output...</p>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="flex gap-3">
              <span className="text-slate-600 shrink-0 tabular-nums">
                {new Date(log.createdAt).toLocaleTimeString()}
              </span>
              <span className={cn(LEVEL_COLORS[log.level] || 'text-slate-300')}>
                {log.message}
              </span>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
