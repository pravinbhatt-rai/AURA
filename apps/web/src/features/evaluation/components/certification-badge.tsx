'use client'

import { cn } from '@/lib/utils'
import type { CertificationLevel } from '@/types/evaluation'

const CERT_CONFIG: Record<CertificationLevel, {
  emoji: string
  label: string
  gradient: string
  border: string
  text: string
  description: string
}> = {
  elite:    { emoji: '🏆', label: 'Elite',    gradient: 'from-violet-500 to-purple-600',  border: 'border-violet-400', text: 'text-violet-300', description: 'Exceptional quality. Production-ready at any scale.' },
  platinum: { emoji: '💎', label: 'Platinum', gradient: 'from-blue-400 to-cyan-500',      border: 'border-blue-400',   text: 'text-blue-300',   description: 'Highly reliable and secure. Production-ready.' },
  gold:     { emoji: '🥇', label: 'Gold',     gradient: 'from-amber-400 to-yellow-500',   border: 'border-amber-400',  text: 'text-amber-300',  description: 'Strong performance with minor areas for improvement.' },
  silver:   { emoji: '🥈', label: 'Silver',   gradient: 'from-slate-300 to-slate-400',    border: 'border-slate-400',  text: 'text-slate-300',  description: 'Solid foundation with measurable improvement opportunities.' },
  bronze:   { emoji: '🥉', label: 'Bronze',   gradient: 'from-orange-600 to-amber-700',   border: 'border-orange-400', text: 'text-orange-300', description: 'Functional but requires improvements before production.' },
  none:     { emoji: '—',  label: 'Not Certified', gradient: 'from-slate-600 to-slate-700', border: 'border-slate-600', text: 'text-slate-400', description: 'Significant improvements needed.' },
}

interface CertificationBadgeProps {
  level: CertificationLevel
  certificateId?: string
  overallScore?: number
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

export function CertificationBadge({
  level, certificateId, overallScore, size = 'md', className
}: CertificationBadgeProps) {
  const cfg = CERT_CONFIG[level]

  if (size === 'sm') {
    return (
      <div className={cn('inline-flex items-center gap-1.5 rounded-full border px-3 py-1', cfg.border, className)}>
        <span className="text-base">{cfg.emoji}</span>
        <span className={cn('text-xs font-semibold', cfg.text)}>Aura {cfg.label}</span>
      </div>
    )
  }

  return (
    <div className={cn(
      'relative overflow-hidden rounded-2xl border-2 p-6 text-center space-y-3',
      cfg.border,
      'bg-gradient-to-br from-slate-900 to-slate-950',
      className,
    )}>
      {/* Background glow */}
      <div className={cn('absolute inset-0 opacity-10 bg-gradient-to-br', cfg.gradient)} />

      <div className="relative space-y-2">
        <div className={cn('text-5xl', size === 'lg' ? 'text-7xl' : '')}>
          {cfg.emoji}
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-500">Aura Certified</p>
          <h2 className={cn('font-bold', cfg.text, size === 'lg' ? 'text-4xl' : 'text-2xl')}>
            {cfg.label}
          </h2>
        </div>
        {overallScore != null && (
          <p className="text-sm text-slate-400">Score: <span className={cn('font-bold', cfg.text)}>{Math.round(overallScore)}/100</span></p>
        )}
        <p className="text-xs text-slate-500 max-w-xs mx-auto">{cfg.description}</p>
        {certificateId && (
          <p className="text-[10px] font-mono text-slate-600">{certificateId}</p>
        )}
      </div>
    </div>
  )
}
