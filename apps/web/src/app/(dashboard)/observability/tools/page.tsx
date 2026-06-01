"use client";

import { Wrench, Clock, CheckCircle, AlertTriangle, AlertCircle, RefreshCw, ChevronUp, ChevronDown } from "lucide-react";
import { useState } from "react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { useToolStats } from "@/hooks/use-observability";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type SortKey = "toolName" | "callCount" | "successRate" | "avgLatencyMs" | "timeoutCount";
type SortDir = "asc" | "desc";

function formatMs(ms: number): string {
  if (ms < 1000) return `${ms.toFixed(0)}ms`;
  return `${(ms / 1000).toFixed(2)}s`;
}

function SortIcon({ active, dir }: { active: boolean; dir: SortDir }) {
  return (
    <span className="inline-flex flex-col ml-1">
      <ChevronUp className={cn("h-2.5 w-2.5 -mb-0.5", active && dir === "asc" ? "text-violet-400" : "text-slate-600")} />
      <ChevronDown className={cn("h-2.5 w-2.5", active && dir === "desc" ? "text-violet-400" : "text-slate-600")} />
    </span>
  );
}

export default function ToolsPage() {
  const { data: tools, isLoading, error, refetch } = useToolStats();
  const [sortKey, setSortKey] = useState<SortKey>("callCount");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  const handleSort = (key: SortKey) => {
    if (sortKey === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else { setSortKey(key); setSortDir("desc"); }
  };

  const sorted = tools
    ? [...tools].sort((a, b) => {
        const av = a[sortKey];
        const bv = b[sortKey];
        if (typeof av === "string" && typeof bv === "string") {
          return sortDir === "asc" ? av.localeCompare(bv) : bv.localeCompare(av);
        }
        const an = av as number;
        const bn = bv as number;
        return sortDir === "asc" ? an - bn : bn - an;
      })
    : [];

  // Aggregate totals
  const totalCalls = tools?.reduce((s, t) => s + t.callCount, 0) ?? 0;
  const avgSuccessRate = tools && tools.length > 0
    ? tools.reduce((s, t) => s + t.successRate, 0) / tools.length
    : 0;
  const totalTimeouts = tools?.reduce((s, t) => s + t.timeoutCount, 0) ?? 0;
  const avgLatency = tools && tools.length > 0
    ? tools.reduce((s, t) => s + t.avgLatencyMs, 0) / tools.length
    : 0;

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300 flex-1">Failed to load tool stats.</p>
            <button onClick={() => refetch()} className="flex items-center gap-1.5 text-xs text-red-300 hover:text-red-200 border border-red-500/30 rounded-md px-2 py-1 transition-colors">
              <RefreshCw className="h-3 w-3" />Retry
            </button>
          </div>
        )}

        {/* Summary Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard
            title="Total Calls"
            value={isLoading ? "—" : totalCalls.toLocaleString()}
            icon={Wrench}
            color="blue"
            loading={isLoading}
          />
          <MetricCard
            title="Avg Success Rate"
            value={isLoading ? "—" : `${(avgSuccessRate * 100).toFixed(1)}%`}
            icon={CheckCircle}
            color={avgSuccessRate < 0.9 ? "red" : "green"}
            loading={isLoading}
          />
          <MetricCard
            title="Total Timeouts"
            value={isLoading ? "—" : totalTimeouts.toLocaleString()}
            icon={AlertTriangle}
            color={totalTimeouts > 0 ? "amber" : "green"}
            loading={isLoading}
          />
          <MetricCard
            title="Avg Latency"
            value={isLoading ? "—" : formatMs(avgLatency)}
            icon={Clock}
            color="violet"
            loading={isLoading}
          />
        </div>

        {/* Tool Stats Table */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-700 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Tool Performance</h2>
            <span className="text-xs text-slate-500">{sorted.length} tools</span>
          </div>
          <div className="overflow-x-auto">
            {isLoading ? (
              <div className="p-5 space-y-3">
                {Array.from({ length: 5 }).map((_, i) => (
                  <Skeleton key={i} className="h-10 bg-slate-700" />
                ))}
              </div>
            ) : sorted.length === 0 ? (
              <p className="p-8 text-center text-sm text-slate-500">
                No tool usage data available for this period.
              </p>
            ) : (
              <table className="w-full">
                <thead>
                  <tr className="border-b border-slate-700 bg-slate-800/30">
                    {(
                      [
                        { key: "toolName" as SortKey, label: "Tool Name" },
                        { key: "callCount" as SortKey, label: "Calls" },
                        { key: "successRate" as SortKey, label: "Success Rate" },
                        { key: "avgLatencyMs" as SortKey, label: "Avg Latency" },
                        { key: "timeoutCount" as SortKey, label: "Timeouts" },
                      ] as { key: SortKey; label: string }[]
                    ).map((col) => (
                      <th
                        key={col.key}
                        className="px-5 py-3 text-left text-xs font-medium text-slate-400 cursor-pointer hover:text-slate-200 select-none"
                        onClick={() => handleSort(col.key)}
                      >
                        <span className="inline-flex items-center">
                          {col.label}
                          <SortIcon active={sortKey === col.key} dir={sortDir} />
                        </span>
                      </th>
                    ))}
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Failure Signal</th>
                  </tr>
                </thead>
                <tbody>
                  {sorted.map((tool) => {
                    const failRate = 1 - tool.successRate;
                    const failCount = Math.round(failRate * tool.callCount);
                    return (
                      <tr key={tool.toolName} className="border-b border-slate-700/40 hover:bg-slate-800/40 transition-colors">
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <div className="flex h-6 w-6 items-center justify-center rounded bg-blue-500/10">
                              <Wrench className="h-3 w-3 text-blue-400" />
                            </div>
                            <span className="text-sm text-white font-medium">{tool.toolName}</span>
                          </div>
                        </td>
                        <td className="px-5 py-3 text-sm text-slate-300 tabular-nums">
                          {tool.callCount.toLocaleString()}
                        </td>
                        <td className="px-5 py-3 tabular-nums">
                          <div className="flex items-center gap-2">
                            <div className="h-1.5 w-16 rounded-full bg-slate-700 overflow-hidden">
                              <div
                                className={cn(
                                  "h-full rounded-full transition-all",
                                  tool.successRate >= 0.95 ? "bg-emerald-500" :
                                  tool.successRate >= 0.8 ? "bg-amber-500" : "bg-red-500",
                                )}
                                style={{ width: `${tool.successRate * 100}%` }}
                              />
                            </div>
                            <span className={cn(
                              "text-sm",
                              tool.successRate >= 0.95 ? "text-emerald-400" :
                              tool.successRate >= 0.8 ? "text-amber-400" : "text-red-400",
                            )}>
                              {(tool.successRate * 100).toFixed(1)}%
                            </span>
                          </div>
                        </td>
                        <td className="px-5 py-3 text-sm text-slate-300 tabular-nums">
                          {formatMs(tool.avgLatencyMs)}
                        </td>
                        <td className="px-5 py-3 tabular-nums">
                          <span className={tool.timeoutCount > 0 ? "text-amber-400 text-sm" : "text-slate-500 text-sm"}>
                            {tool.timeoutCount}
                          </span>
                        </td>
                        <td className="px-5 py-3">
                          {failCount > 0 ? (
                            <span className="text-xs text-red-400">
                              {failCount} failed call{failCount > 1 ? "s" : ""}
                            </span>
                          ) : (
                            <span className="text-xs text-emerald-500">No failures</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </ObservabilityLayout>
  );
}
