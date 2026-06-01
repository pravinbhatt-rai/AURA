"use client";

import { useState } from "react";
import Link from "next/link";
import { formatRelativeTime, truncate } from "@/lib/utils";
import { useDeleteProject, useArchiveProject } from "@/hooks/use-projects";
import { StatusBadge } from "@/components/common/ui/status-badge";
import { UserAvatar } from "@/components/common/ui/avatar";
import { ConfirmDialog } from "@/components/common/ui/confirm-dialog";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  MoreHorizontal,
  ExternalLink,
  Archive,
  Trash2,
  Users,
  Clock,
  Github,
} from "lucide-react";
import type { Project } from "@/types";

interface ProjectCardProps {
  project: Project;
}

export function ProjectCard({ project }: ProjectCardProps) {
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [showArchiveDialog, setShowArchiveDialog] = useState(false);

  const { deleteProject, isPending: isDeleting } = useDeleteProject();
  const { archiveProject, isPending: isArchiving } = useArchiveProject();

  return (
    <>
      <Card className="group flex flex-col transition-all duration-200 hover:shadow-md hover:shadow-primary/5 hover:border-primary/20">
        <CardContent className="flex-1 p-5">
          {/* Header */}
          <div className="flex items-start justify-between gap-2 mb-3">
            <div className="min-w-0 flex-1">
              <Link
                href={`/projects/${project.id}`}
                className="font-semibold text-sm hover:text-primary transition-colors line-clamp-1"
              >
                {project.name}
              </Link>
              <StatusBadge status={project.status} className="mt-1.5" />
            </div>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity"
                >
                  <MoreHorizontal className="h-4 w-4" />
                  <span className="sr-only">Actions</span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-40">
                <DropdownMenuItem asChild>
                  <Link href={`/projects/${project.id}`} className="flex items-center gap-2">
                    <ExternalLink className="h-3.5 w-3.5" />
                    View project
                  </Link>
                </DropdownMenuItem>
                {project.githubUrl && (
                  <DropdownMenuItem asChild>
                    <a
                      href={project.githubUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center gap-2"
                    >
                      <Github className="h-3.5 w-3.5" />
                      GitHub repo
                    </a>
                  </DropdownMenuItem>
                )}
                <DropdownMenuSeparator />
                {project.status !== "archived" && (
                  <DropdownMenuItem
                    className="flex items-center gap-2 text-amber-600 dark:text-amber-400 focus:text-amber-600"
                    onClick={() => setShowArchiveDialog(true)}
                  >
                    <Archive className="h-3.5 w-3.5" />
                    Archive
                  </DropdownMenuItem>
                )}
                <DropdownMenuItem
                  className="flex items-center gap-2 text-destructive focus:text-destructive"
                  onClick={() => setShowDeleteDialog(true)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>

          {/* Description */}
          {project.description ? (
            <p className="text-xs text-muted-foreground line-clamp-2 mb-3">
              {truncate(project.description, 120)}
            </p>
          ) : (
            <p className="text-xs text-muted-foreground/50 italic mb-3">No description</p>
          )}

          {/* GitHub link */}
          {project.githubUrl && (
            <a
              href={project.githubUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors mb-3"
            >
              <Github className="h-3 w-3" />
              <span className="truncate max-w-[160px]">
                {project.githubUrl.replace("https://github.com/", "")}
              </span>
            </a>
          )}
        </CardContent>

        <CardFooter className="px-5 py-3 border-t border-border/50 flex items-center justify-between gap-2">
          {/* Owner avatar */}
          <div className="flex items-center gap-2">
            <UserAvatar
              firstName={project.owner?.firstName}
              lastName={project.owner?.lastName}
              avatarUrl={project.owner?.avatarUrl}
              size="xs"
            />
            <span className="text-xs text-muted-foreground">
              {project.owner?.firstName} {project.owner?.lastName}
            </span>
          </div>

          {/* Meta info */}
          <div className="flex items-center gap-3 text-xs text-muted-foreground">
            <span className="flex items-center gap-1">
              <Users className="h-3 w-3" />
              {project.memberCount}
            </span>
            <span className="flex items-center gap-1">
              <Clock className="h-3 w-3" />
              {formatRelativeTime(project.updatedAt)}
            </span>
          </div>
        </CardFooter>
      </Card>

      {/* Delete confirm */}
      <ConfirmDialog
        open={showDeleteDialog}
        onOpenChange={setShowDeleteDialog}
        title="Delete project"
        description={`Are you sure you want to delete "${project.name}"? This action cannot be undone and will permanently remove all project data.`}
        confirmLabel="Delete project"
        variant="destructive"
        isLoading={isDeleting}
        onConfirm={() => {
          deleteProject(project.id);
          setShowDeleteDialog(false);
        }}
      />

      {/* Archive confirm */}
      <ConfirmDialog
        open={showArchiveDialog}
        onOpenChange={setShowArchiveDialog}
        title="Archive project"
        description={`Archive "${project.name}"? Archived projects are hidden from the main view but can be restored later.`}
        confirmLabel="Archive project"
        isLoading={isArchiving}
        onConfirm={() => {
          archiveProject(project.id);
          setShowArchiveDialog(false);
        }}
      />
    </>
  );
}
