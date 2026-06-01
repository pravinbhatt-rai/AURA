"use client";

import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { cn } from "@/lib/utils";

interface DataPoint {
  model: string;
  inputTokens: number;
  outputTokens: number;
}

interface Props { data?: DataPoint[]; className?: string; }

const COLORS = ["#8b5cf6", "#3b82f6", "#06b6d4", "#10b981", "#f59e0b", "#f87171"];

function fmt(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(0)}k`;
  return String(n);
}

export function TokensByModelChart({ data, className }: Props) {
  if (!data?.length) {
    return <div className={cn("flex items-center justify-center text-slate-600 text-xs", className)}>No data</div>;
  }

  const chartData = data.map((d) => ({ ...d, total: d.inputTokens + d.outputTokens }))
    .sort((a, b) => b.total - a.total)
    .slice(0, 8);

  return (
    <div className={cn("w-full", className)}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} layout="vertical" margin={{ top: 0, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" strokeOpacity={0.5} horizontal={false} />
          <XAxis type="number" tickFormatter={fmt} tick={{ fill: "#64748b", fontSize: 11 }} tickLine={false} axisLine={false} />
          <YAxis type="category" dataKey="model" tick={{ fill: "#94a3b8", fontSize: 11 }} tickLine={false} axisLine={false} width={90} />
          <Tooltip
            contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }}
            formatter={(v: unknown) => fmt(Number(v))}
          />
          <Bar dataKey="total" radius={[0, 4, 4, 0]}>
            {chartData.map((_, i) => (
              <Cell key={i} fill={COLORS[i % COLORS.length]} fillOpacity={0.85} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
