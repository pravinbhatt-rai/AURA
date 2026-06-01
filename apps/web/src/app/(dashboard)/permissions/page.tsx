"use client";

import { useState, useEffect } from "react";
import {
  Key, Shield, ShieldCheck, ShieldAlert, ShieldX,
  CheckCircle2, XCircle, Clock, AlertTriangle, Lock,
  Network, HardDrive, DollarSign, Cloud, Database,
  Search, RefreshCw, Loader2, Plus, ChevronDown, ChevronUp,
  Eye, Zap, Users, BarChart3, GitMerge,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Tool {
  name: string; display_name: string; description: string; category: string;
  risk_level: string; requires_secret: boolean; tags: string[];
  capability_count: number;
  capabilities: { code: string; display: string; level: string; risk: string; destructive: boolean }[];
}

interface PermissionEval {
  allowed: boolean; outcome: string; reason: string; risk_level: string;
  requires_approval: boolean; approver_role: string | null;
  policy_applied: string; latency_ms: number;
}

interface CopilotPlan {
  intent: string; detected_domains: string[]; required_tools: string[];
  required_permissions: { tool: string; permission: string; display: string; level: string; risk: string; requires_approval: boolean }[];
  required_secrets: string[]; risk_assessment: { overall_level: string; overall_score: number };
  requires_approval: boolean; explanation: string;
}

interface MarketplaceCard {
  agent_name: string; tools: string[];
  permissions_by_risk: Record<string, string[]>;
  overall_risk: string; overall_score: number;
  requires_approval: string[]; is_safe_to_install: boolean;
  warnings: string[]; summary: string;
}

interface AuditEntry {
  id: string; requester: string; permission: string; tool: string;
  action: string; outcome: string; risk: string; latency_ms: number; at: string;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const RISK_STYLES: Record<string, { badge: string; dot: string }> = {
  low:      { badge: "bg-green-500/20 text-green-400 border-green-500/30",  dot: "bg-green-400" },
  medium:   { badge: "bg-amber-500/20 text-amber-400 border-amber-500/30", dot: "bg-amber-400" },
  high:     { badge: "bg-red-500/20 text-red-400 border-red-500/30",       dot: "bg-red-400" },
  critical: { badge: "bg-red-700/40 text-red-300 border-red-700/50",       dot: "bg-red-600" },
};

const OUTCOME_ICONS: Record<string, { icon: React.ElementType; color: string }> = {
  allow:            { icon: CheckCircle2, color: "text-green-400" },
  deny:             { icon: XCircle,      color: "text-red-400" },
  require_approval: { icon: Clock,        color: "text-amber-400" },
};

const CATEGORY_ICONS: Record<string, React.ElementType> = {
  development:   GitMerge,
  payment:       DollarSign,
  communication: Zap,
  cloud:         Cloud,
  database:      Database,
  search:        Search,
  data:          BarChart3,
  default:       Key,
};

const LEVEL_COLORS: Record<string, string> = {
  read:    "text-green-400",
  write:   "text-amber-400",
  execute: "text-orange-400",
  admin:   "text-red-400",
};

// ─── Evaluate Panel ───────────────────────────────────────────────────────────

function EvaluatePanel() {
  const [agentId, setAgentId] = useState("agent_001");
  const [perm, setPerm] = useState("github.repository.read");
  const [role, setRole] = useState("developer");
  const [result, setResult] = useState<PermissionEval | null>(null);
  const [loading, setLoading] = useState(false);

  const evaluate = async () => {
    setLoading(true);
    try {
      const res = await apiClient.post("/permissions/evaluate", {
        requester_id: agentId, requester_type: "agent",
        permission_code: perm, role,
      });
      setResult(res.data);
    } catch { toast.error("Evaluation failed"); }
    finally { setLoading(false); }
  };

  const outcomeInfo = result ? (OUTCOME_ICONS[result.outcome] ?? OUTCOME_ICONS["deny"]!) : null;

  return (
    <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-4">
      <p className="text-sm font-medium text-slate-200">Permission Evaluator</p>
      <div className="grid grid-cols-3 gap-3">
        <div>
          <label className="text-xs text-slate-500 mb-1 block">Agent/User ID</label>
          <Input value={agentId} onChange={e => setAgentId(e.target.value)}
            className="bg-slate-800 border-slate-700 text-slate-100 text-xs h-8" />
        </div>
        <div>
          <label className="text-xs text-slate-500 mb-1 block">Permission code</label>
          <Input value={perm} onChange={e => setPerm(e.target.value)}
            placeholder="github.repository.read"
            className="bg-slate-800 border-slate-700 text-slate-100 text-xs h-8" />
        </div>
        <div>
          <label className="text-xs text-slate-500 mb-1 block">Role</label>
          <select value={role} onChange={e => setRole(e.target.value)}
            className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-xs px-2">
            {["viewer", "developer", "operator", "manager", "admin", "owner"].map(r =>
              <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
      </div>
      <div className="flex flex-wrap gap-1">
        {["browser.search", "github.pr.merge", "stripe.payment.create", "aws.ec2.create", "memory.read"].map(p => (
          <button key={p} onClick={() => setPerm(p)}
            className="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-500 hover:text-violet-400 transition-colors">
            {p}
          </button>
        ))}
      </div>
      <Button onClick={evaluate} disabled={loading} size="sm" className="w-full bg-violet-600 hover:bg-violet-700">
        {loading ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Key className="h-4 w-4 mr-2" />}
        Evaluate Permission
      </Button>
      {result && outcomeInfo && (
        <div className={cn("rounded-lg border p-4 space-y-2",
          result.allowed ? "border-green-500/30 bg-green-500/5" :
          result.requires_approval ? "border-amber-500/30 bg-amber-500/5" :
          "border-red-500/30 bg-red-500/5")}>
          <div className="flex items-center gap-2">
            <outcomeInfo.icon className={cn("h-4 w-4", outcomeInfo.color)} />
            <span className={cn("text-sm font-bold uppercase", outcomeInfo.color)}>{result.outcome.replace("_", " ")}</span>
            <Badge className={cn("text-[10px] border ml-auto", (RISK_STYLES[result.risk_level] ?? RISK_STYLES["low"]!).badge)}>
              {result.risk_level}
            </Badge>
          </div>
          <p className="text-xs text-slate-400">{result.reason}</p>
          {result.requires_approval && (
            <p className="text-xs text-amber-400 flex items-center gap-1">
              <Clock className="h-3 w-3" />
              Requires approval from: <strong className="text-amber-300">{result.approver_role}</strong>
            </p>
          )}
          <p className="text-[10px] text-slate-600">Policy: {result.policy_applied} · {result.latency_ms.toFixed(3)}ms</p>
        </div>
      )}
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const TABS = [
  { id: "tools",    label: "Tool Registry",   icon: Key },
  { id: "evaluate", label: "Evaluate",        icon: Shield },
  { id: "plan",     label: "Copilot Plan",    icon: Zap },
  { id: "audit",    label: "Audit Log",       icon: BarChart3 },
  { id: "roles",    label: "Roles",           icon: Users },
] as const;
type TabId = typeof TABS[number]["id"];

export default function PermissionsPage() {
  const [tab, setTab] = useState<TabId>("tools");
  const [tools, setTools] = useState<Tool[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [roles, setRoles] = useState<Record<string, { permissions: string[]; permission_count: number }>>({});
  const [expandedTool, setExpandedTool] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Copilot plan
  const [planIntent, setPlanIntent] = useState("");
  const [plan, setPlan] = useState<CopilotPlan | null>(null);
  const [planLoading, setPlanLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [tRes, aRes, rRes] = await Promise.allSettled([
        apiClient.get("/tools"),
        apiClient.get("/permissions/audit?limit=30"),
        apiClient.get("/permissions/roles"),
      ]);
      if (tRes.status === "fulfilled") setTools(tRes.value.data || []);
      if (aRes.status === "fulfilled") setAudit(aRes.value.data || []);
      if (rRes.status === "fulfilled") setRoles(rRes.value.data || {});
    } finally { setLoading(false); }
  };

  const getCopilotPlan = async () => {
    if (!planIntent.trim()) { toast.error("Enter an intent"); return; }
    setPlanLoading(true);
    try {
      const res = await apiClient.post("/permissions/plan", { intent: planIntent });
      setPlan(res.data);
    } catch { toast.error("Plan failed"); }
    finally { setPlanLoading(false); }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-violet-600 to-purple-600 flex items-center justify-center">
              <Key className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Tool Permissions</h1>
              <p className="text-xs text-slate-500">IAM for Agents · RBAC + ABAC · Deny-by-default</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Badge className="bg-green-500/20 text-green-400 border-green-500/30 text-xs">
              <Lock className="h-3 w-3 mr-1" />Deny-by-default
            </Badge>
            <Button size="sm" variant="ghost" onClick={load} disabled={loading}
              className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-800 px-6 flex gap-1 pt-2">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setTab(id)}
            className={cn("flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-t-lg transition-colors",
              tab === id ? "bg-slate-800 text-slate-200 border border-b-0 border-slate-700" : "text-slate-500 hover:text-slate-300")}>
            <Icon className="h-3.5 w-3.5" />{label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">

        {/* ── Tools ──────────────────────────────────────────────────────────── */}
        {tab === "tools" && (
          <div className="grid grid-cols-2 xl:grid-cols-3 gap-3">
            {tools.map(tool => {
              const Icon = CATEGORY_ICONS[tool.category] ?? CATEGORY_ICONS["default"]!;
              const rStyle = RISK_STYLES[tool.risk_level] ?? RISK_STYLES["low"]!;
              const expanded = expandedTool === tool.name;
              return (
                <div key={tool.name} className="rounded-xl border border-slate-700/50 bg-slate-900/80 overflow-hidden">
                  <div className="flex items-start justify-between p-4 cursor-pointer"
                    onClick={() => setExpandedTool(expanded ? null : tool.name)}>
                    <div className="flex items-start gap-3">
                      <div className="h-8 w-8 rounded-lg bg-slate-800 flex items-center justify-center shrink-0">
                        <Icon className="h-4 w-4 text-violet-400" />
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-200">{tool.display_name}</p>
                        <p className="text-[10px] text-slate-500">{tool.category} · {tool.capability_count ?? tool.capabilities?.length ?? 0} capabilities</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <Badge className={cn("text-[9px] border", rStyle.badge)}>{tool.risk_level}</Badge>
                      {expanded ? <ChevronUp className="h-3.5 w-3.5 text-slate-500" /> : <ChevronDown className="h-3.5 w-3.5 text-slate-500" />}
                    </div>
                  </div>
                  {expanded && tool.capabilities && (
                    <div className="border-t border-slate-800 px-4 pb-4 space-y-1.5">
                      {tool.capabilities.map(cap => {
                        const capStyle = RISK_STYLES[cap.risk] ?? RISK_STYLES["low"]!;
                        return (
                          <div key={cap.code} className="flex items-center gap-2 bg-slate-800/50 rounded px-2 py-1.5">
                            <span className={cn("text-[10px] font-medium", LEVEL_COLORS[cap.level] || "text-slate-400")}>{cap.level.toUpperCase()}</span>
                            <span className="text-[10px] text-slate-300 flex-1">{cap.display}</span>
                            <Badge className={cn("text-[9px] border shrink-0", capStyle.badge)}>{cap.risk}</Badge>
                            {cap.destructive && <span className="text-[9px] text-red-400">⚠ destructive</span>}
                          </div>
                        );
                      })}
                      {tool.requires_secret && (
                        <p className="text-[10px] text-amber-400 mt-1 flex items-center gap-1">
                          <Key className="h-3 w-3" />Requires API key/secret
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
            {tools.length === 0 && (
              <div className="col-span-3 text-center py-10">
                <Key className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">Tools loading...</p>
              </div>
            )}
          </div>
        )}

        {/* ── Evaluate ─────────────────────────────────────────────────────── */}
        {tab === "evaluate" && (
          <div className="max-w-2xl space-y-4">
            <EvaluatePanel />
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
              <p className="text-xs font-medium text-slate-300 mb-3">Permission Levels</p>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {[
                  ["READ (Level 1)", "Low-risk access. Usually auto-allowed.", "text-green-400"],
                  ["WRITE (Level 2)", "Modifies data. Role-based check.", "text-amber-400"],
                  ["EXECUTE (Level 3)", "Performs actions. Often needs approval.", "text-orange-400"],
                  ["ADMIN (Level 4)", "Full control. Always needs approval.", "text-red-400"],
                ].map(([level, desc, color]) => (
                  <div key={level} className="bg-slate-800 rounded px-3 py-2">
                    <p className={cn("font-mono font-medium text-[11px]", color)}>{level}</p>
                    <p className="text-[10px] text-slate-500">{desc}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ── Copilot Plan ─────────────────────────────────────────────────── */}
        {tab === "plan" && (
          <div className="max-w-2xl space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
              <p className="text-sm font-medium text-slate-200 flex items-center gap-2">
                <Zap className="h-4 w-4 text-violet-400" />Permission Planner
              </p>
              <p className="text-xs text-slate-500">Describe what you want to build — Aura calculates all required permissions before generating the agent.</p>
              <div className="flex gap-3">
                <Input value={planIntent} onChange={e => setPlanIntent(e.target.value)}
                  placeholder="Build me a trading agent..."
                  className="bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600"
                  onKeyDown={e => e.key === "Enter" && getCopilotPlan()} />
                <Button onClick={getCopilotPlan} disabled={planLoading}
                  className="bg-violet-600 hover:bg-violet-700 shrink-0">
                  {planLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Zap className="h-4 w-4" />}
                </Button>
              </div>
              <div className="flex gap-2">
                {["Build a trading agent", "Build a code reviewer", "Build a support bot"].map(ex => (
                  <button key={ex} onClick={() => setPlanIntent(ex)}
                    className="text-[10px] px-2 py-1 rounded-full bg-slate-800 text-slate-500 hover:text-violet-400 transition-colors">
                    {ex.split(" ").slice(-2).join(" ")}
                  </button>
                ))}
              </div>
            </div>

            {plan && (
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium text-slate-200">{plan.intent.slice(0, 50)}</p>
                  <Badge className={cn("text-xs border", (RISK_STYLES[plan.risk_assessment.overall_level] ?? RISK_STYLES["low"]!).badge)}>
                    {plan.risk_assessment.overall_level} risk
                  </Badge>
                </div>
                <p className="text-xs text-slate-400">{plan.explanation}</p>

                <div>
                  <p className="text-xs text-slate-500 mb-2">Required tools:</p>
                  <div className="flex flex-wrap gap-1">
                    {plan.required_tools.map(t => (
                      <Badge key={t} variant="outline" className="text-[10px] border-slate-600 text-slate-300">{t}</Badge>
                    ))}
                  </div>
                </div>

                <div>
                  <p className="text-xs text-slate-500 mb-2">Permissions ({plan.required_permissions.length}):</p>
                  <div className="space-y-1 max-h-48 overflow-y-auto">
                    {plan.required_permissions.map((p, i) => {
                      const rStyle = RISK_STYLES[p.risk] ?? RISK_STYLES["low"]!;
                      return (
                        <div key={i} className="flex items-center gap-2 bg-slate-800 rounded px-2 py-1.5 text-xs">
                          {p.requires_approval
                            ? <Clock className="h-3 w-3 text-amber-400 shrink-0" />
                            : <CheckCircle2 className="h-3 w-3 text-green-400 shrink-0" />
                          }
                          <span className="text-slate-300 flex-1">{p.display}</span>
                          <Badge className={cn("text-[9px] border shrink-0", rStyle.badge)}>{p.risk}</Badge>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {plan.required_secrets.length > 0 && (
                  <div>
                    <p className="text-xs text-slate-500 mb-1">Secrets required:</p>
                    <div className="flex flex-wrap gap-1">
                      {plan.required_secrets.map(s => (
                        <code key={s} className="text-[10px] bg-slate-800 text-amber-400 px-1.5 py-0.5 rounded">{s}</code>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* ── Audit ────────────────────────────────────────────────────────── */}
        {tab === "audit" && (
          <div className="space-y-2">
            {audit.length === 0 ? (
              <div className="text-center py-10">
                <BarChart3 className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No permission checks recorded yet</p>
              </div>
            ) : audit.map(a => {
              const info = OUTCOME_ICONS[a.outcome] ?? OUTCOME_ICONS["deny"]!;
              return (
                <div key={a.id} className="flex items-center gap-3 bg-slate-900/80 border border-slate-700/50 rounded-lg px-4 py-2.5">
                  <info.icon className={cn("h-4 w-4 shrink-0", info.color)} />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-mono text-slate-200">{a.permission}</p>
                    <p className="text-[10px] text-slate-500">{a.requester} · {a.action}</p>
                  </div>
                  <Badge variant="outline" className={cn("text-[9px] border shrink-0",
                    a.outcome === "allow" ? "border-green-500/30 text-green-400" :
                    a.outcome === "require_approval" ? "border-amber-500/30 text-amber-400" :
                    "border-red-500/30 text-red-400")}>
                    {a.outcome}
                  </Badge>
                  <span className="text-[10px] text-slate-600 shrink-0">{new Date(a.at).toLocaleTimeString()}</span>
                </div>
              );
            })}
          </div>
        )}

        {/* ── Roles ────────────────────────────────────────────────────────── */}
        {tab === "roles" && (
          <div className="grid grid-cols-2 xl:grid-cols-3 gap-4">
            {Object.entries(roles).map(([role, data]) => (
              <div key={role} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold text-slate-200 capitalize">{role}</p>
                  <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-400">
                    {data.permission_count} perms
                  </Badge>
                </div>
                <div className="flex flex-wrap gap-1 max-h-32 overflow-y-auto">
                  {data.permissions.map((p, i) => (
                    <span key={i} className={cn("text-[9px] px-1.5 py-0.5 rounded-full font-mono",
                      p === "*" ? "bg-red-500/20 text-red-400" :
                      p.includes("admin") ? "bg-amber-500/20 text-amber-400" :
                      "bg-slate-800 text-slate-500")}>
                      {p}
                    </span>
                  ))}
                </div>
              </div>
            ))}
            {Object.keys(roles).length === 0 && (
              <div className="col-span-3 text-center py-10">
                <Users className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">Loading roles...</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
