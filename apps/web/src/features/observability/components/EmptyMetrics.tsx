"use client";

import { BarChart3 } from "lucide-react";
import { cn } from "@/lib/utils";

interface EmptyMetricsProps {
  title?: string;
  description?: string;
  suggestion?: string;
  className?: string;
}

export function EmptyMetrics({
  title = "No data for this period",
  description = "No observability data has been collected yet.",
  suggestion = "Start sending traces from your agents to see metrics here.",
  className,
}: EmptyMetricsProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-slate-700 border-dashed bg-slate-800/30 px-6 py-12 text-center",
        className,
      )}
    >
      <div className="rounded-full bg-slate-700/50 p-4">
        <BarChart3 className="h-8 w-8 text-slate-500" />
      </div>
      <h3 className="mt-4 text-sm font-semibold text-slate-300">{title}</h3>
      <p className="mt-1 text-sm text-slate-500">{description}</p>
      {suggestion && (
        <p className="mt-3 text-xs text-slate-600 max-w-xs">{suggestion}</p>
      )}
    </div>
  );
}
