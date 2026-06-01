"use client";

import { useState, useEffect, useRef } from "react";
import {
  Terminal, Cpu, Zap, Database, Network, Activity,
  Layers, GitBranch, Package, Settings, Search,
  ChevronRight, Loader2, CheckCircle2, XCircle,
  AlertTriangle, Clock, DollarSign, Brain, Users,
  Box, HardDrive, BarChart3, ArrowRight, Code2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface OSMetrics {
  namespace: string;
  uptime_seconds: number;
  tasks_by_status?: Record<string, number> | null;
  resources_by_kind?: Record<string, number> | null;
  total_tokens?: number;
  total_cost_usd?: number;
  avg_task_latency_ms?: number;
  error_rate_pct?: number;
}

interface OSResource {
  id: string;
  kind: string;
  name: string;
  namespace: string;
  status: string;
  labels: Record<string, string>;
  created_at: string;
}

interface OSEvent {
  id: string;
  event_type: string;
  source_kind: string;
  source_name?: string;
  severity: string;
  created_at: string;
  payload?: Record<string, unknown>;
}

interface OrchestrationResult {
  correlation_id: string;
  summary: string;
  resources_created: { kind: string; name: string; id: string; endpoint?: string }[];
  deployment_endpoint: string;
  monitoring_url: string;
  governance_applied: boolean;
  total_ms: number;
  event_count: number;
}

interface ShellResult {
  intent: string;
  explanation: string;
  actions: { action: string; params: Record<string, unknown> }[];
  estimated_resources: string[];
  confidence: number;
}

// ─── Constants ────────────────────────────────────────────────────────────────

const KIND_ICONS: Record<string, React.ElementType> = {
  agent: Brain, workflow: GitBranch, deployment: Package,
  memory: Database, tool: Settings, swarm: Users,
  knowledge: HardDrive, task: Zap, process: Cpu,
  runtime: Box, event: Activity, default: Layers,
};

const KIND_COLORS: Record<string, string> = {
  agent:      "text-violet-400 bg-violet-500/10",
  workflow:   "text-blue-400 bg-blue-500/10",
  deployment: "text-green-400 bg-green-500/10",
  memory:     "text-amber-400 bg-amber-500/10",
  swarm:      "text-pink-400 bg-pink-500/10",
  tool:       "text-cyan-400 bg-cyan-500/10",
  task:       "text-indigo-400 bg-indigo-500/10",
  default:    "text-slate-400 bg-slate-800",
};

const STATUS_COLORS: Record<string, string> = {
  active:     "text-green-400",
  running:    "text-blue-400",
  pending:    "text-amber-400",
  failed:     "text-red-400",
  terminated: "text-slate-500",
  deploying:  "text-violet-400",
  default:    "text-slate-400",
};

const SEV_STYLES: Record<string, { dot: string; text: string }> = {
  info:     { dot: "bg-blue-400",   text: "text-blue-400" },
  warning:  { dot: "bg-amber-400",  text: "text-amber-400" },
  error:    { dot: "bg-red-400",    text: "text-red-400" },
  critical: { dot: "bg-red-600",    text: "text-red-500" },
  debug:    { dot: "bg-slate-600",  text: "text-slate-500" },
};

// ─── Sub-components ───────────────────────────────────────────────────────────

function MetricCard({
  icon: Icon, label, value, sub, color = "text-violet-400",
}: {
  icon: React.ElementType; label: string; value: string | number;
  sub?: string; color?: string;
}) {
  return (
    <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
      <Icon className={cn("h-5 w-5 mb-2", color)} />
      <p className={cn("text-2xl font-bold", color)}>{value}</p>
      <p className="text-xs text-slate-400 mt-0.5">{label}</p>
      {sub && <p className="text-[10px] text-slate-600 mt-0.5">{sub}</p>}
    </div>
  );
}

function ResourceRow({ r }: { r: OSResource }) {
  const Icon = (KIND_ICONS[r.kind] ?? KIND_ICONS["default"]) as React.ElementType;
  const kindStyle = KIND_COLORS[r.kind] ?? KIND_COLORS["default"];
  const statusColor = STATUS_COLORS[r.status] ?? STATUS_COLORS["default"];
  return (
    <div className="flex items-center gap-3 px-4 py-2.5 hover:bg-slate-800/40 transition-colors border-b border-slate-800/50 last:border-0">
      <div className={cn("h-7 w-7 rounded-lg flex items-center justify-center shrink-0", kindStyle)}>
        <Icon className="h-3.5 w-3.5" />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-xs font-medium text-slate-200 truncate">{r.name}</p>
        <p className="text-[10px] text-slate-600">{r.namespace} · {r.kind}</p>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        <span className={cn("text-[10px] font-medium", statusColor)}>{r.status}</span>
        <span className="text-[10px] text-slate-600">{new Date(r.created_at).toLocaleTimeString()}</span>
      </div>
    </div>
  );
}

function EventRow({ e }: { e: OSEvent }) {
  const sev = SEV_STYLES[e.severity] ?? SEV_STYLES["info"]!;
  return (
    <div className="flex items-start gap-3 px-4 py-2 border-b border-slate-800/40 last:border-0">
      <div className={cn("h-1.5 w-1.5 rounded-full mt-1.5 shrink-0", sev.dot)} />
      <div className="flex-1 min-w-0">
        <p className={cn("text-[11px] font-mono", sev.text)}>{e.event_type}</p>
        <p className="text-[10px] text-slate-600">{e.source_kind}/{e.source_name || "unknown"}</p>
      </div>
      <span className="text-[10px] text-slate-600 shrink-0">
        {new Date(e.created_at).toLocaleTimeString()}
      </span>
    </div>
  );
}

// ─── OS Shell Panel ───────────────────────────────────────────────────────────

function OSShellPanel() {
  const [input, setInput] = useState("");
  const [history, setHistory] = useState<{ cmd: string; result: ShellResult | string }[]>([]);
  const [loading, setLoading] = useState(false);
  const [orchestrating, setOrchestrating] = useState(false);
  const [orchResult, setOrchResult] = useState<OrchestrationResult | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const runShell = async () => {
    if (!input.trim()) return;
    const cmd = input.trim();
    setInput("");
    setLoading(true);
    try {
      const res = await apiClient.post("/os/shell", { input: cmd });
      setHistory(prev => [...prev, { cmd, result: res.data }]);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Shell error";
      setHistory(prev => [...prev, { cmd, result: msg }]);
    } finally {
      setLoading(false);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  };

  const orchestrate = async () => {
    if (!input.trim()) { toast.error("Describe what you want to build"); return; }
    const intent = input.trim();
    setInput("");
    setOrchestrating(true);
    setOrchResult(null);
    try {
      const res = await apiClient.post("/os/orchestrate", { intent, namespace: "default" });
      setOrchResult(res.data);
      toast.success(`Aura OS created ${res.data.resources_created.length} resources`);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Orchestration failed");
    } finally {
      setOrchestrating(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-[#0a0c14]">
      {/* Terminal history */}
      <div className="flex-1 overflow-y-auto p-4 font-mono text-sm space-y-3">
        {history.length === 0 && (
          <div className="text-slate-600 space-y-1">
            <p className="text-green-400 text-base">Aura OS Shell v1.0</p>
            <p>Type a command or natural language instruction:</p>
            <p className="text-slate-700">  aura agent create trading-bot --framework langgraph</p>
            <p className="text-slate-700">  aura swarm create --goal "build crypto hedge fund"</p>
            <p className="text-slate-700">  Build me a doctor appointment company</p>
            <p className="mt-4 text-violet-400">Or use the Orchestrate button to build everything automatically.</p>
          </div>
        )}
        {history.map((h, i) => (
          <div key={i} className="space-y-2">
            <div className="flex items-center gap-2">
              <span className="text-green-400">aura@os:~$</span>
              <span className="text-slate-200">{h.cmd}</span>
            </div>
            {typeof h.result === "string" ? (
              <p className="text-red-400 pl-4">{h.result}</p>
            ) : (
              <div className="pl-4 space-y-1">
                <p className="text-violet-400">→ {h.result.intent}</p>
                <p className="text-slate-400 text-xs">{h.result.explanation}</p>
                <div className="flex gap-2 mt-1">
                  {h.result.actions.map(a => (
                    <Badge key={a.action} variant="outline" className="text-[10px] border-slate-700 text-slate-500 font-mono">
                      {a.action}
                    </Badge>
                  ))}
                </div>
                <p className="text-[10px] text-slate-600">Confidence: {(h.result.confidence * 100).toFixed(0)}%</p>
              </div>
            )}
          </div>
        ))}
        {(loading || orchestrating) && (
          <div className="flex items-center gap-2 text-violet-400">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            <span>{orchestrating ? "Orchestrating full lifecycle..." : "Processing..."}</span>
          </div>
        )}
      </div>

      {/* Orchestration result */}
      {orchResult && (
        <div className="border-t border-slate-800 p-4 space-y-3 bg-slate-900/60">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-green-400" />
            <span className="text-sm font-medium text-green-400">Orchestration Complete</span>
            <span className="text-xs text-slate-600 ml-auto">{orchResult.total_ms.toFixed(0)}ms</span>
          </div>
          <p className="text-xs text-slate-400">{orchResult.summary}</p>
          <div className="grid grid-cols-2 gap-2">
            {orchResult.resources_created.slice(0, 6).map((r, i) => {
              const Icon = (KIND_ICONS[r.kind] ?? KIND_ICONS["default"]) as React.ElementType;
              const style = KIND_COLORS[r.kind] ?? KIND_COLORS["default"];
              return (
                <div key={i} className="flex items-center gap-2 bg-slate-800 rounded px-2 py-1.5">
                  <div className={cn("h-5 w-5 rounded flex items-center justify-center shrink-0", style)}>
                    <Icon className="h-3 w-3" />
                  </div>
                  <span className="text-[10px] text-slate-300 truncate">{r.name}</span>
                </div>
              );
            })}
          </div>
          <div className="flex gap-3 text-[10px] text-slate-500">
            <span>Endpoint: <span className="text-slate-300 font-mono">{orchResult.deployment_endpoint.slice(0, 40)}...</span></span>
          </div>
        </div>
      )}

      {/* Input */}
      <div className="border-t border-slate-800 p-3 flex gap-2">
        <span className="text-green-400 font-mono text-sm flex items-center shrink-0">aura@os:~$</span>
        <Input
          ref={inputRef}
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === "Enter" && !e.shiftKey && runShell()}
          placeholder="Command or natural language..."
          className="bg-transparent border-0 text-slate-100 font-mono text-sm placeholder:text-slate-700 focus-visible:ring-0 px-1"
        />
        <Button size="sm" variant="ghost" onClick={runShell} disabled={loading}
          className="text-slate-400 hover:text-slate-200 shrink-0 h-7 px-2">
          <ArrowRight className="h-4 w-4" />
        </Button>
        <Button size="sm" onClick={orchestrate} disabled={orchestrating}
          className="bg-violet-600 hover:bg-violet-700 shrink-0 h-7 px-3 text-xs">
          {orchestrating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Orchestrate"}
        </Button>
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const TABS = [
  { id: "shell",     label: "OS Shell",   icon: Terminal },
  { id: "resources", label: "Resources",  icon: Layers },
  { id: "processes", label: "Processes",  icon: Cpu },
  { id: "events",    label: "Events",     icon: Activity },
  { id: "vfs",       label: "Filesystem", icon: HardDrive },
] as const;

export default function AuraOSPage() {
  const [tab, setTab] = useState<typeof TABS[number]["id"]>("shell");
  const [metrics, setMetrics] = useState<OSMetrics | null>(null);
  const [resources, setResources] = useState<OSResource[]>([]);
  const [events, setEvents] = useState<OSEvent[]>([]);
  const [processes, setProcesses] = useState<unknown[]>([]);
  const [vfsPath, setVfsPath] = useState("/");
  const [vfsResult, setVfsResult] = useState<{ mounts?: string[]; kind?: string; description?: string } | null>(null);
  const [loading, setLoading] = useState(false);
  const [kindFilter, setKindFilter] = useState("");

  const loadMetrics = async () => {
    try {
      const res = await apiClient.get("/os/metrics");
      setMetrics(res.data);
    } catch { /* silent */ }
  };

  const loadResources = async () => {
    try {
      const params = kindFilter ? `?kind=${kindFilter}` : "";
      const res = await apiClient.get(`/os/resources${params}`);
      setResources(res.data);
    } catch { setResources([]); }
  };

  const loadEvents = async () => {
    try {
      const res = await apiClient.get("/os/events?limit=50");
      setEvents(res.data);
    } catch { setEvents([]); }
  };

  const loadProcesses = async () => {
    try {
      const res = await apiClient.get("/os/processes");
      setProcesses(res.data);
    } catch { setProcesses([]); }
  };

  const navigateVfs = async (path: string) => {
    setVfsPath(path);
    if (path === "/") {
      const res = await apiClient.get("/os/vfs");
      setVfsResult(res.data);
    } else {
      try {
        const res = await apiClient.get(`/os/vfs/${path.replace(/^\//, "")}`);
        setVfsResult(res.data);
      } catch { setVfsResult({ kind: "unknown" }); }
    }
  };

  useEffect(() => {
    loadMetrics();
    const interval = setInterval(loadMetrics, 15000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (tab === "resources") loadResources();
    if (tab === "events") loadEvents();
    if (tab === "processes") loadProcesses();
    if (tab === "vfs") navigateVfs("/");
  }, [tab, kindFilter]);

  const totalResources = metrics?.resources_by_kind
    ? Object.values(metrics.resources_by_kind).reduce((a, b) => a + b, 0)
    : 0;
  const totalTasks = metrics?.tasks_by_status
    ? Object.values(metrics.tasks_by_status).reduce((a, b) => a + b, 0)
    : 0;

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-green-600 to-emerald-600 flex items-center justify-center">
            <Terminal className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-slate-100">Aura OS</h1>
            <p className="text-xs text-slate-500">Agent Operating System — unified kernel for every resource</p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <div className="h-2 w-2 rounded-full bg-green-400 animate-pulse" />
            <span className="text-xs text-slate-400 font-mono">
              {metrics ? `uptime ${(metrics.uptime_seconds ?? 0).toFixed(0)}s` : "loading..."}
            </span>
          </div>
        </div>
      </div>

      {/* Metrics bar */}
      {metrics && (
        <div className="border-b border-slate-800 px-6 py-3 grid grid-cols-6 gap-4">
          {[
            { icon: Layers, label: "Resources", value: totalResources, color: "text-violet-400" },
            { icon: Zap, label: "Tasks", value: totalTasks, color: "text-blue-400" },
            { icon: Cpu, label: "Running", value: metrics.tasks_by_status?.["running"] ?? 0, color: "text-green-400" },
            { icon: AlertTriangle, label: "Failed", value: metrics.tasks_by_status?.["failed"] ?? 0, color: "text-red-400" },
            { icon: BarChart3, label: "Tokens", value: (metrics.total_tokens ?? 0).toLocaleString(), color: "text-amber-400" },
            { icon: DollarSign, label: "Cost", value: `$${(metrics.total_cost_usd ?? 0).toFixed(4)}`, color: "text-emerald-400" },
          ].map(({ icon: Icon, label, value, color }) => (
            <div key={label} className="flex items-center gap-2">
              <Icon className={cn("h-4 w-4 shrink-0", color)} />
              <div>
                <p className={cn("text-sm font-bold leading-none", color)}>{value}</p>
                <p className="text-[10px] text-slate-600 mt-0.5">{label}</p>
              </div>
            </div>
          ))}
        </div>
      )}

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

      {/* Content */}
      <div className="flex-1 overflow-hidden">

        {tab === "shell" && <OSShellPanel />}

        {tab === "resources" && (
          <div className="flex flex-col h-full">
            <div className="px-4 py-3 border-b border-slate-800 flex items-center gap-3">
              <select value={kindFilter} onChange={e => setKindFilter(e.target.value)}
                className="bg-slate-800 border border-slate-700 rounded-md text-slate-300 text-xs px-3 h-8">
                <option value="">All kinds</option>
                {["agent", "workflow", "deployment", "memory", "swarm", "task", "runtime"].map(k =>
                  <option key={k} value={k}>{k}</option>
                )}
              </select>
              <Button size="sm" variant="ghost" onClick={loadResources}
                className="h-8 text-xs text-slate-400 hover:text-slate-200">
                Refresh
              </Button>
              <span className="text-xs text-slate-600 ml-auto">{resources.length} resources</span>
            </div>
            <div className="flex-1 overflow-y-auto">
              {resources.length === 0 ? (
                <div className="flex items-center justify-center h-40">
                  <div className="text-center">
                    <Layers className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                    <p className="text-sm text-slate-500">No resources in namespace</p>
                    <p className="text-xs text-slate-600 mt-1">Use the OS Shell to create resources</p>
                  </div>
                </div>
              ) : resources.map(r => <ResourceRow key={r.id} r={r} />)}
            </div>
          </div>
        )}

        {tab === "processes" && (
          <div className="flex flex-col h-full">
            <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between">
              <span className="text-xs text-slate-400 font-mono">PID Table — agent processes</span>
              <Button size="sm" variant="ghost" onClick={loadProcesses}
                className="h-7 text-xs text-slate-400">Refresh</Button>
            </div>
            <div className="flex-1 overflow-y-auto">
              {processes.length === 0 ? (
                <div className="flex items-center justify-center h-40">
                  <div className="text-center">
                    <Cpu className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                    <p className="text-sm text-slate-500">No running processes</p>
                  </div>
                </div>
              ) : (
                <table className="w-full text-xs font-mono">
                  <thead className="border-b border-slate-800 sticky top-0 bg-[#0a0f1e]">
                    <tr>
                      {["PID", "State", "Agent", "Framework", "Tokens", "Tools", "Started"].map(h => (
                        <th key={h} className="text-left px-4 py-2 text-slate-500 font-medium">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(processes as Record<string, unknown>[]).map((p, i) => (
                      <tr key={i} className="border-b border-slate-800/40 hover:bg-slate-800/30">
                        <td className="px-4 py-2 text-green-400">{String(p["pid"] ?? "")}</td>
                        <td className="px-4 py-2">
                          <span className={cn(STATUS_COLORS[String(p["state"])] || "text-slate-400")}>
                            {String(p["state"] ?? "")}
                          </span>
                        </td>
                        <td className="px-4 py-2 text-slate-300">{String(p["agent"] ?? p["agent_name"] ?? "")}</td>
                        <td className="px-4 py-2 text-slate-500">{String(p["framework"] ?? "")}</td>
                        <td className="px-4 py-2 text-amber-400">{String(p["tokens"] ?? 0)}</td>
                        <td className="px-4 py-2 text-blue-400">{String(p["tools"] ?? p["tool_calls"] ?? 0)}</td>
                        <td className="px-4 py-2 text-slate-600">{String(p["started"] ?? "-")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        )}

        {tab === "events" && (
          <div className="flex flex-col h-full">
            <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between">
              <span className="text-xs text-slate-400">Global event log</span>
              <Button size="sm" variant="ghost" onClick={loadEvents}
                className="h-7 text-xs text-slate-400">Refresh</Button>
            </div>
            <div className="flex-1 overflow-y-auto">
              {events.length === 0 ? (
                <div className="flex items-center justify-center h-40">
                  <div className="text-center">
                    <Activity className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                    <p className="text-sm text-slate-500">No events yet</p>
                    <p className="text-xs text-slate-600">Events appear as resources are created and used</p>
                  </div>
                </div>
              ) : events.map(e => <EventRow key={e.id} e={e} />)}
            </div>
          </div>
        )}

        {tab === "vfs" && (
          <div className="flex flex-col h-full p-6 space-y-4">
            <div className="flex items-center gap-3">
              <HardDrive className="h-4 w-4 text-green-400" />
              <span className="text-sm font-medium text-slate-200">Virtual Filesystem</span>
              <div className="flex items-center gap-1 bg-slate-800 rounded px-2 py-1 ml-2">
                <span className="text-xs text-green-400 font-mono">{vfsPath}</span>
              </div>
              <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => navigateVfs("/")}>
                /
              </Button>
            </div>

            {vfsResult && (
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
                <p className="text-xs font-mono text-green-400">
                  {vfsPath === "/" ? "/ (root)" : vfsPath}
                </p>
                {vfsResult.mounts && (
                  <div className="grid grid-cols-3 gap-2">
                    {vfsResult.mounts.map(mount => {
                      const path = mount.split("/").filter(Boolean)[0] || "";
                      const Icon = (KIND_ICONS[path] ?? KIND_ICONS["default"]) as React.ElementType;
                      const style = KIND_COLORS[path] ?? KIND_COLORS["default"];
                      return (
                        <button key={mount} onClick={() => navigateVfs(mount.split("/*")[0] ?? "/")}
                          className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 rounded-lg px-3 py-2.5 text-left transition-colors">
                          <div className={cn("h-6 w-6 rounded flex items-center justify-center shrink-0", style)}>
                            <Icon className="h-3 w-3" />
                          </div>
                          <span className="text-xs font-mono text-slate-300">{mount.split("/*")[0]}</span>
                        </button>
                      );
                    })}
                  </div>
                )}
                {vfsResult.kind && vfsResult.kind !== "unknown" && (
                  <div className="space-y-2">
                    <p className="text-xs text-slate-400">
                      Kind: <span className="text-slate-200 font-medium">{vfsResult.kind}</span>
                    </p>
                    {vfsResult.description && (
                      <p className="text-xs text-slate-500">{vfsResult.description}</p>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* VFS legend */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
              <p className="text-xs font-medium text-slate-400 mb-3">Mount points</p>
              <div className="grid grid-cols-2 gap-2">
                {[
                  ["/agents", "All registered agents"],
                  ["/workflows", "Workflow definitions"],
                  ["/tasks", "Task queue and history"],
                  ["/memory", "Memory system mounts"],
                  ["/deployments", "Active deployments"],
                  ["/swarms", "Swarm instances"],
                  ["/knowledge", "Knowledge base"],
                  ["/processes", "Running processes"],
                ].map(([path, desc]) => (
                  <div key={path} className="flex gap-2 text-xs">
                    <span className="text-green-400 font-mono w-28 shrink-0">{path}</span>
                    <span className="text-slate-600">{desc}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
