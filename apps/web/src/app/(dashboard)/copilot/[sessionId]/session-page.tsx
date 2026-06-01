'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useCopilotStore } from '@/store/copilot.store'
import { useCopilotMessages, useCopilotSessions } from '@/hooks/use-copilot-sessions'
import { CopilotLayout } from '@/features/copilot/components/CopilotLayout'

interface CopilotSessionPageProps {
  sessionId: string
}

export function CopilotSessionPage({ sessionId }: CopilotSessionPageProps) {
  const router = useRouter()
  const { sessions, setActiveSession } = useCopilotStore()

  // Ensure sessions are loaded
  const { isLoading: sessionsLoading } = useCopilotSessions()

  // Load messages for this session
  const { isLoading: messagesLoading, isError } = useCopilotMessages(sessionId)

  // Set active session in store when sessions load
  useEffect(() => {
    if (!sessionsLoading && sessions.length > 0) {
      const session = sessions.find((s) => s.id === sessionId)
      if (session) {
        setActiveSession(session)
      }
    }
  }, [sessions, sessionsLoading, sessionId, setActiveSession])

  // Handle session not found
  useEffect(() => {
    if (!sessionsLoading && !messagesLoading && isError) {
      router.replace('/copilot')
    }
  }, [sessionsLoading, messagesLoading, isError, router])

  return (
    <div className="-m-4 md:-m-6 lg:-m-8 flex flex-col" style={{ height: 'calc(100vh - 64px)' }}>
      <CopilotLayout
        sessionId={sessionId}
        isLoadingMessages={messagesLoading}
      />
    </div>
  )
}
