"use client";

import { useState, useEffect } from "react";
import {
  Wand2, Plus, X, Loader2, Sparkles, CheckCircle2, AlertTriangle,
  Bot, Zap, Wrench, Brain, ArrowRight, Download, DollarSign,
  Layers, ChevronDown, ChevronUp, GitMerge, Rocket,
  Code2, Users, BarChart3,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface AgentInput {
  id: string;
  name: string;
  framework: string;
  capabilities: string;   // comma-sep
  description: string;
}

interface CompositionResult {
  id: string;
  name: string;
  slug: string;
  status: string;
  score: { overall: number; grade: string; deployment_readiness: number };
  capabilities: { name: string; display_name: string; is_composite: boolean; confidence: number }[];
  tools: { name: string; category: string; is_deduplicated: boolean; requires_api_key: boolean }[];
  memory: { memory_system: string; scope: string }[];
  workflow: { name: string; steps: number; estimated_latency_ms: number; has_parallelism: boolean };
  validation: {
    passed: boolean;
    findings: { level: string; code: string; message: string; suggestion: string }[];
    recommendations: string[];
  };
  similar_patterns: { pattern_id: string; success_rate: number; capabilities: string[]; domain: string[] }[];
  deployment: { estimated_monthly_cost_usd: number; scaling: { min_replicas: number; max_replicas: number } };
  processing_ms: number;
  aura_package_yaml: string;
}

interface IntentPreview {
  suggested_name: string;
  suggested_agents: string[];
  suggested_capabilities: string[];
  suggested_workflow: string[];
  explanation: string;
  confidence: number;
}

// ─── Framework options ────────────────────────────────────────────────────────

const FRAMEWORKS = [
  "langgraph", "crewai", "openai_agents", "pydantic_ai",
  "autogen", "langchain", "custom",
];

const CAP_SUGGESTIONS = [
  "web_search", "data_analysis", "write", "email", "calendar",
  "voice_speech", "trading", "notifications", "reasoning", "planning",
  "web_scraping", "document_processing", "multi_agent", "streaming",
];

// ─── Sub-components ───────────────────────────────────────────────────────────

function ScoreRing({ score, grade }: { score: number; grade: string }) {
  const color = score >= 80 ? "#4ade80" : score >= 60 ? "#fbbf24" : "#f87171";
  const tcolor = score >= 80 ? "text-green-400" : score >= 60 ? "text-amber-400" : "text-red-400";
  const r = 40; const circ = 2 * Math.PI * r;
  const dash = (score / 100) * circ;
  return (
    <div className="flex flex-col items-center gap-1">
      <div className="relative w-24 h-24">
        <svg viewBox="0 0 96 96" className="w-24 h-24 -rotate-90">
          <circle cx="48" cy="48" r={r} fill="none" stroke="#1e293b" strokeWidth="8" />
          <circle cx="48" cy="48" r={r} fill="none" stroke={color} strokeWidth="8"
            strokeDasharray={`${dash} ${circ}`} strokeLinecap="round" />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={cn("text-2xl font-bold", tcolor)}>{score.toFixed(0)}</span>
          <span className={cn("text-sm font-semibold", tcolor)}>{grade}</span>
        </div>
      </div>
      <span className="text-xs text-slate-500">Composition Score</span>
    </div>
  );
}

function AgentCard({
  agent, index, onUpdate, onRemove,
}: {
  agent: AgentInput; index: number;
  onUpdate: (id: string, field: keyof AgentInput, value: string) => void;
  onRemove: (id: string) => void;
}) {
  const [expanded, setExpanded] = useState(index === 0);

  return (
    <div className="border border-slate-700/50 rounded-xl bg-slate-900/60 overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 cursor-pointer"
        onClick={() => setExpanded(!expanded)}>
        <div className="flex items-center gap-3">
          <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-violet-600/30 to-indigo-600/30 border border-violet-500/30 flex items-center justify-center">
            <Bot className="h-3.5 w-3.5 text-violet-400" />
          </div>
          <span className="text-sm font-medium text-slate-200">
            {agent.name || `Agent ${index + 1}`}
          </span>
          {agent.capabilities && (
            <span className="text-xs text-slate-600 hidden sm:block truncate max-w-[200px]">
              {agent.capabilities}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button onClick={e => { e.stopPropagation(); onRemove(agent.id); }}
            className="h-6 w-6 flex items-center justify-center rounded hover:bg-red-500/20 text-slate-600 hover:text-red-400 transition-colors">
            <X className="h-3.5 w-3.5" />
          </button>
          {expanded ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
        </div>
      </div>

      {expanded && (
        <div className="px-4 pb-4 space-y-3 border-t border-slate-800">
          <div className="grid grid-cols-2 gap-3 pt-3">
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Name *</label>
              <Input value={agent.name}
                onChange={e => onUpdate(agent.id, "name", e.target.value)}
                placeholder="e.g. Voice Agent"
                className="bg-slate-800 border-slate-700 text-slate-100 text-sm h-8" />
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Framework</label>
              <select
                value={agent.framework}
                onChange={e => onUpdate(agent.id, "framework", e.target.value)}
                className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-100 text-sm px-2">
                {FRAMEWORKS.map(f => <option key={f} value={f}>{f}</option>)}
              </select>
            </div>
          </div>

          <div>
            <label className="text-xs text-slate-500 mb-1 block">Capabilities (comma-separated)</label>
            <Input value={agent.capabilities}
              onChange={e => onUpdate(agent.id, "capabilities", e.target.value)}
              placeholder="web_search, data_analysis, write"
              className="bg-slate-800 border-slate-700 text-slate-100 text-sm h-8" />
            <div className="flex flex-wrap gap-1 mt-2">
              {CAP_SUGGESTIONS.filter(c => !agent.capabilities.includes(c)).slice(0, 6).map(cap => (
                <button key={cap}
                  onClick={() => {
                    const existing = agent.capabilities.split(",").map(s => s.trim()).filter(Boolean);
                    onUpdate(agent.id, "capabilities", [...existing, cap].join(", "));
                  }}
                  className="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-500 hover:text-violet-400 hover:bg-violet-500/10 transition-colors">
                  + {cap}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="text-xs text-slate-500 mb-1 block">Description (optional)</label>
            <Input value={agent.description}
              onChange={e => onUpdate(agent.id, "description", e.target.value)}
              placeholder="What does this agent do?"
              className="bg-slate-800 border-slate-700 text-slate-100 text-sm h-8" />
          </div>
        </div>
      )}
    </div>
  );
}

function CollapsibleSection({
  title, icon: Icon, count, badge, children, defaultOpen = false,
}: {
  title: string; icon: React.ElementType; count?: number; badge?: string;
  children: React.ReactNode; defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border border-slate-700/50 rounded-xl overflow-hidden">
      <button onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-4 py-3 bg-slate-800/50 hover:bg-slate-800 transition-colors text-left">
        <div className="flex items-center gap-2.5">
          <Icon className="h-4 w-4 text-violet-400" />
          <span className="text-sm font-medium text-slate-200">{title}</span>
          {count !== undefined && (
            <Badge variant="outline" className="text-xs px-1.5 py-0 border-slate-600 text-slate-400">{count}</Badge>
          )}
          {badge && (
            <Badge className="text-[10px] px-1.5 py-0 bg-violet-500/20 text-violet-400 border-violet-500/30">{badge}</Badge>
          )}
        </div>
        {open ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
      </button>
      {open && <div className="p-4 bg-slate-900/50">{children}</div>}
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

let _agentCounter = 1;
function makeAgent(): AgentInput {
  return { id: `agent_${_agentCounter++}`, name: "", framework: "custom", capabilities: "", description: "" };
}

export default function ComposerPage() {
  const { projectId } = useActiveProject();

  // Intent / copilot
  const [intent, setIntent] = useState("");
  const [intentPreview, setIntentPreview] = useState<IntentPreview | null>(null);
  const [intentLoading, setIntentLoading] = useState(false);

  // Agent builder
  const [composerName, setComposerName] = useState("");
  const [agents, setAgents] = useState<AgentInput[]>([makeAgent(), makeAgent()]);
  const [availableRepos, setAvailableRepos] = useState<{id: string; name: string; frameworks: string[]}[]>([]);

  // Compose
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<CompositionResult | null>(null);

  // Load existing repos from the project so users can pick real agents
  useEffect(() => {
    if (!projectId) return;
    apiClient.get(`/repositories?project_id=${projectId}&size=50`)
      .then(res => {
        const items = res.data?.items ?? res.data ?? [];
        setAvailableRepos(
          (items as {id: string; name: string; detectedFrameworks?: string[]}[])
            .filter(r => r.id && r.name)
            .map(r => ({ id: r.id, name: r.name, frameworks: r.detectedFrameworks ?? [] }))
        );
      })
      .catch(() => { /* project might have no repos yet */ });
  }, [projectId]);
  const [showYaml, setShowYaml] = useState(false);

  const addAgent = () => {
    if (agents.length >= 10) { toast.warning("Maximum 10 agents per composition"); return; }
    setAgents(prev => [...prev, makeAgent()]);
  };

  const removeAgent = (id: string) => {
    if (agents.length <= 2) { toast.warning("At least 2 agents required"); return; }
    setAgents(prev => prev.filter(a => a.id !== id));
  };

  const updateAgent = (id: string, field: keyof AgentInput, value: string) => {
    setAgents(prev => prev.map(a => a.id === id ? { ...a, [field]: value } : a));
  };

  const previewIntent = async () => {
    if (!intent.trim()) return;
    setIntentLoading(true);
    try {
      const res = await apiClient.post("/composer/preview", { intent: intent.trim() });
      setIntentPreview(res.data);
      // camelCase transform: suggested_name → suggestedName
      const suggestedName = res.data.suggestedName ?? res.data.suggested_name;
      const suggestedAgents = (res.data.suggestedAgents ?? res.data.suggested_agents ?? []) as string[];
      const suggestedCaps = (res.data.suggestedCapabilities ?? res.data.suggested_capabilities ?? []) as string[];
      if (!composerName && suggestedName) setComposerName(suggestedName);
      if (suggestedAgents.length > 0) {
        const newAgents = suggestedAgents.map((name: string, i: number) => ({
          id: `agent_preview_${i}`,
          name,
          framework: "custom",
          capabilities: suggestedCaps.slice(i * 2, i * 2 + 2).join(", "),
          description: "",
        }));
        setAgents(newAgents);
      }
    } catch {
      toast.error("Preview failed");
    } finally {
      setIntentLoading(false);
    }
  };

  const compose = async () => {
    if (!projectId) { toast.error("Select a project first"); return; }
    const validAgents = agents.filter(a => a.name.trim());
    if (validAgents.length < 2) { toast.error("Name at least 2 agents"); return; }
    if (!composerName.trim()) { toast.error("Give your composition a name"); return; }

    setLoading(true);
    setResult(null);

    try {
      const res = await apiClient.post("/composer", {
        project_id: projectId,
        name: composerName.trim(),
        intent: intent.trim(),
        agents: validAgents.map(a => ({
          id: a.id,
          name: a.name.trim(),
          framework: a.framework,
          capabilities: a.capabilities.split(",").map(s => s.trim()).filter(Boolean),
          tools: [],
          memory_systems: [],
          models: [],
          secrets: [],
          tags: [],
          description: a.description,
        })),
      });
      setResult(res.data);
      const score = res.data.score ?? {};
      toast.success(`Composed "${composerName}" — Score: ${(score.overall ?? 0).toFixed(0)}/100 (${score.grade ?? "?"})`);

    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Composition failed";
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  const deploy = async () => {
    if (!result) return;
    try {
      await apiClient.post(`/composer/${result.id}/deploy`);
      toast.success("Deployment queued");
      setResult(prev => prev ? { ...prev, status: "deployed" } : prev);
    } catch {
      toast.error("Deploy failed");
    }
  };

  const downloadYaml = () => {
    if (!result?.aura_package_yaml) return;
    const blob = new Blob([result.aura_package_yaml], { type: "text/plain" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
    a.download = `${result.slug}_package.yaml`; a.click();
  };

  const scoreColor = (s: number) =>
    s >= 80 ? "text-green-400" : s >= 60 ? "text-amber-400" : "text-red-400";

  return (
    <div className="flex h-full bg-[#0a0f1e]">

      {/* ── Left panel: Builder ─────────────────────────────────────────────── */}
      <div className="w-[420px] shrink-0 border-r border-slate-800 flex flex-col h-full">
        {/* Header */}
        <div className="border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center">
              <GitMerge className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Agent Composer</h1>
              <p className="text-xs text-slate-500">Combine agents → new agent</p>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">

          {/* Copilot Intent */}
          <div>
            <label className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2 block">
              <Sparkles className="inline h-3 w-3 mr-1 text-violet-400" />
              Describe what you want to build
            </label>
            <div className="flex gap-2">
              <Input
                value={intent}
                onChange={e => setIntent(e.target.value)}
                placeholder="Build me a doctor appointment company..."
                className="bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600 text-sm"
                onKeyDown={e => e.key === "Enter" && previewIntent()}
              />
              <Button size="sm" variant="outline" onClick={previewIntent} disabled={intentLoading}
                className="border-violet-500/40 text-violet-400 hover:bg-violet-500/10 shrink-0">
                {intentLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ArrowRight className="h-3.5 w-3.5" />}
              </Button>
            </div>

            {/* Quick examples */}
            <div className="flex flex-wrap gap-1.5 mt-2">
              {[
                "doctor appointment company",
                "SEO content platform",
                "crypto trading system",
                "customer support suite",
              ].map(ex => (
                <button key={ex} onClick={() => { setIntent(`Build me a ${ex}`); }}
                  className="text-[10px] px-2 py-1 rounded-full bg-slate-800 text-slate-500 hover:text-violet-400 hover:bg-violet-500/10 transition-colors">
                  {ex}
                </button>
              ))}
            </div>
          </div>

          {/* Intent preview result */}
          {intentPreview && (
            <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-violet-400">AI Recommendation</span>
                <Badge className="text-[10px] bg-violet-500/20 text-violet-400 border-violet-500/30">
                  {(intentPreview.confidence * 100).toFixed(0)}% match
                </Badge>
              </div>
              <p className="text-xs text-slate-400">{intentPreview.explanation}</p>
              <div className="text-xs text-slate-500">
                Suggested workflow: {((intentPreview as unknown as Record<string, unknown>).suggestedWorkflow as string[] ?? intentPreview.suggested_workflow ?? []).join(" → ")}
              </div>
            </div>
          )}

          {/* Composition name */}
          <div>
            <label className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2 block">
              Composition Name
            </label>
            <Input
              value={composerName}
              onChange={e => setComposerName(e.target.value)}
              placeholder="e.g. Doctor Appointment Suite"
              className="bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600 text-sm"
            />
          </div>

          {/* Pick from existing repos */}
          {availableRepos.length > 0 && (
            <div>
              <label className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2 block">
                <GitMerge className="inline h-3 w-3 mr-1 text-green-400" />
                Pick from your project repos
              </label>
              <div className="flex flex-wrap gap-1.5">
                {availableRepos.map(repo => (
                  <button
                    key={repo.id}
                    onClick={() => {
                      setAgents(prev => {
                        // fill first empty slot, or append
                        const empty = prev.findIndex(a => !a.name.trim());
                        const agent: AgentInput = {
                          id: `repo_${repo.id}`,
                          name: repo.name,
                          framework: repo.frameworks[0] ?? "custom",
                          capabilities: repo.frameworks.join(", "),
                          description: "",
                        };
                        if (empty >= 0) {
                          const next = [...prev];
                          next[empty] = agent;
                          return next;
                        }
                        return [...prev, agent];
                      });
                      toast.success(`Added "${repo.name}" as source agent`);
                    }}
                    className="text-[11px] px-2.5 py-1 rounded-full border border-slate-700 bg-slate-800 text-slate-300 hover:border-green-500/50 hover:text-green-400 transition-colors flex items-center gap-1.5"
                  >
                    <Bot className="h-3 w-3" />{repo.name}
                    {repo.frameworks[0] && (
                      <span className="text-slate-600">{repo.frameworks[0]}</span>
                    )}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Agents */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-medium text-slate-400 uppercase tracking-wider">
                Source Agents
                <Badge variant="outline" className="ml-2 text-[10px] border-slate-600 text-slate-500">
                  {agents.length}
                </Badge>
              </label>
              <Button size="sm" variant="ghost" onClick={addAgent}
                className="h-7 px-2 text-xs text-violet-400 hover:bg-violet-500/10">
                <Plus className="h-3.5 w-3.5 mr-1" /> Add Agent
              </Button>
            </div>
            <div className="space-y-2">
              {agents.map((agent, i) => (
                <AgentCard key={agent.id} agent={agent} index={i}
                  onUpdate={updateAgent} onRemove={removeAgent} />
              ))}
            </div>
          </div>

        </div>

        {/* Compose button */}
        <div className="border-t border-slate-800 p-4">
          <Button
            onClick={compose}
            disabled={loading}
            className="w-full bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 h-10"
          >
            {loading
              ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Composing…</>
              : <><GitMerge className="h-4 w-4 mr-2" />Compose Agents</>
            }
          </Button>
          <p className="text-[10px] text-slate-600 text-center mt-2">
            Merges capabilities, tools, memory, and generates a workflow
          </p>
        </div>
      </div>

      {/* ── Right panel: Results ───────────────────────────────────────────── */}
      <div className="flex-1 flex flex-col h-full overflow-y-auto">
        {!result && !loading && (
          <div className="flex-1 flex flex-col items-center justify-center text-center px-8">
            <div className="h-16 w-16 rounded-2xl bg-gradient-to-br from-violet-600/20 to-indigo-600/20 border border-violet-500/20 flex items-center justify-center mb-4">
              <Layers className="h-8 w-8 text-violet-400/50" />
            </div>
            <h2 className="text-lg font-semibold text-slate-300 mb-2">Compose your first agent</h2>
            <p className="text-sm text-slate-600 max-w-sm">
              Select 2+ agents on the left, describe your intent, and Aura will merge their
              capabilities, deduplicate tools, unify memory, and generate a ready-to-deploy composite.
            </p>
            <div className="grid grid-cols-3 gap-3 mt-8 max-w-md">
              {[
                { icon: Zap, label: "Capability Synergy", desc: "Detects emergent capabilities" },
                { icon: Wrench, label: "Tool Dedup", desc: "One shared tool instance" },
                { icon: Brain, label: "Unified Memory", desc: "Shared context across agents" },
              ].map(({ icon: Icon, label, desc }) => (
                <div key={label} className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 text-center">
                  <Icon className="h-5 w-5 text-violet-400 mx-auto mb-2" />
                  <p className="text-xs font-medium text-slate-300">{label}</p>
                  <p className="text-[10px] text-slate-600 mt-1">{desc}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {loading && (
          <div className="flex-1 flex flex-col items-center justify-center gap-3">
            <Loader2 className="h-8 w-8 text-violet-400 animate-spin" />
            <p className="text-sm text-slate-400">Merging agents…</p>
          </div>
        )}

        {result && (
          <div className="p-6 space-y-5">
            {/* Score header */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
              <div className="flex items-start gap-6">
                <ScoreRing score={result.score.overall} grade={result.score.grade} />
                <div className="flex-1 min-w-0 space-y-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h2 className="text-xl font-bold text-slate-100">{result.name}</h2>
                      <Badge className={cn("border", result.status === "ready"
                        ? "bg-green-500/20 text-green-400 border-green-500/30"
                        : "bg-slate-700 text-slate-400 border-slate-600")}>
                        {result.status}
                      </Badge>
                      {result.validation.passed
                        ? <CheckCircle2 className="h-4 w-4 text-green-400" />
                        : <AlertTriangle className="h-4 w-4 text-amber-400" />
                      }
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {result.capabilities?.filter(c => c.is_composite).length ?? 0} synergy capabilities ·
                      {" "}{result.tools?.length ?? 0} tools ({result.tools?.filter(t => t.is_deduplicated).length ?? 0} shared) ·
                      {" "}{result.workflow?.steps ?? 0} workflow steps ·
                      {" "}{result.processing_ms?.toFixed(0) ?? "0"}ms
                    </p>
                  </div>

                  {/* Score bars */}
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      ["Deployment", result.score.deployment_readiness],
                      ["Workflow", result.workflow.steps * 15],
                      ["Tools", result.tools.length > 0 ? 80 : 0],
                    ].map(([label, val]) => (
                      <div key={label as string}>
                        <div className="flex justify-between text-[10px] mb-1">
                          <span className="text-slate-500">{label}</span>
                          <span className={scoreColor(val as number)}>{(val as number).toFixed(0)}</span>
                        </div>
                        <div className="h-1 bg-slate-800 rounded-full overflow-hidden">
                          <div className={cn("h-full rounded-full transition-all",
                            (val as number) >= 80 ? "bg-green-400" : (val as number) >= 60 ? "bg-amber-400" : "bg-red-400"
                          )} style={{ width: `${val}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Actions */}
                  <div className="flex gap-2 flex-wrap">
                    <Button size="sm" onClick={deploy}
                      className="h-7 bg-green-600 hover:bg-green-700 text-xs">
                      <Rocket className="h-3 w-3 mr-1.5" />Deploy
                    </Button>
                    <Button size="sm" variant="outline"
                      className="h-7 border-slate-600 text-slate-300 hover:bg-slate-800 text-xs"
                      onClick={() => setShowYaml(!showYaml)}>
                      <Code2 className="h-3 w-3 mr-1.5" />Package YAML
                    </Button>
                    <Button size="sm" variant="ghost"
                      className="h-7 text-slate-400 hover:text-slate-200 text-xs"
                      onClick={downloadYaml}>
                      <Download className="h-3 w-3 mr-1.5" />Download
                    </Button>
                  </div>
                </div>
              </div>

              {/* YAML preview */}
              {showYaml && (
                <pre className="mt-4 text-[10px] font-mono text-slate-300 bg-slate-950 rounded-lg p-4 overflow-x-auto max-h-48 overflow-y-auto border border-slate-800">
                  {result.aura_package_yaml}
                </pre>
              )}
            </div>

            {/* Recommendations & validation findings */}
            {(result.validation.findings.length > 0 || result.validation.recommendations.length > 0) && (
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-3">
                {result.validation.recommendations.map((r, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs">
                    <Sparkles className="h-3.5 w-3.5 text-violet-400 mt-0.5 shrink-0" />
                    <span className="text-slate-400">{r}</span>
                  </div>
                ))}
                {result.validation.findings.map((f, i) => (
                  <div key={i} className={cn("flex items-start gap-2 text-xs p-2 rounded-lg",
                    f.level === "error" ? "bg-red-500/10 text-red-400" :
                    f.level === "warning" ? "bg-amber-500/10 text-amber-400" : "bg-slate-800 text-slate-400")}>
                    {f.level === "error" ? <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" /> :
                     <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5" />}
                    <div>
                      <span>{f.message}</span>
                      {f.suggestion && <p className="text-[10px] opacity-70 mt-0.5">{f.suggestion}</p>}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Capabilities */}
            <CollapsibleSection title="Merged Capabilities" icon={Zap}
              count={result.capabilities.length}
              badge={`${result.capabilities.filter(c => c.is_composite).length} synergies`}
              defaultOpen>
              <div className="flex flex-wrap gap-2">
                {result.capabilities.map(c => (
                  <div key={c.name} className={cn(
                    "flex items-center gap-1.5 rounded-full px-3 py-1.5",
                    c.is_composite
                      ? "bg-violet-500/20 border border-violet-500/30"
                      : "bg-slate-800 border border-slate-700"
                  )}>
                    {c.is_composite && <Sparkles className="h-3 w-3 text-violet-400" />}
                    <span className={cn("text-xs font-medium capitalize",
                      c.is_composite ? "text-violet-300" : "text-slate-300")}>
                      {c.display_name}
                    </span>
                    <span className="text-[10px] text-slate-600">{(c.confidence * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            </CollapsibleSection>

            {/* Tools */}
            <CollapsibleSection title="Merged Tools" icon={Wrench} count={result.tools.length}
              badge={`${result.tools.filter(t => t.is_deduplicated).length} shared`}>
              <div className="grid grid-cols-2 gap-2">
                {result.tools.map(t => (
                  <div key={t.name} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                    <div>
                      <p className="text-xs font-medium text-slate-200 capitalize">{t.name.replace(/_/g, " ")}</p>
                      <p className="text-[10px] text-slate-500">{t.category}</p>
                    </div>
                    <div className="flex gap-1">
                      {t.is_deduplicated && (
                        <Badge className="text-[10px] bg-blue-500/20 text-blue-400 border-blue-500/30 px-1">shared</Badge>
                      )}
                      {t.requires_api_key && (
                        <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-500 px-1">key</Badge>
                      )}
                    </div>
                  </div>
                ))}
                {result.tools.length === 0 && <p className="text-xs text-slate-500 col-span-2">No tools detected</p>}
              </div>
            </CollapsibleSection>

            {/* Memory */}
            <CollapsibleSection title="Unified Memory" icon={Brain} count={result.memory.length}>
              <div className="space-y-2">
                {result.memory.map(m => (
                  <div key={m.memory_system} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                    <span className="text-xs font-medium text-slate-200 font-mono">{m.memory_system}</span>
                    <Badge className={cn("text-[10px] border",
                      m.scope === "shared"
                        ? "bg-green-500/20 text-green-400 border-green-500/30"
                        : "bg-slate-700 text-slate-400 border-slate-600")}>
                      {m.scope}
                    </Badge>
                  </div>
                ))}
              </div>
            </CollapsibleSection>

            {/* Workflow */}
            <CollapsibleSection title="Generated Workflow" icon={BarChart3} defaultOpen>
              <div className="space-y-3">
                <div className="flex gap-4 text-xs">
                  <span className="text-slate-500">Name: <span className="text-slate-300">{result.workflow.name}</span></span>
                  <span className="text-slate-500">Steps: <span className="text-slate-300">{result.workflow.steps}</span></span>
                  <span className="text-slate-500">Latency: <span className="text-slate-300">{result.workflow.estimated_latency_ms}ms</span></span>
                  {result.workflow.has_parallelism && (
                    <Badge className="text-[10px] bg-blue-500/20 text-blue-400 border-blue-500/30">parallel</Badge>
                  )}
                </div>
              </div>
            </CollapsibleSection>

            {/* Revenue / monetization */}
            <CollapsibleSection title="Monetization Readiness" icon={DollarSign}>
              <div className="space-y-2 text-xs">
                <p className="text-slate-400">
                  Platform fee: <span className="text-slate-200">20%</span> ·
                  Pricing: <span className="text-slate-200">Free (default)</span>
                </p>
                <p className="text-slate-500">
                  Use <code className="text-violet-400">POST /composer/{result.id}/publish</code> to set pricing and publish to the marketplace.
                </p>
                <Button size="sm" variant="outline" className="border-slate-600 text-slate-300 text-xs h-7 mt-1">
                  <DollarSign className="h-3 w-3 mr-1.5" />Set Pricing & Publish
                </Button>
              </div>
            </CollapsibleSection>

            {/* Similar patterns */}
            {result.similar_patterns.length > 0 && (
              <CollapsibleSection title="Similar Successful Compositions" icon={Users}
                count={result.similar_patterns.length}>
                <div className="space-y-2">
                  {result.similar_patterns.map(p => (
                    <div key={p.pattern_id} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                      <div>
                        <p className="text-xs text-slate-300">{p.capabilities.join(" + ")}</p>
                        <p className="text-[10px] text-slate-500">{p.domain?.join(", ")}</p>
                      </div>
                      <Badge className="text-[10px] bg-green-500/20 text-green-400 border-green-500/30">
                        {(p.success_rate * 100).toFixed(0)}% success
                      </Badge>
                    </div>
                  ))}
                </div>
              </CollapsibleSection>
            )}

          </div>
        )}
      </div>
    </div>
  );
}
