"use client";

import { useState, useEffect } from "react";
import {
  Cpu, Play, Pause, Square, Zap, Users, BarChart3,
  CheckCircle2, XCircle, Clock, Loader2, RefreshCw,
  Plus, ArrowRight, GitBranch, Activity,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

interface RuntimeAgent {
  id: string; agent_name: string; agent_type: string; status: string;
  capabilities: string[]; tasks_completed: number; tasks_failed: number;
  total_tokens: number; utilization_pct: number; created_at: string;
}

interface RuntimeTask {
  id: string; name: string; type: string; status: string;
  priority: number; tokens: number; latency_ms: number; created_at: string;
}

interface TaskResult {
  task_id: string; status: string; output: { result: string; agents_involved: string[] };
  pipeline_steps: { step: number; agent: string; role: string; status: string; tokens: number }[];
  agents_used: string[]; total_tokens: number; latency_ms: number; routing_reason: string;
}

const STATUS_STYLES: Record<string, { dot: string; text: string }> = {
  idle:     { dot: "bg-green-400", text: "text-green-400" },
  running:  { dot: "bg-blue-400 animate-pulse", text: "text-blue-400" },
  paused:   { dot: "bg-amber-400", text: "text-amber-400" },
  stopped:  { dot: "bg-slate-600", text: "text-slate-500" },
  failed:   { dot: "bg-red-400", text: "text-red-400" },
  starting: { dot: "bg-violet-400 animate-pulse", text: "text-violet-400" },
};

const TYPE_ICONS: Record<string, string> = {
  researcher: "🔍", writer: "✍️", reviewer: "👁️", coordinator: "🎯",
  executor: "⚡", specialist: "🎓", general: "🤖",
};

export default function RuntimePage() {
  const [agents, setAgents] = useState<RuntimeAgent[]>([]);
  const [tasks, setTasks] = useState<RuntimeTask[]>([]);
  const [metrics, setMetrics] = useState<{ agents: Record<string, unknown>; tasks: Record<string, number>; runtime_metrics: Record<string, unknown> } | null>(null);
  const [loading, setLoading] = useState(false);
  const [taskResult, setTaskResult] = useState<TaskResult | null>(null);
  const [taskLoading, setTaskLoading] = useState(false);
  const [tab, setTab] = useState<"agents" | "tasks" | "submit">("agents");

  // Register agent form
  const [regForm, setRegForm] = useState({ depId: "", name: "", type: "researcher", profile: "tool_user" });
  const [regLoading, setRegLoading] = useState(false);

  // Submit task form
  const [taskForm, setTaskForm] = useState({ name: "BTC Market Report", description: "Research BTC market, write analysis, review for accuracy", type: "pipeline" });

  const load = async () => {
    setLoading(true);
    try {
      const [aRes, tRes, mRes] = await Promise.allSettled([
        apiClient.get("/runtime/agents?limit=20"),
        apiClient.get("/runtime/tasks?limit=10"),
        apiClient.get("/runtime/metrics"),
      ]);
      if (aRes.status === "fulfilled") setAgents(aRes.value.data || []);
      if (tRes.status === "fulfilled") setTasks(tRes.value.data || []);
      if (mRes.status === "fulfilled") setMetrics(mRes.value.data);
    } finally { setLoading(false); }
  };

  const registerAgent = async () => {
    if (!regForm.depId || !regForm.name) { toast.error("Fill deployment ID and name"); return; }
    setRegLoading(true);
    try {
      await apiClient.post("/runtime/agents", {
        deployment_id: regForm.depId, agent_name: regForm.name,
        agent_type: regForm.type, sandbox_profile: regForm.profile,
      });
      toast.success(`${regForm.name} registered as runtime worker`);
      load();
    } catch (err: unknown) { toast.error(err instanceof Error ? err.message : "Failed"); }
    finally { setRegLoading(false); }
  };

  const submitTask = async () => {
    setTaskLoading(true); setTaskResult(null);
    try {
      const res = await apiClient.post("/runtime/tasks", {
        task_name: taskForm.name, description: taskForm.description,
        task_type: taskForm.type, priority: 8,
      });
      setTaskResult(res.data);
      toast.success(`Task completed by ${res.data.agents_used?.length || 0} agents`);
      load();
    } catch (err: unknown) { toast.error(err instanceof Error ? err.message : "Task failed"); }
    finally { setTaskLoading(false); }
  };

  const agentAction = async (id: string, action: "pause" | "resume" | "stop") => {
    try {
      await apiClient.post(`/runtime/agents/${id}/${action}`);
      toast.success(`Agent ${action}d`); load();
    } catch { toast.error("Action failed"); }
  };

  useEffect(() => { load(); }, []);

  const idle = agents.filter(a => a.status === "idle").length;
  const running = agents.filter(a => a.status === "running").length;

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-orange-600 to-amber-600 flex items-center justify-center">
              <Cpu className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Multi-Agent Runtime</h1>
              <p className="text-xs text-slate-500">Deploy agents · Route tasks · Execute pipelines</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex gap-3 text-xs">
              <span className="text-green-400">{idle} idle</span>
              {running > 0 && <span className="text-blue-400 animate-pulse">{running} running</span>}
            </div>
            <Button size="sm" variant="ghost" onClick={load} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
        <div className="flex gap-1 mt-3">
          {(["agents", "tasks", "submit"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn("px-3 py-1.5 text-xs font-medium rounded-lg capitalize transition-colors",
                tab === t ? "bg-violet-600 text-white" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">

        {tab === "agents" && (
          <>
            {/* Register form */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-3">
              <p className="text-xs font-medium text-slate-300">Register Agent as Runtime Worker</p>
              <div className="grid grid-cols-4 gap-2">
                <Input value={regForm.depId} onChange={e => setRegForm(p => ({...p, depId: e.target.value}))}
                  placeholder="Deployment ID" className="bg-slate-800 border-slate-700 text-slate-200 text-xs h-8 col-span-2" />
                <Input value={regForm.name} onChange={e => setRegForm(p => ({...p, name: e.target.value}))}
                  placeholder="Agent name" className="bg-slate-800 border-slate-700 text-slate-200 text-xs h-8" />
                <select value={regForm.type} onChange={e => setRegForm(p => ({...p, type: e.target.value}))}
                  className="h-8 bg-slate-800 border border-slate-700 rounded text-slate-200 text-xs px-2">
                  {["general","researcher","writer","reviewer","coordinator","executor"].map(t => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
              </div>
              <Button size="sm" onClick={registerAgent} disabled={regLoading}
                className="bg-orange-600 hover:bg-orange-700 text-xs">
                {regLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" /> : <Plus className="h-3.5 w-3.5 mr-1" />}
                Register Worker
              </Button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {agents.map(agent => {
                const s = STATUS_STYLES[agent.status] ?? STATUS_STYLES["stopped"]!;
                return (
                  <div key={agent.id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="text-lg">{TYPE_ICONS[agent.agent_type] || "🤖"}</span>
                        <div>
                          <p className="text-sm font-medium text-slate-200">{agent.agent_name}</p>
                          <p className="text-[10px] text-slate-500">{agent.agent_type}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <div className={cn("h-2 w-2 rounded-full", s.dot)} />
                        <span className={cn("text-[10px]", s.text)}>{agent.status}</span>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {agent.capabilities.slice(0, 3).map(c => (
                        <Badge key={c} className="text-[9px] bg-slate-800 text-slate-500 border-slate-700">{c}</Badge>
                      ))}
                    </div>
                    <div className="flex gap-3 text-[10px] text-slate-600">
                      <span>✓ {agent.tasks_completed}</span>
                      <span>✗ {agent.tasks_failed}</span>
                      <span>{agent.total_tokens.toLocaleString()} tokens</span>
                    </div>
                    <div className="flex gap-1 pt-1">
                      {agent.status === "idle" && (
                        <Button size="sm" variant="ghost" onClick={() => agentAction(agent.id, "pause")}
                          className="h-6 px-2 text-[10px] text-slate-400">
                          <Pause className="h-3 w-3 mr-1" />Pause
                        </Button>
                      )}
                      {agent.status === "paused" && (
                        <Button size="sm" variant="ghost" onClick={() => agentAction(agent.id, "resume")}
                          className="h-6 px-2 text-[10px] text-green-400">
                          <Play className="h-3 w-3 mr-1" />Resume
                        </Button>
                      )}
                      <Button size="sm" variant="ghost" onClick={() => agentAction(agent.id, "stop")}
                        className="h-6 px-2 text-[10px] text-red-400">
                        <Square className="h-3 w-3 mr-1" />Stop
                      </Button>
                    </div>
                  </div>
                );
              })}
              {agents.length === 0 && (
                <div className="col-span-3 text-center py-10">
                  <Cpu className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                  <p className="text-sm text-slate-500">No runtime agents registered</p>
                </div>
              )}
            </div>
          </>
        )}

        {tab === "tasks" && (
          <div className="space-y-2">
            {tasks.map(t => (
              <div key={t.id} className="flex items-center gap-3 bg-slate-900/80 border border-slate-700/50 rounded-lg px-4 py-3">
                <Badge className={cn("text-[9px] border shrink-0",
                  t.status === "completed" ? "bg-green-500/20 text-green-400 border-green-500/30" :
                  t.status === "failed" ? "bg-red-500/20 text-red-400 border-red-500/30" :
                  "bg-amber-500/20 text-amber-400 border-amber-500/30")}>
                  {t.status}
                </Badge>
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-slate-200 truncate">{t.name}</p>
                  <p className="text-[10px] text-slate-500">{t.type} · priority {t.priority}</p>
                </div>
                <div className="flex gap-3 text-[10px] text-slate-600 shrink-0">
                  <span>{t.tokens} tokens</span>
                  {t.latency_ms && <span>{t.latency_ms}ms</span>}
                </div>
              </div>
            ))}
            {tasks.length === 0 && (
              <div className="text-center py-10">
                <Activity className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No tasks yet — submit one below</p>
              </div>
            )}
          </div>
        )}

        {tab === "submit" && (
          <div className="max-w-lg space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
              <p className="text-sm font-medium text-slate-200">Submit Task</p>
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Task Name</label>
                <Input value={taskForm.name} onChange={e => setTaskForm(p => ({...p, name: e.target.value}))}
                  className="bg-slate-800 border-slate-700 text-slate-200" />
              </div>
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Description</label>
                <textarea value={taskForm.description} onChange={e => setTaskForm(p => ({...p, description: e.target.value}))}
                  rows={3} className="w-full bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-sm px-3 py-2 resize-none" />
              </div>
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Task Type</label>
                <select value={taskForm.type} onChange={e => setTaskForm(p => ({...p, type: e.target.value}))}
                  className="w-full h-8 bg-slate-800 border border-slate-700 rounded text-slate-200 text-xs px-2">
                  {["single","pipeline","parallel","fan_out"].map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div className="flex gap-2">
                {["BTC Market Report", "Write product docs", "Research + Review competitor"].map(ex => (
                  <button key={ex} onClick={() => setTaskForm(p => ({...p, name: ex, description: ex}))}
                    className="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-500 hover:text-orange-400 transition-colors">
                    {ex.split(" ").slice(0,2).join(" ")}
                  </button>
                ))}
              </div>
              <Button onClick={submitTask} disabled={taskLoading} className="w-full bg-orange-600 hover:bg-orange-700">
                {taskLoading ? <><Loader2 className="h-4 w-4 animate-spin mr-2" />Routing…</> :
                  <><Zap className="h-4 w-4 mr-2" />Submit Task</>}
              </Button>
            </div>

            {taskResult && (
              <div className={cn("rounded-xl border p-4 space-y-3",
                taskResult.status === "completed" ? "border-green-500/30 bg-green-500/5" : "border-red-500/30 bg-red-500/5")}>
                <div className="flex items-center gap-2">
                  {taskResult.status === "completed" ? <CheckCircle2 className="h-4 w-4 text-green-400" /> : <XCircle className="h-4 w-4 text-red-400" />}
                  <span className={cn("text-sm font-bold", taskResult.status === "completed" ? "text-green-400" : "text-red-400")}>
                    {taskResult.status.toUpperCase()}
                  </span>
                  <span className="text-xs text-slate-500 ml-auto">{taskResult.latency_ms.toFixed(0)}ms · {taskResult.total_tokens} tokens</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-400">
                  {taskResult.agents_used.map((a, i) => (
                    <div key={i} className="flex items-center gap-1">
                      {i > 0 && <ArrowRight className="h-3 w-3 text-slate-600" />}
                      <span className="bg-slate-800 px-2 py-0.5 rounded">{a}</span>
                    </div>
                  ))}
                </div>
                <p className="text-xs text-slate-300">{taskResult.output?.result?.slice(0, 150)}</p>
                <div className="space-y-1">
                  {taskResult.pipeline_steps.map(s => (
                    <div key={s.step} className="flex items-center gap-2 text-[10px] bg-slate-800 rounded px-2 py-1">
                      <span className="text-slate-600">#{s.step}</span>
                      <span className="text-slate-300">{s.agent}</span>
                      <Badge className="text-[9px] bg-slate-700 text-slate-400 border-slate-600 ml-auto">{s.role}</Badge>
                      <span className="text-green-400">{s.tokens}t</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
