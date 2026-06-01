import { Suspense } from 'react'
import { CopilotSessionPage } from './session-page'

interface Props {
  params: Promise<{ sessionId: string }>
}

export default async function SessionPage({ params }: Props) {
  const { sessionId } = await params
  return (
    <Suspense fallback={null}>
      <CopilotSessionPage sessionId={sessionId} />
    </Suspense>
  )
}
