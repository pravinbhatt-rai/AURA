"use client";

import React from "react";
import { useState, useEffect } from "react";
import {
  Rocket, CheckCircle2, XCircle, AlertTriangle, RefreshCw,
  Loader2, Activity, Shield, Zap, BarChart3, Globe,
  Brain, Cpu, Database, Server, Play,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

interface HealthCheck {
  name: string; status: string; latency_ms: number; message: string;
}

interface HealthData {
  overall_status: string; score: number; grade: string; launch_ready: boolean;
  checks: Record<string, HealthCheck[]>;
  critical_failures: string[]; warnings: string[]; timestamp: string;
}

interface ReadinessData {
  score: number; grade: string; launch_ready: boolean;
  category_scores: Record<string, number>;
  critical_failures: string[]; recommendations: string[];
  summary: string;
}

interface E2EResult {
  scenario: string; passed: boolean; steps_passed: number; steps_total: number;
  latency_ms: number; details: string[]; error?: string;
}

interface ReportData {
  readiness: { score: number; grade: string; launch_ready: boolean; category_scores: Record<string, number> };
  health_summary: { total_checks: number; passed: number; warnings: number; failed: number };
  platform_status: { working_systems: string[]; seeding_needed: string[] };
  recommendations: string[];
  verdict: string;
  next_steps: string[];
}

const STATUS_ICONS: Record<string, { icon: React.ElementType; color: string; bg: string }> = {
  pass:    { icon: CheckCircle2, color: "text-green-400", bg: "bg-green-500/10" },
  warn:    { icon: AlertTriangle, color: "text-amber-400", bg: "bg-amber-500/10" },
  fail:    { icon: XCircle, color: "text-red-400", bg: "bg-red-500/10" },
  skip:    { icon: Activity, color: "text-slate-500", bg: "bg-slate-800" },
};

const GRADE_STYLES: Record<string, { color: string; bg: string; label: string }> = {
  A: { color: "text-green-400", bg: "bg-green-500/20", label: "Excellent" },
  B: { color: "text-blue-400",  bg: "bg-blue-500/20",  label: "Good" },
  C: { color: "text-amber-400", bg: "bg-amber-500/20", label: "Acceptable" },
  D: { color: "text-orange-400",bg: "bg-orange-500/20",label: "Poor" },
  F: { color: "text-red-400",   bg: "bg-red-500/20",   label: "Critical" },
};

const CAT_ICONS: Record<string, React.ElementType> = {
  database: Database, cache: Server, runtime: Cpu, sandbox: Shield,
  gateway: Globe, tools: Zap, endpoints: Globe, memory: Brain,
  marketplace: BarChart3, networking: Activity, fabric: Globe, observability: Activity,
};

function ScoreRing({ score, grade }: { score: number; grade: string }) {
  const gs = GRADE_STYLES[grade] ?? GRADE_STYLES["F"]!;
  const r = 44; const circ = 2 * Math.PI * r;
  const dash = (score / 100) * circ;
  const strokeColor = grade === "A" ? "#4ade80" : grade === "B" ? "#60a5fa" :
                      grade === "C" ? "#fbbf24" : grade === "D" ? "#fb923c" : "#f87171";
  return (
    <div className="flex flex-col items-center">
      <div className="relative w-28 h-28">
        <svg viewBox="0 0 100 100" className="w-28 h-28 -rotate-90">
          <circle cx="50" cy="50" r={r} fill="none" stroke="#1e293b" strokeWidth="9" />
          <circle cx="50" cy="50" r={r} fill="none" stroke={strokeColor} strokeWidth="9"
            strokeDasharray={`${dash} ${circ}`} strokeLinecap="round" />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={cn("text-3xl font-bold", gs.color)}>{score.toFixed(0)}</span>
          <span className={cn("text-sm font-bold", gs.color)}>{grade}</span>
        </div>
      </div>
      <span className="text-xs text-slate-400 mt-1">{gs.label}</span>
    </div>
  );
}

export default function LaunchPage() {
  const [health, setHealth] = useState<HealthData | null>(null);
  const [readiness, setReadiness] = useState<ReadinessData | null>(null);
  const [e2eResults, setE2eResults] = useState<E2EResult[]>([]);
  const [report, setReport] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(false);
  const [e2eLoading, setE2eLoading] = useState(false);
  const [tab, setTab] = useState<"overview" | "health" | "e2e" | "report">("overview");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [hRes, rRes] = await Promise.allSettled([
        apiClient.get("/launch/health"),
        apiClient.get("/launch/readiness"),
      ]);
      if (hRes.status === "fulfilled") setHealth(hRes.value.data);
      if (rRes.status === "fulfilled") setReadiness(rRes.value.data);
    } finally { setLoading(false); }
  };

  const runE2E = async () => {
    setE2eLoading(true);
    try {
      const res = await apiClient.post("/launch/run-tests");
      setE2eResults(res.data.results || []);
      toast.success(`E2E: ${res.data.passed}/${res.data.total} passed`);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "E2E tests failed");
    } finally { setE2eLoading(false); }
  };

  const loadReport = async () => {
    try {
      const res = await apiClient.get("/launch/report");
      setReport(res.data);
    } catch { toast.error("Failed to load report"); }
  };

  useEffect(() => { loadAll(); }, []);
  useEffect(() => { if (tab === "report") loadReport(); }, [tab]);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-green-600 to-emerald-600 flex items-center justify-center">
              <Rocket className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Launch Readiness</h1>
              <p className="text-xs text-slate-500">Platform validation · E2E tests · Health checks</p>
            </div>
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="ghost" onClick={loadAll} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
        <div className="flex gap-1 mt-3">
          {(["overview","health","e2e","report"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn("px-3 py-1.5 text-xs font-medium rounded-lg capitalize transition-colors",
                tab === t ? "bg-green-600 text-white" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
              {t === "e2e" ? "E2E Tests" : t}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-5">

        {tab === "overview" && (
          <>
            <div className="flex gap-6 items-center">
              {readiness && <ScoreRing score={readiness.score} grade={readiness.grade} />}
              <div className="flex-1 space-y-3">
                {readiness && (
                  <>
                    <div className={cn("text-lg font-bold",
                      readiness.launch_ready ? "text-green-400" : readiness.score >= 70 ? "text-amber-400" : "text-red-400")}>
                      {readiness.launch_ready ? "🟢 READY TO LAUNCH" :
                       readiness.score >= 70 ? "🟡 NEARLY READY" : "🔴 NOT READY"}
                    </div>
                    <p className="text-xs text-slate-400">{readiness.summary}</p>
                    {(readiness.critical_failures?.length ?? 0) > 0 && (
                      <div className="space-y-1">
                        {readiness.critical_failures.map((f, i) => (
                          <p key={i} className="text-xs text-red-400 flex items-center gap-1">
                            <XCircle className="h-3 w-3 shrink-0" />{f}
                          </p>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>

            {readiness && (
              <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
                {Object.entries(readiness.category_scores).map(([cat, score]) => {
                  const Icon = CAT_ICONS[cat] ?? Activity;
                  return (
                    <div key={cat} className="rounded-lg bg-slate-800 p-2 text-center">
                      <Icon className={cn("h-4 w-4 mx-auto mb-1",
                        score >= 80 ? "text-green-400" : score >= 60 ? "text-amber-400" : "text-red-400")} />
                      <p className={cn("text-sm font-bold",
                        score >= 80 ? "text-green-400" : score >= 60 ? "text-amber-400" : "text-red-400")}>
                        {score.toFixed(0)}
                      </p>
                      <p className="text-[9px] text-slate-600 capitalize">{cat}</p>
                    </div>
                  );
                })}
              </div>
            )}

            {readiness?.recommendations && readiness.recommendations.length > 0 && (
              <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4 space-y-1">
                <p className="text-xs font-medium text-amber-400 mb-2">Action Items</p>
                {readiness.recommendations.map((r, i) => (
                  <p key={i} className="text-xs text-slate-400 flex items-start gap-1.5">
                    <span className="text-amber-400 shrink-0">→</span>{r}
                  </p>
                ))}
              </div>
            )}
          </>
        )}

        {tab === "health" && (
          <div className="space-y-3">
            {health ? Object.entries(health.checks).map(([category, checks]) => (
              <div key={category} className="rounded-xl border border-slate-700/50 bg-slate-900/80 overflow-hidden">
                <div className="px-4 py-2.5 bg-slate-800/50 flex items-center gap-2">
                  {React.createElement(CAT_ICONS[category] ?? Activity, { className: "h-3.5 w-3.5 text-slate-400" })}
                  <span className="text-xs font-medium text-slate-300 capitalize">{category}</span>
                </div>
                {checks.map((c, i) => {
                  const s = STATUS_ICONS[c.status] ?? STATUS_ICONS["skip"]!;
                  const StatusIcon = s.icon;
                  return (
                    <div key={i} className="flex items-center gap-3 px-4 py-2.5 border-t border-slate-800/40">
                      <div className={cn("h-6 w-6 rounded flex items-center justify-center shrink-0", s.bg)}>
                        <StatusIcon className={cn("h-3.5 w-3.5", s.color)} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-xs text-slate-300">{c.message}</p>
                        <p className="text-[10px] text-slate-600">{c.name}</p>
                      </div>
                      <span className="text-[10px] text-slate-600 shrink-0">{c.latency_ms.toFixed(0)}ms</span>
                    </div>
                  );
                })}
              </div>
            )) : (
              <div className="text-center py-10">
                <Activity className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">Loading health checks...</p>
              </div>
            )}
          </div>
        )}

        {tab === "e2e" && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-400">5 end-to-end scenarios validate the complete platform flow</p>
              <Button onClick={runE2E} disabled={e2eLoading} className="bg-green-600 hover:bg-green-700">
                {e2eLoading ? <><Loader2 className="h-4 w-4 animate-spin mr-2" />Running…</> :
                  <><Play className="h-4 w-4 mr-2" />Run All Tests</>}
              </Button>
            </div>
            {e2eResults.map(r => (
              <div key={r.scenario} className={cn("rounded-xl border p-4 space-y-2",
                r.passed ? "border-green-500/20 bg-green-500/5" : "border-red-500/20 bg-red-500/5")}>
                <div className="flex items-center gap-2">
                  {r.passed ? <CheckCircle2 className="h-4 w-4 text-green-400" /> : <XCircle className="h-4 w-4 text-red-400" />}
                  <span className="text-sm font-medium text-slate-200 capitalize">{r.scenario.replace(/_/g, " ")}</span>
                  <span className="text-xs text-slate-500 ml-auto">{r.latency_ms.toFixed(0)}ms · {r.steps_passed}/{r.steps_total} steps</span>
                </div>
                {r.error && <p className="text-xs text-red-400">{r.error}</p>}
                <div className="flex flex-wrap gap-1">
                  {r.details.map((d, i) => (
                    <span key={i} className="text-[10px] bg-slate-800 text-slate-500 px-2 py-0.5 rounded">{d}</span>
                  ))}
                </div>
              </div>
            ))}
            {e2eResults.length === 0 && (
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-6 text-center">
                <Play className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">Click "Run All Tests" to validate the platform</p>
                <div className="mt-4 space-y-1 text-left max-w-md mx-auto">
                  {["Deploy Agent + Chat", "Agent-to-Agent Messaging", "Tool Execution + Permission Check",
                    "Marketplace Install + Deploy", "Memory Persistence (survives restart)"].map((s, i) => (
                    <p key={i} className="text-xs text-slate-600 flex items-center gap-2">
                      <span className="text-slate-700">#{i+1}</span>{s}
                    </p>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {tab === "report" && report && (
          <div className="space-y-4">
            {/* Verdict */}
            <div className={cn("rounded-xl border p-5 text-center",
              report.readiness.launch_ready ? "border-green-500/30 bg-green-500/5" : "border-amber-500/30 bg-amber-500/5")}>
              <p className="text-2xl font-bold mb-2">{report.verdict}</p>
              <p className="text-sm text-slate-400">
                Readiness: {report.readiness.score.toFixed(0)}/100 · Grade: {report.readiness.grade}
              </p>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-2 gap-4">
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                <p className="text-xs font-medium text-slate-300 mb-2">Health Summary</p>
                <div className="space-y-1 text-xs">
                  <div className="flex justify-between"><span className="text-slate-500">Checks passed</span><span className="text-green-400">{report.health_summary.passed}/{report.health_summary.total_checks}</span></div>
                  <div className="flex justify-between"><span className="text-slate-500">Warnings</span><span className="text-amber-400">{report.health_summary.warnings}</span></div>
                  <div className="flex justify-between"><span className="text-slate-500">Failures</span><span className="text-red-400">{report.health_summary.failed}</span></div>
                </div>
              </div>
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                <p className="text-xs font-medium text-slate-300 mb-2">Working Systems</p>
                <div className="flex flex-wrap gap-1">
                  {report.platform_status.working_systems.map(s => (
                    <Badge key={s} className="text-[9px] bg-green-500/20 text-green-400 border-green-500/30">{s}</Badge>
                  ))}
                </div>
              </div>
            </div>

            {/* Seeding needed */}
            {report.platform_status.seeding_needed.length > 0 && (
              <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
                <p className="text-xs font-medium text-amber-400 mb-2">Seeding Required</p>
                {report.platform_status.seeding_needed.map((s, i) => (
                  <code key={i} className="block text-[10px] text-slate-300 bg-slate-800 rounded px-2 py-1 mb-1">{s}</code>
                ))}
              </div>
            )}

            {/* Next steps */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
              <p className="text-xs font-medium text-slate-300 mb-2">Next Steps</p>
              {report.next_steps.map((s, i) => (
                <p key={i} className="text-xs text-slate-400 flex items-start gap-1.5 mb-1">
                  <span className="text-green-400 shrink-0">{i+1}.</span>{s}
                </p>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

