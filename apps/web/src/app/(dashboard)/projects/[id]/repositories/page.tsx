'use client'

import { useState } from 'react'
import { use } from 'react'
import { Plus, GitBranch, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { PageHeader } from '@/components/common/ui/page-header'
import { EmptyState } from '@/components/common/ui/empty-state'
import { RepositoryCard } from '@/features/repositories/components/repository-card'
import { ImportRepositoryDialog } from '@/features/repositories/components/import-repository-dialog'
import { useRepositories } from '@/hooks/use-repositories'

interface PageProps {
  params: Promise<{ id: string }>
}

export default function ProjectRepositoriesPage({ params }: PageProps) {
  const { id: projectId } = use(params)
  const [showImport, setShowImport] = useState(false)
  const { data, isLoading } = useRepositories(projectId)

  const repositories = data?.items ?? []

  return (
    <>
      <PageHeader
        title="Repositories"
        description="Connect GitHub repositories to analyze AI agents, extract prompts, and build knowledge graphs."
        action={
          <Button onClick={() => setShowImport(true)}>
            <Plus className="h-4 w-4 mr-2" />
            Import Repository
          </Button>
        }
      />

      {isLoading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : repositories.length === 0 ? (
        <EmptyState
          icon={GitBranch}
          title="No repositories yet"
          description="Import a GitHub repository to start analyzing your AI agents. Aura will automatically detect frameworks, extract prompts, build knowledge graphs, and enable semantic search."
          action={
            <Button onClick={() => setShowImport(true)}>
              <Plus className="h-4 w-4 mr-2" />
              Import your first repository
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {repositories.map((repo) => (
            <RepositoryCard key={repo.id} repository={repo} projectId={projectId} />
          ))}
        </div>
      )}

      <ImportRepositoryDialog
        open={showImport}
        onOpenChange={setShowImport}
        projectId={projectId}
      />
    </>
  )
}
