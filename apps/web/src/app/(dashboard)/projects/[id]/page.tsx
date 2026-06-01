"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useProject, useUpdateProject, useDeleteProject, useArchiveProject } from "@/hooks/use-projects";
import { useRepositories } from "@/hooks/use-repositories";
import { useDeployments } from "@/hooks/use-deployments";
import { useAuthStore } from "@/store/auth.store";
import { updateProjectSchema, type UpdateProjectInput } from "@/lib/validations";
import { ProjectStats } from "@/features/projects/components/project-stats";
import { ProjectMembersList } from "@/features/projects/components/project-members-list";
import { StatusBadge } from "@/components/common/ui/status-badge";
import { ConfirmDialog } from "@/components/common/ui/confirm-dialog";
import { ImportRepositoryDialog } from "@/features/repositories/components/import-repository-dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  AlertTriangle, ArrowLeft, Archive, ArrowRight, Bot,
  Edit2, Save, Trash2, X, Loader2, Cpu, GitBranch,
  Plus, Rocket, CheckCircle2, XCircle, Clock, BarChart3,
  FlaskConical, Zap,
} from "lucide-react";
import Link from "next/link";
import { cn, formatRelativeTime } from "@/lib/utils";
import type { Deployment, DeploymentStatus } from "@/types/deployment";

const DEPLOY_STATUS: Record<DeploymentStatus, { color: string; dot: string; label: string }> = {
  running:   { color: "text-green-400",  dot: "bg-green-400",  label: "Running" },
  building:  { color: "text-blue-400",   dot: "bg-blue-400 animate-pulse",   label: "Building" },
  deploying: { color: "text-blue-400",   dot: "bg-blue-400 animate-pulse",   label: "Deploying" },
  pending:   { color: "text-slate-400",  dot: "bg-slate-400",  label: "Pending" },
  failed:    { color: "text-red-400",    dot: "bg-red-400",    label: "Failed" },
  stopped:   { color: "text-slate-500",  dot: "bg-slate-500",  label: "Stopped" },
  archived:  { color: "text-slate-600",  dot: "bg-slate-600",  label: "Archived" },
};

