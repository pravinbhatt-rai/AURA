"use client";

import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { cn } from "@/lib/utils";

interface DataPoint {
  date: string;
  inputTokens: number;
  outputTokens: number;
  wastedTokens?: number;
}

interface Props {
  data?: DataPoint[];
  className?: string;
}

function fmt(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(0)}k`;
  return String(n);
}

export function TokenGrowthChart({ data, className }: Props) {
  if (!data?.length) {
    return (
      <div className={cn("flex items-center justify-center text-slate-600 text-xs", className)}>
        No token data for this period
      </div>
    );
  }

  return (
    <div className={cn("w-full", className)}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="tgInput" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="tgOutput" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="tgWaste" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#f87171" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#f87171" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" strokeOpacity={0.5} />
          <XAxis dataKey="date" tick={{ fill: "#64748b", fontSize: 11 }} tickLine={false} axisLine={false} />
          <YAxis tickFormatter={fmt} tick={{ fill: "#64748b", fontSize: 11 }} tickLine={false} axisLine={false} width={44} />
          <Tooltip
            contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#94a3b8" }}
            formatter={(v: unknown) => fmt(Number(v))}
          />
          <Legend wrapperStyle={{ fontSize: 12, color: "#94a3b8" }} />
          <Area type="monotone" dataKey="inputTokens" name="Input" stroke="#8b5cf6" fill="url(#tgInput)" strokeWidth={2} dot={false} />
          <Area type="monotone" dataKey="outputTokens" name="Output" stroke="#3b82f6" fill="url(#tgOutput)" strokeWidth={2} dot={false} />
          {data.some((d) => d.wastedTokens) && (
            <Area type="monotone" dataKey="wastedTokens" name="Wasted" stroke="#f87171" fill="url(#tgWaste)" strokeWidth={1.5} dot={false} strokeDasharray="4 2" />
          )}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
