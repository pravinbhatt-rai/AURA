import { formatDate } from "@/lib/utils";
import { StatusBadge } from "@/components/common/ui/status-badge";
import { Users, Calendar, Github, Activity } from "lucide-react";
import type { Project } from "@/types";

interface ProjectStatsProps {
  project: Project;
}

export function ProjectStats({ project }: ProjectStatsProps) {
  return (
    <div className="flex flex-wrap gap-4 rounded-lg border bg-card px-4 py-3">
      {/* Status */}
      <div className="flex items-center gap-2">
        <Activity className="h-3.5 w-3.5 text-muted-foreground" />
        <StatusBadge status={project.status} />
      </div>

      {/* Members */}
      <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
        <Users className="h-3.5 w-3.5" />
        <span>
          {project.memberCount} {project.memberCount === 1 ? "member" : "members"}
        </span>
      </div>

      {/* Created date */}
      <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
        <Calendar className="h-3.5 w-3.5" />
        <span>Created {formatDate(project.createdAt)}</span>
      </div>

      {/* GitHub */}
      {project.githubUrl && (
        <a
          href={project.githubUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          <Github className="h-3.5 w-3.5" />
          <span className="truncate max-w-[200px]">
            {project.githubUrl.replace("https://github.com/", "")}
          </span>
        </a>
      )}
    </div>
  );
}
