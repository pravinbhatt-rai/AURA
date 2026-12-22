"use client";

import { useState, useEffect } from "react";
import {
  Wrench, Zap, CheckCircle2, XCircle, Shield, Search,
  BarChart3, RefreshCw, Loader2, Play, GitBranch,
  Activity, AlertTriangle, DollarSign, Clock,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

interface ToolInfo {
  name: string; display_name: string; category: string; risk_level: string;
  requires_secret: boolean; capabilities: string[];
  health_status: string; health_score: number;
  execution_count: number; success_rate: number;
}

interface Execution {
  id: string; execution_id: string; tool: string; capability: string;
  agent: string; status: string; permission: string;
  latency_ms: number; tokens: number; cost: number; at: string;
}

interface ToolMetric {
  tool_id: string; name: string; category: string; calls: number; success: number;
  failures: number; blocked: number; avg_latency_ms: number;
  total_tokens: number; total_cost: number; health: number;
}

const HEALTH_STYLES: Record<string, string> = {
  healthy:   "text-green-400", degraded: "text-amber-400",
  unhealthy: "text-red-400",   unknown: "text-slate-500",
};
const RISK_STYLES: Record<string, string> = {
  low:      "bg-green-500/20 text-green-400 border-green-500/30",
  medium:   "bg-amber-500/20 text-amber-400 border-amber-500/30",
  high:     "bg-red-500/20 text-red-400 border-red-500/30",
  critical: "bg-red-700/30 text-red-300 border-red-700/40",
};
const STATUS_STYLES: Record<string, { icon: typeof CheckCircle2; color: string }> = {
  completed: { icon: CheckCircle2, color: "text-green-400" },
  failed:    { icon: XCircle,      color: "text-red-400" },
  blocked:   { icon: Shield,       color: "text-amber-400" },
};

export default function ToolRuntimePage() {
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [metrics, setMetrics] = useState<ToolMetric[]>([]);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<"tools" | "executions" | "metrics" | "test">("tools");

  // Test tool form
  const [testForm, setTestForm] = useState({ agentId: "agent_001", toolName: "tavily", capability: "search", payload: '{"query": "latest AI news"}' });
  const [testResult, setTestResult] = useState<{ status: string; response?: Record<string, unknown>; permission_decision: string; latency_ms: number; tokens_used: number; error?: string } | null>(null);
  const [testLoading, setTestLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [tRes, eRes, mRes] = await Promise.allSettled([
        apiClient.get("/tool-runtime/tools"),
        apiClient.get("/tool-runtime/executions?limit=20"),
        apiClient.get("/tool-runtime/metrics"),
      ]);
      if (tRes.status === "fulfilled") setTools(tRes.value.data || []);
      if (eRes.status === "fulfilled") setExecutions(eRes.value.data || []);
      if (mRes.status === "fulfilled") setMetrics(mRes.value.data || []);
    } finally { setLoading(false); }
  };

  const testTool = async () => {
    setTestLoading(true); setTestResult(null);
    try {
      let payload: Record<string, unknown> = {};
      try { payload = JSON.parse(testForm.payload); } catch { /* empty */ }
      const res = await apiClient.post("/tool-runtime/execute", {
        tool_name: testForm.toolName, capability: testForm.capability,
        payload, agent_id: testForm.agentId, sandbox_profile: "tool_user",
      });
      setTestResult(res.data);
      toast.success(`${testForm.toolName}: ${res.data.status}`);
      load();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Execution failed");
    } finally { setTestLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const totalCalls = metrics.reduce((s, m) => s + m.calls, 0);
  const totalBlocked = metrics.reduce((s, m) => s + m.blocked, 0);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-teal-600 to-cyan-600 flex items-center justify-center">
              <Wrench className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Tool Runtime Engine</h1>
              <p className="text-xs text-slate-500">Execute · Discover · Permission-gated · Audited</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex gap-3 text-xs text-slate-500">
              <span>{totalCalls} calls</span>
              {totalBlocked > 0 && <span className="text-amber-400">{totalBlocked} blocked</span>}
            </div>
            <Button size="sm" variant="ghost" onClick={load} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
        <div className="flex gap-1 mt-3">
          {(["tools","executions","metrics","test"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn("px-3 py-1.5 text-xs font-medium rounded-lg capitalize transition-colors",
                tab === t ? "bg-teal-600 text-white" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {tab === "tools" && (
          <div className="grid grid-cols-2 lg:grid-cols-3 gap-3">
            {tools.map(t => (
              <div key={t.name} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium text-slate-200">{t.display_name}</p>
                  <div className="flex gap-1">
                    <Badge className={cn("text-[9px] border", RISK_STYLES[t.risk_level] || RISK_STYLES["medium"]!)}>{t.risk_level}</Badge>
                    {t.requires_secret && <Badge className="text-[9px] bg-amber-500/20 text-amber-400 border-amber-500/30">key</Badge>}
                  </div>
                </div>
                <p className={cn("text-[10px] font-medium", HEALTH_STYLES[t.health_status] || "text-slate-500")}>
                  ● {t.health_status} ({((t.health_score ?? 0) * 100).toFixed(0)}%)
                </p>
                <div className="flex flex-wrap gap-1">
                  {t.capabilities.slice(0, 3).map(c => (
                    <span key={c} className="text-[9px] bg-slate-800 text-slate-500 px-1.5 py-0.5 rounded-full">{c.split(".").pop()}</span>
                  ))}
                </div>
                <div className="text-[10px] text-slate-600">{t.execution_count} calls · {(t.success_rate ?? 0).toFixed(0)}% success</div>
              </div>
            ))}
            {tools.length === 0 && (
              <div className="col-span-3 text-center py-10">
                <Wrench className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No tool executions yet</p>
              </div>
            )}
          </div>
        )}

        {tab === "executions" && (
          <div className="space-y-2">
            {executions.map(e => {
              const s = STATUS_STYLES[e.status] ?? STATUS_STYLES["failed"]!;
              const StatusIcon = s.icon;
              return (
                <div key={e.id} className="flex items-center gap-3 bg-slate-900/80 border border-slate-700/50 rounded-lg px-4 py-2.5">
                  <StatusIcon className={cn("h-4 w-4 shrink-0", s.color)} />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-medium text-slate-200">{e.tool} <span className="text-slate-500">·</span> {e.capability}</p>
                    <p className="text-[10px] text-slate-500">{e.agent} · {e.permission}</p>
                  </div>
                  <div className="flex gap-3 text-[10px] text-slate-600 shrink-0">
                    {e.latency_ms && <span>{e.latency_ms.toFixed(0)}ms</span>}
                    <span>{e.tokens}t</span>
                    <span>${(e.cost ?? 0).toFixed(5)}</span>
                  </div>
                </div>
              );
            })}
            {executions.length === 0 && (
              <div className="text-center py-10">
                <Activity className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No executions yet — test a tool below</p>
              </div>
            )}
          </div>
        )}

        {tab === "metrics" && (
          <div className="space-y-2">
            {metrics.map(m => (
              <div key={m.tool_id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                <div className="flex items-center justify-between mb-3">
                  <p className="text-sm font-medium text-slate-200">{m.name}</p>
                  <div className="flex gap-2 text-xs">
                    <span className="text-green-400">{m.success}✓</span>
                    <span className="text-red-400">{m.failures}✗</span>
                    {m.blocked > 0 && <span className="text-amber-400">{m.blocked}⊘</span>}
                  </div>
                </div>
                <div className="grid grid-cols-4 gap-2 text-center">
                  {[
                    { label: "Calls", value: m.calls, color: "text-blue-400" },
                    { label: "Avg Latency", value: `${(m.avg_latency_ms || 0).toFixed(0)}ms`, color: "text-violet-400" },
                    { label: "Tokens", value: m.total_tokens, color: "text-amber-400" },
                    { label: "Cost", value: `$${(m.total_cost || 0).toFixed(4)}`, color: "text-emerald-400" },
                  ].map(({ label, value, color }) => (
                    <div key={label} className="bg-slate-800 rounded px-2 py-1.5">
                      <p className={cn("text-sm font-bold", color)}>{value}</p>
                      <p className="text-[9px] text-slate-600">{label}</p>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === "test" && (
          <div className="max-w-lg space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
              <p className="text-sm font-medium text-slate-200">Test Tool Execution</p>
              <div className="grid grid-cols-2 gap-2">
                {[
                  { label: "Agent ID", key: "agentId", ph: "agent_001" },
                  { label: "Tool Name", key: "toolName", ph: "tavily" },
                  { label: "Capability", key: "capability", ph: "search" },
                ].map(({ label, key, ph }) => (
                  <div key={key}>
                    <label className="text-xs text-slate-500 mb-1 block">{label}</label>
                    <Input value={(testForm as Record<string, string>)[key]}
                      onChange={e => setTestForm(p => ({...p, [key]: e.target.value}))}
                      placeholder={ph} className="bg-slate-800 border-slate-700 text-slate-200 text-xs h-8" />
                  </div>
                ))}
                <div>
                  <label className="text-xs text-slate-500 mb-1 block">Quick select</label>
                  <select onChange={e => {
                    const [t, c] = e.target.value.split(":");
                    setTestForm(p => ({...p, toolName: t ?? "", capability: c ?? ""}));
                  }} className="w-full h-8 bg-slate-800 border border-slate-700 rounded text-slate-200 text-xs px-2">
                    <option value="">— select —</option>
                    {["tavily:search","browser:navigate","github:repository.read",
                      "postgres:query.read","memory:read","slack:message.send"].map(o => (
                      <option key={o} value={o}>{o}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Payload (JSON)</label>
                <textarea value={testForm.payload}
                  onChange={e => setTestForm(p => ({...p, payload: e.target.value}))}
                  rows={3} className="w-full bg-slate-800 border border-slate-700 rounded text-slate-200 text-xs font-mono px-3 py-2 resize-none" />
              </div>
              <Button onClick={testTool} disabled={testLoading} className="w-full bg-teal-600 hover:bg-teal-700">
                {testLoading ? <><Loader2 className="h-4 w-4 animate-spin mr-2" />Executing…</> :
                  <><Zap className="h-4 w-4 mr-2" />Execute Tool</>}
              </Button>
            </div>
            {testResult && (
              <div className={cn("rounded-xl border p-4 space-y-2",
                testResult.status === "completed" ? "border-green-500/30 bg-green-500/5" :
                testResult.status === "blocked" ? "border-amber-500/30 bg-amber-500/5" :
                "border-red-500/30 bg-red-500/5")}>
                <div className="flex items-center gap-2">
                  {testResult.status === "completed" ? <CheckCircle2 className="h-4 w-4 text-green-400" /> :
                   testResult.status === "blocked" ? <Shield className="h-4 w-4 text-amber-400" /> :
                   <XCircle className="h-4 w-4 text-red-400" />}
                  <span className="text-sm font-bold text-slate-200">{testResult.status.toUpperCase()}</span>
                  <span className="text-xs text-slate-500 ml-auto">
                    {(testResult.latency_ms ?? 0).toFixed(0)}ms · {testResult.tokens_used ?? 0} tokens
                  </span>
                </div>
                {testResult.error && <p className="text-xs text-red-400">{testResult.error}</p>}
                {testResult.response && (
                  <pre className="text-[10px] font-mono text-slate-300 bg-slate-800 rounded p-3 overflow-x-auto max-h-32 overflow-y-auto">
                    {JSON.stringify(testResult.response, null, 2)}
                  </pre>
                )}
                <p className="text-[10px] text-slate-600">Permission: {testResult.permission_decision}</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
