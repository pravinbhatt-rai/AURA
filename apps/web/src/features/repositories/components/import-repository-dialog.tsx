'use client'

import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Loader2, GitBranch, AlertCircle } from 'lucide-react'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { cn } from '@/lib/utils'
import { useImportRepository } from '@/hooks/use-repositories'

// Normalize any GitHub URL to https://github.com/owner/repo
function normalizeGithubUrl(raw: string): string {
  try {
    const url = new URL(raw.trim())
    if (!url.hostname.endsWith('github.com')) return raw
    const parts = url.pathname.replace(/^\//, '').split('/')
    if (parts.length < 2) return raw
    return `https://github.com/${parts[0]}/${(parts[1] ?? '').replace(/\.git$/, '')}`
  } catch {
    return raw
  }
}

const importSchema = z.object({
  githubUrl: z
    .string()
    .min(1, 'GitHub URL is required')
    .refine(
      (v) => /^https:\/\/(?:www\.)?github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+/.test(v),
      'Must be a GitHub repository URL (e.g. https://github.com/owner/repo)'
    ),
  branch: z.string().optional(),
})

type ImportFormData = z.infer<typeof importSchema>

interface ImportRepositoryDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  projectId: string
}

export function ImportRepositoryDialog({ open, onOpenChange, projectId }: ImportRepositoryDialogProps) {
  const { mutate: importRepo, isPending } = useImportRepository()

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
  } = useForm<ImportFormData>({
    resolver: zodResolver(importSchema),
    defaultValues: { githubUrl: '', branch: '' },
  })

  const onSubmit = (data: ImportFormData) => {
    importRepo(
      {
        githubUrl: normalizeGithubUrl(data.githubUrl),
        projectId,
        branch: data.branch || 'main',
      },
      {
        onSuccess: () => {
          reset()
          onOpenChange(false)
        },
      },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <GitBranch className="h-5 w-5 text-violet-500" />
            Import Repository
          </DialogTitle>
          <DialogDescription>
            Import a GitHub repository for AI agent analysis. Aura will scan the codebase,
            detect agent frameworks, and build a knowledge graph.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 mt-2">
          <div className="space-y-2">
            <Label htmlFor="githubUrl">GitHub Repository URL</Label>
            <Input
              id="githubUrl"
              placeholder="https://github.com/owner/repository"
              disabled={isPending}
              className={cn(errors.githubUrl && 'border-destructive')}
              {...register('githubUrl')}
            />
            {errors.githubUrl && (
              <p className="flex items-center gap-1 text-xs text-destructive">
                <AlertCircle className="h-3 w-3" />
                {errors.githubUrl.message}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="branch">
              Branch <span className="text-muted-foreground font-normal">(optional)</span>
            </Label>
            <Input
              id="branch"
              placeholder="main"
              disabled={isPending}
              {...register('branch')}
            />
          </div>

          <div className="rounded-md bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800 p-3">
            <p className="text-xs text-blue-700 dark:text-blue-300">
              Aura will clone the repository, parse all code files, detect AI agent frameworks
              (LangGraph, CrewAI, OpenAI Agents, PydanticAI), extract prompts and tools,
              build a knowledge graph, and generate semantic embeddings for intelligent querying.
            </p>
          </div>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)} disabled={isPending}>
              Cancel
            </Button>
            <Button type="submit" disabled={isPending}>
              {isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin mr-2" />
                  Importing...
                </>
              ) : (
                'Import Repository'
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}
