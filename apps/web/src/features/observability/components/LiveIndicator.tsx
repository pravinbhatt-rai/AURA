"use client";

import { cn } from "@/lib/utils";

interface LiveIndicatorProps {
  lastUpdated?: Date | null;
  className?: string;
}

export function LiveIndicator({ lastUpdated, className }: LiveIndicatorProps) {
  const ago = lastUpdated
    ? Math.round((Date.now() - lastUpdated.getTime()) / 1000)
    : null;

  return (
    <div className={cn("flex items-center gap-2", className)}>
      <span className="relative flex h-2 w-2">
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75" />
        <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500" />
      </span>
      <span className="text-xs text-slate-400">
        Live
        {ago !== null && (
          <span className="ml-1 text-slate-600">· {ago < 60 ? `${ago}s ago` : `${Math.round(ago / 60)}m ago`}</span>
        )}
      </span>
    </div>
  );
}
