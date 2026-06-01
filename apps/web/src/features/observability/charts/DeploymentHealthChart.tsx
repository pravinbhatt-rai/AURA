"use client";

import { cn } from "@/lib/utils";
import type { DeploymentMetric } from "@/types/observability";

interface Props { data?: DeploymentMetric[]; className?: string; }

function healthColor(score: number) {
  if (score >= 80) return { bar: "bg-green-500", text: "text-green-400" };
  if (score >= 50) return { bar: "bg-amber-500", text: "text-amber-400" };
  return { bar: "bg-red-500", text: "text-red-400" };
}

export function DeploymentHealthChart({ data, className }: Props) {
  if (!data?.length) {
    return <div className={cn("flex items-center justify-center text-slate-600 text-xs", className)}>No deployments</div>;
  }

  const sorted = [...data].sort((a, b) => a.healthScore - b.healthScore);

  return (
    <div className={cn("space-y-2.5", className)}>
      {sorted.map((d) => {
        const c = healthColor(d.healthScore);
        return (
          <div key={d.deploymentId} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-300 truncate max-w-[180px]">{d.deploymentName}</span>
              <span className={cn("font-mono font-medium tabular-nums", c.text)}>{d.healthScore}%</span>
            </div>
            <div className="h-2 w-full rounded-full bg-slate-700/60">
              <div
                className={cn("h-2 rounded-full transition-all", c.bar)}
                style={{ width: `${d.healthScore}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
