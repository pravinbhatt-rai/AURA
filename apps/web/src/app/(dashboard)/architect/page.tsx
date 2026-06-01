"use client";

import { useState, useRef } from "react";
import {
  Cpu, Sparkles, ArrowRight, Loader2, CheckCircle,
  AlertTriangle, Info, DollarSign, Zap, Wrench,
  Brain, Bot, GitBranch, ChevronDown, ChevronUp,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface DesignResult {
  sessionId: string;
  blueprintId: string;
  requirement: string;
  domain: string;
  domainConfidence: number;
  capabilities: string[];
  tools: { capability: string; tool: string; name: string; reason: string; costTier: string }[];
  memorySystems: string[];
  agents: { name: string; role: string; capabilities: string[]; primaryModel: string; fallbackModel: string }[];
  workflows: { name: string; displayName: string; steps: { step: string; type: string }[]; hasHumanApproval: boolean; estimatedLatencyMs: number }[];
  modelAssignments: { role: string; primaryModel: string; fallbackModel: string; reasoning: string; costPer1k: number }[];
  costEstimate: { toolsMonthlyUsd: number; modelPer1kRequestsUsd: number; estimatedMonthlyAt10kRequests: number; costTips: string[] };
  scaleEstimate: { agentCount: number; capabilityCount: number; toolCount: number; estimatedP95LatencyMs: number };
  validationSummary: { passed: boolean; errorCount: number; warningCount: number; infoCount: number; findings: { ruleId: string; severity: string; category: string; message: string; suggestion: string }[] };
  score: { overall: number; grade: string; cost: number; scalability: number; reliability: number; security: number; maintainability: number; simplicity: number };
  processingMs: number;
}

const formatFixed = (value: number | null | undefined, digits: number, fallback = "0") => (
  typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : fallback
);

// ─── Sub-components ───────────────────────────────────────────────────────────

function ScoreRing({ score, grade }: { score: number; grade: string }) {
  const safeScore = Number.isFinite(score) ? score : 0;
  const color = safeScore >= 80 ? "text-green-400" : safeScore >= 60 ? "text-amber-400" : "text-red-400";
  const stroke = safeScore >= 80 ? "#4ade80" : safeScore >= 60 ? "#fbbf24" : "#f87171";
  const r = 36; const circ = 2 * Math.PI * r;
  const dash = (safeScore / 100) * circ;

  return (
    <div className="flex flex-col items-center gap-1">
      <div className="relative w-24 h-24">
        <svg viewBox="0 0 88 88" className="w-24 h-24 -rotate-90">
          <circle cx="44" cy="44" r={r} fill="none" stroke="#1e293b" strokeWidth="8" />
          <circle cx="44" cy="44" r={r} fill="none" stroke={stroke} strokeWidth="8"
            strokeDasharray={`${dash} ${circ}`} strokeLinecap="round" />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={cn("text-2xl font-bold", color)}>{formatFixed(safeScore, 0)}</span>
          <span className={cn("text-sm font-medium", color)}>{grade}</span>
        </div>
      </div>
      <span className="text-xs text-slate-400">Design Score</span>
    </div>
  );
}

function ScoreBar({ label, value, color = "bg-violet-500" }: { label: string; value: number; color?: string }) {
  const safeValue = Number.isFinite(value) ? value : 0;
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-slate-400">{label}</span>
        <span className="text-slate-300 font-mono">{formatFixed(safeValue, 0)}</span>
      </div>
      <div className="h-1.5 bg-slate-700 rounded-full">
        <div className={cn("h-1.5 rounded-full transition-all", color)} style={{ width: `${safeValue}%` }} />
      </div>
    </div>
  );
}

