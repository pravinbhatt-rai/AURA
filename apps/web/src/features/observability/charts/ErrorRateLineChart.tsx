"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import { EmptyMetrics } from "../components/EmptyMetrics";

interface ErrorRateDataPoint {
  date: string;
  errorRate: number;
}

interface ErrorRateLineChartProps {
  data?: ErrorRateDataPoint[];
  className?: string;
}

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
  const rate = payload[0].value;
  return (
    <div className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 shadow-xl">
      <p className="text-xs text-slate-400">{label}</p>
      <p
        className={`mt-1 text-sm font-semibold ${
          rate > 5 ? "text-red-400" : "text-emerald-400"
        }`}
      >
        {rate.toFixed(2)}%
      </p>
    </div>
  );
}

export function ErrorRateLineChart({ data, className }: ErrorRateLineChartProps) {
  if (!data || data.length === 0) {
    return <EmptyMetrics className={className} />;
  }

  return (
    <div className={className}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
          <XAxis
            dataKey="date"
            tick={{ fill: "#94a3b8", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(val: string) => {
              const d = new Date(val);
              return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
            }}
          />
          <YAxis
            tick={{ fill: "#94a3b8", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(val: number) => `${val}%`}
            width={45}
          />
          <Tooltip content={<CustomTooltip />} />
          <ReferenceLine
            y={5}
            stroke="#ef4444"
            strokeDasharray="4 4"
            strokeOpacity={0.7}
            label={{
              value: "5% threshold",
              fill: "#ef4444",
              fontSize: 11,
              position: "insideTopRight",
            }}
          />
          <Line
            type="monotone"
            dataKey="errorRate"
            stroke="#ef4444"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, fill: "#ef4444", stroke: "#1e293b", strokeWidth: 2 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
