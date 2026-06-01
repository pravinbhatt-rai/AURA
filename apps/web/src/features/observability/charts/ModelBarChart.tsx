"use client";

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
import { EmptyMetrics } from "../components/EmptyMetrics";

interface ModelBreakdown {
  model: string;
  cost: number;
}

interface ModelBarChartProps {
  data?: ModelBreakdown[];
  className?: string;
}

const COLORS = ["#8b5cf6", "#6d28d9", "#7c3aed", "#5b21b6", "#4c1d95"];

function CustomTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: { value: number }[];
  label?: string;
}) {
  if (!active || !payload?.length || payload[0] == null) return null;
  return (
    <div className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 shadow-xl">
      <p className="text-xs text-slate-400 truncate max-w-[160px]">{label}</p>
      <p className="mt-1 text-sm font-semibold text-white">
        ${payload[0].value.toFixed(4)}
      </p>
    </div>
  );
}

export function ModelBarChart({ data, className }: ModelBarChartProps) {
  if (!data || data.length === 0) {
    return <EmptyMetrics className={className} />;
  }

  const sorted = [...data].sort((a, b) => b.cost - a.cost);

  return (
    <div className={className}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={sorted}
          layout="vertical"
          margin={{ top: 5, right: 20, left: 0, bottom: 5 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" horizontal={false} />
          <XAxis
            type="number"
            tick={{ fill: "#94a3b8", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(val: number) => `$${val.toFixed(3)}`}
          />
          <YAxis
            type="category"
            dataKey="model"
            tick={{ fill: "#94a3b8", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            width={120}
            tickFormatter={(val: string) =>
              val.length > 18 ? val.slice(0, 16) + "…" : val
            }
          />
          <Tooltip content={<CustomTooltip />} />
          <Bar dataKey="cost" radius={[0, 4, 4, 0]} maxBarSize={20}>
            {sorted.map((_, idx) => (
              <Cell
                key={idx}
                fill={COLORS[idx % COLORS.length]}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
