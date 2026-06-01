"use client";

import { DollarSign, TrendingUp, Cpu, Calendar, Lightbulb, AlertCircle, RefreshCw } from "lucide-react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { CostLineChart } from "@/features/observability/charts/CostLineChart";
import { ModelBarChart } from "@/features/observability/charts/ModelBarChart";
import { useCostData, useModelStats, useOverview } from "@/hooks/use-observability";
import { useObservabilityStore } from "@/store/observability.store";
import { Skeleton } from "@/components/ui/skeleton";

function formatCost(usd: number): string {
  if (usd < 0.001) return `$${usd.toFixed(6)}`;
  if (usd < 1) return `$${usd.toFixed(4)}`;
  return `$${usd.toFixed(2)}`;
}

function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
  return String(n);
}

export default function CostAnalyticsPage() {
  const { period } = useObservabilityStore();
  const { data: costData, isLoading: costLoading, error: costError, refetch } = useCostData();
  const { data: models, isLoading: modelsLoading } = useModelStats();
  const { data: overview, isLoading: overviewLoading } = useOverview();

  // Estimate monthly from current period
  const periodDays: Record<string, number> = { "1h": 1 / 24, "24h": 1, "7d": 7, "30d": 30 };
  const days = periodDays[period] ?? 1;
  const estimatedMonthly = costData ? (costData.totalCostUsd / days) * 30 : 0;

  const sortedModels = models ? [...models].sort((a, b) => b.totalCostUsd - a.totalCostUsd) : [];

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {/* Error banner */}
        {costError && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300 flex-1">Failed to load cost data.</p>
            <button
              onClick={() => refetch()}
              className="flex items-center gap-1.5 text-xs text-red-300 hover:text-red-200 border border-red-500/30 rounded-md px-2 py-1 transition-colors"
            >
              <RefreshCw className="h-3 w-3" />
              Retry
            </button>
          </div>
        )}

        {/* Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard
            title="Total Cost"
            value={costData ? formatCost(costData.totalCostUsd) : "—"}
            icon={DollarSign}
            color="green"
            loading={costLoading}
          />
          <MetricCard
            title="Avg Cost / Request"
            value={costData ? formatCost(costData.avgCostPerRequest) : "—"}
            icon={TrendingUp}
            color="violet"
            loading={costLoading}
          />
          <MetricCard
            title="Total Tokens"
            value={overview ? formatTokens(overview.totalInputTokens + overview.totalOutputTokens) : "—"}
            icon={Cpu}
            color="blue"
            loading={overviewLoading}
          />
          <MetricCard
            title="Est. Monthly"
            value={costData ? formatCost(estimatedMonthly) : "—"}
            icon={Calendar}
            color="amber"
            loading={costLoading}
            subtitle="based on current period"
          />
        </div>

        {/* Cost Line Chart - Full Width */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">Daily Cost Breakdown</h2>
          <CostLineChart
            data={costData?.dailySeries}
            className="h-72"
          />
        </div>

        {/* Charts - 2 column */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-4 text-sm font-semibold text-white">Cost by Model</h2>
            <ModelBarChart
              data={costData?.modelBreakdown}
              className="h-64"
            />
          </div>

          {/* Model Breakdown Table */}
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-4 text-sm font-semibold text-white">Model Cost Breakdown</h2>
            {modelsLoading ? (
              <div className="space-y-3">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-10 bg-slate-700" />
                ))}
              </div>
            ) : sortedModels.length === 0 ? (
              <p className="text-sm text-slate-500 text-center py-8">No model data available</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-slate-700">
                      <th className="pb-2 text-left text-xs font-medium text-slate-400">Model</th>
                      <th className="pb-2 text-right text-xs font-medium text-slate-400">Calls</th>
                      <th className="pb-2 text-right text-xs font-medium text-slate-400">Total</th>
                      <th className="pb-2 text-right text-xs font-medium text-slate-400">Avg/Call</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sortedModels.map((m) => (
                      <tr key={m.model} className="border-b border-slate-700/40 hover:bg-slate-700/20 transition-colors">
                        <td className="py-2.5 pr-3">
                          <span className="text-xs text-slate-300 truncate block max-w-[130px]">
                            {m.model}
                          </span>
                        </td>
                        <td className="py-2.5 text-right text-xs text-slate-400 tabular-nums">
                          {m.callCount.toLocaleString()}
                        </td>
                        <td className="py-2.5 text-right text-xs text-emerald-400 tabular-nums">
                          {formatCost(m.totalCostUsd)}
                        </td>
                        <td className="py-2.5 text-right text-xs text-slate-400 tabular-nums">
                          {formatCost(m.callCount > 0 ? m.totalCostUsd / m.callCount : 0)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* Savings Opportunities */}
        {sortedModels.length > 0 && (
          <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">
            <div className="flex items-center gap-2 mb-4">
              <Lightbulb className="h-4 w-4 text-amber-400" />
              <h2 className="text-sm font-semibold text-amber-300">Savings Opportunities</h2>
            </div>
            <div className="space-y-3">
              {sortedModels[0] && sortedModels[0].totalCostUsd > 0.01 && (
                <div className="rounded-lg bg-amber-500/10 border border-amber-500/20 p-3">
                  <p className="text-sm text-amber-200 font-medium">
                    High cost on {sortedModels[0].model}
                  </p>
                  <p className="text-xs text-amber-300/70 mt-1">
                    This model accounts for the most spend. Consider routing low-complexity tasks
                    to a smaller, cheaper model (e.g. gpt-4o-mini or claude-haiku) to reduce costs
                    by up to 70%.
                  </p>
                </div>
              )}
              {sortedModels.some((m) => m.errorCount > 0) && (
                <div className="rounded-lg bg-amber-500/10 border border-amber-500/20 p-3">
                  <p className="text-sm text-amber-200 font-medium">
                    Failed calls waste tokens
                  </p>
                  <p className="text-xs text-amber-300/70 mt-1">
                    Some model calls are erroring out. Failed calls still consume tokens.
                    Review your error traces to fix root causes and eliminate wasted spend.
                  </p>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </ObservabilityLayout>
  );
}
