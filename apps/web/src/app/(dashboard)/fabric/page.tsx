"use client";

import { useState, useEffect } from "react";
import {
  Globe, Server, Zap, Shield, DollarSign, Activity,
  Cpu, HardDrive, Network, Loader2, CheckCircle2,
  AlertTriangle, RefreshCw, Plus, ArrowRight,
  BarChart3, GitBranch, Cloud, Lock, Layers,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Region {
  id: string; name: string; display_name: string; geography: string;
  status: string; is_primary: boolean; supports_gpu: boolean; supports_edge: boolean;
  cost_multiplier: number; latency_ms: number; compliance_zones: {standard: string}[];
}

interface Cluster {
  id: string; name: string; cluster_type: string; status: string;
  node_count: number; total_cpu: number; used_cpu: number;
  total_memory_gb: number; active_deployments: number;
  cpu_utilization_pct: number; memory_utilization_pct: number;
  is_primary: boolean; is_edge: boolean;
}

interface FabricHealth {
  total_clusters: number; healthy_clusters: number;
  total_regions: number; healthy_regions: number;
  total_deployments: number; active_deployments: number;
  global_rps?: number; global_error_rate_pct?: number;
  global_p99_ms?: number; global_cpu_pct?: number; global_memory_pct?: number;
  alerts?: {level: string; message: string}[];
}

interface DeployResult {
  correlation_id: string; agent_name: string; region: string;
  cluster: string; strategy: string; endpoint: string;
  replicas: number; mtls_enabled: boolean; network_policy_applied: boolean;
  cost_per_month_usd: number; processing_ms: number; summary: string;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const GEOGRAPHY_FLAGS: Record<string, string> = {
  "us-east": "🇺🇸", "us-west": "🇺🇸", "europe": "🇪🇺",
  "asia-pacific": "🌏", "middle-east": "🌍", "india": "🇮🇳",
};

const STATUS_COLORS: Record<string, string> = {
  active:      "bg-green-500/20 text-green-400 border-green-500/30",
  degraded:    "bg-amber-500/20 text-amber-400 border-amber-500/30",
  outage:      "bg-red-500/20 text-red-400 border-red-500/30",
  maintenance: "bg-slate-700 text-slate-400 border-slate-600",
  disabled:    "bg-slate-800 text-slate-600 border-slate-700",
};

function UtilBar({ pct, label }: { pct: number; label: string }) {
  const color = pct > 85 ? "bg-red-400" : pct > 70 ? "bg-amber-400" : "bg-green-400";
  return (
    <div>
      <div className="flex justify-between text-[10px] mb-0.5">
        <span className="text-slate-500">{label}</span>
        <span className={pct > 85 ? "text-red-400" : pct > 70 ? "text-amber-400" : "text-slate-400"}>
          {pct.toFixed(0)}%
        </span>
      </div>
      <div className="h-1 bg-slate-800 rounded-full overflow-hidden">
        <div className={cn("h-full rounded-full transition-all", color)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

// ─── Deploy Panel ─────────────────────────────────────────────────────────────

function DeployPanel({ regions }: { regions: Region[] }) {
  const [agentName, setAgentName] = useState("");
  const [orgId, setOrgId] = useState("org_default");
  const [image, setImage] = useState("aura/agent");
  const [strategy, setStrategy] = useState("rolling");
  const [compliance, setCompliance] = useState("");
  const [requireGpu, setRequireGpu] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<DeployResult | null>(null);

  const deploy = async () => {
    if (!agentName.trim()) { toast.error("Enter an agent name"); return; }
    setLoading(true); setResult(null);
    try {
      const res = await apiClient.post("/fabric/deploy", {
        agent_name: agentName.trim(),
        org_id: orgId,
        image: image.trim(),
        tag: "latest",
        strategy,
        compliance: compliance || undefined,
        require_gpu: requireGpu,
        plan: "enterprise",
      });
      setResult(res.data);
      toast.success(`Deployed to ${res.data.region}`);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Deploy failed");
    } finally { setLoading(false); }
  };

  return (
    <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-4">
      <p className="text-sm font-medium text-slate-200 flex items-center gap-2">
        <Cloud className="h-4 w-4 text-violet-400" />Global Fabric Deploy
      </p>
      <div className="grid grid-cols-2 gap-3">
        {[
          { label: "Agent name", val: agentName, set: setAgentName, ph: "research-agent" },
          { label: "Image", val: image, set: setImage, ph: "aura/research-agent" },
          { label: "Org ID", val: orgId, set: setOrgId, ph: "org_acme" },
        ].map(({ label, val, set, ph }) => (
          <div key={label}>
            <label className="text-xs text-slate-500 mb-1 block">{label}</label>
            <Input value={val} onChange={e => set(e.target.value)} placeholder={ph}
              className="bg-slate-800 border-slate-700 text-slate-100 text-xs h-8" />
          </div>
        ))}
        <div>
          <label className="text-xs text-slate-500 mb-1 block">Strategy</label>
          <select value={strategy} onChange={e => setStrategy(e.target.value)}
            className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-xs px-2">
            {["rolling", "blue_green", "canary", "shadow"].map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div>
          <label className="text-xs text-slate-500 mb-1 block">Compliance</label>
          <select value={compliance} onChange={e => setCompliance(e.target.value)}
            className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-xs px-2">
            <option value="">None</option>
            {["gdpr", "hipaa", "soc2", "india"].map(c => <option key={c} value={c}>{c.toUpperCase()}</option>)}
          </select>
        </div>
        <div className="flex items-center gap-2 col-span-2">
          <input type="checkbox" checked={requireGpu} onChange={e => setRequireGpu(e.target.checked)}
            id="gpu" className="rounded" />
          <label htmlFor="gpu" className="text-xs text-slate-400">Require GPU</label>
        </div>
      </div>
      <Button onClick={deploy} disabled={loading} className="w-full bg-violet-600 hover:bg-violet-700">
        {loading ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Deploying globally…</> :
          <><Globe className="h-4 w-4 mr-2" />Deploy to Fabric</>}
      </Button>
      {result && (
        <div className="rounded-lg border border-green-500/30 bg-green-500/5 p-4 space-y-2">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-green-400" />
            <span className="text-sm font-medium text-green-400">{result.agent_name} deployed</span>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            {[
              ["Region", result.region], ["Strategy", result.strategy],
              ["Endpoint", result.endpoint.slice(0, 30) + "..."],
              ["Cost", `$${(result.cost_per_month_usd ?? 0).toFixed(2)}/mo`],
              ["mTLS", result.mtls_enabled ? "✓ Enabled" : "✗"],
              ["Net Policy", result.network_policy_applied ? "✓ Applied" : "✗"],
            ].map(([k, v]) => (
              <div key={k} className="flex justify-between bg-slate-800 rounded px-2 py-1">
                <span className="text-slate-500">{k}</span>
                <span className="text-slate-300 font-mono text-[10px]">{v}</span>
              </div>
            ))}
          </div>
          <p className="text-[10px] text-slate-500">{result.summary.slice(0, 120)}</p>
        </div>
      )}
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const TABS = [
  { id: "overview",   label: "Overview",   icon: Globe },
  { id: "regions",    label: "Regions",    icon: Network },
  { id: "clusters",   label: "Clusters",   icon: Server },
  { id: "deploy",     label: "Deploy",     icon: Cloud },
] as const;

type TabId = typeof TABS[number]["id"];

export default function FabricPage() {
  const [tab, setTab] = useState<TabId>("overview");
  const [regions, setRegions] = useState<Region[]>([]);
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [health, setHealth] = useState<FabricHealth | null>(null);
  const [loading, setLoading] = useState(false);
  const [seeding, setSeeding] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [regRes, clRes, hRes] = await Promise.allSettled([
        apiClient.get("/fabric/regions"),
        apiClient.get("/fabric/clusters?status_filter=active"),
        apiClient.get("/fabric/health"),
      ]);
      if (regRes.status === "fulfilled") setRegions(regRes.value.data || []);
      if (clRes.status === "fulfilled") setClusters(clRes.value.data || []);
      if (hRes.status === "fulfilled") setHealth(hRes.value.data);
    } finally { setLoading(false); }
  };

  const seedRegions = async () => {
    setSeeding(true);
    try {
      const res = await apiClient.post("/fabric/regions/seed");
      toast.success(res.data.message);
      load();
    } finally { setSeeding(false); }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-blue-600 to-cyan-600 flex items-center justify-center">
              <Globe className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Global Runtime Fabric</h1>
              <p className="text-xs text-slate-500">Kubernetes-native · Multi-region · Cloud-agnostic</p>
            </div>
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="ghost" onClick={load} disabled={loading}
              className="h-8 text-slate-400">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
            </Button>
            {regions.length === 0 && (
              <Button size="sm" onClick={seedRegions} disabled={seeding}
                className="h-8 bg-blue-600 hover:bg-blue-700 text-xs">
                {seeding ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <Plus className="h-4 w-4 mr-1" />}
                Seed Regions
              </Button>
            )}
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

      <div className="flex-1 overflow-y-auto p-6 space-y-5">

        {/* ── Overview ─────────────────────────────────────────────────────── */}
        {tab === "overview" && (
          <>
            {/* Global health metrics */}
            {health && (
              <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
                {[
                  { icon: Server, label: "Clusters", value: `${health.healthy_clusters}/${health.total_clusters}`, color: "text-blue-400" },
                  { icon: Globe, label: "Regions", value: `${health.healthy_regions}/${health.total_regions}`, color: "text-cyan-400" },
                  { icon: Layers, label: "Deployments", value: health.active_deployments, color: "text-violet-400" },
                  { icon: Activity, label: "RPS", value: (health.global_rps ?? 0).toFixed(0), color: "text-green-400" },
                  { icon: Zap, label: "P99 Latency", value: `${(health.global_p99_ms ?? 0).toFixed(0)}ms`, color: "text-amber-400" },
                  { icon: AlertTriangle, label: "Error Rate", value: `${(health.global_error_rate_pct ?? 0).toFixed(1)}%`, color: (health.global_error_rate_pct ?? 0) > 1 ? "text-red-400" : "text-green-400" },
                ].map(({ icon: Icon, label, value, color }) => (
                  <div key={label} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-3 text-center">
                    <Icon className={cn("h-4 w-4 mx-auto mb-1", color)} />
                    <p className={cn("text-xl font-bold", color)}>{value}</p>
                    <p className="text-[10px] text-slate-500">{label}</p>
                  </div>
                ))}
              </div>
            )}

            {/* Alerts */}
            {health?.alerts && health.alerts.length > 0 && (
              <div className="space-y-2">
                {health.alerts.map((a, i) => (
                  <div key={i} className={cn("rounded-lg border px-3 py-2 flex items-center gap-2 text-xs",
                    a.level === "critical" ? "border-red-500/30 bg-red-500/5 text-red-400" :
                    "border-amber-500/30 bg-amber-500/5 text-amber-400")}>
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                    {a.message}
                  </div>
                ))}
              </div>
            )}

            {/* Architecture summary */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
              <p className="text-sm font-medium text-slate-200 mb-4">Fabric Architecture</p>
              <div className="grid grid-cols-4 gap-4">
                {[
                  { icon: Network, label: "Control Plane", desc: "Scheduling, discovery, policies, governance", color: "text-blue-400" },
                  { icon: Zap, label: "Data Plane", desc: "Execution, routing, inter-service comms", color: "text-violet-400" },
                  { icon: Shield, label: "Service Mesh", desc: "mTLS, circuit breaking, traffic splitting (Istio-compatible)", color: "text-green-400" },
                  { icon: Lock, label: "Multi-Tenant", desc: "Per-org namespace, resource quotas, network isolation", color: "text-amber-400" },
                ].map(({ icon: Icon, label, desc, color }) => (
                  <div key={label} className="bg-slate-800 rounded-lg p-3 space-y-1">
                    <Icon className={cn("h-5 w-5", color)} />
                    <p className="text-xs font-medium text-slate-200">{label}</p>
                    <p className="text-[10px] text-slate-500">{desc}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Deployment strategies */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
              <p className="text-sm font-medium text-slate-200 mb-3">Deployment Strategies</p>
              <div className="grid grid-cols-2 gap-3">
                {[
                  { name: "Rolling", desc: "Zero-downtime replacement", risk: "low" },
                  { name: "Blue-Green", desc: "Instant switch between versions", risk: "medium" },
                  { name: "Canary", desc: "Gradual traffic promotion", risk: "low" },
                  { name: "Shadow", desc: "Mirror traffic, no user impact", risk: "none" },
                ].map(s => (
                  <div key={s.name} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                    <div>
                      <p className="text-xs font-medium text-slate-200">{s.name}</p>
                      <p className="text-[10px] text-slate-500">{s.desc}</p>
                    </div>
                    <Badge className={cn("text-[10px] border shrink-0",
                      s.risk === "none" ? "bg-green-500/20 text-green-400 border-green-500/30" :
                      s.risk === "low" ? "bg-blue-500/20 text-blue-400 border-blue-500/30" :
                      "bg-amber-500/20 text-amber-400 border-amber-500/30")}>
                      {s.risk} risk
                    </Badge>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}

        {/* ── Regions ──────────────────────────────────────────────────────── */}
        {tab === "regions" && (
          <div className="space-y-3">
            {regions.length === 0 ? (
              <div className="text-center py-10">
                <Globe className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No regions — click "Seed Regions" to initialise the global fabric</p>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-3">
                {regions.map(r => (
                  <div key={r.id} className={cn(
                    "rounded-xl border p-4 space-y-2",
                    r.status === "active" ? "border-slate-700/50 bg-slate-900/80" : "border-red-500/20 bg-red-500/5"
                  )}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="text-lg">{GEOGRAPHY_FLAGS[r.geography] || "🌐"}</span>
                        <div>
                          <p className="text-xs font-semibold text-slate-200">{r.display_name}</p>
                          <p className="text-[10px] text-slate-500 font-mono">{r.name}</p>
                        </div>
                      </div>
                      <Badge className={cn("text-[10px] border", STATUS_COLORS[r.status] || STATUS_COLORS["maintenance"])}>
                        {r.status}
                      </Badge>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {r.is_primary && <Badge className="text-[9px] bg-blue-500/20 text-blue-400 border-blue-500/30">primary</Badge>}
                      {r.supports_gpu && <Badge className="text-[9px] bg-violet-500/20 text-violet-400 border-violet-500/30">GPU</Badge>}
                      {r.supports_edge && <Badge className="text-[9px] bg-amber-500/20 text-amber-400 border-amber-500/30">edge</Badge>}
                      {r.compliance_zones?.map((c: {standard: string}) => (
                        <Badge key={c.standard} className="text-[9px] bg-green-500/20 text-green-400 border-green-500/30">
                          {c.standard.toUpperCase()}
                        </Badge>
                      ))}
                    </div>
                    <div className="flex gap-4 text-[10px] text-slate-500">
                      <span>{r.latency_ms}ms baseline</span>
                      <span>{r.cost_multiplier}× cost</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ── Clusters ─────────────────────────────────────────────────────── */}
        {tab === "clusters" && (
          <div className="space-y-3">
            {clusters.length === 0 ? (
              <div className="text-center py-10">
                <Server className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No active clusters registered</p>
              </div>
            ) : clusters.map(c => (
              <div key={c.id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Server className="h-4 w-4 text-blue-400" />
                    <span className="text-sm font-medium text-slate-200">{c.name}</span>
                    {c.is_primary && <Badge className="text-[10px] bg-blue-500/20 text-blue-400 border-blue-500/30">primary</Badge>}
                    {c.is_edge && <Badge className="text-[10px] bg-amber-500/20 text-amber-400 border-amber-500/30">edge</Badge>}
                  </div>
                  <Badge className={cn("text-[10px] border", STATUS_COLORS[c.status] || STATUS_COLORS["maintenance"])}>
                    {c.status}
                  </Badge>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <UtilBar pct={c.cpu_utilization_pct || 0} label={`CPU (${c.used_cpu?.toFixed(1)}/${c.total_cpu?.toFixed(0)} cores)`} />
                  <UtilBar pct={c.memory_utilization_pct || 0} label={`Memory (${c.active_deployments} deployments)`} />
                </div>
                <div className="flex gap-3 text-[10px] text-slate-600">
                  <span>{c.node_count} nodes</span>
                  <span>{c.cluster_type}</span>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* ── Deploy ───────────────────────────────────────────────────────── */}
        {tab === "deploy" && <DeployPanel regions={regions} />}

      </div>
    </div>
  );
}
