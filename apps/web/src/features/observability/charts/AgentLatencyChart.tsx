"use client";

import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { cn } from "@/lib/utils";

interface DataPoint {
  agentName: string;
  avgLatencyMs: number;
  p95LatencyMs?: number;
}

interface Props { data?: DataPoint[]; className?: string; }

function fmtMs(n: number) {
  if (n < 1000) return `${n.toFixed(0)}ms`;
  return `${(n / 1000).toFixed(1)}s`;
}

export function AgentLatencyChart({ data, className }: Props) {
  if (!data?.length) {
    return <div className={cn("flex items-center justify-center text-slate-600 text-xs", className)}>No data</div>;
  }

  const chartData = [...data].sort((a, b) => b.avgLatencyMs - a.avgLatencyMs).slice(0, 10);

  return (
    <div className={cn("w-full", className)}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} layout="vertical" margin={{ top: 0, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" strokeOpacity={0.4} horizontal={false} />
          <XAxis type="number" tickFormatter={fmtMs} tick={{ fill: "#64748b", fontSize: 11 }} tickLine={false} axisLine={false} />
          <YAxis type="category" dataKey="agentName" tick={{ fill: "#94a3b8", fontSize: 11 }} tickLine={false} axisLine={false} width={90} />
          <Tooltip
            contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }}
            formatter={(v: unknown) => fmtMs(Number(v))}
          />
          <Legend wrapperStyle={{ fontSize: 12, color: "#94a3b8" }} />
          <Bar dataKey="avgLatencyMs" name="Avg" fill="#8b5cf6" fillOpacity={0.85} radius={[0, 3, 3, 0]} barSize={8} />
          {chartData.some((d) => d.p95LatencyMs) && (
            <Bar dataKey="p95LatencyMs" name="P95" fill="#f87171" fillOpacity={0.7} radius={[0, 3, 3, 0]} barSize={8} />
          )}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