export default function ProjectDetailPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;

  const { project, isLoading } = useProject(id);
  const { user } = useAuthStore();
  const { updateProject, isPending: isUpdating } = useUpdateProject();
  const { deleteProject, isPending: isDeleting } = useDeleteProject();
  const { archiveProject, isPending: isArchiving } = useArchiveProject();

  const { data: repoData, isLoading: reposLoading } = useRepositories(id);
  const { data: deployments, isLoading: deploymentsLoading } = useDeployments(id);

  const [isEditing, setIsEditing] = useState(false);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [showArchiveDialog, setShowArchiveDialog] = useState(false);
  const [showImport, setShowImport] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<UpdateProjectInput>({
    resolver: zodResolver(updateProjectSchema),
    values: {
      name: project?.name ?? "",
      description: project?.description ?? "",
      githubUrl: project?.githubUrl ?? "",
    },
  });

  const currentUserMember = project?.members?.find((m) => m.userId === user?.id);
  const currentUserRole = currentUserMember?.role ?? (project?.ownerId === user?.id ? "owner" : "viewer");
  const canEdit = currentUserRole === "owner" || currentUserRole === "admin";

  const repos = repoData?.items ?? [];
  const readyRepos = repos.filter((r) => r.ingestionStatus === "ready");
  const deployList: Deployment[] = (deployments as Deployment[] | undefined) ?? [];
  const runningDeps = deployList.filter((d) => d.status === "running");

  const onSubmit = (data: UpdateProjectInput) => {
    updateProject(
      { id, data: { ...data, githubUrl: data.githubUrl || undefined } },
      { onSuccess: () => setIsEditing(false) },
    );
  };

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-16 w-full" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}
        </div>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-center">
        <p className="text-lg font-semibold">Project not found</p>
        <p className="text-muted-foreground text-sm mt-1">
          This project doesn&apos;t exist or you don&apos;t have access.
        </p>
        <Button asChild className="mt-4" variant="outline">
          <Link href="/projects"><ArrowLeft className="h-4 w-4 mr-2" />Back to projects</Link>
        </Button>
      </div>
    );
  }

  return (
    <>
      <div className="space-y-6 animate-fade-in">
        {/* Breadcrumb */}
        <Button variant="ghost" size="sm" asChild className="-ml-2 text-muted-foreground">
          <Link href="/projects"><ArrowLeft className="h-4 w-4 mr-1.5" />Projects</Link>
        </Button>

        {/* Header */}
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-3 flex-wrap">
              <h1 className="text-2xl font-bold truncate">{project.name}</h1>
              <StatusBadge status={project.status} />
            </div>
            {project.description && (
              <p className="text-muted-foreground mt-1 text-sm">{project.description}</p>
            )}
          </div>
          {canEdit && (
            <Button
              variant="outline" size="sm"
              onClick={() => { setIsEditing(!isEditing); if (isEditing) reset(); }}
            >
              {isEditing ? <><X className="h-3.5 w-3.5 mr-1.5" />Cancel</> : <><Edit2 className="h-3.5 w-3.5 mr-1.5" />Edit</>}
            </Button>
          )}
        </div>

        {/* Stats bar */}
        <ProjectStats project={project} />

        {/* Tabs */}
        <Tabs defaultValue="overview">
          <TabsList>
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="members">Members ({project.memberCount})</TabsTrigger>
            {canEdit && <TabsTrigger value="settings">Settings</TabsTrigger>}
          </TabsList>

          {/* ── OVERVIEW TAB ── */}
          <TabsContent value="overview" className="mt-6 space-y-6">

            {/* Feature cards */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {/* Repositories */}
              <Link href={`/projects/${id}/repositories`}>
                <Card className="hover:shadow-md hover:border-violet-500/40 transition-all cursor-pointer group">
                  <CardContent className="p-5">
                    <div className="flex items-center justify-between mb-3">
                      <div className="h-9 w-9 rounded-lg bg-violet-500/10 flex items-center justify-center">
                        <GitBranch className="h-5 w-5 text-violet-400" />
                      </div>
                      <ArrowRight className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                    <p className="font-semibold text-sm">Repositories</p>
                    <p className="text-muted-foreground text-xs mt-0.5">Import & analyze GitHub repos</p>
                    <div className="mt-3 flex items-center gap-2">
                      {reposLoading ? (
                        <Skeleton className="h-5 w-16" />
                      ) : (
                        <>
                          <span className="text-xl font-bold">{repos.length}</span>
                          <span className="text-xs text-muted-foreground">
                            {readyRepos.length} ready
                          </span>
                        </>
                      )}
                    </div>
                  </CardContent>
                </Card>
              </Link>

              {/* Deployments */}
              <Link href={`/projects/${id}/deployments`}>
                <Card className="hover:shadow-md hover:border-green-500/40 transition-all cursor-pointer group">
                  <CardContent className="p-5">
                    <div className="flex items-center justify-between mb-3">
                      <div className="h-9 w-9 rounded-lg bg-green-500/10 flex items-center justify-center">
                        <Rocket className="h-5 w-5 text-green-400" />
                      </div>
                      <ArrowRight className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                    <p className="font-semibold text-sm">Deployments</p>
                    <p className="text-muted-foreground text-xs mt-0.5">Deploy agents as REST endpoints</p>
                    <div className="mt-3 flex items-center gap-2">
                      {deploymentsLoading ? (
                        <Skeleton className="h-5 w-16" />
                      ) : (
                        <>
                          <span className="text-xl font-bold">{deployList.length}</span>
                          <span className="text-xs text-green-400">
                            {runningDeps.length} running
                          </span>
                        </>
                      )}
                    </div>
                  </CardContent>
                </Card>
              </Link>

              {/* Analysis — link to first ready repo's analysis, or repos page */}
              <Link href={readyRepos[0] ? `/projects/${id}/repositories/${readyRepos[0].id}/analysis` : `/projects/${id}/repositories`}>
                <Card className="hover:shadow-md hover:border-blue-500/40 transition-all cursor-pointer group">
                  <CardContent className="p-5">
                    <div className="flex items-center justify-between mb-3">
                      <div className="h-9 w-9 rounded-lg bg-blue-500/10 flex items-center justify-center">
                        <BarChart3 className="h-5 w-5 text-blue-400" />
                      </div>
                      <ArrowRight className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                    <p className="font-semibold text-sm">Analysis</p>
                    <p className="text-muted-foreground text-xs mt-0.5">Code intelligence & capabilities</p>
                    <div className="mt-3 flex items-center gap-2">
                      <span className="text-xl font-bold">{readyRepos.length}</span>
                      <span className="text-xs text-muted-foreground">repos ready to analyze</span>
                    </div>
                  </CardContent>
                </Card>
              </Link>

              {/* Evaluation */}
              <Link href={readyRepos[0] ? `/projects/${id}/repositories/${readyRepos[0].id}/evaluation` : `/projects/${id}/repositories`}>
                <Card className="hover:shadow-md hover:border-amber-500/40 transition-all cursor-pointer group">
                  <CardContent className="p-5">
                    <div className="flex items-center justify-between mb-3">
                      <div className="h-9 w-9 rounded-lg bg-amber-500/10 flex items-center justify-center">
                        <FlaskConical className="h-5 w-5 text-amber-400" />
                      </div>
                      <ArrowRight className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                    <p className="font-semibold text-sm">Evaluation</p>
                    <p className="text-muted-foreground text-xs mt-0.5">Quality scoring & certification</p>
                    <div className="mt-3 flex items-center gap-2">
                      <span className="text-xl font-bold">{readyRepos.length}</span>
                      <span className="text-xs text-muted-foreground">repos ready to evaluate</span>
                    </div>
                  </CardContent>
                </Card>
              </Link>
            </div>

            {/* ── Repositories section ── */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <p className="text-sm font-semibold flex items-center gap-2">
                  <GitBranch className="h-4 w-4 text-violet-400" />
                  Repositories
                </p>
                <div className="flex gap-2">
                  <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => setShowImport(true)}>
                    <Plus className="h-3.5 w-3.5 mr-1" />Import
                  </Button>
                  <Button size="sm" variant="ghost" className="h-7 text-xs" asChild>
                    <Link href={`/projects/${id}/repositories`}>View all<ArrowRight className="h-3 w-3 ml-1" /></Link>
                  </Button>
                </div>
              </div>

              {reposLoading ? (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {[1, 2].map(i => <Skeleton key={i} className="h-20" />)}
                </div>
              ) : repos.length === 0 ? (
                <Card className="border-dashed">
                  <CardContent className="flex flex-col items-center py-8 text-center">
                    <GitBranch className="h-8 w-8 text-muted-foreground/50 mb-2" />
                    <p className="text-sm text-muted-foreground">No repositories yet</p>
                    <Button size="sm" variant="outline" className="mt-3" onClick={() => setShowImport(true)}>
                      <Plus className="h-3.5 w-3.5 mr-1.5" />Import a GitHub repository
                    </Button>
                  </CardContent>
                </Card>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {repos.slice(0, 3).map((repo) => {
                    const isReady = repo.ingestionStatus === "ready";
                    const isActive = ["cloning","scanning","parsing","embedding","graph_building","summarizing"].includes(repo.ingestionStatus);
                    return (
                      <Link key={repo.id} href={`/projects/${id}/repositories/${repo.id}`}>
                        <Card className="hover:shadow-md transition-shadow cursor-pointer group h-full">
                          <CardContent className="p-4">
                            <div className="flex items-start justify-between gap-2">
                              <div className="min-w-0">
                                <p className="font-medium text-sm truncate group-hover:text-primary transition-colors">{repo.name}</p>
                                {repo.primaryLanguage && (
                                  <p className="text-[11px] text-muted-foreground">{repo.primaryLanguage}</p>
                                )}
                              </div>
                              <Badge
                                variant={isReady ? "default" : "secondary"}
                                className={cn("shrink-0 text-[10px]", isActive && "animate-pulse")}
                              >
                                {repo.ingestionStatus === "ready" ? "Ready" :
                                 isActive ? "Processing..." : repo.ingestionStatus}
                              </Badge>
                            </div>
                            {repo.detectedFrameworks.length > 0 && (
                              <div className="flex flex-wrap gap-1 mt-2">
                                {repo.detectedFrameworks.slice(0, 3).map(fw => (
                                  <span key={fw} className="text-[10px] bg-muted rounded-full px-1.5 py-0.5">{fw}</span>
                                ))}
                              </div>
                            )}
                            {isReady && (
                              <div className="flex gap-2 mt-2">
                                <Link
                                  href={`/projects/${id}/repositories/${repo.id}/analysis`}
                                  className="text-[11px] text-blue-400 hover:text-blue-300 flex items-center gap-0.5"
                                  onClick={e => e.stopPropagation()}
                                >
                                  <BarChart3 className="h-3 w-3" />Analysis
                                </Link>
                                <Link
                                  href={`/projects/${id}/repositories/${repo.id}/evaluation`}
                                  className="text-[11px] text-amber-400 hover:text-amber-300 flex items-center gap-0.5"
                                  onClick={e => e.stopPropagation()}
                                >
                                  <FlaskConical className="h-3 w-3" />Evaluation
                                </Link>
                              </div>
                            )}
                          </CardContent>
                        </Card>
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>

            {/* ── Deployments section ── */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <p className="text-sm font-semibold flex items-center gap-2">
                  <Rocket className="h-4 w-4 text-green-400" />
                  Deployments
                </p>
                <Button size="sm" variant="ghost" className="h-7 text-xs" asChild>
                  <Link href={`/projects/${id}/deployments`}>View all<ArrowRight className="h-3 w-3 ml-1" /></Link>
                </Button>
              </div>

              {deploymentsLoading ? (
                <div className="space-y-2">{[1, 2].map(i => <Skeleton key={i} className="h-14" />)}</div>
              ) : deployList.length === 0 ? (
                <Card className="border-dashed">
                  <CardContent className="flex flex-col items-center py-8 text-center">
                    <Rocket className="h-8 w-8 text-muted-foreground/50 mb-2" />
                    <p className="text-sm text-muted-foreground">No deployments yet</p>
                    <Button size="sm" variant="outline" className="mt-3" asChild>
                      <Link href={`/projects/${id}/deployments`}>
                        <Plus className="h-3.5 w-3.5 mr-1.5" />Deploy an agent
                      </Link>
                    </Button>
                  </CardContent>
                </Card>
              ) : (
                <div className="space-y-2">
                  {deployList.slice(0, 4).map((dep) => {
                    const s = DEPLOY_STATUS[dep.status] ?? DEPLOY_STATUS.pending;
                    return (
                      <Link key={dep.id} href={`/projects/${id}/deployments/${dep.id}`}>
                        <div className="flex items-center justify-between p-3 rounded-lg border bg-card hover:bg-muted/50 transition-colors cursor-pointer group">
                          <div className="flex items-center gap-3 min-w-0">
                            <div className={cn("h-2 w-2 rounded-full shrink-0", s.dot)} />
                            <div className="min-w-0">
                              <p className="text-sm font-medium truncate group-hover:text-primary transition-colors">{dep.name}</p>
                              <p className="text-[11px] text-muted-foreground">{dep.slug}{dep.framework ? ` · ${dep.framework}` : ""}</p>
                            </div>
                          </div>
                          <div className="flex items-center gap-3 shrink-0">
                            <span className={cn("text-xs font-medium", s.color)}>{s.label}</span>
                            {dep.lastDeployedAt && (
                              <span className="text-[11px] text-muted-foreground hidden sm:block">
                                {formatRelativeTime(dep.lastDeployedAt)}
                              </span>
                            )}
                            {dep.endpointUrl && dep.status === "running" && (
                              <Badge variant="outline" className="text-[10px] font-mono px-1.5 py-0 text-green-400 border-green-500/30">
                                live
                              </Badge>
                            )}
                          </div>
                        </div>
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          </TabsContent>

          {/* ── MEMBERS TAB ── */}
          <TabsContent value="members" className="mt-6">
            <ProjectMembersList projectId={id} currentUserRole={currentUserRole} />
          </TabsContent>

          {/* ── SETTINGS TAB ── */}
          {canEdit && (
            <TabsContent value="settings" className="mt-6 space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Project settings</CardTitle>
                  <CardDescription>Update your project details and configuration</CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
                    <div className="space-y-2">
                      <Label htmlFor="name">Project name</Label>
                      <Input id="name" disabled={isUpdating}
                        className={cn(errors.name && "border-destructive")}
                        {...register("name")} />
                      {errors.name && <p className="text-xs text-destructive">{errors.name.message}</p>}
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="description">Description</Label>
                      <Textarea id="description" rows={3} className="resize-none" disabled={isUpdating} {...register("description")} />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="githubUrl">GitHub repository</Label>
                      <Input id="githubUrl" placeholder="https://github.com/org/repo"
                        disabled={isUpdating}
                        className={cn(errors.githubUrl && "border-destructive")}
                        {...register("githubUrl")} />
                      {errors.githubUrl && <p className="text-xs text-destructive">{errors.githubUrl.message}</p>}
                    </div>
                    <Button type="submit" disabled={isUpdating || !isDirty}>
                      {isUpdating ? <><Loader2 className="h-4 w-4 animate-spin" />Saving...</> : <><Save className="h-4 w-4" />Save changes</>}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              <Card className="border-destructive/30">
                <CardHeader>
                  <div className="flex items-center gap-2 text-destructive">
                    <AlertTriangle className="h-4 w-4" />
                    <CardTitle className="text-base">Danger zone</CardTitle>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {project.status !== "archived" && (
                    <div className="flex items-center justify-between p-3 rounded-lg border border-amber-200 bg-amber-50 dark:border-amber-900/50 dark:bg-amber-900/10">
                      <div>
                        <p className="text-sm font-medium">Archive project</p>
                        <p className="text-xs text-muted-foreground">Hide from view but preserve all data</p>
                      </div>
                      <Button variant="outline" size="sm"
                        className="border-amber-300 text-amber-700 hover:bg-amber-100 dark:border-amber-700 dark:text-amber-400"
                        onClick={() => setShowArchiveDialog(true)} disabled={isArchiving}>
                        <Archive className="h-3.5 w-3.5 mr-1.5" />Archive
                      </Button>
                    </div>
                  )}
                  <div className="flex items-center justify-between p-3 rounded-lg border border-red-200 bg-red-50 dark:border-red-900/50 dark:bg-red-900/10">
                    <div>
                      <p className="text-sm font-medium">Delete project</p>
                      <p className="text-xs text-muted-foreground">Permanently remove all project data</p>
                    </div>
                    <Button variant="destructive" size="sm"
                      onClick={() => setShowDeleteDialog(true)} disabled={isDeleting}>
                      <Trash2 className="h-3.5 w-3.5 mr-1.5" />Delete
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>
          )}
        </Tabs>
      </div>

      <ImportRepositoryDialog
        projectId={id}
        open={showImport}
        onOpenChange={setShowImport}
      />

      <ConfirmDialog
        open={showDeleteDialog}
        onOpenChange={setShowDeleteDialog}
        title="Delete project"
        description={`Permanently delete "${project.name}"? All data including members and configurations will be removed.`}
        confirmLabel="Delete project"
        variant="destructive"
        isLoading={isDeleting}
        onConfirm={() => { deleteProject(id, { onSuccess: () => router.push("/projects") }); }}
      />

      <ConfirmDialog
        open={showArchiveDialog}
        onOpenChange={setShowArchiveDialog}
        title="Archive project"
        description={`Archive "${project.name}"? You can restore it later from the archived projects view.`}
        confirmLabel="Archive"
        isLoading={isArchiving}
        onConfirm={() => { archiveProject(id); setShowArchiveDialog(false); }}
      />
    </>
  );
}
