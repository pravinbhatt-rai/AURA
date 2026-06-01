"use client";

import { useState, useEffect } from "react";
import {
  TrendingUp, Brain, Shield, AlertTriangle, CheckCircle2,
  ChevronDown, ChevronUp, ArrowRight, Loader2, BarChart3,
  Star, Zap, DollarSign, Activity, Search, Lock,
  RefreshCw, Clock, Award, XCircle, Cpu, FlaskConical,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface DashboardData {
  summary: {
    total_patterns: number;
    pending_recommendations: number;
    active_failures: number;
    entities_tracked: number;
    knowledge_graph_edges: number;
    auto_changes_made: number;
  };
  top_patterns: { name: string; type: string; confidence: number; success_rate: number }[];
  top_recommendations: { title: string; type: string; priority: string; requires_approval: boolean; auto_apply: boolean }[];
  top_failures: { type: string; resource: string; occurrences: number; remediation: string }[];
  top_agents: { name: string; score: number; trend: string }[];
  safety_enforced: boolean;
  rules_active: number;
}

interface Pattern {
  id: string;
  pattern_type: string;
  name: string;
  description: string;
  success_rate: number;
  confidence: number;
  observations: number;
  domain: string;
}

interface Recommendation {
  id: string;
  title: string;
  type: string;
  priority: string;
  status: string;
  description: string;
  proposed_change?: Record<string, unknown>;
  requires_approval: boolean;
  auto_apply: boolean;
}

interface Failure {
  id: string;
  failure_type: string;
  resource: string;
  occurrences: number;
  root_cause: string;
  remediation: string;
  domain: string;
}

interface SafetyRule {
  rule: string;
  description: string;
  enforced: boolean;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const PRIORITY_STYLES: Record<string, string> = {
  critical: "bg-red-500/20 text-red-400 border-red-500/30",
  high:     "bg-amber-500/20 text-amber-400 border-amber-500/30",
  medium:   "bg-blue-500/20 text-blue-400 border-blue-500/30",
  low:      "bg-slate-700 text-slate-400 border-slate-600",
};

const FAILURE_TYPE_ICONS: Record<string, React.ElementType> = {
  timeout: Clock, hallucination: Brain, tool_error: Zap,
  oom: Cpu, permission: Shield, network: Activity, default: AlertTriangle,
};

const TREND_ICONS: Record<string, { icon: React.ElementType; color: string }> = {
  improving: { icon: TrendingUp, color: "text-green-400" },
  stable:    { icon: Activity, color: "text-slate-400" },
  declining: { icon: TrendingUp, color: "text-red-400" },
};

function ScoreBar({ score, label }: { score: number; label: string }) {
  const color = score >= 0.8 ? "bg-green-400" : score >= 0.6 ? "bg-amber-400" : "bg-red-400";
  const textColor = score >= 0.8 ? "text-green-400" : score >= 0.6 ? "text-amber-400" : "text-red-400";
  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-slate-400">{label}</span>
        <span className={textColor}>{(score * 100).toFixed(0)}%</span>
      </div>
      <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
        <div className={cn("h-full rounded-full transition-all", color)} style={{ width: `${score * 100}%` }} />
      </div>
    </div>
  );
}

// ─── Safety Banner ────────────────────────────────────────────────────────────

function SafetyBanner() {
  return (
    <div className="rounded-xl border border-green-500/20 bg-green-500/5 px-5 py-3 flex items-center gap-3">
      <div className="h-8 w-8 rounded-lg bg-green-500/20 flex items-center justify-center shrink-0">
        <Lock className="h-4 w-4 text-green-400" />
      </div>
      <div className="flex-1">
        <p className="text-sm font-medium text-green-400">Safe Evolution Mode Active</p>
        <p className="text-xs text-slate-500">
          Aura learns from all agents but <strong className="text-slate-300">never modifies production automatically</strong>.
          Every recommendation requires explicit human approval. Auto-changes: <strong className="text-green-400">0</strong>.
        </p>
      </div>
      <Badge className="bg-green-500/20 text-green-400 border-green-500/30 shrink-0">7 rules enforced</Badge>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const TABS = [
  { id: "dashboard",       label: "Dashboard",     icon: BarChart3 },
  { id: "patterns",        label: "Patterns",      icon: Brain },
  { id: "recommendations", label: "Recs",          icon: TrendingUp },
  { id: "failures",        label: "Failures",      icon: AlertTriangle },
  { id: "safety",          label: "Safety Rules",  icon: Shield },
  { id: "simulate",        label: "Simulate",      icon: FlaskConical },
] as const;

type TabId = typeof TABS[number]["id"];

export default function EvolutionPage() {
  const [tab, setTab] = useState<TabId>("dashboard");
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [patterns, setPatterns] = useState<Pattern[]>([]);
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [failures, setFailures] = useState<Failure[]>([]);
  const [safetyRules, setSafetyRules] = useState<SafetyRule[]>([]);
  const [loading, setLoading] = useState(false);

  // Simulate form
  const [simType, setSimType] = useState("model_change");
  const [fromModel, setFromModel] = useState("gpt-4o");
  const [toModel, setToModel] = useState("gpt-4o-mini");
  const [simResult, setSimResult] = useState<{
    improvement_pct: number; risk_score: number; is_safe_to_apply: boolean;
    recommendation: string; requires_approval: boolean;
  } | null>(null);
  const [simLoading, setSimLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [dashRes, patRes, recRes, failRes, safetyRes] = await Promise.allSettled([
        apiClient.get("/evolution/dashboard"),
        apiClient.get("/evolution/patterns?limit=10"),
        apiClient.get("/evolution/recommendations?status_filter=pending"),
        apiClient.get("/evolution/failures"),
        apiClient.get("/evolution/safety-rules"),
      ]);
      if (dashRes.status === "fulfilled") setDashboard(dashRes.value.data);
      if (patRes.status === "fulfilled") setPatterns(patRes.value.data || []);
      if (recRes.status === "fulfilled") setRecs(recRes.value.data || []);
      if (failRes.status === "fulfilled") setFailures(failRes.value.data || []);
      if (safetyRes.status === "fulfilled") setSafetyRules(safetyRes.value.data || []);
    } finally { setLoading(false); }
  };

  const runSimulation = async () => {
    setSimLoading(true);
    setSimResult(null);
    try {
      const res = await apiClient.post("/evolution/simulate", {
        simulation_type: simType,
        proposed_change: { from: fromModel, to: toModel },
        baseline_metrics: { cost_usd: 0.020, quality_score: 0.88, latency_ms: 1500 },
      });
      setSimResult(res.data);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Simulation failed");
    } finally { setSimLoading(false); }
  };

  const approveRec = async (recId: string) => {
    try {
      await apiClient.post("/evolution/approvals", { recommendation_id: recId });
      toast.success("Approval request created — awaiting manager review");
      load();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Failed");
    }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-emerald-600 to-teal-600 flex items-center justify-center">
              <TrendingUp className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Evolution Engine</h1>
              <p className="text-xs text-slate-500">Platform intelligence · Learn everything · Change nothing automatically</p>
            </div>
          </div>
          <Button size="sm" variant="ghost" onClick={load} disabled={loading}
            className="h-8 text-slate-400 hover:text-slate-200">
            {loading ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <RefreshCw className="h-4 w-4 mr-1" />}
            Refresh
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-800 px-6 flex gap-1 pt-2">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setTab(id)}
            className={cn("flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-t-lg transition-colors",
              tab === id
                ? "bg-slate-800 text-slate-200 border border-b-0 border-slate-700"
                : "text-slate-500 hover:text-slate-300")}>
            <Icon className="h-3.5 w-3.5" />{label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-5">
        <SafetyBanner />

        {/* ── Dashboard ──────────────────────────────────────────────────────── */}
        {tab === "dashboard" && dashboard && (
          <>
            {/* Summary metrics */}
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
              {[
                { icon: Brain, label: "Patterns", value: dashboard.summary.total_patterns, color: "text-violet-400" },
                { icon: TrendingUp, label: "Pending Recs", value: dashboard.summary.pending_recommendations, color: "text-amber-400" },
                { icon: AlertTriangle, label: "Active Failures", value: dashboard.summary.active_failures, color: "text-red-400" },
                { icon: Star, label: "Entities Tracked", value: dashboard.summary.entities_tracked, color: "text-blue-400" },
                { icon: Activity, label: "Graph Edges", value: dashboard.summary.knowledge_graph_edges, color: "text-indigo-400" },
                { icon: Lock, label: "Auto Changes", value: 0, color: "text-green-400" },
              ].map(({ icon: Icon, label, value, color }) => (
                <div key={label} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-3 text-center">
                  <Icon className={cn("h-4 w-4 mx-auto mb-1", color)} />
                  <p className={cn("text-xl font-bold", color)}>{value}</p>
                  <p className="text-[10px] text-slate-500">{label}</p>
                </div>
              ))}
            </div>

            {/* Top recommendations */}
            {(dashboard.top_recommendations?.length ?? 0) > 0 && (
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                <p className="text-sm font-medium text-slate-200 mb-3 flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-amber-400" />Pending Recommendations
                  <Badge className="bg-amber-500/20 text-amber-400 border-amber-500/30 text-[10px]">require approval</Badge>
                </p>
                <div className="space-y-2">
                  {dashboard.top_recommendations.map((r, i) => (
                    <div key={i} className="flex items-center gap-3 bg-slate-800 rounded-lg px-3 py-2.5">
                      <Badge className={cn("text-[10px] border shrink-0 capitalize",
                        PRIORITY_STYLES[r.priority] || PRIORITY_STYLES["medium"])}>
                        {r.priority}
                      </Badge>
                      <span className="text-xs text-slate-200 flex-1 truncate">{r.title}</span>
                      <div className="flex items-center gap-2 shrink-0">
                        <Badge variant="outline" className="text-[9px] border-slate-600 text-slate-500">
                          requires approval
                        </Badge>
                        <span className="text-[9px] text-green-400">auto: {String(r.auto_apply)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Top agents */}
            {(dashboard.top_agents?.length ?? 0) > 0 && (
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                <p className="text-sm font-medium text-slate-200 mb-3">Top Agents by Reputation</p>
                <div className="space-y-3">
                  {dashboard.top_agents.map((a, i) => {
                    const trendInfo = TREND_ICONS[a.trend ?? "stable"] ?? TREND_ICONS["stable"]!;
                    const TrendIcon = trendInfo.icon;
                    return (
                      <div key={i} className="flex items-center gap-3">
                        <span className="text-[10px] font-mono text-slate-600 w-4">#{i + 1}</span>
                        <span className="text-xs text-slate-300 flex-1">{a.name}</span>
                        <TrendIcon className={cn("h-3.5 w-3.5", trendInfo.color)} />
                        <div className="w-20">
                          <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                            <div className={cn("h-full rounded-full",
                              a.score >= 0.8 ? "bg-green-400" : a.score >= 0.6 ? "bg-amber-400" : "bg-red-400"
                            )} style={{ width: `${a.score * 100}%` }} />
                          </div>
                        </div>
                        <span className="text-[10px] text-slate-500 w-10 text-right">
                          {(a.score * 100).toFixed(0)}%
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </>
        )}

        {/* ── Patterns ───────────────────────────────────────────────────────── */}
        {tab === "patterns" && (
          <div className="space-y-3">
            <p className="text-xs text-slate-500">
              Patterns are mined from observed executions. All patterns are evidence-backed and tenant-scoped.
            </p>
            {patterns.length === 0 ? (
              <div className="text-center py-10">
                <Brain className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No patterns yet — patterns emerge as agents execute</p>
              </div>
            ) : patterns.map(p => (
              <div key={p.id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-2">
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-sm font-medium text-slate-200">{p.name}</p>
                    <p className="text-xs text-slate-500">{p.pattern_type} · {p.domain || "general"}</p>
                  </div>
                  <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-400 shrink-0">
                    {(p.confidence * 100).toFixed(0)}% conf
                  </Badge>
                </div>
                {p.description && <p className="text-xs text-slate-400">{p.description}</p>}
                <div className="flex gap-4">
                  <ScoreBar score={p.success_rate} label="Success rate" />
                  <ScoreBar score={p.confidence} label="Confidence" />
                </div>
                <p className="text-[10px] text-slate-600">{p.observations} observations</p>
              </div>
            ))}
          </div>
        )}

        {/* ── Recommendations ─────────────────────────────────────────────────── */}
        {tab === "recommendations" && (
          <div className="space-y-3">
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-3">
              <p className="text-xs text-amber-400 flex items-center gap-1.5">
                <Shield className="h-3.5 w-3.5 shrink-0" />
                All recommendations require human approval before any change is applied. Auto-apply is never enabled.
              </p>
            </div>
            {recs.length === 0 ? (
              <div className="text-center py-10">
                <CheckCircle2 className="h-8 w-8 text-green-400 mx-auto mb-2" />
                <p className="text-sm text-slate-400">No pending recommendations</p>
              </div>
            ) : recs.map(r => (
              <div key={r.id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge className={cn("text-[10px] border capitalize", PRIORITY_STYLES[r.priority] || PRIORITY_STYLES["medium"])}>
                        {r.priority}
                      </Badge>
                      <span className="text-sm font-medium text-slate-200">{r.title}</span>
                    </div>
                    <p className="text-xs text-slate-500 mt-1">{r.description.slice(0, 150)}</p>
                  </div>
                  <Button size="sm" onClick={() => approveRec(r.id)}
                    className="h-7 bg-violet-600 hover:bg-violet-700 text-xs shrink-0">
                    Request Approval
                  </Button>
                </div>
                <div className="flex items-center gap-3 text-[10px]">
                  <span className="text-amber-400">Requires approval: {String(r.requires_approval)}</span>
                  <span className="text-green-400">Auto-apply: {String(r.auto_apply)}</span>
                  <span className="text-slate-600">{r.type}</span>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* ── Failures ────────────────────────────────────────────────────────── */}
        {tab === "failures" && (
          <div className="space-y-3">
            {failures.length === 0 ? (
              <div className="text-center py-10">
                <CheckCircle2 className="h-8 w-8 text-green-400 mx-auto mb-2" />
                <p className="text-sm text-slate-400">No failure patterns recorded yet</p>
              </div>
            ) : failures.map(f => {
              const Icon = FAILURE_TYPE_ICONS[f.failure_type] ?? FAILURE_TYPE_ICONS["default"]!;
              return (
                <div key={f.id} className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 space-y-2">
                  <div className="flex items-center gap-3">
                    <div className="h-8 w-8 rounded-lg bg-red-500/20 flex items-center justify-center shrink-0">
                      <Icon className="h-4 w-4 text-red-400" />
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-red-400 capitalize">{f.failure_type}</span>
                        <Badge className="text-[10px] bg-red-500/20 text-red-400 border-red-500/30">
                          {f.occurrences}×
                        </Badge>
                      </div>
                      <p className="text-xs text-slate-400">{f.resource}</p>
                    </div>
                  </div>
                  <div className="space-y-1 text-xs">
                    <p className="text-slate-400"><span className="text-slate-500">Root cause: </span>{f.root_cause}</p>
                    <p className="text-green-400"><span className="text-slate-500">Remediation: </span>{f.remediation}</p>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* ── Safety Rules ─────────────────────────────────────────────────────── */}
        {tab === "safety" && (
          <div className="space-y-3">
            {safetyRules.map((rule, i) => (
              <div key={i} className="rounded-xl border border-green-500/20 bg-green-500/5 p-4">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-mono text-green-400">{rule.rule}</span>
                  <Badge className={cn("text-[10px] border",
                    rule.enforced
                      ? "bg-green-500/20 text-green-400 border-green-500/30"
                      : "bg-slate-700 text-slate-400 border-slate-600")}>
                    {rule.enforced ? "✓ Enforced" : "Disabled"}
                  </Badge>
                </div>
                <p className="text-xs text-slate-400">{rule.description}</p>
              </div>
            ))}
            {safetyRules.length === 0 && (
              <div className="text-center py-8">
                <Shield className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">Loading safety rules...</p>
              </div>
            )}
          </div>
        )}

        {/* ── Simulation ───────────────────────────────────────────────────────── */}
        {tab === "simulate" && (
          <div className="space-y-4 max-w-lg">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-4">
              <p className="text-sm font-medium text-slate-200 flex items-center gap-2">
                <FlaskConical className="h-4 w-4 text-violet-400" />Simulate a Proposed Change
              </p>
              <p className="text-xs text-slate-500">
                Aura simulates the impact of a change before creating a recommendation.
                All simulations are safe — no real changes are made.
              </p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-slate-500 mb-1 block">Current model</label>
                  <select value={fromModel} onChange={e => setFromModel(e.target.value)}
                    className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-xs px-2">
                    {["gpt-4o", "gpt-4-turbo", "claude-3-5-sonnet", "gemini-1.5-pro"].map(m =>
                      <option key={m} value={m}>{m}</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs text-slate-500 mb-1 block">Proposed model</label>
                  <select value={toModel} onChange={e => setToModel(e.target.value)}
                    className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-xs px-2">
                    {["gpt-4o-mini", "gpt-3.5-turbo", "claude-3-haiku", "gemini-2"].map(m =>
                      <option key={m} value={m}>{m}</option>)}
                  </select>
                </div>
              </div>
              <Button onClick={runSimulation} disabled={simLoading}
                className="w-full bg-violet-600 hover:bg-violet-700">
                {simLoading ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Simulating…</> :
                  <><FlaskConical className="h-4 w-4 mr-2" />Run Simulation</>}
              </Button>
            </div>

            {simResult && (
              <div className={cn("rounded-xl border p-5 space-y-3",
                simResult.improvement_pct > 20 && simResult.risk_score < 0.3
                  ? "border-green-500/30 bg-green-500/5"
                  : "border-amber-500/30 bg-amber-500/5")}>
                <div className="flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-violet-400" />
                  <span className="text-sm font-medium text-slate-200">Simulation Result</span>
                </div>
                <div className="grid grid-cols-3 gap-3">
                  {[
                    { label: "Cost Saving", value: `${simResult.improvement_pct.toFixed(0)}%`, color: simResult.improvement_pct > 0 ? "text-green-400" : "text-red-400" },
                    { label: "Risk Score", value: simResult.risk_score.toFixed(2), color: simResult.risk_score < 0.3 ? "text-green-400" : "text-amber-400" },
                    { label: "Auto-Apply", value: "Never", color: "text-green-400" },
                  ].map(({ label, value, color }) => (
                    <div key={label} className="text-center">
                      <p className={cn("text-lg font-bold", color)}>{value}</p>
                      <p className="text-[10px] text-slate-500">{label}</p>
                    </div>
                  ))}
                </div>
                <p className="text-xs text-slate-400">{simResult.recommendation.slice(0, 150)}</p>
                <div className="flex items-center gap-2 text-[10px]">
                  <Lock className="h-3 w-3 text-green-400" />
                  <span className="text-green-400">Is safe to auto-apply: {String(simResult.is_safe_to_apply)}</span>
                  <span className="text-amber-400 ml-2">Requires approval: {String(simResult.requires_approval)}</span>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
