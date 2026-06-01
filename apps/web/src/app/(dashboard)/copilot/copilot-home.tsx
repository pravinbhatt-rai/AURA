'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useCopilotStore } from '@/store/copilot.store'
import { useCopilotSessions } from '@/hooks/use-copilot-sessions'
import { CopilotLayout } from '@/features/copilot/components/CopilotLayout'

export function CopilotHomePage() {
  const router = useRouter()
  const { sessions } = useCopilotStore()
  const { isLoading } = useCopilotSessions()

  // Redirect to the most recent session if one exists
  useEffect(() => {
    if (!isLoading && sessions.length > 0) {
      const latest = sessions[0]
      if (latest) {
        router.replace(`/copilot/${latest.id}`)
      }
    }
  }, [sessions, isLoading, router])

  // Show the new chat layout (no session yet)
  // Use negative margins to break out of the container padding and fill the content area
  return (
    <div className="-m-4 md:-m-6 lg:-m-8 flex flex-col" style={{ height: 'calc(100vh - 64px)' }}>
      <CopilotLayout />
    </div>
  )
}
