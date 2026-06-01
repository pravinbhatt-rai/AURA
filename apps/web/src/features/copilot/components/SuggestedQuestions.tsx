'use client'

import {
  DollarSign,
  Cpu,
  Network,
  AlertTriangle,
  Activity,
  Wrench,
  Shield,
  Zap,
} from 'lucide-react'
import { cn } from '@/lib/utils'

interface SuggestedQuestion {
  text: string
  category: string
  Icon: React.ElementType
  color: string
}

const DEFAULT_QUESTIONS: SuggestedQuestion[] = [
  {
    text: 'Why is my agent expensive?',
    category: 'Cost',
    Icon: DollarSign,
    color: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
  },
  {
    text: 'Which model should I downgrade?',
    category: 'Cost',
    Icon: Cpu,
    color: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
  },
  {
    text: 'Show architecture bottlenecks',
    category: 'Architecture',
    Icon: Network,
    color: 'text-violet-400 bg-violet-500/10 border-violet-500/20',
  },
  {
    text: 'What prompts are risky?',
    category: 'Security',
    Icon: Shield,
    color: 'text-red-400 bg-red-500/10 border-red-500/20',
  },
  {
    text: 'Explain the deployment health',
    category: 'Deployment',
    Icon: Activity,
    color: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
  },
  {
    text: 'Which tools are failing?',
    category: 'Performance',
    Icon: Wrench,
    color: 'text-orange-400 bg-orange-500/10 border-orange-500/20',
  },
  {
    text: 'What are the top performance issues?',
    category: 'Performance',
    Icon: Zap,
    color: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
  },
  {
    text: 'List all security vulnerabilities',
    category: 'Security',
    Icon: AlertTriangle,
    color: 'text-red-400 bg-red-500/10 border-red-500/20',
  },
]

interface SuggestedQuestionsProps {
  onSelect: (question: string) => void
  questions?: SuggestedQuestion[]
  className?: string
  variant?: 'grid' | 'chips'
  limit?: number
}

export function SuggestedQuestions({
  onSelect,
  questions = DEFAULT_QUESTIONS,
  className,
  variant = 'grid',
  limit,
}: SuggestedQuestionsProps) {
  const displayQuestions = limit ? questions.slice(0, limit) : questions

  if (variant === 'chips') {
    return (
      <div className={cn('flex flex-wrap gap-2', className)}>
        {displayQuestions.map((q) => {
          const Icon = q.Icon
          return (
            <button
              key={q.text}
              onClick={() => onSelect(q.text)}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium',
                'transition-all duration-150 hover:scale-[1.02] active:scale-[0.98]',
                q.color,
                'hover:brightness-125',
              )}
            >
              <Icon className="h-3 w-3 shrink-0" />
              {q.text}
            </button>
          )
        })}
      </div>
    )
  }

  return (
    <div className={cn('grid grid-cols-1 gap-2 sm:grid-cols-2', className)}>
      {displayQuestions.map((q) => {
        const Icon = q.Icon
        return (
          <button
            key={q.text}
            onClick={() => onSelect(q.text)}
            className={cn(
              'group flex items-center gap-3 rounded-xl border p-3 text-left',
              'transition-all duration-150 hover:scale-[1.01] active:scale-[0.99]',
              'border-slate-700/60 bg-slate-800/40 hover:border-slate-600 hover:bg-slate-800/80',
            )}
          >
            <div
              className={cn(
                'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border',
                q.color,
              )}
            >
              <Icon className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium text-slate-200 group-hover:text-white transition-colors">
                {q.text}
              </p>
              <p className="text-[10px] text-slate-500 mt-0.5">{q.category}</p>
            </div>
          </button>
        )
      })}
    </div>
  )
}
