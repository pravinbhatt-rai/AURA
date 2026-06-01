'use client'

import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Loader2, Rocket, AlertCircle } from 'lucide-react'
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { cn } from '@/lib/utils'
import { useCreateDeployment } from '@/hooks/use-deployments'

const schema = z.object({
  name: z
    .string()
    .min(3, 'Must be at least 3 characters')
    .max(50, 'Must be 50 characters or less')
    .regex(/^[a-z0-9][a-z0-9-]*[a-z0-9]$/, 'Lowercase letters, numbers, and hyphens only'),
  description: z.string().optional(),
})

type FormData = z.infer<typeof schema>

interface CreateDeploymentDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  projectId: string
  repositoryId: string
}

export function CreateDeploymentDialog({
  open, onOpenChange, projectId, repositoryId,
}: CreateDeploymentDialogProps) {
  const { mutate: create, isPending } = useCreateDeployment()
  const { register, handleSubmit, formState: { errors }, reset } = useForm<FormData>({
    resolver: zodResolver(schema),
  })

  const onSubmit = (data: FormData) => {
    create(
      { ...data, projectId, repositoryId },
      { onSuccess: () => { reset(); onOpenChange(false) } },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Rocket className="h-5 w-5 text-indigo-500" />
            Deploy Agent
          </DialogTitle>
          <DialogDescription>
            Aura will build a container from your repository and expose it as a REST API endpoint.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 mt-2">
          <div className="space-y-2">
            <Label htmlFor="name">Deployment Name</Label>
            <Input
              id="name"
              placeholder="research-agent"
              disabled={isPending}
              className={cn(errors.name && 'border-destructive')}
              {...register('name')}
            />
            {errors.name ? (
              <p className="flex items-center gap-1 text-xs text-destructive">
                <AlertCircle className="h-3 w-3" />
                {errors.name.message}
              </p>
            ) : (
              <p className="text-xs text-muted-foreground">
                Your endpoint will be: <span className="font-mono">https://api.aura.run/{'{name}'}</span>
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="description">
              Description <span className="text-muted-foreground font-normal">(optional)</span>
            </Label>
            <Input
              id="description"
              placeholder="Brief description of what this agent does"
              disabled={isPending}
              {...register('description')}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)} disabled={isPending}>
              Cancel
            </Button>
            <Button type="submit" disabled={isPending}>
              {isPending ? (
                <><Loader2 className="h-4 w-4 animate-spin mr-2" />Deploying...</>
              ) : (
                <><Rocket className="h-4 w-4 mr-2" />Deploy</>
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}
