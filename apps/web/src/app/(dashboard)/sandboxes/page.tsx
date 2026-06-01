"use client";

import { useState, useEffect } from "react";
import {
  Shield, ShieldCheck, ShieldAlert, ShieldX,
  HardDrive, Brain, Wrench, Key, Network,
  Activity, Loader2, RefreshCw, Pause, Play,
  Trash2, CheckCircle2, XCircle, AlertTriangle,
  RotateCw, ChevronDown, ChevronUp,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface SandboxItem {
  id: string; sandbox_name: string; deployment_id: string;
  sandbox_type: string; sandbox_profile: string; status: string;
  network_policy: string; sandbox_address?: string;
  risk_score: number; risk_level: string; violations: number;
  cpu_pct?: number; memory_mb?: number; last_heartbeat?: string; created_at: string;
}

interface SandboxDetail extends SandboxItem {
  mounts: { type: string; target: string; source: string; writable: boolean }[];
  recent_events: { type: string; severity: string; description: string; blocked: boolean; at: string }[];
  vfs_structure: string[];
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const STATUS_STYLES: Record<string, { icon: React.ElementType; color: string; bg: string }> = {
  ready:    { icon: ShieldCheck, color: "text-green-400",  bg: "bg-green-500/10" },
  running:  { icon: ShieldCheck, color: "text-blue-400",   bg: "bg-blue-500/10" },
  creating: { icon: Shield,      color: "text-amber-400",  bg: "bg-amber-500/10" },
  paused:   { icon: Pause,       color: "text-slate-400",  bg: "bg-slate-800" },
  destroyed:{ icon: ShieldX,     color: "text-slate-500",  bg: "bg-slate-900" },
  failed:   { icon: ShieldAlert, color: "text-red-400",    bg: "bg-red-500/10" },
};

const RISK_STYLES: Record<string, { badge: string }> = {
  low:      { badge: "bg-green-500/20 text-green-400 border-green-500/30" },
  medium:   { badge: "bg-amber-500/20 text-amber-400 border-amber-500/30" },
  high:     { badge: "bg-red-500/20 text-red-400 border-red-500/30" },
  critical: { badge: "bg-red-700/30 text-red-300 border-red-700/40" },
};

const MOUNT_ICONS: Record<string, React.ElementType> = {
  memory: Brain, tool: Wrench, filesystem: HardDrive, secret: Key, default: HardDrive,
};

// ─── Path/Network checker ─────────────────────────────────────────────────────

function SecurityChecker({ sandboxId, profile }: { sandboxId: string; profile: string }) {
  const [pathTest, setPathTest] = useState("../../etc/passwd");
  const [netTest, setNetTest] = useState("http://169.254.169.254/metadata");
  const [pathResult, setPathResult] = useState<{ allowed: boolean; reason: string } | null>(null);
  const [netResult, setNetResult] = useState<{ allowed: boolean; is_ssrf_attempt?: boolean; policy?: string } | null>(null);

  const checkPath = async () => {
    try {
      const res = await apiClient.post(`/hosted/sandboxes/${sandboxId}/check-path`,
        { path: pathTest, operation: "read" });
      setPathResult(res.data);
    } catch { /* silent */ }
  };

  const checkNet = async () => {
    try {
      const res = await apiClient.post(`/hosted/sandboxes/${sandboxId}/check-net`,
        { target_url: netTest });
      setNetResult(res.data);
    } catch { /* silent */ }
  };

  return (
    <div className="space-y-3">
      <p className="text-xs font-medium text-slate-300">Security Checker</p>
      <div className="space-y-2">
        <div className="flex gap-2">
          <Input value={pathTest} onChange={e => setPathTest(e.target.value)}
            placeholder="Path to test" className="bg-slate-800 border-slate-700 text-slate-200 text-xs h-7 font-mono" />
          <Button size="sm" onClick={checkPath} className="h-7 text-xs shrink-0 bg-slate-700 hover:bg-slate-600">
            Test Path
          </Button>
        </div>
        {pathResult && (
          <div className={cn("flex items-center gap-2 text-xs px-2 py-1.5 rounded",
            pathResult.allowed ? "bg-green-500/10 text-green-400" : "bg-red-500/10 text-red-400")}>
            {pathResult.allowed ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
            {pathResult.reason?.slice(0, 60)}
          </div>
        )}
        <div className="flex gap-2">
          <Input value={netTest} onChange={e => setNetTest(e.target.value)}
            placeholder="URL to test" className="bg-slate-800 border-slate-700 text-slate-200 text-xs h-7 font-mono" />
          <Button size="sm" onClick={checkNet} className="h-7 text-xs shrink-0 bg-slate-700 hover:bg-slate-600">
            Test Network
          </Button>
        </div>
        {netResult && (
          <div className={cn("flex items-center gap-2 text-xs px-2 py-1.5 rounded",
            netResult.allowed ? "bg-green-500/10 text-green-400" :
            netResult.is_ssrf_attempt ? "bg-red-700/20 text-red-300" : "bg-amber-500/10 text-amber-400")}>
            {netResult.allowed ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
            {netResult.is_ssrf_attempt ? "⚠ SSRF attempt blocked" : netResult.allowed ? "Allowed" : "Blocked"}
            {netResult.policy && <span className="text-slate-500 ml-auto">{netResult.policy}</span>}
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function SandboxesPage() {
  const [sandboxes, setSandboxes] = useState<SandboxItem[]>([]);
  const [selected, setSelected] = useState<SandboxDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [showVfs, setShowVfs] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/hosted/sandboxes?limit=30");
      setSandboxes(res.data || []);
    } finally { setLoading(false); }
  };

  const loadDetail = async (id: string) => {
    try {
      const res = await apiClient.get(`/hosted/sandboxes/${id}`);
      setSelected(res.data);
    } catch { toast.error("Failed to load"); }
  };

  const action = async (id: string, type: string) => {
    try {
      if (type === "destroy") {
        await apiClient.delete(`/hosted/sandboxes/${id}`);
        toast.success("Sandbox destroyed");
        setSelected(null);
      } else {
        await apiClient.post(`/hosted/sandboxes/${id}/${type}`);
        toast.success(`${type} successful`);
        loadDetail(id);
      }
      load();
    } catch (err: unknown) { toast.error(err instanceof Error ? err.message : "Failed"); }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-red-600 to-rose-600 flex items-center justify-center">
              <Shield className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Sandbox Runtime</h1>
              <p className="text-xs text-slate-500">Isolated execution · VFS · Memory · Tools · Network policy</p>
            </div>
          </div>
          <Button size="sm" variant="ghost" onClick={load} disabled={loading} className="h-8 text-slate-400">
            <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
          </Button>
        </div>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Left: list */}
        <div className="w-[320px] shrink-0 border-r border-slate-800 overflow-y-auto p-3 space-y-2">
          {sandboxes.length === 0 && !loading && (
            <div className="text-center py-10">
              <Shield className="h-8 w-8 text-slate-700 mx-auto mb-2" />
              <p className="text-sm text-slate-500">No sandboxes yet</p>
              <p className="text-xs text-slate-600 mt-1">Deploy an agent to create a sandbox</p>
            </div>
          )}
          {sandboxes.map(sbx => {
            const s = STATUS_STYLES[sbx.status] ?? STATUS_STYLES["creating"]!;
            const StatusIcon = s.icon;
            const rStyle = RISK_STYLES[sbx.risk_level] ?? RISK_STYLES["low"]!;
            return (
              <div key={sbx.id} onClick={() => loadDetail(sbx.id)}
                className={cn("rounded-xl border p-4 cursor-pointer transition-all",
                  selected?.id === sbx.id ? "border-violet-500/50 bg-violet-500/5" :
                  "border-slate-700/50 bg-slate-900/80 hover:border-slate-600")}>
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <div className={cn("h-7 w-7 rounded-lg flex items-center justify-center shrink-0", s.bg)}>
                      <StatusIcon className={cn("h-3.5 w-3.5", s.color)} />
                    </div>
                    <div>
                      <p className="text-xs font-medium text-slate-200">{sbx.sandbox_name}</p>
                      <p className="text-[10px] text-slate-500">{sbx.sandbox_type} · {sbx.sandbox_profile}</p>
                    </div>
                  </div>
                  <Badge className={cn("text-[9px] border", rStyle.badge)}>{sbx.risk_level}</Badge>
                </div>
                <div className="flex items-center gap-3 text-[10px] text-slate-600">
                  <span className="flex items-center gap-1">
                    <Network className="h-3 w-3" />{sbx.network_policy}
                  </span>
                  {sbx.violations > 0 && (
                    <span className="text-red-400">{sbx.violations} violations</span>
                  )}
                  <span className="ml-auto">{sbx.status}</span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Right: detail */}
        <div className="flex-1 overflow-y-auto">
          {selected ? (
            <div className="p-5 space-y-5">
              {/* Header */}
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-base font-bold text-slate-100">{selected.sandbox_name}</h2>
                  <p className="text-xs text-slate-500 font-mono mt-0.5">{selected.sandbox_address}</p>
                </div>
                <div className="flex gap-2">
                  {selected.status === "running" && (
                    <Button size="sm" variant="outline" onClick={() => action(selected.id, "pause")}
                      className="border-slate-600 text-slate-300 text-xs h-7">
                      <Pause className="h-3.5 w-3.5 mr-1" />Pause
                    </Button>
                  )}
                  {selected.status === "paused" && (
                    <Button size="sm" variant="outline" onClick={() => action(selected.id, "resume")}
                      className="border-slate-600 text-slate-300 text-xs h-7">
                      <Play className="h-3.5 w-3.5 mr-1" />Resume
                    </Button>
                  )}
                  <Button size="sm" variant="outline" onClick={() => action(selected.id, "restart")}
                    className="border-slate-600 text-slate-300 text-xs h-7">
                    <RotateCw className="h-3.5 w-3.5 mr-1" />Restart
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => action(selected.id, "destroy")}
                    className="text-red-400 hover:text-red-300 text-xs h-7">
                    <Trash2 className="h-3.5 w-3.5 mr-1" />Destroy
                  </Button>
                </div>
              </div>

              {/* Stats */}
              <div className="grid grid-cols-4 gap-3">
                {[
                  { icon: Shield, label: "Risk", value: selected.risk_level, color: selected.risk_level === "low" ? "text-green-400" : "text-amber-400" },
                  { icon: AlertTriangle, label: "Violations", value: selected.violations.toString(), color: selected.violations > 0 ? "text-red-400" : "text-green-400" },
                  { icon: Network, label: "Network", value: selected.network_policy, color: "text-slate-300" },
                  { icon: Activity, label: "Status", value: selected.status, color: selected.status === "running" || selected.status === "ready" ? "text-green-400" : "text-slate-400" },
                ].map(({ icon: Icon, label, value, color }) => (
                  <div key={label} className="rounded-lg bg-slate-800 p-3">
                    <Icon className={cn("h-4 w-4 mb-1", color)} />
                    <p className={cn("text-sm font-bold", color)}>{value}</p>
                    <p className="text-[10px] text-slate-500">{label}</p>
                  </div>
                ))}
              </div>

              {/* VFS Structure */}
              <div>
                <button onClick={() => setShowVfs(!showVfs)}
                  className="flex items-center gap-2 text-xs font-medium text-slate-300 mb-2 hover:text-slate-100">
                  <HardDrive className="h-3.5 w-3.5 text-slate-400" />
                  Virtual Filesystem
                  {showVfs ? <ChevronUp className="h-3 w-3 text-slate-500" /> : <ChevronDown className="h-3 w-3 text-slate-500" />}
                </button>
                {showVfs && (
                  <div className="grid grid-cols-3 gap-1.5">
                    {(selected.vfs_structure || []).map(path => (
                      <div key={path} className="bg-slate-800 rounded px-2 py-1.5 text-[10px] font-mono text-slate-400">
                        {path}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Mounts */}
              {selected.mounts.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-slate-300 mb-2">Active Mounts ({selected.mounts.length})</p>
                  <div className="space-y-1.5">
                    {selected.mounts.map((m, i) => {
                      const Icon = MOUNT_ICONS[m.type] ?? MOUNT_ICONS["default"]!;
                      return (
                        <div key={i} className="flex items-center gap-3 bg-slate-800 rounded px-3 py-2 text-xs">
                          <Icon className="h-3.5 w-3.5 text-slate-500 shrink-0" />
                          <span className="text-slate-400 w-16 shrink-0">{m.type}</span>
                          <span className="text-slate-300 font-mono flex-1 truncate">{m.target}</span>
                          <span className="text-slate-600 shrink-0">{m.source}</span>
                          <Badge className={cn("text-[9px] border shrink-0",
                            m.writable ? "bg-amber-500/20 text-amber-400 border-amber-500/30" :
                            "bg-slate-700 text-slate-500 border-slate-600")}>
                            {m.writable ? "rw" : "ro"}
                          </Badge>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Security checker */}
              <SecurityChecker sandboxId={selected.id} profile={selected.sandbox_profile} />

              {/* Events */}
              {selected.recent_events.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-slate-300 mb-2">Security Events</p>
                  <div className="space-y-1">
                    {selected.recent_events.map((e, i) => (
                      <div key={i} className={cn("flex items-start gap-2 text-xs rounded px-2 py-1.5",
                        e.blocked ? "bg-red-500/10 text-red-400" :
                        e.severity === "warning" ? "bg-amber-500/10 text-amber-400" :
                        "bg-slate-800 text-slate-400")}>
                        {e.blocked ? <XCircle className="h-3 w-3 mt-0.5 shrink-0" /> :
                          <CheckCircle2 className="h-3 w-3 mt-0.5 shrink-0" />}
                        <span className="flex-1">{e.type.replace(/_/g, " ")}</span>
                        {e.description && <span className="text-slate-600 text-[9px] truncate max-w-[200px]">{e.description}</span>}
                        <span className="text-slate-700 shrink-0 text-[9px]">
                          {new Date(e.at).toLocaleTimeString()}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center justify-center h-full text-center">
              <div>
                <Shield className="h-10 w-10 text-slate-700 mx-auto mb-3" />
                <p className="text-sm text-slate-500">Select a sandbox to inspect it</p>
                <p className="text-xs text-slate-600 mt-1">VFS paths · Mounts · Security events</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
