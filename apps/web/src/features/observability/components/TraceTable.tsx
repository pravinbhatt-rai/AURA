"use client";

import { useState } from "react";
import { ChevronUp, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ObsTrace } from "@/types/observability";
import { TraceRow } from "./TraceRow";
import { EmptyMetrics } from "./EmptyMetrics";
import { Skeleton } from "@/components/ui/skeleton";

interface TraceTableProps {
  traces: ObsTrace[];
  loading?: boolean;
  selectedTraceId?: string | null;
  onSelectTrace: (traceId: string) => void;
  limit?: number;
}

type SortKey = "startedAt" | "durationMs" | "totalCostUsd" | "totalInputTokens";
type SortDir = "asc" | "desc";

interface Column {
  key: SortKey | null;
  label: string;
  className?: string;
}

const COLUMNS: Column[] = [
  { key: null, label: "Agent" },
  { key: null, label: "Status" },
  { key: "durationMs", label: "Duration" },
  { key: "totalCostUsd", label: "Cost" },
  { key: "totalInputTokens", label: "Tokens" },
  { key: null, label: "Tools" },
  { key: "startedAt", label: "Time" },
  { key: null, label: "" },
];

export function TraceTable({
  traces,
  loading,
  selectedTraceId,
  onSelectTrace,
  limit,
}: TraceTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("startedAt");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  const handleSort = (key: SortKey | null) => {
    if (!key) return;
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("desc");
    }
  };

  const sorted = [...traces].sort((a, b) => {
    const av = a[sortKey];
    const bv = b[sortKey];
    if (av == null && bv == null) return 0;
    if (av == null) return 1;
    if (bv == null) return -1;
    const compare = av < bv ? -1 : av > bv ? 1 : 0;
    return sortDir === "asc" ? compare : -compare;
  });

  const display = limit ? sorted.slice(0, limit) : sorted;

  if (loading) {
    return (
      <div className="overflow-hidden rounded-xl border border-slate-700">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-slate-700 bg-slate-800/50">
                {COLUMNS.map((col, i) => (
                  <th
                    key={i}
                    className="px-4 py-3 text-left text-xs font-medium text-slate-400"
                  >
                    {col.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="border-b border-slate-700/50">
                  {COLUMNS.map((_, j) => (
                    <td key={j} className="px-4 py-3">
                      <Skeleton className="h-4 w-24 bg-slate-700" />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (traces.length === 0) {
    return (
      <EmptyMetrics
        title="No traces found"
        description="No agent traces match the current filters."
        suggestion="Try adjusting your filters or time period."
      />
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-700">
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-slate-700 bg-slate-800/50">
              {COLUMNS.map((col, i) => (
                <th
                  key={i}
                  className={cn(
                    "px-4 py-3 text-left text-xs font-medium text-slate-400",
                    col.key && "cursor-pointer hover:text-slate-200 select-none",
                  )}
                  onClick={() => col.key && handleSort(col.key)}
                >
                  <div className="flex items-center gap-1">
                    {col.label}
                    {col.key && (
                      <span className="flex flex-col">
                        <ChevronUp
                          className={cn(
                            "h-2.5 w-2.5 -mb-0.5",
                            sortKey === col.key && sortDir === "asc"
                              ? "text-violet-400"
                              : "text-slate-600",
                          )}
                        />
                        <ChevronDown
                          className={cn(
                            "h-2.5 w-2.5",
                            sortKey === col.key && sortDir === "desc"
                              ? "text-violet-400"
                              : "text-slate-600",
                          )}
                        />
                      </span>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {display.map((trace) => (
              <TraceRow
                key={trace.id}
                trace={trace}
                isSelected={selectedTraceId === trace.traceId}
                onSelect={onSelectTrace}
              />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
