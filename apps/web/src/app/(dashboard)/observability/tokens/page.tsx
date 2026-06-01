"use client";

import { TrendingUp, TrendingDown, Zap, DollarSign, AlertCircle } from "lucide-react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { EmptyMetrics } from "@/features/observability/components/EmptyMetrics";
import { TokenGrowthChart } from "@/features/observability/charts/TokenGrowthChart";
import { TokensByModelChart } from "@/features/observability/charts/TokensByModelChart";
import { CostByAgentChart } from "@/features/observability/charts/CostByAgentChart";
import { useTokenAnalytics } from "@/hooks/use-observability";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

function fmt(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
  return String(n);
}

function fmtCost(n: number) {
  if (!n) return "$0.00";
  if (n < 0.01) return `$${n.toFixed(5)}`;
  if (n < 10) return `$${n.toFixed(3)}`;
  return `$${n.toFixed(2)}`;
}

export default function TokenAnalyticsPage() {
  const { data, isLoading, error } = useTokenAnalytics();

  const wastePercent = data && data.totalTokens > 0
    ? ((data.wastedTokens / data.totalTokens) * 100).toFixed(1)
    : "0";

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {/* Error */}
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300">Failed to load token analytics. The backend may not have data yet.</p>
          </div>
        )}

        {/* Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard
            title="Total Tokens"
            value={data ? fmt(data.totalTokens) : "—"}
           
            color="violet"
            loading={isLoading}
            subtitle={data ? `${fmt(data.totalInputTokens)} in / ${fmt(data.totalOutputTokens)} out` : undefined}
          />
          <MetricCard
            title="Input Tokens"
            value={data ? fmt(data.totalInputTokens) : "—"}
            icon={TrendingUp}
            color="blue"
            loading={isLoading}
            subtitle={data ? `avg ${fmt(data.avgInputPerRequest)}/req` : undefined}
          />
          <MetricCard
            title="Output Tokens"
            value={data ? fmt(data.totalOutputTokens) : "—"}
            icon={TrendingDown}
            color="cyan"
            loading={isLoading}
            subtitle={data ? `avg ${fmt(data.avgOutputPerRequest)}/req` : undefined}
          />
          <MetricCard
            title="Wasted Tokens"
            value={data ? fmt(data.wastedTokens) : "—"}
            icon={Zap}
            color={data && data.wastedTokens > data.totalTokens * 0.1 ? "red" : "amber"}
            loading={isLoading}
            subtitle={data ? `${wastePercent}% of total (from errors)` : undefined}
          />
        </div>

        {/* Growth chart */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
          <h2 className="mb-1 text-sm font-semibold text-white">Token Growth</h2>
          <p className="mb-4 text-xs text-slate-500">Daily input, output, and wasted tokens over time</p>
          {isLoading ? (
            <Skeleton className="h-64 bg-slate-700" />
          ) : (
            <TokenGrowthChart data={data?.dailySeries} className="h-64" />
          )}
        </div>

        {/* Charts grid */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-1 text-sm font-semibold text-white">Tokens by Model</h2>
            <p className="mb-4 text-xs text-slate-500">Total token consumption per model</p>
            {isLoading ? (
              <Skeleton className="h-56 bg-slate-700" />
            ) : (
              <TokensByModelChart data={data?.byModel} className="h-56" />
            )}
          </div>
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-1 text-sm font-semibold text-white">Cost by Agent</h2>
            <p className="mb-4 text-xs text-slate-500">Token spend per agent</p>
            {isLoading ? (
              <Skeleton className="h-56 bg-slate-700" />
            ) : (
              <CostByAgentChart data={data?.byAgent} className="h-56" />
            )}
          </div>
        </div>

        {/* Top consumers table */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-700 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Top Consumers</h2>
              <p className="text-xs text-slate-500 mt-0.5">Highest token usage across agents, tools, and models</p>
            </div>
          </div>
          {isLoading ? (
            <div className="p-5 space-y-3">
              {[1,2,3,4,5].map(i => <Skeleton key={i} className="h-10 bg-slate-700" />)}
            </div>
          ) : !data?.topConsumers?.length ? (
            <EmptyMetrics title="No consumer data" description="Run agent traces to see token consumption." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-700/60">
                    {["Name", "Type", "Total Tokens", "Cost", "% of Total"].map(h => (
                      <th key={h} className="px-5 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-700/40">
                  {data.topConsumers.map((c, i) => {
                    const pct = data.totalTokens > 0 ? (c.totalTokens / data.totalTokens) * 100 : 0;
                    return (
                      <tr key={i} className="hover:bg-slate-700/30 transition-colors">
                        <td className="px-5 py-3 font-medium text-white">{c.name}</td>
                        <td className="px-5 py-3">
                          <span className={cn(
                            "text-xs rounded-full px-2 py-0.5 font-medium",
                            c.type === "agent" && "bg-violet-500/20 text-violet-300",
                            c.type === "tool" && "bg-blue-500/20 text-blue-300",
                            c.type === "model" && "bg-cyan-500/20 text-cyan-300",
                          )}>
                            {c.type}
                          </span>
                        </td>
                        <td className="px-5 py-3 text-slate-300 tabular-nums">{fmt(c.totalTokens)}</td>
                        <td className="px-5 py-3 text-slate-300 tabular-nums">{fmtCost(c.costUsd)}</td>
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <div className="h-1.5 w-24 rounded-full bg-slate-700">
                              <div className="h-1.5 rounded-full bg-violet-500" style={{ width: `${Math.min(pct, 100)}%` }} />
                            </div>
                            <span className="text-xs text-slate-400 tabular-nums">{pct.toFixed(1)}%</span>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Cost projections */}
        {data && (
          <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-5">
            <div className="flex items-center gap-2 mb-3">
              <DollarSign className="h-4 w-4 text-violet-400" />
              <h2 className="text-sm font-semibold text-white">Cost Projections</h2>
            </div>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              {[
                { label: "Projected Monthly Tokens", value: fmt(data.projectedMonthlyTokens) },
                { label: "Projected Monthly Cost", value: fmtCost(data.projectedMonthlyCostUsd) },
                { label: "Avg Cost per 1k Tokens", value: data.totalTokens > 0 ? fmtCost((data.projectedMonthlyCostUsd / data.projectedMonthlyTokens) * 1000) : "—" },
                { label: "Wasted Spend", value: data.totalTokens > 0 ? fmtCost(data.projectedMonthlyCostUsd * (data.wastedTokens / data.totalTokens)) : "$0.00" },
              ].map(({ label, value }) => (
                <div key={label} className="space-y-1">
                  <p className="text-xs text-slate-500">{label}</p>
                  <p className="text-lg font-semibold text-white tabular-nums">{value}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </ObservabilityLayout>
  );
}
