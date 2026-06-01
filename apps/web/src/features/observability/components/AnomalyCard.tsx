"use client";

import { useState } from "react";
import { AlertTriangle, ChevronDown, ChevronUp, GitBranch, Wrench, Cpu, FileCode, Lightbulb } from "lucide-react";
import { cn } from "@/lib/utils";
import { useObservabilityStore } from "@/store/observability.store";
import type { AnomalyExplanation } from "@/types/observability";

const SEVERITY_STYLES = {
  critical: { border: "border-red-500/40", bg: "bg-red-500/5", badge: "bg-red-500/20 text-red-300", icon: "text-red-400" },
  high:     { border: "border-orange-500/40", bg: "bg-orange-500/5", badge: "bg-orange-500/20 text-orange-300", icon: "text-orange-400" },
  medium:   { border: "border-amber-500/40", bg: "bg-amber-500/5", badge: "bg-amber-500/20 text-amber-300", icon: "text-amber-400" },
  low:      { border: "border-blue-500/40", bg: "bg-blue-500/5", badge: "bg-blue-500/20 text-blue-300", icon: "text-blue-400" },
};

const TYPE_LABELS: Record<AnomalyExplanation["anomalyType"], string> = {
  cost_spike:          "Cost Spike",
  latency_spike:       "Latency Spike",
  error_spike:         "Error Spike",
  hallucination_spike: "Hallucination Spike",
  token_waste:         "Token Waste",
};

function fmt(d: string) {
  return new Date(d).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

interface Props {
  anomaly: AnomalyExplanation;
}

export function AnomalyCard({ anomaly }: Props) {
  const [expanded, setExpanded] = useState(false);
  const { setSelectedTrace } = useObservabilityStore();
  const s = SEVERITY_STYLES[anomaly.severity];

  return (
    <div className={cn("rounded-xl border p-4 space-y-3 transition-all", s.border, s.bg)}>
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <AlertTriangle className={cn("h-4 w-4 shrink-0 mt-0.5", s.icon)} />
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className={cn("text-xs font-medium rounded-full px-2 py-0.5", s.badge)}>
                {anomaly.severity.toUpperCase()}
              </span>
              <span className="text-xs text-slate-400">{TYPE_LABELS[anomaly.anomalyType]}</span>
              <span className="text-xs text-slate-600">{fmt(anomaly.detectedAt)}</span>
            </div>
            <p className="text-sm font-medium text-white mt-1">{anomaly.summary}</p>
          </div>
        </div>
        <button
          onClick={() => setExpanded(!expanded)}
          className="shrink-0 flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200 transition-colors"
        >
          Why?
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {/* Root cause (always visible) */}
      <p className="text-xs text-slate-400 leading-relaxed">{anomaly.rootCause}</p>

      {/* Expanded — evidence */}
      {expanded && (
        <div className="space-y-3 pt-1 border-t border-slate-700/50">
          {anomaly.linkedTraceIds.length > 0 && (
            <div>
              <p className="text-xs font-medium text-slate-300 mb-1.5 flex items-center gap-1.5">
                <GitBranch className="h-3 w-3" /> Linked Traces
              </p>
              <div className="flex flex-wrap gap-1.5">
                {anomaly.linkedTraceIds.slice(0, 5).map((id) => (
                  <button
                    key={id}
                    onClick={() => setSelectedTrace(id)}
                    className="font-mono text-xs text-violet-400 hover:text-violet-300 border border-violet-500/30 rounded px-1.5 py-0.5 transition-colors"
                  >
                    {id.slice(0, 12)}…
                  </button>
                ))}
              </div>
            </div>
          )}

          {anomaly.linkedToolNames.length > 0 && (
            <div>
              <p className="text-xs font-medium text-slate-300 mb-1.5 flex items-center gap-1.5">
                <Wrench className="h-3 w-3" /> Affected Tools
              </p>
              <div className="flex flex-wrap gap-1.5">
                {anomaly.linkedToolNames.map((t) => (
                  <span key={t} className="text-xs bg-slate-700/60 text-slate-300 rounded px-2 py-0.5">{t}</span>
                ))}
              </div>
            </div>
          )}

          {anomaly.linkedModelNames.length > 0 && (
            <div>
              <p className="text-xs font-medium text-slate-300 mb-1.5 flex items-center gap-1.5">
                <Cpu className="h-3 w-3" /> Affected Models
              </p>
              <div className="flex flex-wrap gap-1.5">
                {anomaly.linkedModelNames.map((m) => (
                  <span key={m} className="text-xs bg-slate-700/60 text-slate-300 rounded px-2 py-0.5 font-mono">{m}</span>
                ))}
              </div>
            </div>
          )}

          {anomaly.linkedFileRefs.length > 0 && (
            <div>
              <p className="text-xs font-medium text-slate-300 mb-1.5 flex items-center gap-1.5">
                <FileCode className="h-3 w-3" /> Repository Files
              </p>
              <div className="space-y-1">
                {anomaly.linkedFileRefs.map((f) => (
                  <p key={f} className="text-xs font-mono text-slate-400">{f}</p>
                ))}
              </div>
            </div>
          )}

          {/* Suggested fix */}
          <div className="rounded-lg bg-slate-800/80 border border-slate-700 p-3 flex gap-2">
            <Lightbulb className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
            <p className="text-xs text-slate-300 leading-relaxed">{anomaly.suggestedFix}</p>
          </div>
        </div>
      )}
    </div>
  );
}
