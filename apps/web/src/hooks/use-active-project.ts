"use client";

import { useEffect } from "react";
import { useProjectStore } from "@/store/project.store";
import { useProjects } from "@/hooks/use-projects";

/**
 * Returns the active project ID, auto-selecting the first project if none selected.
 * This is the single source of truth for projectId across all pages.
 */
export function useActiveProject() {
  const { activeProjectId, activeProjectName, setActiveProject } = useProjectStore();
  const { projects, isLoading } = useProjects({ limit: 50 } as Parameters<typeof useProjects>[0]);

  // Auto-select first project if none is active
  useEffect(() => {
    if (!activeProjectId && projects.length > 0 && projects[0]) {
      setActiveProject(projects[0].id, projects[0].name);
    }
  }, [activeProjectId, projects, setActiveProject]);

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? projects[0] ?? null;

  return {
    projectId: activeProject?.id ?? activeProjectId ?? "",
    projectName: activeProject?.name ?? activeProjectName ?? "",
    activeProject,
    projects,
    isLoading,
    setActiveProject,
  };
}
