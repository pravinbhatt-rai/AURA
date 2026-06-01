'use client'

import { Shield, ShieldAlert, ShieldOff, ShieldCheck } from 'lucide-react'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import type { ConfidenceLevel } from '@/types/copilot'

interface ConfidenceBadgeProps {
  confidence?: number
  className?: string
  size?: 'sm' | 'md'
}

function getLevel(confidence: number | undefined): ConfidenceLevel {
  if (confidence === undefined || confidence === null) return 'none'
  if (confidence > 0.75) return 'high'
  if (confidence >= 0.5) return 'medium'
  return 'low'
}

const CONFIG: Record<
  ConfidenceLevel,
  {
    label: string
    Icon: React.ElementType
    className: string
    description: string
  }
> = {
  high: {
    label: 'HIGH',
    Icon: ShieldCheck,
    className: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    description:
      'High confidence — this answer is grounded in strong, directly relevant evidence from your repository.',
  },
  medium: {
    label: 'MEDIUM',
    Icon: Shield,
    className: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
    description:
      'Medium confidence — some evidence supports this answer but it may not be fully comprehensive.',
  },
  low: {
    label: 'LOW',
    Icon: ShieldAlert,
    className: 'bg-red-500/15 text-red-400 border-red-500/30',
    description:
      'Low confidence — limited evidence was found. Treat this answer with caution and verify independently.',
  },
  none: {
    label: 'N/A',
    Icon: ShieldOff,
    className: 'bg-slate-700/50 text-slate-500 border-slate-600/30',
    description: 'Confidence could not be determined for this response.',
  },
}

export function ConfidenceBadge({ confidence, className, size = 'sm' }: ConfidenceBadgeProps) {
  const level = getLevel(confidence)
  const { label, Icon, className: levelClass, description } = CONFIG[level]

  return (
    <TooltipProvider delayDuration={200}>
      <Tooltip>
        <TooltipTrigger asChild>
          <span
            className={cn(
              'inline-flex items-center gap-1 rounded-full border font-mono font-semibold tracking-wider select-none cursor-default',
              size === 'sm' ? 'px-1.5 py-0.5 text-[10px]' : 'px-2 py-1 text-xs',
              levelClass,
              className,
            )}
          >
            <Icon className={size === 'sm' ? 'h-2.5 w-2.5' : 'h-3 w-3'} />
            {label}
            {confidence !== undefined && (
              <span className="opacity-70">
                {Math.round(confidence * 100)}%
              </span>
            )}
          </span>
        </TooltipTrigger>
        <TooltipContent side="top" className="max-w-xs text-xs">
          <p className="font-medium mb-1">Confidence: {label}</p>
          <p className="text-muted-foreground">{description}</p>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  )
}
