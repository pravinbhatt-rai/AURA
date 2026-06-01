"use client";

import { useObservabilityStore } from "@/store/observability.store";
import type { TimePeriod } from "@/types/observability";
import { cn } from "@/lib/utils";

const PERIODS: { value: TimePeriod; label: string }[] = [
  { value: "1h", label: "1h" },
  { value: "24h", label: "24h" },
  { value: "7d", label: "7d" },
  { value: "30d", label: "30d" },
];

export function PeriodSelector() {
  const { period, setPeriod } = useObservabilityStore();

  return (
    <div className="flex items-center gap-1 rounded-lg bg-slate-800 p-1 border border-slate-700">
      {PERIODS.map((p) => (
        <button
          key={p.value}
          onClick={() => setPeriod(p.value)}
          className={cn(
            "px-3 py-1.5 text-xs font-medium rounded-md transition-all duration-150",
            period === p.value
              ? "bg-violet-600 text-white shadow-sm shadow-violet-500/30"
              : "text-slate-400 hover:text-slate-200 hover:bg-slate-700",
          )}
        >
          {p.label}
        </button>
      ))}
    </div>
  );
}
