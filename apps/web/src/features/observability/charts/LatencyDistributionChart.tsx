"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { EmptyMetrics } from "../components/EmptyMetrics";
import type { ModelStat } from "@/types/observability";

interface LatencyDistributionChartProps {
  data?: ModelStat[];
  className?: string;
}

function CustomTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: { name: string; value: number; color: string }[];
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 shadow-xl">
      <p className="text-xs text-slate-400 truncate max-w-[150px]">{label}</p>
      {payload.map((p) => (
        <div key={p.name} className="mt-1 flex items-center gap-2">
          <span
            className="inline-block h-2 w-2 rounded-sm"
            style={{ backgroundColor: p.color }}
          />
          <span className="text-xs text-slate-300">{p.name}:</span>
          <span className="text-xs font-semibold text-white">
            {p.value.toFixed(0)}ms
          </span>
        </div>
      ))}
    </div>
  );
}

export function LatencyDistributionChart({
  data,
  className,
}: LatencyDistributionChartProps) {
  if (!data || data.length === 0) {
    return <EmptyMetrics className={className} />;
  }

  // Build chart data with simulated p50/p95/p99 from avgLatencyMs
  const chartData = data.map((m) => ({
    model: m.model.length > 20 ? m.model.slice(0, 18) + "…" : m.model,
    p50: Math.round(m.avgLatencyMs * 0.7),
    p95: Math.round(m.avgLatencyMs * 1.4),
    p99: Math.round(m.avgLatencyMs * 2.0),
  }));

  return (
    <div className={className}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
          <XAxis
            dataKey="model"
            tick={{ fill: "#94a3b8", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={{ fill: "#94a3b8", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(val: number) => `${val}ms`}
            width={60}
          />
          <Tooltip content={<CustomTooltip />} />
          <Legend
            wrapperStyle={{ color: "#94a3b8", fontSize: "12px" }}
          />
          <Bar dataKey="p50" name="p50" fill="#8b5cf6" radius={[2, 2, 0, 0]} maxBarSize={24} />
          <Bar dataKey="p95" name="p95" fill="#3b82f6" radius={[2, 2, 0, 0]} maxBarSize={24} />
          <Bar dataKey="p99" name="p99" fill="#f59e0b" radius={[2, 2, 0, 0]} maxBarSize={24} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
