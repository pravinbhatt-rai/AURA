"use client";

import { Cpu, Clock, DollarSign, AlertTriangle, AlertCircle, RefreshCw, ChevronUp, ChevronDown } from "lucide-react";
import { useState } from "react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { LatencyDistributionChart } from "@/features/observability/charts/LatencyDistributionChart";
import { useModelStats } from "@/hooks/use-observability";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type SortKey = "model" | "callCount" | "avgLatencyMs" | "totalCostUsd" | "errorCount";
type SortDir = "asc" | "desc";

function formatCost(usd: number): string {
  if (usd < 0.001) return `$${usd.toFixed(6)}`;
  if (usd < 1) return `$${usd.toFixed(4)}`;
  return `$${usd.toFixed(2)}`;
}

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

export default function ModelsPage() {
  const { data: models, isLoading, error, refetch } = useModelStats();
  const [sortKey, setSortKey] = useState<SortKey>("totalCostUsd");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  const handleSort = (key: SortKey) => {
    if (sortKey === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else { setSortKey(key); setSortDir("desc"); }
  };

  const sorted = models
    ? [...models].sort((a, b) => {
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
  const totalCalls = models?.reduce((s, m) => s + m.callCount, 0) ?? 0;
  const avgLatency = models && models.length > 0
    ? models.reduce((s, m) => s + m.avgLatencyMs, 0) / models.length
    : 0;
  const totalCost = models?.reduce((s, m) => s + m.totalCostUsd, 0) ?? 0;
  const totalErrors = models?.reduce((s, m) => s + m.errorCount, 0) ?? 0;

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300 flex-1">Failed to load model stats.</p>
            <button onClick={() => refetch()} className="flex items-center gap-1.5 text-xs text-red-300 hover:text-red-200 border border-red-500/30 rounded-md px-2 py-1 transition-colors">
              <RefreshCw className="h-3 w-3" />Retry
            </button>
          </div>
        )}

        {/* Summary Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard title="Total Calls" value={isLoading ? "—" : totalCalls.toLocaleString()} icon={Cpu} color="violet" loading={isLoading} />
          <MetricCard title="Avg Latency" value={isLoading ? "—" : formatMs(avgLatency)} icon={Clock} color="blue" loading={isLoading} subtitle="across all models" />
          <MetricCard title="Total Cost" value={isLoading ? "—" : formatCost(totalCost)} icon={DollarSign} color="green" loading={isLoading} />
          <MetricCard title="Total Errors" value={isLoading ? "—" : totalErrors.toLocaleString()} icon={AlertTriangle} color={totalErrors > 0 ? "red" : "amber"} loading={isLoading} />
        </div>

        {/* Latency Distribution Chart */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">Latency Distribution (p50 / p95 / p99)</h2>
          <LatencyDistributionChart data={models} className="h-72" />
        </div>

        {/* Model Stats Table */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-700">
            <h2 className="text-sm font-semibold text-white">Model Statistics</h2>
          </div>
          <div className="overflow-x-auto">
            {isLoading ? (
              <div className="p-5 space-y-3">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-10 bg-slate-700" />
                ))}
              </div>
            ) : sorted.length === 0 ? (
              <p className="p-8 text-center text-sm text-slate-500">No model data available for this period.</p>
            ) : (
              <table className="w-full">
                <thead>
                  <tr className="border-b border-slate-700 bg-slate-800/30">
                    {(
                      [
                        { key: "model" as SortKey, label: "Model" },
                        { key: "callCount" as SortKey, label: "Calls" },
                        { key: "avgLatencyMs" as SortKey, label: "Avg Latency" },
                        { key: "totalCostUsd" as SortKey, label: "Total Cost" },
                        { key: "errorCount" as SortKey, label: "Errors" },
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
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Error Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {sorted.map((m) => (
                    <tr key={m.model} className="border-b border-slate-700/40 hover:bg-slate-800/40 transition-colors">
                      <td className="px-5 py-3">
                        <span className="text-sm text-white font-medium">{m.model}</span>
                      </td>
                      <td className="px-5 py-3 text-sm text-slate-300 tabular-nums">
                        {m.callCount.toLocaleString()}
                      </td>
                      <td className="px-5 py-3 text-sm text-slate-300 tabular-nums">
                        {formatMs(m.avgLatencyMs)}
                      </td>
                      <td className="px-5 py-3 text-sm text-emerald-400 tabular-nums">
                        {formatCost(m.totalCostUsd)}
                      </td>
                      <td className="px-5 py-3 text-sm tabular-nums">
                        <span className={m.errorCount > 0 ? "text-red-400" : "text-slate-400"}>
                          {m.errorCount}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-sm tabular-nums">
                        {m.callCount > 0 ? (
                          <span className={m.errorCount / m.callCount > 0.05 ? "text-red-400" : "text-slate-400"}>
                            {((m.errorCount / m.callCount) * 100).toFixed(1)}%
                          </span>
                        ) : (
                          <span className="text-slate-500">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        {/* Recommendations */}
        {sorted.length > 0 && (
          <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 p-5">
            <h2 className="text-sm font-semibold text-blue-300 mb-3">Model Routing Recommendations</h2>
            <div className="space-y-2">
              {sorted.filter(m => m.avgLatencyMs > 5000).map(m => (
                <div key={m.model} className="rounded-lg bg-blue-500/10 border border-blue-500/20 px-3 py-2">
                  <p className="text-xs text-blue-200">
                    <span className="font-medium">{m.model}</span> has high latency ({formatMs(m.avgLatencyMs)}).
                    Consider using a faster model for latency-sensitive tasks.
                  </p>
                </div>
              ))}
              {sorted.filter(m => m.errorCount > 0 && m.callCount > 0 && (m.errorCount / m.callCount) > 0.05).map(m => (
                <div key={`err-${m.model}`} className="rounded-lg bg-red-500/10 border border-red-500/20 px-3 py-2">
                  <p className="text-xs text-red-200">
                    <span className="font-medium">{m.model}</span> has a {((m.errorCount / m.callCount) * 100).toFixed(1)}% error rate.
                    Check your prompt formats and context window limits.
                  </p>
                </div>
              ))}
              {sorted.filter(m => m.errorCount > 0 || m.avgLatencyMs > 5000).length === 0 && (
                <p className="text-xs text-blue-300/70">All models are performing within normal parameters.</p>
              )}
            </div>
          </div>
        )}
      </div>
    </ObservabilityLayout>
  );
}
