"use client";

import { useState, useCallback } from "react";
import { useProjects } from "@/hooks/use-projects";
import { PageHeader } from "@/components/common/ui/page-header";
import { ProjectGrid } from "@/features/projects/components/project-grid";
import { CreateProjectDialog } from "@/features/projects/components/create-project-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Plus, Search, ChevronLeft, ChevronRight } from "lucide-react";
import type { ProjectStatus } from "@/types";

type FilterStatus = "all" | ProjectStatus;

export default function ProjectsPage() {
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<FilterStatus>("all");
  const [page, setPage] = useState(1);
  const LIMIT = 9;

  const { projects, total, isLoading } = useProjects({
    page,
    limit: LIMIT,
    search: search || undefined,
    status: filter === "all" ? undefined : filter,
  });

  const handleFilterChange = (value: string) => {
    setFilter(value as FilterStatus);
    setPage(1);
  };

  const handleSearchChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setPage(1);
  }, []);

  return (
    <>
      <div className="space-y-6 animate-fade-in">
        <PageHeader
          title="Projects"
          description="Organize and manage your AI agent projects"
          action={
            <Button onClick={() => setShowCreateDialog(true)}>
              <Plus className="h-4 w-4 mr-1.5" />
              New project
            </Button>
          }
        />

        {/* Filters */}
        <div className="flex flex-col sm:flex-row gap-3">
          {/* Search */}
          <div className="relative flex-1 max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search projects..."
              value={search}
              onChange={handleSearchChange}
              className="pl-9"
            />
          </div>

          {/* Status filter */}
          <Tabs value={filter} onValueChange={handleFilterChange}>
            <TabsList>
              <TabsTrigger value="all">All</TabsTrigger>
              <TabsTrigger value="active">Active</TabsTrigger>
              <TabsTrigger value="draft">Draft</TabsTrigger>
              <TabsTrigger value="archived">Archived</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>

        {/* Grid */}
        <ProjectGrid
          projects={projects}
          isLoading={isLoading}
          onCreateProject={() => setShowCreateDialog(true)}
          emptyStateTitle={
            search || filter !== "all"
              ? "No matching projects"
              : "No projects yet"
          }
          emptyStateDescription={
            search || filter !== "all"
              ? "Try adjusting your search or filter to find what you're looking for."
              : "Create your first project to start organizing your AI agents."
          }
        />

        {/* Pagination */}
        {total > LIMIT && (
          <div className="flex items-center justify-between border-t border-border pt-4">
            <p className="text-sm text-muted-foreground">
              Showing {(page - 1) * LIMIT + 1}–{Math.min(page * LIMIT, total)} of{" "}
              {total} projects
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </Button>
              <span className="text-sm text-muted-foreground">
                {page} / {Math.ceil(total / LIMIT)}
              </span>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage((p) => p + 1)}
                disabled={page * LIMIT >= total}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}
      </div>

      <CreateProjectDialog
        open={showCreateDialog}
        onOpenChange={setShowCreateDialog}
      />
    </>
  );
}
