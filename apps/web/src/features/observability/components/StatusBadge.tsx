"use client";

import { cn } from "@/lib/utils";
import type { ObsTrace } from "@/types/observability";

interface StatusBadgeProps {
  status: ObsTrace["status"];
  className?: string;
}

const statusConfig = {
  success: {
    label: "Success",
    className: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    dot: "bg-emerald-400",
  },
  error: {
    label: "Error",
    className: "bg-red-500/15 text-red-400 border-red-500/30",
    dot: "bg-red-400",
  },
  running: {
    label: "Running",
    className: "bg-blue-500/15 text-blue-400 border-blue-500/30",
    dot: "bg-blue-400 animate-pulse",
  },
  timeout: {
    label: "Timeout",
    className: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    dot: "bg-amber-400",
  },
};

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const config = statusConfig[status];

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium",
        config.className,
        className,
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", config.dot)} />
      {config.label}
    </span>
  );
}
