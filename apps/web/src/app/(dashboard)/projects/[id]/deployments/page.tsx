'use client'

import { use, useState } from 'react'
import { Plus, Rocket, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { PageHeader } from '@/components/common/ui/page-header'
import { EmptyState } from '@/components/common/ui/empty-state'
import { DeploymentCard } from '@/features/deployments/components/deployment-card'
import { CreateDeploymentDialog } from '@/features/deployments/components/create-deployment-dialog'
import { useDeployments } from '@/hooks/use-deployments'
import { useRepositories } from '@/hooks/use-repositories'

interface PageProps {
  params: Promise<{ id: string }>
}

export default function DeploymentsPage({ params }: PageProps) {
  const { id: projectId } = use(params)
  const [showCreate, setShowCreate] = useState(false)
  const { data: deployments, isLoading } = useDeployments(projectId)
  const { data: repoData } = useRepositories(projectId)
  const repositories = repoData?.items ?? []

  const readyRepos = repositories.filter(r => r.ingestionStatus === 'ready')

  return (
    <>
      <PageHeader
        title="Deployments"
        description="Deploy your AI agents as production-ready REST API endpoints."
        action={
          <Button onClick={() => setShowCreate(true)} disabled={readyRepos.length === 0}>
            <Plus className="h-4 w-4 mr-2" />
            Deploy Agent
          </Button>
        }
      />

      {isLoading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : !deployments || deployments.length === 0 ? (
        <EmptyState
          icon={Rocket}
          title="No deployments yet"
          description={
            readyRepos.length === 0
              ? "Import and analyze a repository first, then deploy it as an API endpoint."
              : "Deploy an analyzed repository as a production AI agent API endpoint."
          }
          action={
            readyRepos.length > 0 ? (
              <Button onClick={() => setShowCreate(true)}>
                <Plus className="h-4 w-4 mr-2" />
                Deploy your first agent
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {deployments.map((dep) => (
            <DeploymentCard key={dep.id} deployment={dep} projectId={projectId} />
          ))}
        </div>
      )}

      {showCreate && (
        <CreateDeploymentDialog
          open={showCreate}
          onOpenChange={setShowCreate}
          projectId={projectId}
          repositoryId={readyRepos[0]?.id ?? ''}
        />
      )}
    </>
  )
}
