"use client";

import { useState } from "react";
import { Activity, AlertTriangle, CheckCircle, ChevronDown, ChevronUp, AlertCircle } from "lucide-react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { EmptyMetrics } from "@/features/observability/components/EmptyMetrics";
import { DeploymentHealthChart } from "@/features/observability/charts/DeploymentHealthChart";
import { StatusBadge } from "@/features/observability/components/StatusBadge";
import { useDeploymentMetrics } from "@/hooks/use-observability";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type { DeploymentMetric } from "@/types/observability";

type SortKey = "deploymentName" | "healthScore" | "requestCount" | "avgLatencyMs" | "errorRate" | "restarts";
type SortDir = "asc" | "desc";

function fmtMs(n: number) { return n < 1000 ? `${n.toFixed(0)}ms` : `${(n / 1000).toFixed(1)}s`; }
function fmtUptime(s: number) {
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m`;
  if (s < 86400) return `${Math.floor(s / 3600)}h`;
  return `${Math.floor(s / 86400)}d`;
}

function SortIcon({ active, dir }: { active: boolean; dir: SortDir }) {
  return (
    <span className="inline-flex flex-col ml-1">
      <ChevronUp className={cn("h-2.5 w-2.5 -mb-0.5", active && dir === "asc" ? "text-violet-400" : "text-slate-600")} />
      <ChevronDown className={cn("h-2.5 w-2.5", active && dir === "desc" ? "text-violet-400" : "text-slate-600")} />
    </span>
  );
}

function ExpandedRow({ d }: { d: DeploymentMetric }) {
  return (
    <tr>
      <td colSpan={9} className="px-5 py-4 bg-slate-900/60 border-b border-slate-700/60">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6 text-xs">
          {[
            { label: "Agent", value: d.agentName },
            { label: "Version", value: d.version ?? "—" },
            { label: "Uptime", value: fmtUptime(d.uptime) },
            { label: "Last Deployed", value: d.lastDeployedAt ? new Date(d.lastDeployedAt).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "—" },
            { label: "CPU", value: d.cpuPercent !== null ? `${d.cpuPercent.toFixed(1)}%` : "—" },
            { label: "Memory", value: d.memoryMb !== null ? `${d.memoryMb.toFixed(0)} MB` : "—" },
          ].map(({ label, value }) => (
            <div key={label}>
              <p className="text-slate-500">{label}</p>
              <p className="text-slate-200 font-medium mt-0.5">{value}</p>
            </div>
          ))}
        </div>
      </td>
    </tr>
  );
}

export default function DeploymentMonitoringPage() {
  const { data, isLoading, error } = useDeploymentMetrics();
  const [sortKey, setSortKey] = useState<SortKey>("healthScore");
  const [sortDir, setSortDir] = useState<SortDir>("asc");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const deployments = data ?? [];
  const healthy = deployments.filter(d => d.status === "healthy").length;
  const degraded = deployments.filter(d => d.status === "degraded" || d.status === "unhealthy").length;
  const avgHealth = deployments.length > 0
    ? deployments.reduce((s, d) => s + d.healthScore, 0) / deployments.length
    : 0;

  const sorted = [...deployments].sort((a, b) => {
    const av = a[sortKey] as number;
    const bv = b[sortKey] as number;
    if (typeof av === "string") return sortDir === "asc" ? String(av).localeCompare(String(bv)) : String(bv).localeCompare(String(av));
    return sortDir === "asc" ? av - bv : bv - av;
  });

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortDir(d => d === "asc" ? "desc" : "asc");
    else { setSortKey(key); setSortDir("desc"); }
  };

  const headers: { key: SortKey; label: string }[] = [
    { key: "deploymentName", label: "Deployment" },
    { key: "healthScore", label: "Health" },
    { key: "requestCount", label: "Requests" },
    { key: "avgLatencyMs", label: "Avg Latency" },
    { key: "errorRate", label: "Error Rate" },
    { key: "restarts", label: "Restarts" },
  ];

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300">Failed to load deployment metrics.</p>
          </div>
        )}

        {/* Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard title="Total Deployments" value={isLoading ? "—" : String(deployments.length)} color="violet" loading={isLoading} />
          <MetricCard title="Healthy" value={isLoading ? "—" : String(healthy)} icon={CheckCircle} color="green" loading={isLoading} subtitle={deployments.length > 0 ? `${((healthy / deployments.length) * 100).toFixed(0)}% of fleet` : undefined} />
          <MetricCard title="Degraded / Unhealthy" value={isLoading ? "—" : String(degraded)} icon={AlertTriangle} color={degraded > 0 ? "red" : "green"} loading={isLoading} />
          <MetricCard title="Avg Health Score" value={isLoading ? "—" : `${avgHealth.toFixed(0)}%`} icon={Activity} color={avgHealth >= 80 ? "green" : avgHealth >= 50 ? "amber" : "red"} loading={isLoading} />
        </div>

        {/* Health chart */}
        {!isLoading && deployments.length > 0 && (
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-1 text-sm font-semibold text-white">Fleet Health</h2>
            <p className="mb-4 text-xs text-slate-500">Health score per deployment (0–100)</p>
            <DeploymentHealthChart data={deployments} className="max-h-64 overflow-y-auto" />
          </div>
        )}

        {/* Deployments table */}
        <div className="rounded-xl border border-slate-700 bg-slate-800/50 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-700">
            <h2 className="text-sm font-semibold text-white">All Deployments</h2>
            <p className="text-xs text-slate-500 mt-0.5">Click a row to expand details · Click headers to sort</p>
          </div>
          {isLoading ? (
            <div className="p-5 space-y-3">{[1,2,3].map(i => <Skeleton key={i} className="h-10 bg-slate-700" />)}</div>
          ) : !sorted.length ? (
            <EmptyMetrics title="No deployments" description="Deploy an agent to see monitoring data here." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-700/60">
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider w-8" />
                    {headers.map(({ key, label }) => (
                      <th
                        key={key}
                        onClick={() => toggleSort(key)}
                        className="px-5 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider cursor-pointer hover:text-slate-200 select-none whitespace-nowrap"
                      >
                        {label}<SortIcon active={sortKey === key} dir={sortDir} />
                      </th>
                    ))}
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">Status</th>
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">CPU / Mem</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-700/40">
                  {sorted.map((d) => {
                    const isExpanded = expandedId === d.deploymentId;
                    const hc = d.healthScore >= 80 ? "text-green-400" : d.healthScore >= 50 ? "text-amber-400" : "text-red-400";
                    return [
                      <tr
                        key={d.deploymentId}
                        className="hover:bg-slate-700/30 transition-colors cursor-pointer"
                        onClick={() => setExpandedId(isExpanded ? null : d.deploymentId)}
                      >
                        <td className="px-3 py-3 text-slate-500">
                          {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                        </td>
                        <td className="px-5 py-3 font-medium text-white">{d.deploymentName}</td>
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <div className="h-1.5 w-12 rounded-full bg-slate-700">
                              <div className={cn("h-1.5 rounded-full", d.healthScore >= 80 ? "bg-green-500" : d.healthScore >= 50 ? "bg-amber-500" : "bg-red-500")} style={{ width: `${d.healthScore}%` }} />
                            </div>
                            <span className={cn("text-xs tabular-nums font-medium", hc)}>{d.healthScore}%</span>
                          </div>
                        </td>
                        <td className="px-5 py-3 text-slate-300 tabular-nums">{d.requestCount.toLocaleString()}</td>
                        <td className="px-5 py-3 text-slate-300 tabular-nums">{fmtMs(d.avgLatencyMs)}</td>
                        <td className="px-5 py-3">
                          <span className={cn("text-xs tabular-nums", d.errorRate > 0.05 ? "text-red-400" : "text-slate-400")}>
                            {(d.errorRate * 100).toFixed(1)}%
                          </span>
                        </td>
                        <td className="px-5 py-3">
                          <span className={cn("text-xs tabular-nums", d.restarts > 0 ? "text-amber-400" : "text-slate-400")}>{d.restarts}</span>
                        </td>
                        <td className="px-5 py-3"><StatusBadge status={d.status as "success" | "error" | "running" | "timeout"} /></td>
                        <td className="px-5 py-3 text-xs text-slate-400 tabular-nums">
                          {d.cpuPercent !== null ? `${d.cpuPercent.toFixed(0)}%` : "—"} /
                          {d.memoryMb !== null ? ` ${d.memoryMb.toFixed(0)}MB` : " —"}
                        </td>
                      </tr>,
                      isExpanded && <ExpandedRow key={`${d.deploymentId}-expanded`} d={d} />,
                    ];
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </ObservabilityLayout>
  );
}
