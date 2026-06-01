"use client";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { EmptyMetrics } from "../components/EmptyMetrics";

interface TokenDataPoint {
  date: string;
  inputTokens: number;
  outputTokens: number;
}

interface TokenAreaChartProps {
  data?: TokenDataPoint[];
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
      <p className="text-xs text-slate-400">{label}</p>
      {payload.map((p) => (
        <div key={p.name} className="mt-1 flex items-center gap-2">
          <span
            className="inline-block h-2 w-2 rounded-full"
            style={{ backgroundColor: p.color }}
          />
          <span className="text-xs text-slate-300 capitalize">
            {p.name === "inputTokens" ? "Input" : "Output"}:
          </span>
          <span className="text-xs font-semibold text-white">
            {p.value.toLocaleString()}
          </span>
        </div>
      ))}
    </div>
  );
}

export function TokenAreaChart({ data, className }: TokenAreaChartProps) {
  if (!data || data.length === 0) {
    return <EmptyMetrics className={className} />;
  }

  return (
    <div className={className}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
          <defs>
            <linearGradient id="inputGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="outputGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
            </linearGradient>
          </defs>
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
            tickFormatter={(val: number) =>
              val >= 1000 ? `${(val / 1000).toFixed(0)}k` : String(val)
            }
            width={50}
          />
          <Tooltip content={<CustomTooltip />} />
          <Legend
            formatter={(value: string) =>
              value === "inputTokens" ? "Input Tokens" : "Output Tokens"
            }
            wrapperStyle={{ color: "#94a3b8", fontSize: "12px" }}
          />
          <Area
            type="monotone"
            dataKey="inputTokens"
            stroke="#8b5cf6"
            strokeWidth={2}
            fill="url(#inputGradient)"
            dot={false}
          />
          <Area
            type="monotone"
            dataKey="outputTokens"
            stroke="#3b82f6"
            strokeWidth={2}
            fill="url(#outputGradient)"
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
