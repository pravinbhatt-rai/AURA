"use client";

import { FolderOpen } from "lucide-react";
import { ProjectCard } from "./project-card";
import { EmptyState } from "@/components/common/ui/empty-state";
import { ProjectGridSkeleton } from "@/components/common/ui/loading-skeleton";
import type { Project } from "@/types";

interface ProjectGridProps {
  projects: Project[];
  isLoading: boolean;
  onCreateProject?: () => void;
  emptyStateTitle?: string;
  emptyStateDescription?: string;
}

export function ProjectGrid({
  projects,
  isLoading,
  onCreateProject,
  emptyStateTitle = "No projects yet",
  emptyStateDescription = "Create your first project to start building AI agents. Projects help you organize your work.",
}: ProjectGridProps) {
  if (isLoading) {
    return <ProjectGridSkeleton />;
  }

  if (projects.length === 0) {
    return (
      <EmptyState
        icon={FolderOpen}
        title={emptyStateTitle}
        description={emptyStateDescription}
        action={
          onCreateProject
            ? {
                label: "Create project",
                onClick: onCreateProject,
              }
            : undefined
        }
      />
    );
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {projects.map((project) => (
        <ProjectCard key={project.id} project={project} />
      ))}
    </div>
  );
}
