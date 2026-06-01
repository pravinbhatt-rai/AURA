"use client";

import { useRef } from "react";
import { DollarSign, Clock, AlertTriangle, Activity, Cpu, Wrench, Bot, Zap, RefreshCw, AlertCircle } from "lucide-react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { TraceTable } from "@/features/observability/components/TraceTable";
import { AnomalyCard } from "@/features/observability/components/AnomalyCard";
import { LiveIndicator } from "@/features/observability/components/LiveIndicator";
import { CostLineChart } from "@/features/observability/charts/CostLineChart";
import { ModelBarChart } from "@/features/observability/charts/ModelBarChart";
import { useRealtimeOverview, useCostData, useTraces, useAnomalies } from "@/hooks/use-observability";
import { useObservabilityStore } from "@/store/observability.store";

function fmtCost(n: number) {
  if (n < 0.01) return `$${n.toFixed(6)}`;
  if (n < 10) return `$${n.toFixed(4)}`;
  return `$${n.toFixed(2)}`;
}

function fmtMs(ms: number) {
  if (ms < 1000) return `${ms.toFixed(0)}ms`;
  return `${(ms / 1000).toFixed(2)}s`;
}

function fmtTokens(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
  return String(n);
}

export default function ObservabilityOverviewPage() {
  const { setSelectedTrace, selectedTraceId } = useObservabilityStore();
  const lastUpdated = useRef<Date | null>(null);

  const { data: overview, isLoading: overviewLoading, error: overviewError, refetch: refetchOverview, dataUpdatedAt } = useRealtimeOverview();
  const { data: costData } = useCostData();
  const { data: traces, isLoading: tracesLoading } = useTraces();
  const { data: anomalies } = useAnomalies();

  if (dataUpdatedAt) lastUpdated.current = new Date(dataUpdatedAt);

  const recentTraces = traces?.slice(0, 10) ?? [];
  const topAnomalies = (anomalies ?? []).slice(0, 3);

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {/* Live indicator */}
        <div className="flex items-center justify-between">
          <LiveIndicator lastUpdated={lastUpdated.current} />
          {overviewError && (
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-2 text-sm text-red-300">
                <AlertCircle className="h-4 w-4" />
                Backend unavailable
              </div>
              <button
                onClick={() => refetchOverview()}
                className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200 border border-slate-700 rounded-md px-2 py-1 transition-colors"
              >
                <RefreshCw className="h-3 w-3" /> Retry
              </button>
            </div>
          )}
        </div>

        {/* Anomaly cards — WHY layer */}
        {topAnomalies.length > 0 && (
          <div className="space-y-3">
            <h2 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Active Anomalies</h2>
            {topAnomalies.map((a, i) => <AnomalyCard key={i} anomaly={a} />)}
          </div>
        )}

        {/* Primary Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard title="Total Requests" value={overview ? overview.totalTraces.toLocaleString() : "—"} icon={Activity} color="violet" loading={overviewLoading} subtitle="agent runs" />
          <MetricCard title="Total Cost" value={overview ? fmtCost(overview.totalCostUsd) : "—"} icon={DollarSign} color="green" loading={overviewLoading} subtitle="this period" />
          <MetricCard title="Avg Latency" value={overview ? fmtMs(overview.avgDurationMs) : "—"} icon={Clock} color="blue" loading={overviewLoading} subtitle="per trace" />
          <MetricCard title="Error Rate" value={overview ? `${(overview.errorRate * 100).toFixed(1)}%` : "—"} icon={AlertTriangle} color={overview && overview.errorRate > 0.05 ? "red" : "amber"} loading={overviewLoading} subtitle={overview ? `${overview.totalErrors} errors` : undefined} />
        </div>

        {/* Secondary Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard title="Total Tokens" value={overview ? fmtTokens(overview.totalInputTokens + overview.totalOutputTokens) : "—"} icon={Cpu} color="cyan" loading={overviewLoading} subtitle={overview ? `${fmtTokens(overview.totalInputTokens)} in / ${fmtTokens(overview.totalOutputTokens)} out` : undefined} />
          <MetricCard title="Hallucination Rate" value="—" icon={Zap} color="amber" loading={overviewLoading} subtitle="see Hallucinations tab" />
          <MetricCard title="Tool Calls" value={overview ? overview.totalToolCalls.toLocaleString() : "—"} icon={Wrench} color="blue" loading={overviewLoading} />
          <MetricCard title="Model Calls" value={overview ? overview.totalModelCalls.toLocaleString() : "—"} icon={Bot} color="violet" loading={overviewLoading} />
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-4 text-sm font-semibold text-white">Cost Over Time</h2>
            <CostLineChart data={costData?.dailySeries} className="h-64" />
          </div>
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-4 text-sm font-semibold text-white">Cost by Model</h2>
            <ModelBarChart data={costData?.modelBreakdown} className="h-64" />
          </div>
        </div>

        {/* Recent Traces */}
        <div>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent Traces</h2>
            <a href="/observability/traces" className="text-xs text-violet-400 hover:text-violet-300 transition-colors">
              View all traces →
            </a>
          </div>
          <TraceTable traces={recentTraces} loading={tracesLoading} selectedTraceId={selectedTraceId} onSelectTrace={setSelectedTrace} limit={10} />
        </div>
      </div>
    </ObservabilityLayout>
  );
}
