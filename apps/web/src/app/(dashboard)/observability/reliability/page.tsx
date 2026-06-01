"use client";

import {
  CheckCircle,
  AlertTriangle,
  RefreshCw,
  AlertCircle,
  Timer,
  Layers,
  ExternalLink,
  ChevronUp,
  ChevronDown,
} from "lucide-react";
import { useState } from "react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { ErrorRateLineChart } from "@/features/observability/charts/ErrorRateLineChart";
import { useErrorStats, useTraces, useOverview } from "@/hooks/use-observability";
import { useObservabilityStore } from "@/store/observability.store";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type SortDir = "asc" | "desc";

function SortIcon({ active, dir }: { active: boolean; dir: SortDir }) {
  return (
    <span className="inline-flex flex-col ml-1">
      <ChevronUp className={cn("h-2.5 w-2.5 -mb-0.5", active && dir === "asc" ? "text-violet-400" : "text-slate-600")} />
      <ChevronDown className={cn("h-2.5 w-2.5", active && dir === "desc" ? "text-violet-400" : "text-slate-600")} />
    </span>
  );
}

export default function ReliabilityPage() {
  const { setSelectedTrace } = useObservabilityStore();
  const { data: errorStats, isLoading: errorLoading, error, refetch } = useErrorStats();
  const { data: overview, isLoading: overviewLoading } = useOverview();
  const { data: errorTraces, isLoading: tracesLoading } = useTraces({ status: "error" });
  const { data: timeoutTraces } = useTraces({ status: "timeout" });

  const [sortDir, setSortDir] = useState<SortDir>("desc");

  // Compute metrics
  const totalTraces = overview?.totalTraces ?? 0;
  const totalErrors = overview?.totalErrors ?? 0;
  const errorRate = overview?.errorRate ?? 0;
  const successRate = 1 - errorRate;
  const timeoutCount = timeoutTraces?.length ?? 0;
  const timeoutRate = totalTraces > 0 ? timeoutCount / totalTraces : 0;

  // Error breakdown by type
  const byTypeEntries = errorStats
    ? Object.entries(errorStats.byType)
        .map(([type, count]) => ({ type, count, pct: totalErrors > 0 ? count / totalErrors : 0 }))
        .sort((a, b) => sortDir === "desc" ? b.count - a.count : a.count - b.count)
    : [];

  // Most failing components: group error traces by agentName
  const failingAgents: { name: string; errors: number; traces: string[] }[] = [];
  if (errorTraces) {
    const agentMap: Record<string, { errors: number; traces: string[] }> = {};
    errorTraces.forEach((t) => {
      if (!agentMap[t.agentName]) agentMap[t.agentName] = { errors: 0, traces: [] };
      const entry = agentMap[t.agentName]!;
      entry.errors++;
      entry.traces.push(t.traceId);
    });
    Object.entries(agentMap)
      .sort((a, b) => b[1].errors - a[1].errors)
      .slice(0, 5)
      .forEach(([name, val]) => failingAgents.push({ name, ...val }));
  }

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300 flex-1">Failed to load reliability data.</p>
            <button onClick={() => refetch()} className="flex items-center gap-1.5 text-xs text-red-300 hover:text-red-200 border border-red-500/30 rounded-md px-2 py-1 transition-colors">
              <RefreshCw className="h-3 w-3" />Retry
            </button>
          </div>
        )}

        {/* Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard
            title="Success Rate"
            value={overviewLoading ? "—" : `${(successRate * 100).toFixed(1)}%`}
            icon={CheckCircle}
            color={successRate >= 0.95 ? "green" : successRate >= 0.8 ? "amber" : "red"}
            loading={overviewLoading}
            subtitle={`${totalTraces.toLocaleString()} total traces`}
          />
          <MetricCard
            title="Error Rate"
            value={overviewLoading ? "—" : `${(errorRate * 100).toFixed(1)}%`}
            icon={AlertTriangle}
            color={errorRate > 0.05 ? "red" : "green"}
            loading={overviewLoading}
            subtitle={`${totalErrors} errors`}
          />
          <MetricCard
            title="Retry Rate"
            value="—"
            icon={RefreshCw}
            color="amber"
            loading={overviewLoading}
            subtitle="not yet tracked"
          />
          <MetricCard
            title="Timeout Rate"
            value={overviewLoading ? "—" : `${(timeoutRate * 100).toFixed(1)}%`}
            icon={Timer}
            color={timeoutRate > 0.02 ? "amber" : "green"}
            loading={overviewLoading}
            subtitle={`${timeoutCount} timeouts`}
          />
        </div>

        {/* Error Rate Chart */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">Error Rate Over Time</h2>
          <ErrorRateLineChart
            data={errorStats?.dailySeries}
            className="h-64"
          />
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Error Breakdown Table */}
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-700 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Error Breakdown by Type</h2>
              <button
                onClick={() => setSortDir((d) => (d === "desc" ? "asc" : "desc"))}
                className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200"
              >
                Count <SortIcon active dir={sortDir} />
              </button>
            </div>
            <div className="overflow-x-auto">
              {errorLoading ? (
                <div className="p-5 space-y-3">
                  {Array.from({ length: 4 }).map((_, i) => (
                    <Skeleton key={i} className="h-8 bg-slate-700" />
                  ))}
                </div>
              ) : byTypeEntries.length === 0 ? (
                <p className="p-8 text-center text-sm text-emerald-400">
                  No errors recorded for this period.
                </p>
              ) : (
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-slate-700 bg-slate-800/30">
                      <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Error Type</th>
                      <th className="px-5 py-3 text-right text-xs font-medium text-slate-400">Count</th>
                      <th className="px-5 py-3 text-right text-xs font-medium text-slate-400">% of Errors</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byTypeEntries.map(({ type, count, pct }) => (
                      <tr key={type} className="border-b border-slate-700/40 hover:bg-slate-800/40 transition-colors">
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <span className="h-2 w-2 rounded-full bg-red-500 shrink-0" />
                            <span className="text-sm text-slate-200">{type}</span>
                          </div>
                        </td>
                        <td className="px-5 py-3 text-right text-sm text-red-400 tabular-nums">{count}</td>
                        <td className="px-5 py-3 text-right">
                          <div className="flex items-center justify-end gap-2">
                            <div className="h-1.5 w-20 rounded-full bg-slate-700 overflow-hidden">
                              <div
                                className="h-full rounded-full bg-red-500"
                                style={{ width: `${pct * 100}%` }}
                              />
                            </div>
                            <span className="text-xs text-slate-400 tabular-nums w-10 text-right">
                              {(pct * 100).toFixed(1)}%
                            </span>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>

          {/* Most Failing Components */}
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <div className="flex items-center gap-2 mb-4">
              <Layers className="h-4 w-4 text-red-400" />
              <h2 className="text-sm font-semibold text-white">Most Failing Components</h2>
            </div>
            {tracesLoading ? (
              <div className="space-y-3">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-10 bg-slate-700" />
                ))}
              </div>
            ) : failingAgents.length === 0 ? (
              <p className="text-sm text-emerald-400 text-center py-8">
                No failing components detected.
              </p>
            ) : (
              <div className="space-y-2">
                {failingAgents.map((agent) => (
                  <div
                    key={agent.name}
                    className="rounded-lg border border-slate-700 bg-slate-800/50 p-3 hover:bg-slate-800 transition-colors"
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-sm font-medium text-white truncate">{agent.name}</span>
                      <span className="text-xs text-red-400 shrink-0 ml-2">
                        {agent.errors} error{agent.errors > 1 ? "s" : ""}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {agent.traces.slice(0, 3).map((tid) => (
                        <button
                          key={tid}
                          onClick={() => setSelectedTrace(tid)}
                          className="flex items-center gap-0.5 text-xs text-violet-400 hover:text-violet-300 font-mono transition-colors"
                        >
                          {tid.slice(0, 12)}…
                          <ExternalLink className="h-2.5 w-2.5" />
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </ObservabilityLayout>
  );
}
