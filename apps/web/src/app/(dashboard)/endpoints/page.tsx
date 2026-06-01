"use client";

import { useState, useEffect } from "react";
import {
  Globe, Link, Key, BarChart3, RefreshCw, Loader2,
  Plus, Copy, ExternalLink, Lock, Unlock, Zap,
  CheckCircle2, XCircle, AlertTriangle, Eye, EyeOff,
  Trash2, Activity,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

interface Endpoint {
  id: string; endpoint_name: string; slug: string; full_url: string;
  type: string; auth_mode: string; status: string;
  rate_limit_mode: string; rate_limit_per_hour: number;
  request_count: number; error_count: number;
  total_tokens: number; avg_latency_ms: number | null;
  last_accessed: string | null; created_at: string;
}

interface EndpointDetail extends Endpoint {
  api_keys: { id: string; name: string; prefix: string; use_count: number }[];
  recent_requests: { id: string; method: string; status: number; latency: number; at: string }[];
}

const AUTH_STYLES: Record<string, { badge: string; icon: React.ElementType }> = {
  public:    { badge: "bg-green-500/20 text-green-400 border-green-500/30", icon: Unlock },
  api_key:   { badge: "bg-violet-500/20 text-violet-400 border-violet-500/30", icon: Key },
  workspace: { badge: "bg-blue-500/20 text-blue-400 border-blue-500/30", icon: Lock },
  private:   { badge: "bg-slate-700 text-slate-400 border-slate-600", icon: Lock },
};

const TYPE_ICONS: Record<string, React.ElementType> = {
  chat: Zap, api: Globe, webhook: Activity, stream: Zap,
};

function CreateEndpointModal({ onCreated }: { onCreated: () => void }) {
  const [open, setOpen] = useState(false);
  const [depId, setDepId] = useState("");
  const [endpointType, setEndpointType] = useState("chat");
  const [authMode, setAuthMode] = useState("api_key");
  const [loading, setLoading] = useState(false);
  const [created, setCreated] = useState<{ full_url: string; api_key?: string; api_key_prefix: string } | null>(null);

  const create = async () => {
    if (!depId.trim()) { toast.error("Enter deployment ID"); return; }
    setLoading(true);
    try {
      const res = await apiClient.post("/endpoints", {
        deployment_id: depId.trim(),
        endpoint_type: endpointType,
        auth_mode: authMode,
      });
      setCreated(res.data);
      toast.success("Endpoint created!");
      onCreated();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Failed");
    } finally { setLoading(false); }
  };

  return (
    <>
      <Button onClick={() => setOpen(true)} className="bg-violet-600 hover:bg-violet-700">
        <Plus className="h-4 w-4 mr-2" />Create Endpoint
      </Button>
      {open && (
        <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-700 rounded-2xl p-6 w-full max-w-md space-y-4">
            <h2 className="font-semibold text-slate-100 flex items-center gap-2">
              <Globe className="h-4 w-4 text-violet-400" />Create Public Endpoint
            </h2>
            {!created ? (
              <>
                <div>
                  <label className="text-xs text-slate-400 mb-1 block">Deployment ID *</label>
                  <Input value={depId} onChange={e => setDepId(e.target.value)}
                    placeholder="Paste deployment ID from /deployments"
                    className="bg-slate-800 border-slate-700 text-slate-100 text-sm font-mono" />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  {[
                    { label: "Type", key: "endpointType", val: endpointType, set: setEndpointType, opts: ["chat","api","webhook","stream"] },
                    { label: "Auth", key: "authMode", val: authMode, set: setAuthMode, opts: ["api_key","public","workspace","private"] },
                  ].map(({ label, key, val, set, opts }) => (
                    <div key={key}>
                      <label className="text-xs text-slate-400 mb-1 block">{label}</label>
                      <select value={val} onChange={e => set(e.target.value)}
                        className="w-full h-8 bg-slate-800 border border-slate-700 rounded text-slate-200 text-xs px-2">
                        {opts.map(o => <option key={o} value={o}>{o}</option>)}
                      </select>
                    </div>
                  ))}
                </div>
                <div className="flex gap-3">
                  <Button variant="outline" onClick={() => setOpen(false)}
                    className="flex-1 border-slate-600 text-slate-300">Cancel</Button>
                  <Button onClick={create} disabled={loading}
                    className="flex-1 bg-violet-600 hover:bg-violet-700">
                    {loading ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : null}Create
                  </Button>
                </div>
              </>
            ) : (
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-green-400">
                  <CheckCircle2 className="h-4 w-4" />Endpoint ready
                </div>
                <div className="bg-slate-800 rounded p-3 space-y-2">
                  <p className="text-xs text-slate-500">Public URL</p>
                  <p className="text-sm font-mono text-green-400 break-all">{created.full_url}</p>
                </div>
                {created.api_key && (
                  <div className="bg-amber-500/10 border border-amber-500/20 rounded p-3 space-y-1">
                    <p className="text-xs text-amber-400">API Key — save this now, shown only once</p>
                    <code className="text-xs font-mono text-amber-300 break-all">{created.api_key}</code>
                  </div>
                )}
                <Button onClick={() => { setOpen(false); setCreated(null); }}
                  className="w-full bg-violet-600 hover:bg-violet-700">Done</Button>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}

export default function EndpointsPage() {
  const [endpoints, setEndpoints] = useState<Endpoint[]>([]);
  const [selected, setSelected] = useState<EndpointDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [testMsg, setTestMsg] = useState("Hello, what can you do?");
  const [testResult, setTestResult] = useState<string | null>(null);
  const [testLoading, setTestLoading] = useState(false);
  const [showKey, setShowKey] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/endpoints?limit=20");
      setEndpoints(res.data || []);
    } finally { setLoading(false); }
  };

  const loadDetail = async (id: string) => {
    try {
      const res = await apiClient.get(`/endpoints/${id}`);
      setSelected(res.data);
    } catch { toast.error("Failed to load"); }
  };

  const testEndpoint = async () => {
    if (!selected) return;
    setTestLoading(true);
    setTestResult(null);
    try {
      const res = await apiClient.post(`/endpoints/${selected.slug}/chat`,
        { message: testMsg }, { headers: {} });
      setTestResult(res.data.response || JSON.stringify(res.data));
    } catch (err: unknown) {
      setTestResult(`Error: ${err instanceof Error ? err.message : "failed"}`);
    } finally { setTestLoading(false); }
  };

  const generateKey = async () => {
    if (!selected) return;
    try {
      const res = await apiClient.post(`/endpoints/${selected.id}/apikey`, { key_name: "new-key" });
      toast.success(`New key: ${res.data.api_key?.slice(0, 20)}...`);
      loadDetail(selected.id);
    } catch { toast.error("Failed"); }
  };

  const copyUrl = (url: string) => {
    navigator.clipboard.writeText(url);
    toast.success("URL copied!");
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-green-600 to-emerald-600 flex items-center justify-center">
              <Globe className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Public Agent Endpoints</h1>
              <p className="text-xs text-slate-500">Deploy Agent → Get URL → Use Anywhere</p>
            </div>
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="ghost" onClick={load} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
            <CreateEndpointModal onCreated={load} />
          </div>
        </div>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Left: endpoint list */}
        <div className="w-[360px] shrink-0 border-r border-slate-800 overflow-y-auto p-3 space-y-2">
          {endpoints.length === 0 && !loading && (
            <div className="text-center py-10">
              <Globe className="h-8 w-8 text-slate-700 mx-auto mb-2" />
              <p className="text-sm text-slate-500">No endpoints yet</p>
              <p className="text-xs text-slate-600 mt-1">Create an endpoint to get a public URL</p>
            </div>
          )}
          {endpoints.map(ep => {
            const authStyle = AUTH_STYLES[ep.auth_mode] ?? AUTH_STYLES["api_key"]!;
            const TypeIcon = TYPE_ICONS[ep.type] ?? Globe;
            return (
              <div key={ep.id} onClick={() => loadDetail(ep.id)}
                className={cn("rounded-xl border p-4 cursor-pointer transition-all",
                  selected?.id === ep.id ? "border-violet-500/50 bg-violet-500/5" :
                  "border-slate-700/50 bg-slate-900/80 hover:border-slate-600")}>
                <div className="flex items-start justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <TypeIcon className="h-4 w-4 text-green-400 shrink-0" />
                    <div>
                      <p className="text-sm font-medium text-slate-200">{ep.endpoint_name}</p>
                      <p className="text-[10px] font-mono text-green-400 truncate max-w-[200px]">
                        {ep.full_url.replace("https://agent.aura.ai/", "→ ")}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-col gap-1 items-end shrink-0">
                    <Badge className={cn("text-[9px] border", authStyle.badge)}>{ep.auth_mode}</Badge>
                    <Badge className={cn("text-[9px] border",
                      ep.status === "active" ? "bg-green-500/20 text-green-400 border-green-500/30" :
                      "bg-slate-700 text-slate-400 border-slate-600")}>
                      {ep.status}
                    </Badge>
                  </div>
                </div>
                <div className="flex gap-3 text-[10px] text-slate-600">
                  <span>{ep.request_count} reqs</span>
                  <span>{ep.total_tokens.toLocaleString()} tokens</span>
                  {ep.avg_latency_ms && <span>{ep.avg_latency_ms.toFixed(0)}ms avg</span>}
                  {ep.error_count > 0 && <span className="text-red-400">{ep.error_count} errors</span>}
                </div>
              </div>
            );
          })}
        </div>

        {/* Right: detail */}
        <div className="flex-1 overflow-y-auto">
          {selected ? (
            <div className="p-6 space-y-5">
              {/* URL card */}
              <div className="rounded-xl border border-green-500/20 bg-green-500/5 p-4">
                <p className="text-xs text-slate-400 mb-1">Public URL</p>
                <div className="flex items-center gap-2">
                  <code className="text-sm font-mono text-green-400 flex-1 break-all">{selected.full_url}</code>
                  <Button size="sm" variant="ghost" onClick={() => copyUrl(selected.full_url)}
                    className="h-7 w-7 p-0 shrink-0 text-slate-400 hover:text-green-400">
                    <Copy className="h-3.5 w-3.5" />
                  </Button>
                  <Button size="sm" variant="ghost" className="h-7 w-7 p-0 shrink-0 text-slate-400">
                    <ExternalLink className="h-3.5 w-3.5" />
                  </Button>
                </div>
                <div className="flex gap-2 mt-2 text-xs">
                  <span className="text-slate-500">Type: <span className="text-slate-300">{selected.type}</span></span>
                  <span className="text-slate-500">Auth: <span className="text-slate-300">{selected.auth_mode}</span></span>
                  <span className="text-slate-500">Rate: <span className="text-slate-300">{selected.rate_limit_per_hour}/hr</span></span>
                </div>
              </div>

              {/* Stats */}
              <div className="grid grid-cols-4 gap-3">
                {[
                  { label: "Requests", value: selected.request_count, color: "text-blue-400" },
                  { label: "Tokens", value: selected.total_tokens.toLocaleString(), color: "text-amber-400" },
                  { label: "Errors", value: selected.error_count, color: selected.error_count > 0 ? "text-red-400" : "text-green-400" },
                  { label: "Avg Latency", value: selected.avg_latency_ms ? `${selected.avg_latency_ms.toFixed(0)}ms` : "—", color: "text-violet-400" },
                ].map(({ label, value, color }) => (
                  <div key={label} className="bg-slate-800 rounded-lg p-3 text-center">
                    <p className={cn("text-xl font-bold", color)}>{value}</p>
                    <p className="text-[10px] text-slate-500">{label}</p>
                  </div>
                ))}
              </div>

              {/* API keys */}
              {selected.api_keys.length > 0 && (
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <p className="text-xs font-medium text-slate-300">API Keys</p>
                    <Button size="sm" variant="ghost" onClick={generateKey} className="h-7 text-xs text-violet-400">
                      <Plus className="h-3 w-3 mr-1" />New Key
                    </Button>
                  </div>
                  {selected.api_keys.map(k => (
                    <div key={k.id} className="flex items-center gap-3 bg-slate-800 rounded-lg px-3 py-2 mb-1.5 text-xs">
                      <Key className="h-3.5 w-3.5 text-violet-400 shrink-0" />
                      <span className="text-slate-300">{k.name}</span>
                      <code className="font-mono text-slate-500 text-[10px]">{k.prefix}...</code>
                      <span className="text-slate-600 ml-auto">{k.use_count} uses</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Live test */}
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-3">
                <p className="text-xs font-medium text-slate-300">Test Endpoint</p>
                <div className="flex gap-2">
                  <Input value={testMsg} onChange={e => setTestMsg(e.target.value)}
                    placeholder="Send a test message..."
                    className="bg-slate-800 border-slate-700 text-slate-200 text-sm"
                    onKeyDown={e => e.key === "Enter" && testEndpoint()} />
                  <Button onClick={testEndpoint} disabled={testLoading}
                    className="bg-green-600 hover:bg-green-700 shrink-0">
                    {testLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Zap className="h-4 w-4" />}
                  </Button>
                </div>
                {testResult && (
                  <div className="bg-slate-800 rounded p-3 text-xs text-slate-300 break-words max-h-32 overflow-y-auto">
                    {testResult}
                  </div>
                )}
                <p className="text-[10px] text-slate-600">
                  Note: Auth bypass for same-account test. Public access requires x-aura-key header.
                </p>
              </div>

              {/* Recent requests */}
              {selected.recent_requests.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-slate-300 mb-2">Recent Requests</p>
                  {selected.recent_requests.map((r, i) => (
                    <div key={i} className="flex items-center gap-3 text-xs bg-slate-800 rounded px-3 py-2 mb-1">
                      <Badge className={cn("text-[9px] border shrink-0 w-12 justify-center",
                        r.status >= 200 && r.status < 300 ? "bg-green-500/20 text-green-400 border-green-500/30" :
                        "bg-red-500/20 text-red-400 border-red-500/30")}>
                        {r.status}
                      </Badge>
                      <span className="text-slate-500">{r.method}</span>
                      <span className="text-slate-400 flex-1">{r.id}</span>
                      {r.latency && <span className="text-slate-600">{r.latency.toFixed(0)}ms</span>}
                      <span className="text-slate-700 text-[10px]">{new Date(r.at).toLocaleTimeString()}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center justify-center h-full text-center">
              <div>
                <Globe className="h-10 w-10 text-slate-700 mx-auto mb-3" />
                <p className="text-sm text-slate-500">Select an endpoint to manage it</p>
                <p className="text-xs text-slate-600 mt-1">Test · Generate Keys · View Traffic</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
