"use client";

import { useState, useEffect } from "react";
import {
  Globe, Activity, Shield, Zap, RefreshCw, Loader2,
  CheckCircle2, XCircle, AlertTriangle, Plus, BarChart3,
  Network, Lock, RotateCw, Server,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

interface GatewayRoute {
  route_id: string; slug: string; hostname: string; public_url: string;
  lb_policy: string; auth_mode: string; status: string;
  total_requests: number; total_errors: number; avg_latency_ms: number | null; created_at: string;
}

interface Traffic {
  total_requests: number; total_errors: number; error_rate_pct: number;
  cache_hits: number; cache_hit_rate_pct: number; failovers: number;
  avg_latency_ms: number; by_region: Record<string, number>;
}

interface Region {
  name: string; display: string; geography: string; status: string;
  latency_ms: number; cost_multiplier: number; gpu: boolean; edge: boolean;
}

interface GatewayHealth {
  status: string; active_routes: number; total_requests_processed: number;
  supported_hostnames: string[]; lb_policies: string[]; features: string[];
}

const AUTH_BADGES: Record<string, string> = {
  public: "bg-green-500/20 text-green-400 border-green-500/30",
  api_key: "bg-violet-500/20 text-violet-400 border-violet-500/30",
  workspace: "bg-blue-500/20 text-blue-400 border-blue-500/30",
  private: "bg-slate-700 text-slate-400 border-slate-600",
};

export default function GatewayPage() {
  const [routes, setRoutes] = useState<GatewayRoute[]>([]);
  const [traffic, setTraffic] = useState<Traffic | null>(null);
  const [regions, setRegions] = useState<Region[]>([]);
  const [health, setHealth] = useState<GatewayHealth | null>(null);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<"routes" | "traffic" | "regions" | "create">("routes");

  // Create route form
  const [form, setForm] = useState({ depId: "", slug: "", lb: "latency", auth: "api_key" });
  const [creating, setCreating] = useState(false);
  const [created, setCreated] = useState<{ public_url: string; route_id: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [rRes, tRes, regRes, hRes] = await Promise.allSettled([
        apiClient.get("/gateway/routes?limit=20"),
        apiClient.get("/gateway/traffic"),
        apiClient.get("/gateway/regions"),
        apiClient.get("/gateway/health"),
      ]);
      if (rRes.status === "fulfilled") setRoutes(rRes.value.data || []);
      if (tRes.status === "fulfilled") setTraffic(tRes.value.data);
      if (regRes.status === "fulfilled") setRegions(regRes.value.data || []);
      if (hRes.status === "fulfilled") setHealth(hRes.value.data);
    } finally { setLoading(false); }
  };

  const createRoute = async () => {
    if (!form.depId) { toast.error("Enter deployment ID"); return; }
    setCreating(true); setCreated(null);
    try {
      const res = await apiClient.post("/gateway/routes", {
        deployment_id: form.depId, slug: form.slug || undefined,
        lb_policy: form.lb, auth_mode: form.auth,
      });
      setCreated(res.data);
      toast.success(`Route created: ${res.data.public_url}`);
      load();
    } catch (err: unknown) { toast.error(err instanceof Error ? err.message : "Failed"); }
    finally { setCreating(false); }
  };

  const toggleRoute = async (routeId: string, currentStatus: string) => {
    const newStatus = currentStatus === "active" ? "disabled" : "active";
    try {
      await apiClient.patch(`/gateway/routes/${routeId}`, { status: newStatus });
      toast.success(`Route ${newStatus}`); load();
    } catch { toast.error("Failed"); }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-indigo-600 to-blue-600 flex items-center justify-center">
              <Globe className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Global Agent Gateway</h1>
              <p className="text-xs text-slate-500">Route · Load balance · Authenticate · Cache · Failover</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {health && (
              <Badge className={cn("text-xs border",
                health.status === "operational" ? "bg-green-500/20 text-green-400 border-green-500/30" :
                "bg-amber-500/20 text-amber-400 border-amber-500/30")}>
                ● {health.status}
              </Badge>
            )}
            <Button size="sm" variant="ghost" onClick={load} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
        <div className="flex gap-1 mt-3">
          {(["routes", "traffic", "regions", "create"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn("px-3 py-1.5 text-xs font-medium rounded-lg capitalize transition-colors",
                tab === t ? "bg-indigo-600 text-white" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">

        {tab === "routes" && (
          <>
            {routes.map(r => (
              <div key={r.route_id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-2">
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-sm font-semibold text-slate-200">{r.slug}</p>
                    <code className="text-xs text-green-400">{r.public_url}</code>
                  </div>
                  <div className="flex gap-2 items-center shrink-0">
                    <Badge className={cn("text-[9px] border", AUTH_BADGES[r.auth_mode] || AUTH_BADGES["api_key"]!)}>
                      {r.auth_mode}
                    </Badge>
                    <Badge className={cn("text-[9px] border",
                      r.status === "active" ? "bg-green-500/20 text-green-400 border-green-500/30" :
                      "bg-slate-700 text-slate-400 border-slate-600")}>
                      {r.status}
                    </Badge>
                    <Button size="sm" variant="ghost" onClick={() => toggleRoute(r.route_id, r.status)}
                      className="h-6 px-2 text-[10px] text-slate-400 hover:text-slate-200">
                      {r.status === "active" ? "Disable" : "Enable"}
                    </Button>
                  </div>
                </div>
                <div className="flex gap-4 text-[10px] text-slate-600">
                  <span>LB: {r.lb_policy}</span>
                  <span>{r.total_requests} requests</span>
                  {r.total_errors > 0 && <span className="text-red-400">{r.total_errors} errors</span>}
                  {r.avg_latency_ms && <span>{r.avg_latency_ms.toFixed(0)}ms avg</span>}
                </div>
              </div>
            ))}
            {routes.length === 0 && (
              <div className="text-center py-10">
                <Globe className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No gateway routes yet</p>
                <p className="text-xs text-slate-600 mt-1">Create a route to expose your agent globally</p>
              </div>
            )}
          </>
        )}

        {tab === "traffic" && traffic && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { label: "Total Requests", value: traffic.total_requests, color: "text-blue-400" },
                { label: "Error Rate", value: `${traffic.error_rate_pct.toFixed(1)}%`, color: traffic.error_rate_pct > 5 ? "text-red-400" : "text-green-400" },
                { label: "Cache Hit Rate", value: `${traffic.cache_hit_rate_pct.toFixed(1)}%`, color: "text-violet-400" },
                { label: "Avg Latency", value: `${traffic.avg_latency_ms.toFixed(0)}ms`, color: "text-amber-400" },
              ].map(({ label, value, color }) => (
                <div key={label} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-3 text-center">
                  <p className={cn("text-2xl font-bold", color)}>{value}</p>
                  <p className="text-[10px] text-slate-500">{label}</p>
                </div>
              ))}
            </div>
            {Object.keys(traffic.by_region).length > 0 && (
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                <p className="text-xs font-medium text-slate-300 mb-3">Traffic by Region</p>
                {Object.entries(traffic.by_region).sort(([,a],[,b]) => b-a).map(([region, count]) => (
                  <div key={region} className="flex items-center gap-3 mb-2 text-xs">
                    <span className="text-slate-400 w-32 shrink-0">{region}</span>
                    <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-indigo-500 rounded-full"
                        style={{ width: `${(count / traffic.total_requests) * 100}%` }} />
                    </div>
                    <span className="text-slate-500 w-8 text-right">{count}</span>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {tab === "regions" && (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {regions.map(r => (
              <div key={r.name} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-slate-200">{r.display}</p>
                  <Badge className="text-[9px] bg-green-500/20 text-green-400 border-green-500/30">{r.status}</Badge>
                </div>
                <p className="text-[10px] font-mono text-slate-500">{r.name}</p>
                <div className="flex flex-wrap gap-1">
                  {r.gpu && <Badge className="text-[9px] bg-violet-500/20 text-violet-400 border-violet-500/30">GPU</Badge>}
                  {r.edge && <Badge className="text-[9px] bg-amber-500/20 text-amber-400 border-amber-500/30">Edge</Badge>}
                </div>
                <div className="flex justify-between text-[10px] text-slate-600">
                  <span>{r.latency_ms}ms</span>
                  <span>{r.cost_multiplier}× cost</span>
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === "create" && (
          <div className="max-w-md space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
              <p className="text-sm font-medium text-slate-200">Create Gateway Route</p>
              <p className="text-xs text-slate-500">Creates a public URL at agent.aura.ai/{"{slug}"}</p>
              {[
                { label: "Deployment ID *", key: "depId", ph: "Paste deployment ID" },
                { label: "Custom slug (optional)", key: "slug", ph: "my-agent (auto-generated if empty)" },
              ].map(({ label, key, ph }) => (
                <div key={key}>
                  <label className="text-xs text-slate-400 mb-1 block">{label}</label>
                  <Input value={(form as Record<string, string>)[key]}
                    onChange={e => setForm(p => ({...p, [key]: e.target.value}))}
                    placeholder={ph} className="bg-slate-800 border-slate-700 text-slate-200 text-sm font-mono" />
                </div>
              ))}
              <div className="grid grid-cols-2 gap-3">
                {[
                  { label: "Load Balancer", key: "lb", opts: ["latency","round_robin","least_load","region_affinity","compliance"] },
                  { label: "Authentication", key: "auth", opts: ["api_key","public","workspace","private"] },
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
              <Button onClick={createRoute} disabled={creating} className="w-full bg-indigo-600 hover:bg-indigo-700">
                {creating ? <><Loader2 className="h-4 w-4 animate-spin mr-2" />Creating…</> :
                  <><Globe className="h-4 w-4 mr-2" />Create Route</>}
              </Button>
            </div>
            {created && (
              <div className="rounded-xl border border-green-500/30 bg-green-500/5 p-4 space-y-2">
                <div className="flex items-center gap-2 text-green-400">
                  <CheckCircle2 className="h-4 w-4" />Route created
                </div>
                <code className="text-sm text-green-400 break-all">{created.public_url}</code>
                <p className="text-[10px] text-slate-500">Route ID: {created.route_id}</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
