"use client";

import { useState } from "react";
import Link from "next/link";
import { useAuthStore } from "@/store/auth.store";
import { useProjects } from "@/hooks/use-projects";

import { StatCard } from "@/components/common/ui/stat-card";
import { StatCardSkeleton } from "@/components/common/ui/loading-skeleton";
import { ProjectCard } from "@/features/projects/components/project-card";
import { CreateProjectDialog } from "@/features/projects/components/create-project-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  FolderOpen,
  Plus,
  Github,
  Activity,
  Users,


  Rocket,
  ArrowRight,
} from "lucide-react";

export default function DashboardPage() {
  const { user } = useAuthStore();
  const [showCreateDialog, setShowCreateDialog] = useState(false);

  const { projects, isLoading } = useProjects({ limit: 6 });
  const { projects: activeProjects, isLoading: isLoadingActive } = useProjects({
    status: "active",
    limit: 100,
  });

  const totalProjects = projects.length;
  const activeCount = activeProjects.length;
  const recentProjects = projects.slice(0, 5);

  const greeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return "Good morning";
    if (hour < 18) return "Good afternoon";
    return "Good evening";
  };

  return (
    <>
      <div className="space-y-8 animate-fade-in">
        {/* Welcome header */}
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">
              {greeting()}, {user?.firstName ?? "there"} 👋
            </h1>
            <p className="text-muted-foreground mt-1 text-sm">
              Here&apos;s what&apos;s happening with your AI agents today.
            </p>
          </div>
          <Button onClick={() => setShowCreateDialog(true)} className="shrink-0">
            <Plus className="h-4 w-4 mr-1.5" />
            New project
          </Button>
        </div>

        {/* Stats row */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {isLoading ? (
            <>
              <StatCardSkeleton />
              <StatCardSkeleton />
              <StatCardSkeleton />
            </>
          ) : (
            <>
              <StatCard
                label="Total projects"
                value={totalProjects}
                icon={FolderOpen}
                iconClassName="bg-violet-100 text-violet-600 dark:bg-violet-900/30 dark:text-violet-400"
                trend={{ value: 12, label: "this month" }}
              />
              <StatCard
                label="Active projects"
                value={isLoadingActive ? "..." : activeCount}
                icon={Activity}
                iconClassName="bg-emerald-100 text-emerald-600 dark:bg-emerald-900/30 dark:text-emerald-400"
              />
              <StatCard
                label="Team members"
                value={
                  projects.reduce((acc, p) => {
                    return Math.max(acc, p.memberCount);
                  }, 1)
                }
                icon={Users}
                iconClassName="bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:text-blue-400"
              />
            </>
          )}
        </div>

        {/* Main content grid */}
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Recent projects */}
          <div className="lg:col-span-2 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Recent projects</h2>
              <Button variant="ghost" size="sm" asChild>
                <Link href="/projects" className="gap-1">
                  View all
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </Button>
            </div>

            {isLoading ? (
              <div className="space-y-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-24 rounded-lg border bg-card animate-pulse" />
                ))}
              </div>
            ) : recentProjects.length > 0 ? (
              <div className="grid gap-3 sm:grid-cols-2">
                {recentProjects.slice(0, 4).map((project) => (
                  <ProjectCard key={project.id} project={project} />
                ))}
              </div>
            ) : (
              <Card className="border-dashed">
                <CardContent className="flex flex-col items-center justify-center p-8 text-center">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted mb-3">
                    <FolderOpen className="h-6 w-6 text-muted-foreground" />
                  </div>
                  <p className="font-medium mb-1">No projects yet</p>
                  <p className="text-sm text-muted-foreground mb-4">
                    Create your first project to get started
                  </p>
                  <Button size="sm" onClick={() => setShowCreateDialog(true)}>
                    <Plus className="h-3.5 w-3.5 mr-1.5" />
                    Create project
                  </Button>
                </CardContent>
              </Card>
            )}
          </div>

          {/* Quick actions + platform status */}
          <div className="space-y-4">
            {/* Quick actions */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-semibold">Quick actions</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                <Button
                  variant="outline"
                  className="w-full justify-start gap-3 h-auto py-3"
                  onClick={() => setShowCreateDialog(true)}
                >
                  <div className="flex h-8 w-8 items-center justify-center rounded-md bg-violet-100 dark:bg-violet-900/30">
                    <Plus className="h-4 w-4 text-violet-600 dark:text-violet-400" />
                  </div>
                  <div className="text-left">
                    <p className="text-sm font-medium">Create project</p>
                    <p className="text-xs text-muted-foreground">Start a new AI agent project</p>
                  </div>
                </Button>
                <Button
                  variant="outline"
                  className="w-full justify-start gap-3 h-auto py-3 opacity-60 cursor-not-allowed"
                  disabled
                >
                  <div className="flex h-8 w-8 items-center justify-center rounded-md bg-slate-100 dark:bg-slate-800">
                    <Github className="h-4 w-4 text-slate-600 dark:text-slate-400" />
                  </div>
                  <div className="text-left">
                    <p className="text-sm font-medium">Connect GitHub</p>
                    <p className="text-xs text-muted-foreground">Coming soon</p>
                  </div>
                </Button>
                <Button
                  variant="outline"
                  className="w-full justify-start gap-3 h-auto py-3 opacity-60 cursor-not-allowed"
                  disabled
                >
                  <div className="flex h-8 w-8 items-center justify-center rounded-md bg-slate-100 dark:bg-slate-800">
                    <Rocket className="h-4 w-4 text-slate-600 dark:text-slate-400" />
                  </div>
                  <div className="text-left">
                    <p className="text-sm font-medium">Deploy agent</p>
                    <p className="text-xs text-muted-foreground">Coming soon</p>
                  </div>
                </Button>
              </CardContent>
            </Card>

            {/* Platform status */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-semibold">Platform status</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {[
                  { name: "API", status: "Operational" },
                  { name: "Deployments", status: "Operational" },
                  { name: "Monitoring", status: "Operational" },
                ].map((service) => (
                  <div key={service.name} className="flex items-center justify-between">
                    <span className="text-sm text-muted-foreground">{service.name}</span>
                    <div className="flex items-center gap-1.5">
                      <div className="h-2 w-2 rounded-full bg-emerald-500" />
                      <span className="text-xs text-emerald-600 dark:text-emerald-400">
                        {service.status}
                      </span>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>

      <CreateProjectDialog
        open={showCreateDialog}
        onOpenChange={setShowCreateDialog}
      />
    </>
  );
}
