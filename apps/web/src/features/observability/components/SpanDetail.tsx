"use client";

import { useState } from "react";
import { X, ChevronDown, ChevronRight, Clock, Coins, Cpu, Wrench, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ObsSpan } from "@/types/observability";

interface SpanDetailProps {
  span: ObsSpan;
  onClose: () => void;
}

const kindConfig: Record<
  ObsSpan["kind"],
  { label: string; color: string; bg: string }
> = {
  agent: { label: "Agent", color: "text-violet-400", bg: "bg-violet-500/15 border-violet-500/30" },
  planner: { label: "Planner", color: "text-indigo-400", bg: "bg-indigo-500/15 border-indigo-500/30" },
  tool: { label: "Tool", color: "text-blue-400", bg: "bg-blue-500/15 border-blue-500/30" },
  model: { label: "Model", color: "text-amber-400", bg: "bg-amber-500/15 border-amber-500/30" },
  memory: { label: "Memory", color: "text-cyan-400", bg: "bg-cyan-500/15 border-cyan-500/30" },
  validator: { label: "Validator", color: "text-green-400", bg: "bg-green-500/15 border-green-500/30" },
  output: { label: "Output", color: "text-pink-400", bg: "bg-pink-500/15 border-pink-500/30" },
};

const statusColor: Record<ObsSpan["status"], string> = {
  success: "text-emerald-400",
  error: "text-red-400",
  running: "text-blue-400",
  timeout: "text-amber-400",
};

export function SpanDetail({ span, onClose }: SpanDetailProps) {
  const [attrsOpen, setAttrsOpen] = useState(false);
  const kind = kindConfig[span.kind];

  const attrs: Record<string, unknown> = {};
  if (span.model) attrs.model = span.model;
  if (span.toolName) attrs.tool_name = span.toolName;
  if (span.inputTokens) attrs.input_tokens = span.inputTokens;
  if (span.outputTokens) attrs.output_tokens = span.outputTokens;
  if (span.costUsd) attrs.cost_usd = span.costUsd;
  if (span.spanId) attrs.span_id = span.spanId;
  if (span.parentSpanId) attrs.parent_span_id = span.parentSpanId;

  return (
    <div className="flex flex-col h-full bg-slate-900 border-l border-slate-700">
      {/* Header */}
      <div className="flex items-start justify-between px-4 py-3 border-b border-slate-700">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span
              className={cn(
                "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium",
                kind.bg,
                kind.color,
              )}
            >
              {kind.label}
            </span>
            <span className={cn("text-xs font-medium", statusColor[span.status])}>
              {span.status}
            </span>
          </div>
          <h3 className="mt-1.5 text-sm font-semibold text-white truncate">{span.name}</h3>
        </div>
        <button
          onClick={onClose}
          className="ml-2 rounded-md p-1 text-slate-400 hover:bg-slate-700 hover:text-white transition-colors shrink-0"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-2 gap-3 p-4">
        <div className="rounded-lg bg-slate-800 p-3">
          <div className="flex items-center gap-1.5 text-slate-400 mb-1">
            <Clock className="h-3.5 w-3.5" />
            <span className="text-xs">Duration</span>
          </div>
          <p className="text-sm font-semibold text-white">
            {span.durationMs != null ? `${span.durationMs.toFixed(0)}ms` : "—"}
          </p>
        </div>

        <div className="rounded-lg bg-slate-800 p-3">
          <div className="flex items-center gap-1.5 text-slate-400 mb-1">
            <Coins className="h-3.5 w-3.5" />
            <span className="text-xs">Cost</span>
          </div>
          <p className="text-sm font-semibold text-white">
            ${span.costUsd.toFixed(6)}
          </p>
        </div>

        <div className="rounded-lg bg-slate-800 p-3">
          <div className="flex items-center gap-1.5 text-slate-400 mb-1">
            <Cpu className="h-3.5 w-3.5" />
            <span className="text-xs">Tokens In</span>
          </div>
          <p className="text-sm font-semibold text-white">
            {span.inputTokens.toLocaleString()}
          </p>
        </div>

        <div className="rounded-lg bg-slate-800 p-3">
          <div className="flex items-center gap-1.5 text-slate-400 mb-1">
            <Cpu className="h-3.5 w-3.5" />
            <span className="text-xs">Tokens Out</span>
          </div>
          <p className="text-sm font-semibold text-white">
            {span.outputTokens.toLocaleString()}
          </p>
        </div>
      </div>

      {/* Model / Tool */}
      {(span.model || span.toolName) && (
        <div className="px-4 pb-3">
          {span.model && (
            <div className="flex items-center gap-2 rounded-lg bg-amber-500/10 border border-amber-500/20 px-3 py-2">
              <Cpu className="h-3.5 w-3.5 text-amber-400" />
              <span className="text-xs text-amber-300 font-medium">{span.model}</span>
            </div>
          )}
          {span.toolName && (
            <div className="flex items-center gap-2 rounded-lg bg-blue-500/10 border border-blue-500/20 px-3 py-2 mt-2">
              <Wrench className="h-3.5 w-3.5 text-blue-400" />
              <span className="text-xs text-blue-300 font-medium">{span.toolName}</span>
            </div>
          )}
        </div>
      )}

      {/* Error Message */}
      {span.errorMessage && (
        <div className="mx-4 mb-3 flex items-start gap-2 rounded-lg bg-red-500/10 border border-red-500/20 px-3 py-2">
          <AlertCircle className="h-4 w-4 text-red-400 shrink-0 mt-0.5" />
          <p className="text-xs text-red-300 leading-relaxed">{span.errorMessage}</p>
        </div>
      )}

      {/* Attributes (collapsible) */}
      <div className="px-4 pb-4">
        <button
          onClick={() => setAttrsOpen(!attrsOpen)}
          className="flex w-full items-center justify-between rounded-lg border border-slate-700 bg-slate-800/50 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800 transition-colors"
        >
          <span>Attributes</span>
          {attrsOpen ? (
            <ChevronDown className="h-3.5 w-3.5" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5" />
          )}
        </button>
        {attrsOpen && (
          <pre className="mt-2 overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-300 border border-slate-800 max-h-64">
            {JSON.stringify(attrs, null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
}
