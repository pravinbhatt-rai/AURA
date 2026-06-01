"use client";

import { useState, useEffect } from "react";
import {
  Rocket, Play, Square, RotateCw, Trash2, Copy,
  Activity, Cpu, Database, Wrench, Globe, Shield,
  CheckCircle2, XCircle, AlertTriangle, Clock,
  Loader2, RefreshCw, Plus, ChevronDown, ChevronUp,
  Zap, Brain, Network, BarChart3,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Deployment {
  id: string; agent_name: string; agent_source: string;
  deployment_name: string; deployment_type: string;
  status: string; health_status: string; sandbox_profile: string;
  endpoint_url?: string; mesh_address?: string;
  replica_count: number; restart_count: number;
  total_tokens: number; total_tool_calls: number;
  total_requests: number; cost_usd: number; uptime_seconds: number;
  started_at?: string; created_at: string;
}

interface DeploymentDetail extends Deployment {
  memory_mounts: { scope: string; backend: string; path: string; writable: boolean }[];
  tool_mounts: { tool: string; level: string; active: boolean }[];
  sandbox?: { id: string; status: string; type: string; address?: string; violations: number };
  recent_events: { type: string; severity: string; message: string; at: string }[];
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const STATUS_STYLES: Record<string, { icon: React.ElementType; color: string; bg: string; dot: string }> = {
  running:   { icon: CheckCircle2, color: "text-green-400", bg: "bg-green-500/10", dot: "bg-green-400" },
  starting:  { icon: Loader2,      color: "text-blue-400",  bg: "bg-blue-500/10",  dot: "bg-blue-400" },
  stopped:   { icon: Square,       color: "text-slate-400", bg: "bg-slate-800",    dot: "bg-slate-600" },
  failed:    { icon: XCircle,      color: "text-red-400",   bg: "bg-red-500/10",   dot: "bg-red-400" },
  pending:   { icon: Clock,        color: "text-amber-400", bg: "bg-amber-500/10", dot: "bg-amber-400" },
  restarting:{ icon: RotateCw,     color: "text-violet-400",bg: "bg-violet-500/10",dot: "bg-violet-400" },
};

const HEALTH_DOTS: Record<string, string> = {
  healthy: "bg-green-400", degraded: "bg-amber-400", critical: "bg-red-400",
  offline: "bg-slate-600", unknown: "bg-slate-600",
};

const PROFILE_COLORS: Record<string, string> = {
  read_only: "text-green-400", tool_user: "text-blue-400",
  builder: "text-violet-400", network_agent: "text-amber-400", trusted: "text-red-400",
};

function formatUptime(s: number): string {
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s/60)}m ${s%60}s`;
  return `${Math.floor(s/3600)}h ${Math.floor((s%3600)/60)}m`;
}

// ─── Deploy Modal ─────────────────────────────────────────────────────────────

function DeployModal({ projectId, onDeployed }: { projectId: string; onDeployed: () => void }) {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    agentName: "", framework: "custom", deployType: "service",
    profile: "tool_user", tools: "", memory: "workspace",
  });

  const deploy = async () => {
    if (!form.agentName.trim()) { toast.error("Enter agent name"); return; }
    setLoading(true);
    try {
      const res = await apiClient.post("/hosted/deployments", {
        project_id: projectId,
        agent_name: form.agentName.trim(),
        framework: form.framework,
        deployment_type: form.deployType,
        sandbox_profile: form.profile,
        tool_names: form.tools.split(",").map(s => s.trim()).filter(Boolean),
        memory_scopes: form.memory.split(",").map(s => s.trim()).filter(Boolean),
      });
      toast.success(`${form.agentName} deployed! Endpoint ready.`);
      setOpen(false);
      onDeployed();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Deploy failed");
    } finally { setLoading(false); }
  };

  return (
    <>
      <Button onClick={() => setOpen(true)} className="bg-violet-600 hover:bg-violet-700">
        <Plus className="h-4 w-4 mr-2" />Deploy Agent
      </Button>
      {open && (
        <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-700 rounded-2xl p-6 w-full max-w-md space-y-4">
            <h2 className="font-semibold text-slate-100 flex items-center gap-2">
              <Rocket className="h-4 w-4 text-violet-400" />Deploy Agent
            </h2>
            {[
              { label: "Agent Name *", key: "agentName", ph: "e.g. Doctor Appointment Agent" },
              { label: "Tools (comma-sep)", key: "tools", ph: "browser, tavily, sendgrid" },
              { label: "Memory Scopes", key: "memory", ph: "workspace, private" },
            ].map(({ label, key, ph }) => (
              <div key={key}>
                <label className="text-xs text-slate-400 mb-1 block">{label}</label>
                <Input value={(form as Record<string, string>)[key]}
                  onChange={e => setForm(p => ({...p, [key]: e.target.value}))}
                  placeholder={ph}
                  className="bg-slate-800 border-slate-700 text-slate-100 text-sm h-8" />
              </div>
            ))}
            <div className="grid grid-cols-2 gap-3">
              {[
                { label: "Sandbox Profile", key: "profile", opts: ["read_only","tool_user","builder","network_agent","trusted"] },
                { label: "Type", key: "deployType", opts: ["sandbox","service","api","worker"] },
              ].map(({ label, key, opts }) => (
                <div key={key}>
                  <label className="text-xs text-slate-400 mb-1 block">{label}</label>
                  <select value={(form as Record<string, string>)[key]}
                    onChange={e => setForm(p => ({...p, [key]: e.target.value}))}
                    className="w-full h-8 bg-slate-800 border border-slate-700 rounded text-slate-200 text-xs px-2">
                    {opts.map(o => <option key={o} value={o}>{o}</option>)}
                  </select>
                </div>
              ))}
            </div>
            <div className="flex gap-3 pt-1">
              <Button variant="outline" onClick={() => setOpen(false)}
                className="flex-1 border-slate-600 text-slate-300">Cancel</Button>
              <Button onClick={deploy} disabled={loading}
                className="flex-1 bg-violet-600 hover:bg-violet-700">
                {loading ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Deploying…</> : "Deploy"}
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

// ─── Deployment Card ──────────────────────────────────────────────────────────

function DeploymentCard({ dep, selected, onClick }: {
  dep: Deployment; selected: boolean; onClick: () => void;
}) {
  const s = STATUS_STYLES[dep.status] ?? STATUS_STYLES["pending"]!;
  const StatusIcon = s.icon;
  return (
    <div onClick={onClick}
      className={cn("rounded-xl border p-4 cursor-pointer transition-all",
        selected ? "border-violet-500/50 bg-violet-500/5" : "border-slate-700/50 bg-slate-900/80 hover:border-slate-600")}>
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className={cn("h-8 w-8 rounded-lg flex items-center justify-center shrink-0", s.bg)}>
            <StatusIcon className={cn("h-4 w-4", s.color, dep.status === "starting" && "animate-spin")} />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-100">{dep.agent_name}</p>
            <p className="text-[10px] text-slate-500">{dep.deployment_type} · {dep.agent_source}</p>
          </div>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <div className={cn("h-2 w-2 rounded-full", HEALTH_DOTS[dep.health_status] || "bg-slate-600")} />
          <span className="text-[10px] text-slate-500">{dep.health_status}</span>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-4 gap-2 text-center">
        {[
          { label: "Uptime", value: formatUptime(dep.uptime_seconds) },
          { label: "Tokens", value: dep.total_tokens.toLocaleString() },
          { label: "Calls", value: dep.total_tool_calls.toString() },
          { label: "Cost", value: `$${dep.cost_usd.toFixed(4)}` },
        ].map(({ label, value }) => (
          <div key={label} className="bg-slate-800 rounded px-2 py-1">
            <p className="text-xs text-slate-200 font-medium">{value}</p>
            <p className="text-[9px] text-slate-600">{label}</p>
          </div>
        ))}
      </div>

      <div className="mt-2 flex items-center gap-2">
        <span className={cn("text-[10px] font-mono", PROFILE_COLORS[dep.sandbox_profile] || "text-slate-400")}>
          {dep.sandbox_profile}
        </span>
        {dep.restart_count > 0 && (
          <span className="text-[10px] text-amber-400">{dep.restart_count} restarts</span>
        )}
        {dep.endpoint_url && (
          <span className="text-[10px] text-slate-600 truncate ml-auto">
            {dep.endpoint_url.replace("https://", "").slice(0, 30)}...
          </span>
        )}
      </div>
    </div>
  );
}

// ─── Detail Panel ─────────────────────────────────────────────────────────────

function DetailPanel({ dep, onAction }: { dep: DeploymentDetail; onAction: () => void }) {
  const [loading, setLoading] = useState<string | null>(null);

  const action = async (type: string) => {
    setLoading(type);
    try {
      if (type === "delete") {
        await apiClient.delete(`/hosted/deployments/${dep.id}`);
        toast.success("Deployment deleted");
      } else {
        await apiClient.post(`/hosted/deployments/${dep.id}/${type}`);
        toast.success(`${type.charAt(0).toUpperCase() + type.slice(1)} successful`);
      }
      onAction();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : `${type} failed`);
    } finally { setLoading(null); }
  };

  return (
    <div className="flex flex-col h-full bg-slate-900/60 border-l border-slate-800 overflow-y-auto">
      <div className="border-b border-slate-800 px-5 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-100">{dep.agent_name}</h2>
            <p className="text-xs text-slate-500">{dep.deployment_name}</p>
          </div>
          <div className="flex items-center gap-1">
            {[
              { key: "restart", icon: RotateCw, label: "Restart" },
              { key: "stop", icon: Square, label: "Stop" },
              { key: "clone", icon: Copy, label: "Clone" },
              { key: "delete", icon: Trash2, label: "Delete", danger: true },
            ].map(({ key, icon: Icon, label, danger }) => (
              <Button key={key} size="sm" variant="ghost" onClick={() => action(key)}
                disabled={!!loading}
                className={cn("h-7 w-7 p-0", danger && "hover:text-red-400")}>
                {loading === key ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> :
                  <Icon className="h-3.5 w-3.5" />}
              </Button>
            ))}
          </div>
        </div>
        {dep.endpoint_url && (
          <div className="mt-2 bg-slate-800 rounded px-3 py-1.5">
            <p className="text-[10px] text-slate-500 mb-0.5">Endpoint</p>
            <p className="text-xs font-mono text-green-400 truncate">{dep.endpoint_url}</p>
          </div>
        )}
      </div>

      <div className="flex-1 p-5 space-y-4">
        {/* Sandbox */}
        {dep.sandbox && (
          <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
            <p className="text-xs font-medium text-slate-300 mb-2 flex items-center gap-1.5">
              <Shield className="h-3.5 w-3.5 text-violet-400" />Sandbox
            </p>
            <div className="grid grid-cols-2 gap-2 text-xs">
              {[
                ["Status", dep.sandbox.status],
                ["Type", dep.sandbox.type],
                ["Profile", dep.sandbox_profile],
                ["Violations", dep.sandbox.violations.toString()],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between bg-slate-800 rounded px-2 py-1.5">
                  <span className="text-slate-500">{k}</span>
                  <span className={cn("text-slate-300 font-mono",
                    k === "Violations" && dep.sandbox!.violations > 0 && "text-red-400")}>{v}</span>
                </div>
              ))}
            </div>
            {dep.sandbox.address && (
              <p className="text-[10px] text-slate-600 mt-2 font-mono">{dep.sandbox.address}</p>
            )}
          </div>
        )}

        {/* Memory mounts */}
        {dep.memory_mounts.length > 0 && (
          <div>
            <p className="text-xs font-medium text-slate-400 mb-2 flex items-center gap-1.5">
              <Brain className="h-3.5 w-3.5 text-amber-400" />Memory ({dep.memory_mounts.length} scopes)
            </p>
            <div className="space-y-1">
              {dep.memory_mounts.map(m => (
                <div key={m.scope} className="flex items-center gap-2 bg-slate-800 rounded px-3 py-2 text-xs">
                  <span className="text-slate-400 w-20 shrink-0">{m.scope}</span>
                  <span className="text-slate-600 font-mono text-[10px]">{m.path}</span>
                  <Badge className={cn("text-[9px] ml-auto border",
                    m.writable ? "bg-amber-500/20 text-amber-400 border-amber-500/30" :
                    "bg-slate-700 text-slate-500 border-slate-600")}>
                    {m.writable ? "rw" : "ro"}
                  </Badge>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tool mounts */}
        {dep.tool_mounts.length > 0 && (
          <div>
            <p className="text-xs font-medium text-slate-400 mb-2 flex items-center gap-1.5">
              <Wrench className="h-3.5 w-3.5 text-blue-400" />Tools ({dep.tool_mounts.length})
            </p>
            <div className="flex flex-wrap gap-1.5">
              {dep.tool_mounts.map(t => (
                <Badge key={t.tool} className={cn("text-[10px] border",
                  t.active ? "bg-blue-500/20 text-blue-400 border-blue-500/30" :
                  "bg-slate-700 text-slate-500 border-slate-600")}>
                  {t.tool} ({t.level})
                </Badge>
              ))}
            </div>
          </div>
        )}

        {/* Events */}
        {dep.recent_events.length > 0 && (
          <div>
            <p className="text-xs font-medium text-slate-400 mb-2 flex items-center gap-1.5">
              <Activity className="h-3.5 w-3.5 text-slate-400" />Recent Events
            </p>
            <div className="space-y-1">
              {dep.recent_events.map((e, i) => (
                <div key={i} className={cn("flex items-start gap-2 text-xs rounded px-2 py-1.5",
                  e.severity === "error" ? "text-red-400" :
                  e.severity === "warning" ? "text-amber-400" : "text-slate-400")}>
                  <div className={cn("h-1.5 w-1.5 rounded-full mt-1.5 shrink-0",
                    e.severity === "error" ? "bg-red-400" : "bg-slate-600")} />
                  <span className="flex-1">{e.type.replace(/_/g, " ")}</span>
                  <span className="text-slate-600 shrink-0 text-[10px]">
                    {new Date(e.at).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function DeploymentsPage() {
  const { projectId } = useActiveProject();
  const [deployments, setDeployments] = useState<Deployment[]>([]);
  const [selected, setSelected] = useState<DeploymentDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState("");

  const load = async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const params = new URLSearchParams({ project_id: projectId });
      if (statusFilter) params.append("status_filter", statusFilter);
      const res = await apiClient.get(`/hosted/deployments?${params}`);
      setDeployments(res.data || []);
    } finally { setLoading(false); }
  };

  const loadDetail = async (id: string) => {
    try {
      const res = await apiClient.get(`/hosted/deployments/${id}`);
      setSelected(res.data);
    } catch { toast.error("Failed to load details"); }
  };

  useEffect(() => { load(); }, [projectId, statusFilter]);

  const running = deployments.filter(d => d.status === "running").length;
  const failed = deployments.filter(d => d.status === "failed").length;

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center">
              <Rocket className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Persistent Agent Hosting</h1>
              <p className="text-xs text-slate-500">Deploy · Sandbox · Memory · Tools · Monitor</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex gap-3 text-xs text-slate-500">
              <span className="text-green-400 font-medium">{running} running</span>
              {failed > 0 && <span className="text-red-400">{failed} failed</span>}
            </div>
            <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)}
              className="h-7 bg-slate-800 border border-slate-700 rounded text-slate-300 text-xs px-2">
              <option value="">All status</option>
              {["running","stopped","failed","pending"].map(s => <option key={s} value={s}>{s}</option>)}
            </select>
            <Button size="sm" variant="ghost" onClick={load} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
            {projectId && <DeployModal projectId={projectId} onDeployed={load} />}
          </div>
        </div>
      </div>

      {/* Success criteria flow */}
      <div className="border-b border-slate-800 px-6 py-2 flex items-center gap-2 overflow-x-auto">
        {["Build Agent", "Deploy Agent", "Sandbox Created", "Memory Mounted", "Tools Mounted", "Status: RUNNING", "Endpoint Ready"].map((step, i) => (
          <div key={step} className="flex items-center gap-2 shrink-0">
            <span className="text-[10px] text-slate-500">{step}</span>
            {i < 6 && <span className="text-slate-700">→</span>}
          </div>
        ))}
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Left: list */}
        <div className="w-[360px] shrink-0 border-r border-slate-800 overflow-y-auto p-3 space-y-2">
          {loading && (
            <div className="flex items-center justify-center h-20">
              <Loader2 className="h-5 w-5 text-slate-600 animate-spin" />
            </div>
          )}
          {!loading && deployments.length === 0 && (
            <div className="text-center py-10">
              <Rocket className="h-8 w-8 text-slate-700 mx-auto mb-2" />
              <p className="text-sm text-slate-500">No deployments yet</p>
              <p className="text-xs text-slate-600 mt-1">Click "Deploy Agent" to get started</p>
            </div>
          )}
          {deployments.map(dep => (
            <DeploymentCard key={dep.id} dep={dep}
              selected={selected?.id === dep.id}
              onClick={() => loadDetail(dep.id)} />
          ))}
        </div>

        {/* Right: detail */}
        <div className="flex-1">
          {selected ? (
            <DetailPanel dep={selected} onAction={() => { load(); loadDetail(selected.id); }} />
          ) : (
            <div className="flex items-center justify-center h-full text-center">
              <div>
                <Rocket className="h-10 w-10 text-slate-700 mx-auto mb-3" />
                <p className="text-sm text-slate-500">Select a deployment to manage it</p>
                <p className="text-xs text-slate-600 mt-1">Stop · Restart · Clone · Scale · Delete</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