function FindingCard({ f }: { f: DesignResult["validationSummary"]["findings"][0] }) {
  const icons = { error: AlertTriangle, warning: AlertTriangle, info: Info };
  const colors = { error: "border-red-500/30 bg-red-500/5 text-red-400", warning: "border-amber-500/30 bg-amber-500/5 text-amber-400", info: "border-blue-500/30 bg-blue-500/5 text-blue-400" };
  const Icon = icons[f.severity as keyof typeof icons] ?? Info;
  const color = colors[f.severity as keyof typeof colors] ?? colors.info;

  return (
    <div className={cn("rounded-lg border px-3 py-2.5", color.split(" ").slice(0, 2).join(" "))}>
      <div className="flex items-start gap-2">
        <Icon className={cn("h-4 w-4 shrink-0 mt-0.5", color.split(" ")[2])} />
        <div>
          <p className="text-xs font-medium text-slate-200">{f.message}</p>
          {f.suggestion && <p className="text-[10px] text-slate-500 mt-0.5">💡 {f.suggestion}</p>}
        </div>
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const EXAMPLE_PROMPTS = [
  "Build a doctor appointment scheduling system with SMS reminders",
  "AI stock trading assistant with risk management and signals",
  "Customer support chatbot with ticket routing and escalation",
  "Research assistant that finds papers and generates citations",
  "DevOps agent that monitors deployments and sends alerts",
  "Legal contract review system with compliance checking",
];

export default function ArchitectPage() {
  const { projectId } = useActiveProject();
  const [requirement, setRequirement] = useState("");
  const [options, setOptions] = useState({ preferLocal: false, preferOpenSource: false, costSensitive: false, requireHumanApproval: false });
  const [isDesigning, setIsDesigning] = useState(false);
  const [result, setResult] = useState<DesignResult | null>(null);
  const [activeTab, setActiveTab] = useState<"overview" | "tools" | "memory" | "models" | "workflows" | "validation">("overview");
  const [showOptions, setShowOptions] = useState(false);
  const resultRef = useRef<HTMLDivElement>(null);

  const handleDesign = async () => {
    if (!requirement.trim() || !projectId) return;
    setIsDesigning(true);
    setResult(null);

    try {
      const r = await apiClient.post("/architect/design", {
        projectId,
        requirement: requirement.trim(),
        preferLocal: options.preferLocal,
        preferOpenSource: options.preferOpenSource,
        costSensitive: options.costSensitive,
        requireHumanApproval: options.requireHumanApproval,
      });
      setResult(r.data as DesignResult);
      setTimeout(() => resultRef.current?.scrollIntoView({ behavior: "smooth" }), 100);
    } catch {
      toast.error("Architecture design failed");
    } finally {
      setIsDesigning(false);
    }
  };

  return (
    <div className="space-y-8 animate-fade-in max-w-5xl mx-auto">
      {/* Header */}
      <div className="text-center space-y-3">
        <div className="flex items-center justify-center gap-3 mb-2">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600 to-indigo-600 shadow-lg shadow-violet-500/30">
            <Cpu className="h-7 w-7 text-white" />
          </div>
        </div>
        <h1 className="text-3xl font-bold text-white">Agent Architect</h1>
        <p className="text-slate-400 text-sm max-w-lg mx-auto">
          Describe your AI agent system in plain language. Aura designs the complete architecture —
          capabilities, tools, memory, models, workflows — in under 1ms. No guessing.
        </p>
      </div>

      {/* Input */}
      <div className="rounded-2xl border border-slate-700 bg-slate-900 p-6 space-y-4">
        <textarea
          value={requirement}
          onChange={(e) => setRequirement(e.target.value)}
          placeholder="Describe your agent system... e.g. 'Build a doctor appointment system with SMS reminders and calendar integration'"
          rows={4}
          className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-white placeholder-slate-500 resize-none focus:outline-none focus:border-violet-500/60 focus:ring-1 focus:ring-violet-500/20"
          disabled={isDesigning}
          onKeyDown={(e) => e.key === "Enter" && e.ctrlKey && handleDesign()}
        />

        {/* Examples */}
        <div className="flex flex-wrap gap-2">
          {EXAMPLE_PROMPTS.map((p) => (
            <button key={p} onClick={() => setRequirement(p)}
              className="text-[11px] bg-slate-800 border border-slate-700 hover:border-violet-500/50 text-slate-400 hover:text-violet-300 rounded-full px-3 py-1 transition-colors">
              {p.slice(0, 40)}…
            </button>
          ))}
        </div>

        {/* Options toggle */}
        <button onClick={() => setShowOptions(!showOptions)}
          className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 transition-colors">
          {showOptions ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          Design options
        </button>

        {showOptions && (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {[
              { key: "preferLocal", label: "Prefer Local LLM", desc: "Use Ollama models" },
              { key: "preferOpenSource", label: "Open Source Tools", desc: "Prefer OSS tools" },
              { key: "costSensitive", label: "Cost Optimised", desc: "Minimise API costs" },
              { key: "requireHumanApproval", label: "Human Approval", desc: "Add approval steps" },
            ].map(({ key, label, desc }) => (
              <button key={key}
                onClick={() => setOptions(o => ({ ...o, [key]: !o[key as keyof typeof o] }))}
                className={cn(
                  "flex flex-col items-start rounded-lg border p-3 text-left transition-all",
                  options[key as keyof typeof options]
                    ? "border-violet-500/50 bg-violet-500/10"
                    : "border-slate-700 hover:border-slate-600",
                )}>
                <span className={cn("text-xs font-medium", options[key as keyof typeof options] ? "text-violet-300" : "text-slate-300")}>{label}</span>
                <span className="text-[10px] text-slate-500 mt-0.5">{desc}</span>
              </button>
            ))}
          </div>
        )}

        <div className="flex items-center justify-between">
          <p className="text-[10px] text-slate-600">Ctrl+Enter to submit · Processes in &lt;1ms · No LLM calls</p>
          <Button onClick={handleDesign}
            disabled={!requirement.trim() || !projectId || isDesigning}
            className="bg-violet-600 hover:bg-violet-500 gap-2">
            {isDesigning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {isDesigning ? "Designing..." : "Design System"}
          </Button>
        </div>
      </div>

      {/* Results */}
      {result && (
        <div ref={resultRef} className="space-y-6">
          {/* Summary header */}
          <div className="rounded-2xl border border-slate-700 bg-slate-900 p-6">
            <div className="flex items-start justify-between gap-6 flex-wrap">
              <div className="space-y-2 flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-lg font-bold text-white capitalize">{result.domain.replace(/_/g, " ")} Agent System</span>
                  <span className="text-[10px] bg-violet-500/20 text-violet-300 rounded-full px-2 py-0.5 font-medium">
                    {formatFixed(result.domainConfidence != null ? result.domainConfidence * 100 : undefined, 0)}% confidence
                  </span>
                  <span className="text-[10px] bg-slate-700 text-slate-400 rounded-full px-2 py-0.5">
                    {formatFixed(result.processingMs, 1)}ms
                  </span>
                </div>
                <p className="text-xs text-slate-400 italic">&ldquo;{result.requirement.slice(0, 100)}&rdquo;</p>

                {/* Key stats */}
                <div className="flex flex-wrap gap-4 mt-3">
                  {[
                    { label: "Capabilities", value: result.capabilities.length, icon: Zap, color: "text-violet-400" },
                    { label: "Agents", value: result.agents.length, icon: Bot, color: "text-blue-400" },
                    { label: "Tools", value: result.tools.length, icon: Wrench, color: "text-cyan-400" },
                    { label: "Memory Systems", value: result.memorySystems.length, icon: Brain, color: "text-amber-400" },
                    { label: "Workflows", value: result.workflows.length, icon: GitBranch, color: "text-green-400" },
                  ].map(({ label, value, icon: Icon, color }) => (
                    <div key={label} className="flex items-center gap-1.5">
                      <Icon className={cn("h-3.5 w-3.5", color)} />
                      <span className="text-sm font-semibold text-white">{value}</span>
                      <span className="text-xs text-slate-500">{label}</span>
                    </div>
                  ))}
                </div>

                {/* Validation banner */}
                {result.validationSummary.errorCount > 0 ? (
                  <div className="flex items-center gap-2 rounded-lg bg-red-500/10 border border-red-500/30 px-3 py-2 mt-2">
                    <AlertTriangle className="h-4 w-4 text-red-400" />
                    <span className="text-xs text-red-300">{result.validationSummary.errorCount} design error(s) detected — review Validation tab</span>
                  </div>
                ) : result.validationSummary.warningCount > 0 ? (
                  <div className="flex items-center gap-2 rounded-lg bg-amber-500/10 border border-amber-500/30 px-3 py-2 mt-2">
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                    <span className="text-xs text-amber-300">{result.validationSummary.warningCount} warning(s) — review Validation tab</span>
                  </div>
                ) : (
                  <div className="flex items-center gap-2 rounded-lg bg-green-500/10 border border-green-500/30 px-3 py-2 mt-2">
                    <CheckCircle className="h-4 w-4 text-green-400" />
                    <span className="text-xs text-green-300">All validation checks passed</span>
                  </div>
                )}
              </div>

              {/* Score ring */}
              <div className="flex flex-col items-center gap-4">
                <ScoreRing score={result.score.overall} grade={result.score.grade} />
                <div className="w-40 space-y-2">
                  <ScoreBar label="Cost" value={result.score.cost} color={result.score.cost >= 70 ? "bg-green-500" : "bg-amber-500"} />
                  <ScoreBar label="Reliability" value={result.score.reliability} />
                  <ScoreBar label="Security" value={result.score.security} color="bg-blue-500" />
                  <ScoreBar label="Scalability" value={result.score.scalability} color="bg-cyan-500" />
                </div>
              </div>
            </div>
          </div>

          {/* Detail tabs */}
          <div className="rounded-2xl border border-slate-700 bg-slate-900 overflow-hidden">
            {/* Tab bar */}
            <div className="flex border-b border-slate-700/50 overflow-x-auto">
              {([
                { id: "overview", label: "Overview" },
                { id: "tools", label: "Tools" },
                { id: "memory", label: "Memory" },
                { id: "models", label: "Models" },
                { id: "workflows", label: "Workflows" },
                { id: "validation", label: `Validation ${result.validationSummary.errorCount + result.validationSummary.warningCount > 0 ? "⚠" : "✓"}` },
              ] as { id: typeof activeTab; label: string }[]).map(({ id, label }) => (
                <button key={id} onClick={() => setActiveTab(id)}
                  className={cn(
                    "px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors border-b-2",
                    activeTab === id ? "text-violet-300 border-violet-500" : "text-slate-400 border-transparent hover:text-slate-200",
                  )}>
                  {label}
                </button>
              ))}
            </div>

            <div className="p-5">
              {/* Overview */}
              {activeTab === "overview" && (
                <div className="space-y-5">
                  {/* Capabilities */}
                  <div>
                    <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                      <Zap className="h-3.5 w-3.5 text-violet-400" /> Capabilities
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {result.capabilities.map((cap) => (
                        <span key={cap} className="text-xs bg-violet-500/15 text-violet-300 border border-violet-500/20 rounded-full px-2.5 py-1 font-medium">
                          {cap.replace(/_/g, " ")}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Agents */}
                  <div>
                    <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                      <Bot className="h-3.5 w-3.5 text-blue-400" /> Agents
                    </h3>
                    <div className="grid gap-3 sm:grid-cols-2">
                      {result.agents.map((agent) => (
                        <div key={agent.name} className="rounded-xl border border-slate-700 bg-slate-800/50 p-3">
                          <div className="flex items-center gap-2 mb-2">
                            <div className="h-7 w-7 flex items-center justify-center rounded-lg bg-blue-500/10 border border-blue-500/20">
                              <Bot className="h-4 w-4 text-blue-400" />
                            </div>
                            <div>
                              <p className="text-sm font-medium text-white">{agent.name.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}</p>
                              <p className="text-[10px] text-slate-500">Model: {agent.primaryModel}</p>
                            </div>
                          </div>
                          <div className="flex flex-wrap gap-1">
                            {agent.capabilities.slice(0, 3).map((c) => (
                              <span key={c} className="text-[9px] bg-slate-700 text-slate-400 rounded px-1.5 py-0.5">{c.replace(/_/g, " ")}</span>
                            ))}
                            {agent.capabilities.length > 3 && <span className="text-[9px] text-slate-600">+{agent.capabilities.length - 3}</span>}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Cost estimate */}
                  <div className="rounded-xl border border-green-500/20 bg-green-500/5 p-4">
                    <h3 className="text-xs font-semibold text-green-400 uppercase tracking-wider mb-3 flex items-center gap-1.5">
                      <DollarSign className="h-3.5 w-3.5" /> Cost Estimate
                    </h3>
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 text-xs">
                      <div><p className="text-slate-500">Tools/month</p><p className="text-white font-semibold">${formatFixed(result.costEstimate?.toolsMonthlyUsd, 0)}</p></div>
                      <div><p className="text-slate-500">Model per 1k req</p><p className="text-white font-semibold">${formatFixed(result.costEstimate?.modelPer1kRequestsUsd, 3)}</p></div>
                      <div><p className="text-slate-500">Est. monthly (10k req)</p><p className="text-white font-semibold">${formatFixed(result.costEstimate?.estimatedMonthlyAt10kRequests, 0)}</p></div>
                    </div>
                    {result.costEstimate.costTips.length > 0 && (
                      <div className="mt-2 space-y-1">
                        {result.costEstimate.costTips.map((tip, i) => (
                          <p key={i} className="text-[10px] text-green-300">💡 {tip}</p>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Tools */}
              {activeTab === "tools" && (
                <div className="space-y-2">
                  {result.tools.map((t) => (
                    <div key={t.capability} className="flex items-center gap-3 rounded-lg border border-slate-700 bg-slate-800/40 px-4 py-3">
                      <Wrench className="h-4 w-4 text-cyan-400 shrink-0" />
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <p className="text-sm font-medium text-white">{t.name}</p>
                          <span className={cn("text-[9px] rounded px-1.5 py-0.5 font-medium",
                            t.costTier === "free" ? "bg-green-500/20 text-green-400" :
                            t.costTier === "low" ? "bg-blue-500/20 text-blue-400" :
                            "bg-amber-500/20 text-amber-400"
                          )}>{t.costTier}</span>
                        </div>
                        <p className="text-[10px] text-slate-500">For: {t.capability.replace(/_/g, " ")} · {t.reason}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Memory */}
              {activeTab === "memory" && (
                <div className="space-y-2">
                  {result.memorySystems.map((m) => (
                    <div key={m} className="flex items-center gap-3 rounded-lg border border-slate-700 bg-slate-800/40 px-4 py-3">
                      <Brain className="h-4 w-4 text-amber-400 shrink-0" />
                      <p className="text-sm text-white">{m.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}</p>
                    </div>
                  ))}
                </div>
              )}

              {/* Models */}
              {activeTab === "models" && (
                <div className="space-y-3">
                  {result.modelAssignments.map((a) => (
                    <div key={a.role} className="rounded-xl border border-slate-700 bg-slate-800/50 p-4">
                      <div className="flex items-center justify-between mb-2">
                        <p className="text-sm font-medium text-white capitalize">{a.role.replace(/_/g, " ")}</p>
                        <span className="text-[10px] text-slate-500">${formatFixed(a.costPer1k, 3)}/1k reqs</span>
                      </div>
                      <div className="flex items-center gap-4 text-xs">
                        <div><span className="text-slate-500">Primary: </span><span className="text-violet-300 font-mono">{a.primaryModel}</span></div>
                        <div><span className="text-slate-500">Fallback: </span><span className="text-slate-400 font-mono">{a.fallbackModel}</span></div>
                      </div>
                      <p className="text-[10px] text-slate-500 mt-1">{a.reasoning}</p>
                    </div>
                  ))}
                </div>
              )}

              {/* Workflows */}
              {activeTab === "workflows" && (
                <div className="space-y-4">
                  {result.workflows.map((w) => (
                    <div key={w.name} className="rounded-xl border border-slate-700 bg-slate-800/50 p-4">
                      <div className="flex items-center gap-2 mb-3">
                        <GitBranch className="h-4 w-4 text-green-400" />
                        <p className="text-sm font-semibold text-white">{w.displayName}</p>
                        {w.hasHumanApproval && <span className="text-[9px] bg-orange-500/20 text-orange-400 rounded px-1.5 py-0.5">Human Approval</span>}
                        <span className="text-[9px] text-slate-500 ml-auto">{formatFixed(w.estimatedLatencyMs != null ? w.estimatedLatencyMs / 1000 : undefined, 1)}s est.</span>
                      </div>
                      <div className="flex items-center gap-1 flex-wrap">
                        {w.steps.map((step, i) => (
                          <div key={i} className="flex items-center gap-1">
                            <span className={cn(
                              "text-[10px] rounded px-1.5 py-0.5",
                              step.type === "human_approval" ? "bg-orange-500/20 text-orange-300" :
                              step.type === "tool_call" ? "bg-blue-500/20 text-blue-300" :
                              step.type === "reasoning" ? "bg-violet-500/20 text-violet-300" :
                              "bg-slate-700 text-slate-400",
                            )}>
                              {step.step.replace(/_/g, " ")}
                            </span>
                            {i < w.steps.length - 1 && <ArrowRight className="h-2.5 w-2.5 text-slate-600 shrink-0" />}
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Validation */}
              {activeTab === "validation" && (
                <div className="space-y-3">
                  <div className="flex items-center gap-4 text-sm">
                    <span className="text-red-400">{result.validationSummary.errorCount} errors</span>
                    <span className="text-amber-400">{result.validationSummary.warningCount} warnings</span>
                    <span className="text-blue-400">{result.validationSummary.infoCount} info</span>
                    <span className="text-slate-500 ml-auto">Pass rate: {formatFixed(result.validationSummary.errorCount === 0 ? 100 : (1 - result.validationSummary.errorCount / 12) * 100, 0)}%</span>
                  </div>
                  {result.validationSummary.findings.length === 0 ? (
                    <div className="flex items-center gap-2 text-green-400 text-sm">
                      <CheckCircle className="h-5 w-5" /> All validation checks passed
                    </div>
                  ) : (
                    result.validationSummary.findings.map((f, i) => <FindingCard key={i} f={f} />)
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
