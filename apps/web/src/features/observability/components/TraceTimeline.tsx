"use client";

import { useState, useMemo } from "react";
import { cn } from "@/lib/utils";
import type { ObsSpan } from "@/types/observability";
import { SpanDetail } from "./SpanDetail";
import { Skeleton } from "@/components/ui/skeleton";

interface TraceTimelineProps {
  spans: ObsSpan[];
  loading?: boolean;
}

const kindColors: Record<ObsSpan["kind"], string> = {
  agent: "bg-violet-500",
  planner: "bg-indigo-500",
  tool: "bg-blue-500",
  model: "bg-amber-500",
  memory: "bg-cyan-500",
  validator: "bg-green-500",
  output: "bg-pink-500",
};

const kindBorder: Record<ObsSpan["kind"], string> = {
  agent: "border-violet-500/50",
  planner: "border-indigo-500/50",
  tool: "border-blue-500/50",
  model: "border-amber-500/50",
  memory: "border-cyan-500/50",
  validator: "border-green-500/50",
  output: "border-pink-500/50",
};

interface SpanNode extends ObsSpan {
  depth: number;
  startOffsetMs: number;
}

function buildTree(spans: ObsSpan[]): SpanNode[] {
  if (spans.length === 0) return [];

  const startTimes = spans.map((s) => new Date(s.startedAt).getTime());
  const traceStart = Math.min(...startTimes);

  // Build parent-child map
  const byId: Record<string, ObsSpan> = {};
  spans.forEach((s) => (byId[s.spanId] = s));

  const children: Record<string, string[]> = {};
  const roots: string[] = [];
  spans.forEach((s) => {
    if (!s.parentSpanId || !byId[s.parentSpanId]) {
      roots.push(s.spanId);
    } else {
      const pid = s.parentSpanId!;
      if (!children[pid]) children[pid] = [];
      children[pid]!.push(s.spanId);
    }
  });

  const ordered: SpanNode[] = [];

  function walk(spanId: string, depth: number) {
    const span = byId[spanId];
    if (!span) return;
    ordered.push({
      ...span,
      depth,
      startOffsetMs: new Date(span.startedAt).getTime() - traceStart,
    });
    (children[spanId] ?? []).forEach((cid) => walk(cid, depth + 1));
  }

  roots.forEach((r) => walk(r, 0));
  return ordered;
}

export function TraceTimeline({ spans, loading }: TraceTimelineProps) {
  const [selectedSpan, setSelectedSpan] = useState<ObsSpan | null>(null);
  const [hoveredSpan, setHoveredSpan] = useState<string | null>(null);

  const nodes = useMemo(() => buildTree(spans), [spans]);

  const totalDuration = useMemo(() => {
    if (nodes.length === 0) return 1;
    const maxEnd = nodes.reduce((max, s) => {
      const end = s.startOffsetMs + (s.durationMs ?? 0);
      return Math.max(max, end);
    }, 0);
    return Math.max(maxEnd, 1);
  }, [nodes]);

  if (loading) {
    return (
      <div className="space-y-2 p-4">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-8 bg-slate-700" style={{ marginLeft: i * 12 }} />
        ))}
      </div>
    );
  }

  if (nodes.length === 0) {
    return (
      <div className="flex items-center justify-center h-40 text-sm text-slate-500">
        No spans found for this trace.
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-0">
      {/* Timeline */}
      <div className="flex-1 overflow-auto">
        {/* Header */}
        <div className="sticky top-0 z-10 flex bg-slate-900 border-b border-slate-700 text-xs text-slate-500 px-4 py-2 gap-4">
          <span className="w-48 shrink-0">Span</span>
          <span className="flex-1">Timeline</span>
          <span className="w-20 text-right">Duration</span>
        </div>

        {/* Rows */}
        {nodes.map((node) => {
          const leftPct = (node.startOffsetMs / totalDuration) * 100;
          const widthPct = Math.max(
            ((node.durationMs ?? 1) / totalDuration) * 100,
            0.5,
          );
          const isSelected = selectedSpan?.spanId === node.spanId;
          const isHovered = hoveredSpan === node.spanId;

          return (
            <div
              key={node.spanId}
              className={cn(
                "flex items-center gap-4 px-4 py-2 border-b border-slate-800 cursor-pointer transition-colors",
                isSelected
                  ? "bg-violet-500/10 border-l-2 border-l-violet-500"
                  : isHovered
                  ? "bg-slate-800/60"
                  : "hover:bg-slate-800/40",
              )}
              style={{ paddingLeft: `${16 + node.depth * 16}px` }}
              onClick={() => setSelectedSpan(isSelected ? null : node)}
              onMouseEnter={() => setHoveredSpan(node.spanId)}
              onMouseLeave={() => setHoveredSpan(null)}
            >
              {/* Name */}
              <div className="w-48 shrink-0 flex items-center gap-2 min-w-0">
                <span
                  className={cn(
                    "h-2 w-2 rounded-sm shrink-0",
                    kindColors[node.kind],
                  )}
                />
                <span className="text-xs text-slate-300 truncate">{node.name}</span>
              </div>

              {/* Bar */}
              <div className="flex-1 relative h-6">
                <div
                  className={cn(
                    "absolute top-1 h-4 rounded transition-opacity border",
                    kindColors[node.kind],
                    kindBorder[node.kind],
                    isHovered || isSelected ? "opacity-100" : "opacity-80",
                  )}
                  style={{
                    left: `${leftPct}%`,
                    width: `${widthPct}%`,
                    minWidth: "4px",
                  }}
                />
              </div>

              {/* Duration */}
              <span className="w-20 shrink-0 text-right text-xs text-slate-400 tabular-nums">
                {node.durationMs != null ? `${node.durationMs.toFixed(0)}ms` : "—"}
              </span>
            </div>
          );
        })}
      </div>

      {/* Span detail panel */}
      {selectedSpan && (
        <div className="w-72 shrink-0 overflow-auto">
          <SpanDetail
            span={selectedSpan}
            onClose={() => setSelectedSpan(null)}
          />
        </div>
      )}
    </div>
  );
}
