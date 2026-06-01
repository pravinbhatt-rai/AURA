"use client";

import { useState } from "react";
import { Search, X, AlertCircle, RefreshCw } from "lucide-react";
import { ObservabilityLayout } from "@/features/observability/components/ObservabilityLayout";
import { TraceTable } from "@/features/observability/components/TraceTable";
import { TraceTimeline } from "@/features/observability/components/TraceTimeline";
import { useTraces, useTraceSpans } from "@/hooks/use-observability";
import { useObservabilityStore } from "@/store/observability.store";
import type { ObsTrace } from "@/types/observability";
import { cn } from "@/lib/utils";

const STATUS_OPTIONS: { value: ObsTrace["status"] | "all"; label: string }[] = [
  { value: "all", label: "All" },
  { value: "success", label: "Success" },
  { value: "error", label: "Error" },
  { value: "running", label: "Running" },
  { value: "timeout", label: "Timeout" },
];

export default function TracesPage() {
  const { selectedTraceId, setSelectedTrace, clearFilters } =
    useObservabilityStore();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ObsTrace["status"] | "all">("all");

  const { data: traces, isLoading, error, refetch } = useTraces({
    status: statusFilter !== "all" ? statusFilter : undefined,
  });

  const { data: spans, isLoading: spansLoading } = useTraceSpans(selectedTraceId);

  const filteredTraces = (traces ?? []).filter((t) =>
    search
      ? t.agentName.toLowerCase().includes(search.toLowerCase()) ||
        t.traceId.toLowerCase().includes(search.toLowerCase())
      : true,
  );

  const selectedTrace = traces?.find((t) => t.traceId === selectedTraceId);

  return (
    <ObservabilityLayout>
      <div className="flex h-full min-h-0 flex-col">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center gap-3 px-6 py-4 border-b border-slate-700/50 bg-slate-900/30 shrink-0">
          {/* Search */}
          <div className="relative flex-1 min-w-[200px] max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search agent name or trace ID…"
              className="w-full rounded-lg border border-slate-700 bg-slate-800 pl-9 pr-4 py-2 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-violet-500/50 focus:border-violet-500"
            />
            {search && (
              <button
                onClick={() => setSearch("")}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {/* Status filter */}
          <div className="flex items-center gap-1 rounded-lg bg-slate-800 p-1 border border-slate-700">
            {STATUS_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                onClick={() => setStatusFilter(opt.value)}
                className={cn(
                  "px-3 py-1.5 text-xs font-medium rounded-md transition-all",
                  statusFilter === opt.value
                    ? "bg-violet-600 text-white shadow-sm"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-700",
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {/* Clear filters */}
          {(search || statusFilter !== "all") && (
            <button
              onClick={() => {
                setSearch("");
                setStatusFilter("all");
                clearFilters();
              }}
              className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200 border border-slate-700 rounded-md px-2 py-1.5 transition-colors"
            >
              <X className="h-3 w-3" />
              Clear
            </button>
          )}

          <div className="ml-auto flex items-center gap-2">
            <span className="text-xs text-slate-500">
              {filteredTraces.length} trace{filteredTraces.length !== 1 ? "s" : ""}
            </span>
            <button
              onClick={() => refetch()}
              className="p-1.5 rounded-md border border-slate-700 text-slate-400 hover:text-slate-200 hover:bg-slate-700 transition-colors"
              title="Refresh"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Error banner */}
        {error && (
          <div className="mx-6 mt-4 flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3">
            <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
            <p className="text-sm text-red-300">Failed to load traces.</p>
          </div>
        )}

        {/* Content: table + optional trace panel */}
        <div className="flex flex-1 min-h-0 overflow-hidden">
          {/* Trace Table */}
          <div
            className={cn(
              "flex-1 overflow-auto p-6",
              selectedTraceId && "lg:flex-none lg:w-1/2 xl:w-2/3",
            )}
          >
            <TraceTable
              traces={filteredTraces}
              loading={isLoading}
              selectedTraceId={selectedTraceId}
              onSelectTrace={(id) =>
                setSelectedTrace(selectedTraceId === id ? null : id)
              }
            />
          </div>

          {/* Trace Detail Slide-in Panel */}
          {selectedTraceId && (
            <div className="hidden lg:flex flex-col flex-1 min-w-0 border-l border-slate-700 bg-slate-900/50 overflow-hidden">
              {/* Panel Header */}
              <div className="flex items-center justify-between px-4 py-3 border-b border-slate-700 bg-slate-900 shrink-0">
                <div className="min-w-0">
                  <p className="text-xs text-slate-500">Trace</p>
                  <p className="text-sm font-medium text-white truncate">
                    {selectedTrace?.agentName ?? selectedTraceId}
                  </p>
                  <p className="text-xs text-slate-500 font-mono truncate">{selectedTraceId}</p>
                </div>
                <button
                  onClick={() => setSelectedTrace(null)}
                  className="ml-2 p-1.5 rounded-md text-slate-400 hover:bg-slate-700 hover:text-white transition-colors shrink-0"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {/* Span Timeline */}
              <div className="flex-1 overflow-auto">
                <TraceTimeline
                  spans={spans ?? []}
                  loading={spansLoading}
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </ObservabilityLayout>
  );
}
