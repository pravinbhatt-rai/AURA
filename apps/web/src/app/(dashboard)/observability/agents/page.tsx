"use client";

import { useState } from "react";
import { Clock, DollarSign, CheckCircle, TrendingUp, AlertCircle, ChevronUp, ChevronDown } from "lucide-react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { EmptyMetrics } from "@/features/observability/components/EmptyMetrics";
import { AgentLatencyChart } from "@/features/observability/charts/AgentLatencyChart";
import { CostByAgentChart } from "@/features/observability/charts/CostByAgentChart";
import { useAgentStats } from "@/hooks/use-observability";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type { AgentStat } from "@/types/observability";

type SortKey = keyof AgentStat;
type SortDir = "asc" | "desc";

function fmtMs(n: number) { return n < 1000 ? `${n.toFixed(0)}ms` : `${(n / 1000).toFixed(1)}s`; }
function fmtCost(n: number) { return n < 0.01 ? `$${n.toFixed(5)}` : n < 1 ? `$${n.toFixed(3)}` : `$${n.toFixed(2)}`; }
function fmt(n: number) { return n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)}M` : n >= 1000 ? `${(n / 1000).toFixed(0)}k` : String(n); }

function SortIcon({ active, dir }: { active: boolean; dir: SortDir }) {
  return (
    <span className="inline-flex flex-col ml-1">
      <ChevronUp className={cn("h-2.5 w-2.5 -mb-0.5", active && dir === "asc" ? "text-violet-400" : "text-slate-600")} />
      <ChevronDown className={cn("h-2.5 w-2.5", active && dir === "desc" ? "text-violet-400" : "text-slate-600")} />
    </span>
  );
}

export default function AgentPerformancePage() {
  const { data, isLoading, error } = useAgentStats();
  const [sortKey, setSortKey] = useState<SortKey>("totalCostUsd");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  const agents = data ?? [];

  const avgSuccessRate = agents.length > 0
    ? agents.reduce((s, a) => s + a.successRate, 0) / agents.length
    : 0;
  const avgLatency = agents.length > 0
    ? agents.reduce((s, a) => s + a.avgLatencyMs, 0) / agents.length
    : 0;
  const totalCost = agents.reduce((s, a) => s + a.totalCostUsd, 0);

  const sorted = [...agents].sort((a, b) => {
    const av = a[sortKey] as number;
    const bv = b[sortKey] as number;
    return sortDir === "asc" ? av - bv : bv - av;
  });

  const top5byCost = [...agents]
    .sort((a, b) => b.totalCostUsd - a.totalCostUsd)
    .slice(0, 5)
    .map((a) => ({ agentName: a.agentName, costUsd: a.totalCostUsd, callCount: a.callCount }));

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortDir(d => d === "asc" ? "desc" : "asc");
    else { setSortKey(key); setSortDir("desc"); }
  };

  const headers: { key: SortKey; label: string }[] = [
    { key: "agentName", label: "Agent" },
    { key: "callCount", label: "Calls" },
    { key: "successRate", label: "Success Rate" },
    { key: "avgLatencyMs", label: "Avg Latency" },
    { key: "p95LatencyMs", label: "P95" },
    { key: "totalCostUsd", label: "Total Cost" },
    { key: "hallucinationRate", label: "Hallucination %" },
    { key: "totalToolCalls", label: "Tool Calls" },
  ];

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300">Failed to load agent stats.</p>
          </div>
        )}

        {/* Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard title="Total Agents" value={isLoading ? "—" : String(agents.length)} color="violet" loading={isLoading} />
          <MetricCard title="Avg Success Rate" value={isLoading ? "—" : `${(avgSuccessRate * 100).toFixed(1)}%`} icon={CheckCircle} color={avgSuccessRate > 0.9 ? "green" : "amber"} loading={isLoading} />
          <MetricCard title="Avg Latency" value={isLoading ? "—" : fmtMs(avgLatency)} icon={Clock} color="blue" loading={isLoading} subtitle="per agent" />
          <MetricCard title="Total Cost" value={isLoading ? "—" : fmtCost(totalCost)} icon={DollarSign} color="green" loading={isLoading} subtitle="this period" />
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-1 text-sm font-semibold text-white">Latency by Agent</h2>
            <p className="mb-4 text-xs text-slate-500">Avg and P95 latency per agent</p>
            {isLoading ? <Skeleton className="h-56 bg-slate-700" /> : <AgentLatencyChart data={agents} className="h-56" />}
          </div>
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-1 text-sm font-semibold text-white">Top Spenders</h2>
            <p className="mb-4 text-xs text-slate-500">Cost by agent this period</p>
            {isLoading ? <Skeleton className="h-56 bg-slate-700" /> : <CostByAgentChart data={top5byCost} className="h-56" />}
          </div>
        </div>

        {/* Agents table */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-700">
            <h2 className="text-sm font-semibold text-white">Agent Performance</h2>
            <p className="text-xs text-slate-500 mt-0.5">Click column headers to sort</p>
          </div>
          {isLoading ? (
            <div className="p-5 space-y-3">{[1,2,3,4].map(i => <Skeleton key={i} className="h-10 bg-slate-700" />)}</div>
          ) : !sorted.length ? (
            <EmptyMetrics title="No agent data" description="Run agent traces to see per-agent performance." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-700/60">
                    {headers.map(({ key, label }) => (
                      <th
                        key={key}
                        onClick={() => toggleSort(key)}
                        className="px-5 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider cursor-pointer hover:text-slate-200 select-none whitespace-nowrap"
                      >
                        {label}
                        <SortIcon active={sortKey === key} dir={sortDir} />
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-700/40">
                  {sorted.map((a) => (
                    <tr key={a.agentName} className="hover:bg-slate-700/30 transition-colors">
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-2">
                          {a.errorRate > 0.1 && <span className="h-2 w-2 rounded-full bg-red-500 shrink-0" title="High error rate" />}
                          <span className="font-medium text-white">{a.agentName}</span>
                        </div>
                      </td>
                      <td className="px-5 py-3 text-slate-300 tabular-nums">{a.callCount.toLocaleString()}</td>
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-2">
                          <div className="h-1.5 w-16 rounded-full bg-slate-700">
                            <div
                              className={cn("h-1.5 rounded-full", a.successRate >= 0.9 ? "bg-green-500" : a.successRate >= 0.7 ? "bg-amber-500" : "bg-red-500")}
                              style={{ width: `${(a.successRate * 100).toFixed(0)}%` }}
                            />
                          </div>
                          <span className={cn("text-xs tabular-nums", a.successRate >= 0.9 ? "text-green-400" : a.successRate >= 0.7 ? "text-amber-400" : "text-red-400")}>
                            {(a.successRate * 100).toFixed(1)}%
                          </span>
                        </div>
                      </td>
                      <td className="px-5 py-3 text-slate-300 tabular-nums">{fmtMs(a.avgLatencyMs)}</td>
                      <td className="px-5 py-3 text-slate-300 tabular-nums">{fmtMs(a.p95LatencyMs)}</td>
                      <td className="px-5 py-3 text-slate-300 tabular-nums">{fmtCost(a.totalCostUsd)}</td>
                      <td className="px-5 py-3">
                        <span className={cn("text-xs tabular-nums", a.hallucinationRate > 0.05 ? "text-red-400" : "text-slate-400")}>
                          {(a.hallucinationRate * 100).toFixed(1)}%
                        </span>
                      </td>
                      <td className="px-5 py-3 text-slate-300 tabular-nums">{fmt(a.totalToolCalls)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Top spender breakdown */}
        {top5byCost.length > 0 && (
          <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-5">
            <div className="flex items-center gap-2 mb-4">
              <TrendingUp className="h-4 w-4 text-violet-400" />
              <h2 className="text-sm font-semibold text-white">Top 5 Agents by Cost</h2>
            </div>
            <div className="space-y-3">
              {top5byCost.map((a) => {
                const pct = totalCost > 0 ? (a.costUsd / totalCost) * 100 : 0;
                return (
                  <div key={a.agentName} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-slate-300">{a.agentName}</span>
                      <span className="text-slate-400 tabular-nums">{fmtCost(a.costUsd)} ({pct.toFixed(1)}%)</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-slate-700">
                      <div className="h-1.5 rounded-full bg-violet-500" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </ObservabilityLayout>
  );
}
