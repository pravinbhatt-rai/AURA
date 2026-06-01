'use client'

import { cn } from '@/lib/utils'
import { TrendingDown, TrendingUp, Zap, DollarSign } from 'lucide-react'

interface OpportunityScoreProps {
  score: number  // 0-100, higher = more room to improve
  projectedCostSavings?: number | null
  projectedLatencyReduction?: number | null
  projectedReliabilityGain?: number | null
  estimatedMonthlySavings?: number | null
  className?: string
}

function getBandColor(score: number) {
  if (score >= 70) return { text: 'text-red-400', ring: 'stroke-red-400', label: 'High opportunity' }
  if (score >= 40) return { text: 'text-amber-400', ring: 'stroke-amber-400', label: 'Moderate opportunity' }
  return { text: 'text-emerald-400', ring: 'stroke-emerald-400', label: 'Well optimized' }
}

export function OpportunityScore({
  score, projectedCostSavings, projectedLatencyReduction,
  projectedReliabilityGain, estimatedMonthlySavings, className,
}: OpportunityScoreProps) {
  const { text, ring, label } = getBandColor(score)
  const radius = 44
  const stroke = 7
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (score / 100) * circumference
  const svgSize = (radius + stroke) * 2 + 4
  const center = svgSize / 2

  return (
    <div className={cn('space-y-4', className)}>
      <div className="relative flex items-center justify-center">
        <svg width={svgSize} height={svgSize} className="-rotate-90">
          <circle cx={center} cy={center} r={radius} fill="none" strokeWidth={stroke} className="stroke-muted" />
          <circle
            cx={center} cy={center} r={radius}
            fill="none" strokeWidth={stroke}
            strokeDasharray={circumference} strokeDashoffset={offset}
            strokeLinecap="round"
            className={cn('transition-all duration-700', ring)}
          />
        </svg>
        <div className="absolute flex flex-col items-center">
          <span className={cn('text-4xl font-bold leading-none', text)}>{Math.round(score)}</span>
          <span className="text-xs text-muted-foreground mt-0.5">/ 100</span>
        </div>
      </div>
      <p className={cn('text-center text-sm font-medium', text)}>{label}</p>

      {/* Projected improvements */}
      <div className="grid grid-cols-2 gap-2">
        {projectedCostSavings != null && projectedCostSavings > 0 && (
          <div className="rounded-lg bg-emerald-500/10 border border-emerald-500/20 p-2.5 text-center">
            <DollarSign className="h-4 w-4 text-emerald-500 mx-auto mb-1" />
            <p className="text-lg font-bold text-emerald-500">-{Math.round(projectedCostSavings)}%</p>
            <p className="text-[10px] text-muted-foreground">Cost</p>
          </div>
        )}
        {projectedLatencyReduction != null && projectedLatencyReduction > 0 && (
          <div className="rounded-lg bg-blue-500/10 border border-blue-500/20 p-2.5 text-center">
            <Zap className="h-4 w-4 text-blue-500 mx-auto mb-1" />
            <p className="text-lg font-bold text-blue-500">-{Math.round(projectedLatencyReduction)}%</p>
            <p className="text-[10px] text-muted-foreground">Latency</p>
          </div>
        )}
        {projectedReliabilityGain != null && projectedReliabilityGain > 0 && (
          <div className="rounded-lg bg-violet-500/10 border border-violet-500/20 p-2.5 text-center">
            <TrendingUp className="h-4 w-4 text-violet-500 mx-auto mb-1" />
            <p className="text-lg font-bold text-violet-500">+{Math.round(projectedReliabilityGain)}%</p>
            <p className="text-[10px] text-muted-foreground">Reliability</p>
          </div>
        )}
        {estimatedMonthlySavings != null && estimatedMonthlySavings > 0 && (
          <div className="rounded-lg bg-amber-500/10 border border-amber-500/20 p-2.5 text-center">
            <TrendingDown className="h-4 w-4 text-amber-500 mx-auto mb-1" />
            <p className="text-lg font-bold text-amber-500">${estimatedMonthlySavings.toFixed(0)}</p>
            <p className="text-[10px] text-muted-foreground">Saved/mo</p>
          </div>
        )}
      </div>
    </div>
  )
}
