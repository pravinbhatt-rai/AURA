"use client";

import {
  AlertTriangle,
  AlertCircle,
  RefreshCw,
  Zap,
  TrendingUp,
  Brain,
  ExternalLink,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { MetricCard } from "@/features/observability/components/MetricCard";
import { useHallucinationData, useTraces } from "@/hooks/use-observability";
import { useObservabilityStore } from "@/store/observability.store";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#ef4444",
  high: "#f97316",
  medium: "#f59e0b",
  low: "#84cc16",
};

const SEVERITY_BG: Record<string, string> = {
  critical: "bg-red-500/15 text-red-400 border-red-500/30",
  high: "bg-orange-500/15 text-orange-400 border-orange-500/30",
  medium: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  low: "bg-lime-500/15 text-lime-400 border-lime-500/30",
};

function SeverityBadge({ severity }: { severity: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium capitalize",
        SEVERITY_BG[severity] ?? "bg-slate-700 text-slate-300 border-slate-600",
      )}
    >
      {severity}
    </span>
  );
}

export default function HallucinationsPage() {
  const { setSelectedTrace } = useObservabilityStore();
  const { data: hallData, isLoading, error, refetch } = useHallucinationData();
  const { data: traces } = useTraces({ status: "error" });

  const bySeverityData = hallData
    ? Object.entries(hallData.bySeverity).map(([name, count]) => ({ name, count }))
    : [];

  const isHighRate = hallData ? hallData.overallRate > 0.1 : false;

  return (
    <ObservabilityLayout>
      <div className="p-6 space-y-6">
        {/* Warning Banner */}
        {isHighRate && (
          <div className="flex items-center gap-3 rounded-xl border border-orange-500/30 bg-orange-500/10 px-4 py-3">
            <AlertTriangle className="h-4 w-4 text-orange-400 shrink-0" />
            <p className="text-sm text-orange-300">
              <span className="font-semibold">High hallucination rate detected:</span>{" "}
              {(hallData!.overallRate * 100).toFixed(1)}% — this exceeds the 10% threshold.
              Review the root cause analysis below.
            </p>
          </div>
        )}

        {/* Error banner */}
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300 flex-1">Failed to load hallucination data.</p>
            <button onClick={() => refetch()} className="flex items-center gap-1.5 text-xs text-red-300 hover:text-red-200 border border-red-500/30 rounded-md px-2 py-1 transition-colors">
              <RefreshCw className="h-3 w-3" />Retry
            </button>
          </div>
        )}

        {/* Metric Cards */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricCard
            title="Total Incidents"
            value={hallData ? hallData.totalIncidents.toLocaleString() : "—"}
            icon={Zap}
            color="amber"
            loading={isLoading}
          />
          <MetricCard
            title="Overall Rate"
            value={hallData ? `${(hallData.overallRate * 100).toFixed(1)}%` : "—"}
            icon={TrendingUp}
            color={isHighRate ? "red" : "green"}
            loading={isLoading}
          />
          <MetricCard
            title="Critical"
            value={hallData ? (hallData.bySeverity["critical"] ?? 0).toLocaleString() : "—"}
            icon={AlertTriangle}
            color="red"
            loading={isLoading}
          />
          <MetricCard
            title="High Severity"
            value={hallData ? (hallData.bySeverity["high"] ?? 0).toLocaleString() : "—"}
            icon={AlertCircle}
            color="amber"
            loading={isLoading}
          />
        </div>

        {/* Severity Bar Chart */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <h2 className="mb-4 text-sm font-semibold text-white">Incidents by Severity</h2>
            {isLoading ? (
              <Skeleton className="h-64 bg-slate-700" />
            ) : bySeverityData.length === 0 ? (
              <div className="flex items-center justify-center h-64 text-sm text-slate-500">
                No incidents recorded
              </div>
            ) : (
              <ResponsiveContainer width="100%" height={256}>
                <BarChart data={bySeverityData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} axisLine={false} tickLine={false} width={35} />
                  <Tooltip
                    content={({ active, payload, label }) => {
                      if (!active || !payload?.length) return null;
                      return (
                        <div className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 shadow-xl">
                          <p className="text-xs text-slate-400 capitalize">{label}</p>
                          <p className="text-sm font-semibold text-white">{(payload[0] as { value: number }).value} incidents</p>
                        </div>
                      );
                    }}
                  />
                  <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={40}>
                    {bySeverityData.map((entry) => (
                      <Cell key={entry.name} fill={SEVERITY_COLORS[entry.name] ?? "#8b5cf6"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* Root Cause Section */}
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 p-5">
            <div className="flex items-center gap-2 mb-4">
              <Brain className="h-4 w-4 text-violet-400" />
              <h2 className="text-sm font-semibold text-white">Root Cause Analysis</h2>
            </div>
            <div className="space-y-3">
              {hallData && hallData.totalIncidents > 0 ? (
                <>
                  <div className="rounded-lg bg-slate-800 border border-slate-700 p-3">
                    <p className="text-xs font-medium text-slate-200 mb-1">Prompt Pattern Risk</p>
                    <p className="text-xs text-slate-400">
                      High hallucination rates often correlate with open-ended prompts lacking
                      explicit grounding instructions. Add &quot;only answer based on the provided
                      context&quot; constraints to system prompts.
                    </p>
                  </div>
                  <div className="rounded-lg bg-slate-800 border border-slate-700 p-3">
                    <p className="text-xs font-medium text-slate-200 mb-1">Model Temperature</p>
                    <p className="text-xs text-slate-400">
                      Elevated temperature settings increase creative generation but also hallucination
                      risk. For factual tasks, consider setting temperature to 0 or 0.1.
                    </p>
                  </div>
                  {traces && traces.length > 0 && (
                    <div className="rounded-lg bg-violet-500/10 border border-violet-500/20 p-3">
                      <p className="text-xs font-medium text-violet-200 mb-2">Linked Error Traces</p>
                      <div className="space-y-1.5">
                        {traces.slice(0, 3).map((t) => (
                          <button
                            key={t.traceId}
                            onClick={() => setSelectedTrace(t.traceId)}
                            className="flex w-full items-center justify-between text-xs text-violet-300 hover:text-violet-100 transition-colors group"
                          >
                            <span className="truncate font-mono">{t.traceId.slice(0, 20)}…</span>
                            <ExternalLink className="h-3 w-3 opacity-0 group-hover:opacity-100 transition-opacity" />
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p className="text-sm text-slate-500 text-center py-8">
                  No hallucination incidents detected for this period.
                </p>
              )}
            </div>
          </div>
        </div>

        {/* Incidents Table */}
        {hallData?.incidents && hallData.incidents.length > 0 && (
          <div className="rounded-xl border border-slate-700 bg-slate-800/50 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-700">
              <h2 className="text-sm font-semibold text-white">Incident Log</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-slate-700 bg-slate-800/30">
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Severity</th>
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Type</th>
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Confidence</th>
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Model</th>
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Time</th>
                    <th className="px-5 py-3 text-left text-xs font-medium text-slate-400">Trace</th>
                  </tr>
                </thead>
                <tbody>
                  {hallData.incidents.map((inc) => (
                    <tr key={inc.id} className="border-b border-slate-700/40 hover:bg-slate-800/40 transition-colors">
                      <td className="px-5 py-3"><SeverityBadge severity={inc.severity} /></td>
                      <td className="px-5 py-3 text-sm text-slate-300">{inc.type}</td>
                      <td className="px-5 py-3 text-sm text-slate-300 tabular-nums">
                        {(inc.confidence * 100).toFixed(1)}%
                      </td>
                      <td className="px-5 py-3 text-xs text-slate-400">{inc.affectedModel}</td>
                      <td className="px-5 py-3 text-xs text-slate-500">
                        {new Date(inc.createdAt).toLocaleString("en-US", {
                          month: "short",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </td>
                      <td className="px-5 py-3">
                        <button
                          onClick={() => setSelectedTrace(inc.traceId)}
                          className="flex items-center gap-1 text-xs text-violet-400 hover:text-violet-300 transition-colors"
                        >
                          <span className="font-mono">{inc.traceId.slice(0, 12)}…</span>
                          <ExternalLink className="h-3 w-3" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </ObservabilityLayout>
  );
}
