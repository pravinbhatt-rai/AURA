"use client";

import { ExternalLink, Bot, Wrench, Cpu } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ObsTrace } from "@/types/observability";
import { StatusBadge } from "./StatusBadge";

interface TraceRowProps {
  trace: ObsTrace;
  isSelected: boolean;
  onSelect: (traceId: string) => void;
}

function formatDuration(ms: number | null): string {
  if (ms == null) return "—";
  if (ms < 1000) return `${ms.toFixed(0)}ms`;
  return `${(ms / 1000).toFixed(2)}s`;
}

function formatCost(usd: number): string {
  if (usd < 0.001) return `$${usd.toFixed(6)}`;
  if (usd < 1) return `$${usd.toFixed(4)}`;
  return `$${usd.toFixed(2)}`;
}

function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
  return String(n);
}

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function TraceRow({ trace, isSelected, onSelect }: TraceRowProps) {
  return (
    <tr
      className={cn(
        "border-b border-slate-700/50 cursor-pointer transition-colors",
        isSelected
          ? "bg-violet-500/10 hover:bg-violet-500/15"
          : "hover:bg-slate-800/50",
      )}
      onClick={() => onSelect(trace.traceId)}
    >
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-violet-500/10 shrink-0">
            <Bot className="h-3.5 w-3.5 text-violet-400" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium text-white truncate max-w-[160px]">
              {trace.agentName}
            </p>
            {trace.framework && (
              <p className="text-xs text-slate-500 truncate">{trace.framework}</p>
            )}
          </div>
        </div>
      </td>
      <td className="px-4 py-3">
        <StatusBadge status={trace.status} />
      </td>
      <td className="px-4 py-3 tabular-nums">
        <span className="text-sm text-slate-300">
          {formatDuration(trace.durationMs)}
        </span>
      </td>
      <td className="px-4 py-3 tabular-nums">
        <span className="text-sm text-emerald-400">{formatCost(trace.totalCostUsd)}</span>
      </td>
      <td className="px-4 py-3 tabular-nums">
        <div className="flex items-center gap-1 text-sm text-slate-300">
          <Cpu className="h-3 w-3 text-slate-500" />
          {formatTokens(trace.totalInputTokens + trace.totalOutputTokens)}
        </div>
      </td>
      <td className="px-4 py-3 tabular-nums">
        <div className="flex items-center gap-1 text-sm text-slate-300">
          <Wrench className="h-3 w-3 text-slate-500" />
          {trace.totalToolCalls}
        </div>
      </td>
      <td className="px-4 py-3">
        <span className="text-xs text-slate-500">{formatTime(trace.startedAt)}</span>
      </td>
      <td className="px-4 py-3">
        <button
          onClick={(e) => {
            e.stopPropagation();
            onSelect(trace.traceId);
          }}
          className="flex items-center gap-1 rounded-md border border-slate-600 px-2 py-1 text-xs text-slate-300 hover:bg-slate-700 hover:text-white transition-colors"
        >
          <ExternalLink className="h-3 w-3" />
          View
        </button>
      </td>
    </tr>
  );
}
