'use client'

import { cn } from '@/lib/utils'
import type { DeploymentStatus } from '@/types/deployment'
import { CheckCircle, Loader2, Clock, XCircle, Square, Archive } from 'lucide-react'

const CONFIG: Record<DeploymentStatus, {
  icon: React.ElementType
  label: string
  className: string
  pulse: boolean
}> = {
  pending:   { icon: Clock,        label: 'Pending',    className: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400',   pulse: false },
  building:  { icon: Loader2,      label: 'Building',   className: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400', pulse: true },
  deploying: { icon: Loader2,      label: 'Deploying',  className: 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400',     pulse: true },
  running:   { icon: CheckCircle,  label: 'Running',    className: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400', pulse: false },
  failed:    { icon: XCircle,      label: 'Failed',     className: 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400',          pulse: false },
  stopped:   { icon: Square,       label: 'Stopped',    className: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400',     pulse: false },
  archived:  { icon: Archive,      label: 'Archived',   className: 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-500',     pulse: false },
}

interface DeploymentStatusBadgeProps {
  status: DeploymentStatus
  className?: string
}

export function DeploymentStatusBadge({ status, className }: DeploymentStatusBadgeProps) {
  const { icon: Icon, label, className: colorClass, pulse } = CONFIG[status]
  return (
    <span className={cn(
      'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium',
      colorClass, className,
    )}>
      <Icon className={cn('h-3.5 w-3.5', pulse && 'animate-spin')} />
      {label}
    </span>
  )
}
