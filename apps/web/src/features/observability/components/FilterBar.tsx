"use client";

import { X, Search, SlidersHorizontal } from "lucide-react";
import { useObservabilityStore } from "@/store/observability.store";
import { cn } from "@/lib/utils";

const STATUS_OPTIONS = ["", "success", "error", "running", "timeout"] as const;
const ENV_OPTIONS = ["", "production", "staging", "development"] as const;

interface FilterBarProps {
  className?: string;
}

export function FilterBar({ className }: FilterBarProps) {
  const {
    filters,
    setFilters,
    clearFilters,
    activeFilterCount,
  } = useObservabilityStore();

  const count = activeFilterCount();

  return (
    <div className={cn(
      "flex flex-wrap items-center gap-2 px-6 py-2.5 border-b border-slate-700/50 bg-slate-900/30",
      className
    )}>
      <SlidersHorizontal className="h-3.5 w-3.5 text-slate-500 shrink-0" />

      {/* Search */}
      <div className="relative flex-1 min-w-[160px] max-w-xs">
        <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3 w-3 text-slate-500" />
        <input
          type="text"
          value={filters.search ?? ""}
          onChange={(e) => setFilters({ search: e.target.value || undefined })}
          placeholder="Search traces…"
          className="w-full bg-slate-800/60 border border-slate-700 rounded-md pl-7 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-violet-500/60 focus:ring-1 focus:ring-violet-500/30"
        />
      </div>

      {/* Status */}
      <select
        value={filters.status ?? ""}
        onChange={(e) => setFilters({ status: (e.target.value as typeof filters.status) || undefined })}
        className="bg-slate-800/60 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-slate-300 focus:outline-none focus:border-violet-500/60"
      >
        <option value="">All Statuses</option>
        {STATUS_OPTIONS.slice(1).map((s) => (
          <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1)}</option>
        ))}
      </select>

      {/* Agent */}
      <input
        type="text"
        value={filters.agentName ?? ""}
        onChange={(e) => setFilters({ agentName: e.target.value || undefined })}
        placeholder="Agent name…"
        className="bg-slate-800/60 border border-slate-700 rounded-md px-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-violet-500/60 w-32"
      />

      {/* Model */}
      <input
        type="text"
        value={filters.model ?? ""}
        onChange={(e) => setFilters({ model: e.target.value || undefined })}
        placeholder="Model…"
        className="bg-slate-800/60 border border-slate-700 rounded-md px-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-violet-500/60 w-28"
      />

      {/* Environment */}
      <select
        value={filters.environment ?? ""}
        onChange={(e) => setFilters({ environment: e.target.value || undefined })}
        className="bg-slate-800/60 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-slate-300 focus:outline-none focus:border-violet-500/60"
      >
        <option value="">All Envs</option>
        {ENV_OPTIONS.slice(1).map((e) => (
          <option key={e} value={e}>{e.charAt(0).toUpperCase() + e.slice(1)}</option>
        ))}
      </select>

      {/* Clear */}
      {count > 0 && (
        <button
          onClick={clearFilters}
          className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200 border border-slate-700 hover:border-slate-500 rounded-md px-2 py-1.5 transition-colors"
        >
          <X className="h-3 w-3" />
          Clear {count > 0 && <span className="bg-violet-500 text-white rounded-full text-[10px] px-1.5 py-px ml-0.5">{count}</span>}
        </button>
      )}
    </div>
  );
}
