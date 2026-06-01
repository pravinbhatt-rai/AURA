"use client";

import { useState, useEffect } from "react";
import {
  CheckCircle2, XCircle, Clock, AlertTriangle, Shield,
  DollarSign, GitBranch, Building2, Cpu, Key,
  RefreshCw, Loader2, ChevronDown, ChevronUp,
  Users, BarChart3, FileText, Plus, Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface ApprovalItem {
  id: string; title: string; description?: string;
  requester_name?: string; requester_type: string;
  action_type: string; category: string;
  status: string; risk_score: number; risk_level: string;
  required_approvers: number; approvals_received: number;
  expires_at?: string; created_at: string;
}

interface ApprovalDetail extends ApprovalItem {
  steps: { step: number; name: string; role: string; approver: string; status: string; decision?: string; comment?: string }[];
  decisions: { approver: string; decision: string; comment?: string; at: string }[];
  evidence?: { agent_reasoning?: string; risk_analysis?: Record<string, unknown>; rollback_plan?: string };
  simulation?: { success_probability?: number; downtime_seconds?: number; cost_impact_usd?: number; warnings?: string[]; rollback_feasible?: boolean };
  can_approve: boolean;
}

interface Metrics {
  total_requests: number; pending: number; approved: number;
  denied: number; expired: number; approval_rate_pct: number;
  by_category: Record<string, number>; by_risk_level: Record<string, number>;
  critical_pending: number;
}

interface CopilotPlan {
  detected_action: string; action_type: string; risk_level: string;
  requires_approval: boolean; explanation: string; context_needed: string[];
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const RISK_STYLES: Record<string, { badge: string; border: string }> = {
  low:      { badge: "bg-green-500/20 text-green-400 border-green-500/30",  border: "border-green-500/20" },
  medium:   { badge: "bg-amber-500/20 text-amber-400 border-amber-500/30", border: "border-amber-500/20" },
  high:     { badge: "bg-red-500/20 text-red-400 border-red-500/30",       border: "border-red-500/20" },
  critical: { badge: "bg-red-700/30 text-red-300 border-red-700/40",       border: "border-red-700/30" },
};

const STATUS_STYLES: Record<string, { icon: React.ElementType; color: string; bg: string }> = {
  pending:           { icon: Clock,        color: "text-amber-400", bg: "bg-amber-500/10" },
  approved:          { icon: CheckCircle2, color: "text-green-400", bg: "bg-green-500/10" },
  denied:            { icon: XCircle,      color: "text-red-400",   bg: "bg-red-500/10" },
  expired:           { icon: Clock,        color: "text-slate-500", bg: "bg-slate-800" },
  cancelled:         { icon: XCircle,      color: "text-slate-500", bg: "bg-slate-800" },
  changes_requested: { icon: AlertTriangle,color: "text-amber-400", bg: "bg-amber-500/10" },
};

const CATEGORY_ICONS: Record<string, React.ElementType> = {
  operational: Cpu, financial: DollarSign, security: Shield,
  development: GitBranch, enterprise: Building2, default: Key,
};

const REQUESTER_ICONS: Record<string, React.ElementType> = {
  agent: Zap, swarm: Users, user: FileText, system: Cpu,
};

function ApprovalCard({
  item, selected, onClick,
}: {
  item: ApprovalItem; selected: boolean; onClick: () => void;
}) {
  const rStyle = RISK_STYLES[item.risk_level] ?? RISK_STYLES["medium"]!;
  const sStyle = STATUS_STYLES[item.status] ?? STATUS_STYLES["pending"]!;
  const StatusIcon = sStyle.icon;
  const CatIcon = CATEGORY_ICONS[item.category] ?? CATEGORY_ICONS["default"]!;
  const expires = item.expires_at ? new Date(item.expires_at) : null;
  const hoursLeft = expires ? (expires.getTime() - Date.now()) / 3600000 : null;
  const isUrgent = (hoursLeft !== null && hoursLeft < 2) && item.status === "pending";

  return (
    <div onClick={onClick}
      className={cn(
        "rounded-xl border p-4 cursor-pointer transition-all duration-150",
        selected ? "border-violet-500/50 bg-violet-500/5" :
        isUrgent ? `border-red-500/30 bg-red-500/5 hover:border-red-500/50` :
        "border-slate-700/50 bg-slate-900/80 hover:border-slate-600",
      )}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 flex-1 min-w-0">
          <div className={cn("h-8 w-8 rounded-lg flex items-center justify-center shrink-0", sStyle.bg)}>
            <StatusIcon className={cn("h-4 w-4", sStyle.color)} />
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-slate-200 truncate">{item.title}</p>
            <div className="flex items-center gap-2 mt-0.5">
              <CatIcon className="h-3 w-3 text-slate-500" />
              <span className="text-[10px] text-slate-500">{item.category} · {item.requester_name || item.requester_type}</span>
            </div>
          </div>
        </div>
        <div className="flex flex-col items-end gap-1 shrink-0">
          <Badge className={cn("text-[9px] border", rStyle.badge)}>{item.risk_level}</Badge>
          <span className="text-[10px] text-slate-600">{new Date(item.created_at).toLocaleDateString()}</span>
        </div>
      </div>
      {isUrgent && (
        <div className="mt-2 flex items-center gap-1 text-[10px] text-red-400">
          <AlertTriangle className="h-3 w-3" />Expires in {hoursLeft!.toFixed(1)}h
        </div>
      )}
      {item.status === "pending" && (
        <div className="mt-2">
          <div className="flex justify-between text-[10px] text-slate-600 mb-1">
            <span>Approvals</span>
            <span>{item.approvals_received}/{item.required_approvers}</span>
          </div>
          <div className="h-1 bg-slate-800 rounded-full overflow-hidden">
            <div className="h-full bg-amber-400 rounded-full transition-all"
              style={{ width: `${(item.approvals_received / Math.max(item.required_approvers, 1)) * 100}%` }} />
          </div>
        </div>
      )}
    </div>
  );
}

function ApprovalDetailPanel({ detail, onDecision }: { detail: ApprovalDetail; onDecision: () => void }) {
  const [comment, setComment] = useState("");
  const [loading, setLoading] = useState(false);
  const [showSim, setShowSim] = useState(false);
  const rStyle = RISK_STYLES[detail.risk_level] ?? RISK_STYLES["medium"]!;

  const decide = async (decision: "approve" | "deny") => {
    setLoading(true);
    try {
      await apiClient.post(`/approvals/${detail.id}/${decision}`, { comment });
      toast.success(decision === "approve" ? "Approved successfully" : "Request denied");
      setComment("");
      onDecision();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Decision failed");
    } finally { setLoading(false); }
  };

  return (
    <div className="flex flex-col h-full bg-slate-900/60 border-l border-slate-800 overflow-y-auto">
      {/* Header */}
      <div className={cn("border-b border-slate-800 px-5 py-4", rStyle.border, "border-l-4")}>
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-100">{detail.title}</h2>
            <p className="text-xs text-slate-500 mt-1">{detail.action_type} · {detail.category}</p>
          </div>
          <Badge className={cn("text-xs border ml-3", rStyle.badge)}>{detail.risk_level} {detail.risk_score.toFixed(0)}</Badge>
        </div>
        {detail.description && (
          <p className="text-xs text-slate-400 mt-2 leading-relaxed">{detail.description}</p>
        )}
      </div>

      <div className="flex-1 p-5 space-y-5">
        {/* Simulation */}
        {detail.simulation && (
          <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 overflow-hidden">
            <button onClick={() => setShowSim(!showSim)}
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-slate-800/50">
              <span className="text-xs font-medium text-slate-300">Pre-approval Simulation</span>
              <div className="flex items-center gap-2">
                <Badge className="text-[10px] bg-green-500/20 text-green-400 border-green-500/30">
                  {((detail.simulation.success_probability ?? 0) * 100).toFixed(0)}% success
                </Badge>
                {showSim ? <ChevronUp className="h-3.5 w-3.5 text-slate-500" /> : <ChevronDown className="h-3.5 w-3.5 text-slate-500" />}
              </div>
            </button>
            {showSim && (
              <div className="px-4 pb-4 space-y-2 text-xs">
                {[
                  ["Downtime", `${detail.simulation.downtime_seconds ?? 0}s`],
                  ["Cost impact", detail.simulation.cost_impact_usd ? `$${detail.simulation.cost_impact_usd.toFixed(2)}` : "$0"],
                  ["Rollback", detail.simulation.rollback_feasible ? "Feasible ✓" : "Not feasible ✗"],
                ].map(([k, v]) => (
                  <div key={k} className="flex justify-between bg-slate-800 rounded px-3 py-1.5">
                    <span className="text-slate-500">{k}</span>
                    <span className="text-slate-300">{v}</span>
                  </div>
                ))}
                {detail.simulation.warnings?.map((w, i) => (
                  <p key={i} className="text-amber-400 flex items-center gap-1">
                    <AlertTriangle className="h-3 w-3 shrink-0" />{w}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Workflow steps */}
        {detail.steps.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-medium text-slate-400">Approval Workflow</p>
            {detail.steps.map(s => (
              <div key={s.step} className={cn("flex items-center gap-3 rounded-lg px-3 py-2.5 border",
                s.status === "approved" ? "border-green-500/20 bg-green-500/5" :
                s.status === "denied" ? "border-red-500/20 bg-red-500/5" :
                s.status === "pending" ? "border-amber-500/20 bg-amber-500/5" :
                "border-slate-700/50 bg-slate-900/60")}>
                <div className="h-5 w-5 rounded-full bg-slate-800 flex items-center justify-center text-[10px] text-slate-400 shrink-0">{s.step}</div>
                <div className="flex-1">
                  <p className="text-xs text-slate-300">{s.name}</p>
                  <p className="text-[10px] text-slate-500">{s.approver} · {s.role}</p>
                </div>
                <Badge className={cn("text-[9px] border",
                  s.status === "approved" ? "bg-green-500/20 text-green-400 border-green-500/30" :
                  s.status === "pending" ? "bg-amber-500/20 text-amber-400 border-amber-500/30" :
                  "bg-slate-700 text-slate-400 border-slate-600")}>
                  {s.decision || s.status}
                </Badge>
              </div>
            ))}
          </div>
        )}

        {/* Evidence */}
        {detail.evidence?.agent_reasoning && (
          <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
            <p className="text-xs font-medium text-slate-400 mb-2">Agent Reasoning</p>
            <p className="text-xs text-slate-300 leading-relaxed">{detail.evidence.agent_reasoning}</p>
            {detail.evidence.rollback_plan && (
              <div className="mt-3 pt-3 border-t border-slate-700">
                <p className="text-[10px] text-slate-500 mb-1">Rollback Plan</p>
                <p className="text-[10px] text-slate-400">{detail.evidence.rollback_plan}</p>
              </div>
            )}
          </div>
        )}

        {/* Previous decisions */}
        {detail.decisions.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-medium text-slate-400">Decision History</p>
            {detail.decisions.map((d, i) => (
              <div key={i} className={cn("flex items-start gap-2 text-xs rounded-lg px-3 py-2",
                d.decision === "approve" ? "bg-green-500/5 border border-green-500/20" :
                d.decision === "deny" ? "bg-red-500/5 border border-red-500/20" :
                "bg-slate-800 border border-slate-700")}>
                {d.decision === "approve"
                  ? <CheckCircle2 className="h-3.5 w-3.5 text-green-400 mt-0.5 shrink-0" />
                  : <XCircle className="h-3.5 w-3.5 text-red-400 mt-0.5 shrink-0" />}
                <div>
                  <span className="text-slate-300">{d.approver}: <span className={d.decision === "approve" ? "text-green-400" : "text-red-400"}>{d.decision}</span></span>
                  {d.comment && <p className="text-slate-500 mt-0.5">{d.comment}</p>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Decision area */}
      {detail.status === "pending" && detail.can_approve && (
        <div className="border-t border-slate-800 p-4 space-y-3">
          <Input value={comment} onChange={e => setComment(e.target.value)}
            placeholder="Add a comment or conditions (optional)..."
            className="bg-slate-800 border-slate-700 text-slate-200 text-xs" />
          <div className="grid grid-cols-2 gap-3">
            <Button onClick={() => decide("deny")} disabled={loading} variant="outline"
              className="border-red-500/40 text-red-400 hover:bg-red-500/10 text-xs">
              <XCircle className="h-3.5 w-3.5 mr-2" />Deny
            </Button>
            <Button onClick={() => decide("approve")} disabled={loading}
              className="bg-green-600 hover:bg-green-700 text-xs">
              {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin mr-2" /> : <CheckCircle2 className="h-3.5 w-3.5 mr-2" />}
              Approve
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const TABS = [
  { id: "inbox",     label: "Inbox",    icon: Clock },
  { id: "sent",      label: "Sent",     icon: FileText },
  { id: "metrics",   label: "Metrics",  icon: BarChart3 },
  { id: "copilot",   label: "AI Plan",  icon: Zap },
] as const;
type TabId = typeof TABS[number]["id"];

export default function ApprovalsPage() {
  const [tab, setTab] = useState<TabId>("inbox");
  const [items, setItems] = useState<ApprovalItem[]>([]);
  const [selected, setSelected] = useState<ApprovalDetail | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [loading, setLoading] = useState(false);
  const [copilotCmd, setCopilotCmd] = useState("");
  const [copilotPlan, setCopilotPlan] = useState<CopilotPlan | null>(null);
  const [planLoading, setPlanLoading] = useState(false);

  const loadItems = async (view: string = "inbox") => {
    setLoading(true);
    try {
      const res = await apiClient.get(`/approvals?view=${view}&limit=30`);
      setItems(res.data || []);
    } finally { setLoading(false); }
  };

  const loadDetail = async (id: string) => {
    try {
      const res = await apiClient.get(`/approvals/${id}`);
      setSelected(res.data);
    } catch { toast.error("Failed to load details"); }
  };

  const loadMetrics = async () => {
    try {
      const res = await apiClient.get("/approvals/metrics");
      setMetrics(res.data);
    } catch { /* silent */ }
  };

  const getCopilotPlan = async () => {
    if (!copilotCmd.trim()) return;
    setPlanLoading(true);
    try {
      const res = await apiClient.post("/approvals/copilot/plan", { command: copilotCmd });
      setCopilotPlan(res.data);
    } catch { toast.error("Plan failed"); }
    finally { setPlanLoading(false); }
  };

  useEffect(() => {
    if (tab === "inbox") loadItems("inbox");
    else if (tab === "sent") loadItems("sent");
    else if (tab === "metrics") loadMetrics();
  }, [tab]);

  const pending = items.filter(i => i.status === "pending");
  const critical = items.filter(i => i.risk_level === "critical" && i.status === "pending");

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-amber-600 to-orange-600 flex items-center justify-center">
              <CheckCircle2 className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Human Approval Engine</h1>
              <p className="text-xs text-slate-500">AI recommends · Humans approve · Nothing executes automatically</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {critical.length > 0 && (
              <Badge className="bg-red-500/20 text-red-400 border-red-500/30 text-xs">
                {critical.length} critical pending
              </Badge>
            )}
            <Button size="sm" variant="ghost" onClick={() => loadItems(tab === "sent" ? "sent" : "inbox")}
              disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
        {/* Tabs */}
        <div className="flex gap-1 mt-3">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button key={id} onClick={() => { setTab(id); setSelected(null); }}
              className={cn("flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg transition-colors",
                tab === id ? "bg-violet-600 text-white" : "text-slate-400 hover:text-slate-200 hover:bg-slate-800")}>
              <Icon className="h-3.5 w-3.5" />{label}
              {id === "inbox" && pending.length > 0 && (
                <span className="ml-1 bg-amber-500 text-black text-[9px] font-bold rounded-full px-1.5">
                  {pending.length}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* ── Inbox / Sent ────────────────────────────────────────────────────── */}
        {(tab === "inbox" || tab === "sent") && (
          <>
            <div className="w-[340px] shrink-0 border-r border-slate-800 overflow-y-auto p-3 space-y-2">
              {loading && (
                <div className="flex items-center justify-center h-20">
                  <Loader2 className="h-5 w-5 text-slate-600 animate-spin" />
                </div>
              )}
              {!loading && items.length === 0 && (
                <div className="text-center py-10">
                  <CheckCircle2 className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                  <p className="text-sm text-slate-500">
                    {tab === "inbox" ? "No pending approvals" : "No requests sent"}
                  </p>
                </div>
              )}
              {items.map(item => (
                <ApprovalCard key={item.id} item={item}
                  selected={selected?.id === item.id}
                  onClick={() => loadDetail(item.id)} />
              ))}
            </div>
            <div className="flex-1">
              {selected ? (
                <ApprovalDetailPanel detail={selected}
                  onDecision={() => { loadItems(tab === "sent" ? "sent" : "inbox"); loadDetail(selected.id); }} />
              ) : (
                <div className="flex items-center justify-center h-full text-center">
                  <div>
                    <Shield className="h-10 w-10 text-slate-700 mx-auto mb-3" />
                    <p className="text-sm text-slate-500">Select a request to review</p>
                    <p className="text-xs text-slate-600 mt-1">Every approval is recorded in the immutable audit log</p>
                  </div>
                </div>
              )}
            </div>
          </>
        )}

        {/* ── Metrics ─────────────────────────────────────────────────────────── */}
        {tab === "metrics" && (
          <div className="flex-1 overflow-y-auto p-6 space-y-5">
            {metrics && (
              <>
                <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
                  {[
                    { label: "Total", value: metrics.total_requests, color: "text-slate-300" },
                    { label: "Pending", value: metrics.pending, color: "text-amber-400" },
                    { label: "Approved", value: metrics.approved, color: "text-green-400" },
                    { label: "Denied", value: metrics.denied, color: "text-red-400" },
                    { label: "Approval Rate", value: `${metrics.approval_rate_pct.toFixed(0)}%`, color: "text-violet-400" },
                    { label: "Critical", value: metrics.critical_pending, color: "text-red-500" },
                  ].map(({ label, value, color }) => (
                    <div key={label} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-3 text-center">
                      <p className={cn("text-2xl font-bold", color)}>{value}</p>
                      <p className="text-[10px] text-slate-500">{label}</p>
                    </div>
                  ))}
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                    <p className="text-xs font-medium text-slate-300 mb-3">By Category</p>
                    {Object.entries(metrics.by_category).map(([cat, count]) => {
                      const Icon = CATEGORY_ICONS[cat] ?? CATEGORY_ICONS["default"]!;
                      return (
                        <div key={cat} className="flex items-center gap-2 mb-2">
                          <Icon className="h-3.5 w-3.5 text-slate-500 shrink-0" />
                          <span className="text-xs text-slate-400 flex-1 capitalize">{cat}</span>
                          <span className="text-xs text-slate-300 font-medium">{count}</span>
                        </div>
                      );
                    })}
                  </div>
                  <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                    <p className="text-xs font-medium text-slate-300 mb-3">By Risk Level</p>
                    {Object.entries(metrics.by_risk_level).map(([risk, count]) => {
                      const s = RISK_STYLES[risk] ?? RISK_STYLES["medium"]!;
                      return (
                        <div key={risk} className="flex items-center gap-2 mb-2">
                          <Badge className={cn("text-[9px] border shrink-0 w-16 justify-center", s.badge)}>{risk}</Badge>
                          <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                            <div className={cn("h-full rounded-full",
                              risk === "critical" ? "bg-red-600" : risk === "high" ? "bg-red-400" :
                              risk === "medium" ? "bg-amber-400" : "bg-green-400"
                            )} style={{ width: `${(count / metrics.total_requests) * 100}%` }} />
                          </div>
                          <span className="text-xs text-slate-400 w-6 text-right">{count}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </>
            )}
            {!metrics && (
              <div className="text-center py-10">
                <BarChart3 className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No approval data yet</p>
              </div>
            )}
          </div>
        )}

        {/* ── Copilot Plan ─────────────────────────────────────────────────────── */}
        {tab === "copilot" && (
          <div className="flex-1 overflow-y-auto p-6 max-w-2xl space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
              <p className="text-sm font-medium text-slate-200 flex items-center gap-2">
                <Zap className="h-4 w-4 text-violet-400" />AI Command Analyzer
              </p>
              <p className="text-xs text-slate-500">
                Paste any AI agent command — Aura detects if it requires human approval before execution.
              </p>
              <div className="flex gap-3">
                <Input value={copilotCmd} onChange={e => setCopilotCmd(e.target.value)}
                  placeholder="Deploy trading-agent to production..."
                  className="bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600"
                  onKeyDown={e => e.key === "Enter" && getCopilotPlan()} />
                <Button onClick={getCopilotPlan} disabled={planLoading}
                  className="bg-violet-600 hover:bg-violet-700 shrink-0">
                  {planLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Zap className="h-4 w-4" />}
                </Button>
              </div>
              <div className="flex flex-wrap gap-2">
                {["Deploy this to production", "Merge the PR", "Buy 100 BTC", "Delete the old deployment", "Access the API key"].map(ex => (
                  <button key={ex} onClick={() => setCopilotCmd(ex)}
                    className="text-[10px] px-2 py-1 rounded-full bg-slate-800 text-slate-500 hover:text-violet-400 transition-colors">
                    {ex}
                  </button>
                ))}
              </div>
            </div>

            {copilotPlan && (
              <div className={cn("rounded-xl border p-5 space-y-3",
                copilotPlan.requires_approval
                  ? (RISK_STYLES[copilotPlan.risk_level] ?? RISK_STYLES["medium"]!).border + " bg-amber-500/5"
                  : "border-green-500/20 bg-green-500/5")}>
                <div className="flex items-center gap-2">
                  {copilotPlan.requires_approval
                    ? <Clock className="h-5 w-5 text-amber-400" />
                    : <CheckCircle2 className="h-5 w-5 text-green-400" />}
                  <span className={cn("text-base font-bold",
                    copilotPlan.requires_approval ? "text-amber-400" : "text-green-400")}>
                    {copilotPlan.requires_approval ? "APPROVAL REQUIRED" : "No approval needed"}
                  </span>
                  <Badge className={cn("text-xs border ml-auto",
                    (RISK_STYLES[copilotPlan.risk_level] ?? RISK_STYLES["medium"]!).badge)}>
                    {copilotPlan.risk_level}
                  </Badge>
                </div>
                <p className="text-xs text-slate-400">{copilotPlan.explanation}</p>
                {copilotPlan.action_type && (
                  <div className="flex items-center gap-2 text-xs">
                    <span className="text-slate-500">Action:</span>
                    <code className="text-violet-400 bg-slate-800 px-2 py-0.5 rounded">{copilotPlan.action_type}</code>
                  </div>
                )}
                {copilotPlan.context_needed.length > 0 && (
                  <div>
                    <p className="text-[10px] text-amber-400 mb-1">Missing context:</p>
                    <div className="flex flex-wrap gap-1">
                      {copilotPlan.context_needed.map(f => (
                        <code key={f} className="text-[10px] bg-slate-800 text-amber-400 px-1.5 py-0.5 rounded">{f}</code>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
