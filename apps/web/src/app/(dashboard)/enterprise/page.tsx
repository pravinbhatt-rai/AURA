"use client";

import { useState, useEffect } from "react";
import {
  Building2, Users, Shield, DollarSign, CheckCircle2,
  XCircle, AlertTriangle, Plus, Loader2, Lock, Globe,
  ChevronDown, ChevronUp, Bell, GitBranch, Key,
  BarChart3, FileText, Sparkles, Crown, Settings,
  ArrowRight, ClipboardCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Org {
  id: string;
  name: string;
  slug: string;
  plan: string;
  status: string;
  memberCount: number;
  agentCount: number;
  departments: { id: string; name: string; memberCount: number }[];
  teams: { id: string; name: string }[];
}

interface ApprovalItem {
  id: string;
  title: string;
  status: string;
  requestType: string;
  resourceName?: string;
  createdAt: string;
}

interface AuditEntry {
  id: string;
  action: string;
  resourceType: string;
  resourceName?: string;
  outcome: string;
  actorName?: string;
  createdAt: string;
}

interface GovernanceResult {
  allowed: boolean;
  decision: string;
  requiresApproval: boolean;
  approvalId?: string;
  budgetWarning?: string;
  role: string;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const PLAN_COLORS: Record<string, string> = {
  free: "bg-slate-700 text-slate-300",
  starter: "bg-blue-500/20 text-blue-400 border-blue-500/30",
  pro: "bg-violet-500/20 text-violet-400 border-violet-500/30",
  enterprise: "bg-amber-500/20 text-amber-400 border-amber-500/30",
};

const OUTCOME_STYLES: Record<string, { icon: typeof CheckCircle2; color: string }> = {
  success: { icon: CheckCircle2, color: "text-green-400" },
  failure: { icon: XCircle, color: "text-red-400" },
  blocked: { icon: Shield, color: "text-amber-400" },
  pending: { icon: AlertTriangle, color: "text-slate-400" },
};

// ─── Create Org Modal ─────────────────────────────────────────────────────────

function CreateOrgModal({ onCreated }: { onCreated: (org: Org) => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [industry, setIndustry] = useState("");
  const [loading, setLoading] = useState(false);

  const create = async () => {
    if (!name.trim()) return;
    setLoading(true);
    try {
      const res = await apiClient.post("/organizations", {
        name: name.trim(), industry: industry || undefined, plan: "free",
      });
      toast.success(`Organization "${name}" created`);
      onCreated(res.data);
      setOpen(false); setName(""); setIndustry("");
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Failed");
    } finally { setLoading(false); }
  };

  return (
    <>
      <Button onClick={() => setOpen(true)} className="bg-violet-600 hover:bg-violet-700">
        <Plus className="h-4 w-4 mr-2" />Create Organization
      </Button>
      {open && (
        <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-700 rounded-2xl p-6 w-full max-w-md space-y-4">
            <h2 className="font-semibold text-slate-100 flex items-center gap-2">
              <Building2 className="h-4 w-4 text-violet-400" />Create Organization
            </h2>
            <Input value={name} onChange={e => setName(e.target.value)}
              placeholder="Acme AI" className="bg-slate-800 border-slate-700 text-slate-100" />
            <Input value={industry} onChange={e => setIndustry(e.target.value)}
              placeholder="Industry (optional)" className="bg-slate-800 border-slate-700 text-slate-100" />
            <div className="flex gap-3">
              <Button variant="outline" onClick={() => setOpen(false)}
                className="flex-1 border-slate-600 text-slate-300">Cancel</Button>
              <Button onClick={create} disabled={loading || !name.trim()}
                className="flex-1 bg-violet-600 hover:bg-violet-700">
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Create"}
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

// ─── Governance Tester ────────────────────────────────────────────────────────

function GovernanceTester({ orgId }: { orgId: string }) {
  const [action, setAction] = useState("deploy");
  const [env, setEnv] = useState("production");
  const [role, setRole] = useState("developer");
  const [result, setResult] = useState<GovernanceResult | null>(null);
  const [loading, setLoading] = useState(false);

  const test = async () => {
    setLoading(true);
    try {
      const res = await apiClient.post("/governance/check", {
        org_id: orgId,
        action,
        resource_type: "deployment",
        resource_id: "test_deploy",
        resource_name: "Test Agent",
        resource_attributes: { environment: env, type: "agent" },
        required_permission: action === "deploy" ? "deployment:create" : "agent:read",
      });
      setResult(res.data);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Check failed");
    } finally { setLoading(false); }
  };

  return (
    <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-4">
      <div className="flex items-center gap-2 mb-1">
        <Shield className="h-4 w-4 text-violet-400" />
        <span className="text-sm font-medium text-slate-200">Governance Gate Tester</span>
        <Badge className="text-[10px] bg-violet-500/20 text-violet-400 border-violet-500/30">Part 20</Badge>
      </div>
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: "Action", value: action, options: ["deploy", "read", "delete", "publish"], setter: setAction },
          { label: "Environment", value: env, options: ["development", "staging", "production"], setter: setEnv },
          { label: "Role", value: role, options: ["developer", "manager", "admin", "owner"], setter: setRole },
        ].map(({ label, value, options, setter }) => (
          <div key={label}>
            <label className="text-xs text-slate-500 mb-1 block">{label}</label>
            <select value={value} onChange={e => setter(e.target.value)}
              className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-sm px-2">
              {options.map(o => <option key={o} value={o}>{o}</option>)}
            </select>
          </div>
        ))}
      </div>
      <Button onClick={test} disabled={loading} size="sm"
        className="bg-indigo-600 hover:bg-indigo-700 w-full">
        {loading ? <Loader2 className="h-3.5 w-3.5 mr-2 animate-spin" /> : <Shield className="h-3.5 w-3.5 mr-2" />}
        Check Governance
      </Button>
      {result && (
        <div className={cn("rounded-lg border p-3 space-y-2",
          result.allowed ? "border-green-500/30 bg-green-500/5" :
          result.requiresApproval ? "border-amber-500/30 bg-amber-500/5" :
          "border-red-500/30 bg-red-500/5")}>
          <div className="flex items-center gap-2">
            {result.allowed
              ? <CheckCircle2 className="h-4 w-4 text-green-400" />
              : result.requiresApproval
                ? <AlertTriangle className="h-4 w-4 text-amber-400" />
                : <XCircle className="h-4 w-4 text-red-400" />
            }
            <span className={cn("text-sm font-semibold",
              result.allowed ? "text-green-400" : result.requiresApproval ? "text-amber-400" : "text-red-400")}>
              {result.allowed ? "ALLOWED" : result.requiresApproval ? "APPROVAL REQUIRED" : "BLOCKED"}
            </span>
            <Badge variant="outline" className="ml-auto text-[10px] border-slate-600 text-slate-400">
              role: {result.role}
            </Badge>
          </div>
          <p className="text-xs text-slate-400">{result.decision}</p>
          {result.requiresApproval && (
            <p className="text-xs text-amber-400">Approval request created — awaiting manager review</p>
          )}
          {result.budgetWarning && (
            <p className="text-xs text-amber-400 flex items-center gap-1">
              <Bell className="h-3 w-3" />{result.budgetWarning}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function EnterprisePage() {
  const [orgs, setOrgs] = useState<Org[]>([]);
  const [selectedOrg, setSelectedOrg] = useState<Org | null>(null);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [compliance, setCompliance] = useState<{compliancePct: number; gaps: {controlId: string; name: string}[]} | null>(null);
  const [tab, setTab] = useState<"overview" | "governance" | "approvals" | "audit" | "compliance">("overview");
  const [loadingOrg, setLoadingOrg] = useState(false);
  const [expandPolicies, setExpandPolicies] = useState(false);

  // Load organizations on mount
  useEffect(() => {
    apiClient.get("/organizations?limit=50")
      .then(res => {
        const data = res.data;
        const list = Array.isArray(data) ? data : (data?.items ?? data?.organizations ?? []);
        setOrgs(list);
      })
      .catch(() => { /* no orgs yet */ });
  }, []);

  const loadOrg = async (org: Org) => {
    setSelectedOrg(org);
    setLoadingOrg(true);
    try {
      const [appRes, auditRes, compRes] = await Promise.allSettled([
        apiClient.get(`/approvals?org_id=${org.id}&status_filter=pending&limit=10`),
        apiClient.get(`/organizations/${org.id}/audit?limit=20`),
        apiClient.get(`/organizations/${org.id}/compliance?framework=soc2`),
      ]);
      if (appRes.status === "fulfilled") setApprovals(appRes.value.data || []);
      if (auditRes.status === "fulfilled") setAuditLogs(auditRes.value.data || []);
      if (compRes.status === "fulfilled") setCompliance(compRes.value.data);
    } finally { setLoadingOrg(false); }
  };

  const createPolicy = async () => {
    if (!selectedOrg) return;
    try {
      await apiClient.post(`/organizations/${selectedOrg.id}/policy`, {
        name: "Production Deployment Requires Approval",
        policy_type: "deployment",
        effect: "require_approval",
        description: "Any deployment to production must be approved by a manager",
        conditions: { rules: [
          { field: "resource.environment", operator: "eq", value: "production" },
          { field: "action", operator: "eq", value: "deploy" },
        ]},
        priority: 90,
      });
      toast.success("Policy created: Production Deployment Requires Approval");
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Policy creation failed");
    }
  };

  const TABS = [
    { id: "overview",    label: "Overview",    icon: Building2 },
    { id: "governance",  label: "Governance",  icon: Shield },
    { id: "approvals",   label: "Approvals",   icon: ClipboardCheck },
    { id: "audit",       label: "Audit Log",   icon: FileText },
    { id: "compliance",  label: "Compliance",  icon: CheckCircle2 },
  ] as const;

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center">
              <Building2 className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Enterprise Governance</h1>
              <p className="text-xs text-slate-500">Organizations · RBAC · Policies · Approvals · Compliance</p>
            </div>
          </div>
          <CreateOrgModal onCreated={(org) => { setOrgs(prev => [org as any, ...prev]); }} />
        </div>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Left: Org list */}
        <div className="w-[220px] shrink-0 border-r border-slate-800 overflow-y-auto p-3">
          <p className="text-[10px] text-slate-600 uppercase tracking-wider px-2 mb-2">Organizations</p>
          {orgs.length === 0 && (
            <div className="text-center py-8">
              <Building2 className="h-6 w-6 text-slate-700 mx-auto mb-2" />
              <p className="text-xs text-slate-600">No organizations yet</p>
            </div>
          )}
          {orgs.map(org => (
            <button key={org.id} onClick={() => loadOrg(org)}
              className={cn(
                "w-full text-left rounded-lg px-3 py-2.5 mb-1 transition-colors",
                selectedOrg?.id === org.id
                  ? "bg-violet-600/20 border border-violet-500/30"
                  : "hover:bg-slate-800 border border-transparent"
              )}>
              <div className="flex items-center gap-2">
                <div className="h-6 w-6 rounded bg-gradient-to-br from-violet-600/30 to-indigo-600/30 flex items-center justify-center shrink-0">
                  <span className="text-[10px] font-bold text-violet-400">{org.name[0]}</span>
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-medium text-slate-200 truncate">{org.name}</p>
                  <p className="text-[9px] text-slate-500">{org.memberCount} members</p>
                </div>
              </div>
            </button>
          ))}
        </div>

        {/* Main content */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {!selectedOrg ? (
            <div className="flex-1 flex items-center justify-center text-center px-8">
              <div>
                <Building2 className="h-12 w-12 text-slate-700 mx-auto mb-4" />
                <h2 className="text-lg font-semibold text-slate-300 mb-2">Select or create an organization</h2>
                <p className="text-sm text-slate-600 max-w-sm">
                  Enterprise governance starts with an organization. Create one to set up
                  RBAC, policies, budgets, approvals, and compliance controls.
                </p>
              </div>
            </div>
          ) : (
            <>
              {/* Org header */}
              <div className="border-b border-slate-800 px-6 py-3 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <span className="text-base font-semibold text-slate-100">{selectedOrg.name}</span>
                  <Badge className={cn("text-xs border capitalize", PLAN_COLORS[selectedOrg.plan] || PLAN_COLORS["free"])}>
                    {selectedOrg.plan}
                  </Badge>
                  <Badge className={cn("text-xs border",
                    selectedOrg.status === "active"
                      ? "bg-green-500/20 text-green-400 border-green-500/30"
                      : "bg-slate-700 text-slate-400 border-slate-600")}>
                    {selectedOrg.status}
                  </Badge>
                </div>
                <div className="flex gap-4 text-xs text-slate-500">
                  <span><span className="text-slate-300 font-medium">{selectedOrg.memberCount}</span> members</span>
                  <span><span className="text-slate-300 font-medium">{selectedOrg.departments?.length || 0}</span> depts</span>
                  <span><span className="text-slate-300 font-medium">{selectedOrg.teams?.length || 0}</span> teams</span>
                </div>
              </div>

              {/* Tabs */}
              <div className="border-b border-slate-800 px-6 flex gap-1 pt-2">
                {TABS.map(({ id, label, icon: Icon }) => (
                  <button key={id} onClick={() => setTab(id as typeof tab)}
                    className={cn("flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-t-lg transition-colors",
                      tab === id
                        ? "bg-slate-800 text-slate-200 border border-b-0 border-slate-700"
                        : "text-slate-500 hover:text-slate-300")}>
                    <Icon className="h-3.5 w-3.5" />{label}
                  </button>
                ))}
              </div>

              <div className="flex-1 overflow-y-auto p-6 space-y-5">

                {/* OVERVIEW */}
                {tab === "overview" && (
                  <>
                    <div className="grid grid-cols-4 gap-4">
                      {[
                        { icon: Users, label: "Members", value: selectedOrg.memberCount, color: "text-blue-400" },
                        { icon: GitBranch, label: "Departments", value: selectedOrg.departments?.length || 0, color: "text-violet-400" },
                        { icon: Users, label: "Teams", value: selectedOrg.teams?.length || 0, color: "text-indigo-400" },
                        { icon: Shield, label: "Pending Approvals", value: approvals.length, color: "text-amber-400" },
                      ].map(({ icon: Icon, label, value, color }) => (
                        <div key={label} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                          <Icon className={cn("h-5 w-5 mb-2", color)} />
                          <p className={cn("text-2xl font-bold", color)}>{value}</p>
                          <p className="text-xs text-slate-500">{label}</p>
                        </div>
                      ))}
                    </div>

                    {/* Departments */}
                    {selectedOrg.departments?.length > 0 && (
                      <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                        <p className="text-sm font-medium text-slate-200 mb-3">Departments</p>
                        <div className="grid grid-cols-3 gap-3">
                          {selectedOrg.departments.map(d => (
                            <div key={d.id} className="bg-slate-800 rounded-lg p-3 flex items-center gap-2">
                              <div className="h-7 w-7 rounded bg-violet-500/20 flex items-center justify-center shrink-0">
                                <GitBranch className="h-3.5 w-3.5 text-violet-400" />
                              </div>
                              <div>
                                <p className="text-xs font-medium text-slate-200">{d.name}</p>
                                <p className="text-[10px] text-slate-500">{d.memberCount} members</p>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* RBAC roles summary */}
                    <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                      <p className="text-sm font-medium text-slate-200 mb-3 flex items-center gap-2">
                        <Key className="h-4 w-4 text-violet-400" />System Roles (auto-seeded)
                      </p>
                      <div className="grid grid-cols-4 gap-2">
                        {["Owner", "Admin", "Manager", "Developer", "Analyst", "Operator", "Viewer"].map((role, i) => (
                          <div key={role} className={cn("text-center rounded-lg px-2 py-2",
                            i === 0 ? "bg-amber-500/10 border border-amber-500/20" :
                            i === 1 ? "bg-violet-500/10 border border-violet-500/20" :
                            "bg-slate-800 border border-slate-700")}>
                            {i === 0 && <Crown className="h-3.5 w-3.5 text-amber-400 mx-auto mb-1" />}
                            <p className={cn("text-xs font-medium",
                              i === 0 ? "text-amber-400" : i === 1 ? "text-violet-400" : "text-slate-300")}>
                              {role}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                )}

                {/* GOVERNANCE */}
                {tab === "governance" && (
                  <>
                    <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
                      <div className="flex items-start justify-between">
                        <div>
                          <p className="text-sm font-medium text-amber-400 mb-1">Quick Setup: Production Deployment Policy</p>
                          <p className="text-xs text-slate-400">Apply the most common enterprise policy: require manager approval for all production deployments.</p>
                        </div>
                        <Button size="sm" onClick={createPolicy}
                          className="bg-amber-600 hover:bg-amber-700 text-xs shrink-0 ml-4">
                          <Plus className="h-3 w-3 mr-1.5" />Apply Policy
                        </Button>
                      </div>
                    </div>

                    <GovernanceTester orgId={selectedOrg.id} />

                    <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                      <button onClick={() => setExpandPolicies(!expandPolicies)}
                        className="w-full flex items-center justify-between text-left">
                        <span className="text-sm font-medium text-slate-200">Policy Templates</span>
                        {expandPolicies ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
                      </button>
                      {expandPolicies && (
                        <div className="space-y-2 mt-4">
                          {[
                            { name: "Production Deployment Requires Approval", effect: "require_approval", type: "deployment" },
                            { name: "Developers Cannot Deploy to Production", effect: "deny", type: "deployment" },
                            { name: "Budget Hard Stop", effect: "deny", type: "budget" },
                            { name: "Marketplace Publishing Requires Admin", effect: "deny", type: "access" },
                          ].map(p => (
                            <div key={p.name} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                              <div>
                                <p className="text-xs text-slate-200">{p.name}</p>
                                <p className="text-[10px] text-slate-500">{p.type}</p>
                              </div>
                              <Badge className={cn("text-[10px] border",
                                p.effect === "require_approval" ? "bg-amber-500/20 text-amber-400 border-amber-500/30" :
                                p.effect === "deny" ? "bg-red-500/20 text-red-400 border-red-500/30" :
                                "bg-green-500/20 text-green-400 border-green-500/30")}>
                                {p.effect.replace("_", " ")}
                              </Badge>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </>
                )}

                {/* APPROVALS */}
                {tab === "approvals" && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium text-slate-200">Pending Approvals</p>
                      <Badge className="bg-amber-500/20 text-amber-400 border-amber-500/30">{approvals.length} pending</Badge>
                    </div>
                    {approvals.length === 0 ? (
                      <div className="text-center py-10">
                        <CheckCircle2 className="h-8 w-8 text-green-400 mx-auto mb-2" />
                        <p className="text-sm text-slate-400">No pending approvals</p>
                      </div>
                    ) : approvals.map(a => (
                      <div key={a.id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="text-sm font-medium text-slate-200">{a.title}</p>
                            <p className="text-xs text-slate-500">{a.requestType} · {a.resourceName}</p>
                          </div>
                          <div className="flex gap-2">
                            <Button size="sm" className="h-7 bg-green-600 hover:bg-green-700 text-xs"
                              onClick={async () => {
                                await apiClient.post(`/approvals/${a.id}/approve`, { decision: "approved", comment: "" });
                                setApprovals(prev => prev.filter(x => x.id !== a.id));
                                toast.success("Approved");
                              }}>Approve</Button>
                            <Button size="sm" variant="outline" className="h-7 border-red-500/40 text-red-400 text-xs"
                              onClick={async () => {
                                await apiClient.post(`/approvals/${a.id}/reject`, { decision: "rejected", comment: "" });
                                setApprovals(prev => prev.filter(x => x.id !== a.id));
                                toast.success("Rejected");
                              }}>Reject</Button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* AUDIT */}
                {tab === "audit" && (
                  <div className="space-y-2">
                    <p className="text-sm font-medium text-slate-200">Recent Audit Events</p>
                    {auditLogs.length === 0 ? (
                      <p className="text-xs text-slate-500 text-center py-8">No audit events yet</p>
                    ) : auditLogs.map(log => {
                      const style = (OUTCOME_STYLES[log.outcome] ?? OUTCOME_STYLES["success"])!;
                      const { icon: Icon, color } = style;
                      return (
                        <div key={log.id} className="flex items-start gap-3 bg-slate-900/60 border border-slate-800 rounded-lg px-3 py-2.5">
                          <Icon className={cn("h-4 w-4 mt-0.5 shrink-0", color)} />
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-medium text-slate-200">{log.action}</span>
                              <Badge variant="outline" className="text-[9px] border-slate-700 text-slate-500">{log.resourceType}</Badge>
                            </div>
                            <p className="text-[10px] text-slate-500">{log.resourceName} · {log.actorName}</p>
                          </div>
                          <span className="text-[10px] text-slate-600 shrink-0">
                            {new Date(log.createdAt).toLocaleTimeString()}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* COMPLIANCE */}
                {tab === "compliance" && compliance && (
                  <div className="space-y-4">
                    <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                      <div className="flex items-center justify-between mb-4">
                        <div>
                          <p className="text-lg font-bold text-slate-100">SOC 2 Compliance</p>
                          <p className="text-xs text-slate-500">{compliance.compliancePct.toFixed(0)}% controls implemented</p>
                        </div>
                        <div className="relative w-20 h-20">
                          <svg viewBox="0 0 80 80" className="w-20 h-20 -rotate-90">
                            <circle cx="40" cy="40" r="32" fill="none" stroke="#1e293b" strokeWidth="7" />
                            <circle cx="40" cy="40" r="32" fill="none"
                              stroke={compliance.compliancePct >= 80 ? "#4ade80" : compliance.compliancePct >= 50 ? "#fbbf24" : "#f87171"}
                              strokeWidth="7"
                              strokeDasharray={`${(compliance.compliancePct / 100) * 2 * Math.PI * 32} ${2 * Math.PI * 32}`}
                              strokeLinecap="round" />
                          </svg>
                          <div className="absolute inset-0 flex items-center justify-center">
                            <span className="text-lg font-bold text-slate-200">{compliance.compliancePct.toFixed(0)}%</span>
                          </div>
                        </div>
                      </div>
                      {compliance.gaps.length > 0 && (
                        <div>
                          <p className="text-xs font-medium text-slate-400 mb-2">Gaps to address:</p>
                          <div className="space-y-1">
                            {compliance.gaps.slice(0, 5).map(g => (
                              <div key={g.controlId} className="flex items-center gap-2 text-xs">
                                <Badge variant="outline" className="text-[9px] border-slate-600 text-slate-500 font-mono">{g.controlId}</Badge>
                                <span className="text-slate-400">{g.name}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                    <div className="grid grid-cols-4 gap-3">
                      {["SOC 2", "ISO 27001", "HIPAA", "GDPR"].map(fw => (
                        <div key={fw} className="rounded-lg border border-slate-700/50 bg-slate-800 p-3 text-center">
                          <CheckCircle2 className="h-4 w-4 text-slate-600 mx-auto mb-1" />
                          <p className="text-xs text-slate-300">{fw}</p>
                          <p className="text-[10px] text-slate-600 mt-0.5">Initialize →</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
