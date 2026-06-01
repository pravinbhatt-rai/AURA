import { Suspense } from 'react'
import { CopilotHomePage } from './copilot-home'

export const metadata = {
  title: 'Copilot — Aura',
  description: 'AI engineering copilot for your agent repositories',
}

export default function CopilotPage() {
  return (
    <Suspense fallback={null}>
      <CopilotHomePage />
    </Suspense>
  )
}
