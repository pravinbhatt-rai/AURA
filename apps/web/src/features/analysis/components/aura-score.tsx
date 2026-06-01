'use client'

import { cn } from '@/lib/utils'

interface ScoreDimension {
  dimension: string
  score: number
}

interface AuraScoreProps {
  score: number
  scores?: ScoreDimension[]
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

const SCORE_CONFIG = {
  90: { grade: 'A', color: 'text-emerald-500', ring: 'stroke-emerald-500', bg: 'bg-emerald-500/10', label: 'Excellent' },
  80: { grade: 'B', color: 'text-blue-500', ring: 'stroke-blue-500', bg: 'bg-blue-500/10', label: 'Good' },
  70: { grade: 'C', color: 'text-amber-500', ring: 'stroke-amber-500', bg: 'bg-amber-500/10', label: 'Fair' },
  60: { grade: 'D', color: 'text-orange-500', ring: 'stroke-orange-500', bg: 'bg-orange-500/10', label: 'Poor' },
  0:  { grade: 'F', color: 'text-red-500', ring: 'stroke-red-500', bg: 'bg-red-500/10', label: 'Critical' },
}

function getConfig(score: number) {
  for (const [threshold, config] of Object.entries(SCORE_CONFIG).reverse()) {
    if (score >= Number(threshold)) return config
  }
  return SCORE_CONFIG[0]
}

const DIMENSION_LABELS: Record<string, string> = {
  security: 'Security',
  reliability: 'Reliability',
  cost: 'Cost',
  model: 'Models',
  prompt: 'Prompts',
  tool: 'Tools',
  overall: 'Overall',
}

export function AuraScore({ score, scores, size = 'md', className }: AuraScoreProps) {
  const config = getConfig(score)
  const radius = size === 'lg' ? 52 : size === 'md' ? 40 : 30
  const stroke = size === 'lg' ? 8 : 6
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (score / 100) * circumference

  const svgSize = (radius + stroke) * 2 + 4
  const center = svgSize / 2

  const textSizes = {
    sm: { score: 'text-2xl', grade: 'text-xs' },
    md: { score: 'text-4xl', grade: 'text-sm' },
    lg: { score: 'text-6xl', grade: 'text-base' },
  }

  return (
    <div className={cn('flex flex-col items-center gap-4', className)}>
      {/* Ring chart */}
      <div className="relative flex items-center justify-center">
        <svg width={svgSize} height={svgSize} className="-rotate-90">
          {/* Background ring */}
          <circle
            cx={center} cy={center} r={radius}
            fill="none"
            strokeWidth={stroke}
            className="stroke-muted"
          />
          {/* Score ring */}
          <circle
            cx={center} cy={center} r={radius}
            fill="none"
            strokeWidth={stroke}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            strokeLinecap="round"
            className={cn('transition-all duration-700', config.ring)}
          />
        </svg>
        <div className="absolute flex flex-col items-center">
          <span className={cn('font-bold leading-none', textSizes[size].score, config.color)}>
            {Math.round(score)}
          </span>
          <span className={cn('font-semibold', textSizes[size].grade, config.color)}>
            Grade {config.grade}
          </span>
        </div>
      </div>

      <p className={cn('font-medium', config.color)}>{config.label}</p>

      {/* Dimension scores */}
      {scores && scores.length > 0 && (
        <div className="w-full space-y-2">
          {scores
            .filter(s => s.dimension !== 'overall')
            .sort((a, b) => a.score - b.score)
            .map((s) => {
              const cfg = getConfig(s.score)
              return (
                <div key={s.dimension} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-muted-foreground">{DIMENSION_LABELS[s.dimension] || s.dimension}</span>
                    <span className={cn('font-medium', cfg.color)}>{Math.round(s.score)}</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                    <div
                      className={cn('h-full rounded-full transition-all duration-500', cfg.ring.replace('stroke-', 'bg-'))}
                      style={{ width: `${s.score}%` }}
                    />
                  </div>
                </div>
              )
            })}
        </div>
      )}
    </div>
  )
}
