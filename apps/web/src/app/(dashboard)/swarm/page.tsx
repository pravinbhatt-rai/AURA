"use client";

import { useState } from "react";
import {
  Users, Sparkles, ArrowRight, Loader2, CheckCircle2,
  XCircle, AlertTriangle, Brain, Zap, Shield, BarChart3,
  Crown, ChevronDown, ChevronUp, ThumbsUp, ThumbsDown,
  MessageSquare, Target, Clock, DollarSign, Activity,
  GitBranch, Cpu,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Member {
  role: string;
  agent_name: string;
  capabilities: string[];
  framework: string;
  voting_weight: number;
}

interface FormResult {
  swarm_name: string;
  domain: string;
  goal: string;
  rationale: string;
  members: Member[];
  consensus_threshold: number;
  voting_strategy: string;
  tasks: { title: string; preferred_role: string; order_index: number }[];
  simulation: {
    consensus_probability: number;
    estimated_latency_ms: number;
    estimated_cost_usd: number;
    predicted_accuracy: number;
    bottleneck_role: string;
    optimization_suggestions: string[];
    risk_factors: string[];
  };
  learned_patterns: { description: string; success_rate: number; recommendation: string }[];
  processing_ms: number;
}

interface SessionResult {
  session_id: string;
  trigger: string;
  observations: { total: number; avg_confidence: number; by_type: Record<string, number> };
  debate: { rounds: number; recommended_action: string; summary: string };
  votes: { total: number; approve_pct: number; weighted_approve: number; strategy: string };
  consensus: {
    outcome: string;
    final_decision: string;
    confidence: number;
    rationale: string;
    is_binding: boolean;
    dissenting_views: string[];
  };
  leader: { name: string; role_domain: string; reason: string };
  tasks: { title: string; role: string }[];
  processing_ms: number;
}

// ─── Role colours ─────────────────────────────────────────────────────────────
const ROLE_COLORS: Record<string, string> = {
  researcher:    "bg-blue-500/20 text-blue-400 border-blue-500/30",
  predictor:     "bg-violet-500/20 text-violet-400 border-violet-500/30",
  risk_analyst:  "bg-red-500/20 text-red-400 border-red-500/30",
  executor:      "bg-green-500/20 text-green-400 border-green-500/30",
  planner:       "bg-amber-500/20 text-amber-400 border-amber-500/30",
  qa:            "bg-cyan-500/20 text-cyan-400 border-cyan-500/30",
  observer:      "bg-slate-500/20 text-slate-400 border-slate-600",
  coordinator:   "bg-pink-500/20 text-pink-400 border-pink-500/30",
  communicator:  "bg-teal-500/20 text-teal-400 border-teal-500/30",
  domain_expert: "bg-orange-500/20 text-orange-400 border-orange-500/30",
  leader:        "bg-yellow-500/20 text-yellow-400 border-yellow-500/30",
};

function MemberCard({ m, isLeader }: { m: Member; isLeader?: boolean }) {
  const colorClass = ROLE_COLORS[m.role] || ROLE_COLORS["observer"];
  return (
    <div className={cn(
      "rounded-xl border p-4 space-y-2 relative",
      isLeader ? "border-amber-500/40 bg-amber-500/5" : "border-slate-700/50 bg-slate-900/60"
    )}>
      {isLeader && (
        <div className="absolute -top-2.5 left-3">
          <Badge className="text-[10px] bg-amber-500/20 text-amber-400 border-amber-500/30">
            <Crown className="h-2.5 w-2.5 mr-1" />Leader
          </Badge>
        </div>
      )}
      <div className="flex items-center justify-between">
        <span className="text-sm font-semibold text-slate-100">{m.agent_name}</span>
        <Badge className={cn("text-[10px] border capitalize", colorClass)}>{m.role.replace("_", " ")}</Badge>
      </div>
      <div className="text-[10px] text-slate-500">{m.framework}</div>
      <div className="flex flex-wrap gap-1">
        {m.capabilities.slice(0, 3).map(c => (
          <span key={c} className="text-[9px] px-1.5 py-0.5 rounded-full bg-slate-800 text-slate-500 capitalize">
            {c.replace(/_/g, " ")}
          </span>
        ))}
      </div>
      <div className="text-[10px] text-slate-600">
        Vote weight: <span className="text-slate-400 font-mono">{m.voting_weight}×</span>
      </div>
    </div>
  );
}

function ConsensusBlock({ consensus }: { consensus: SessionResult["consensus"] }) {
  const outcome = consensus.outcome;
  const styles = {
    approved:            { bg: "bg-green-500/10 border-green-500/30", icon: CheckCircle2, label: "APPROVED", color: "text-green-400" },
    rejected:            { bg: "bg-red-500/10 border-red-500/30",   icon: XCircle,      label: "REJECTED", color: "text-red-400" },
    need_more_evidence:  { bg: "bg-amber-500/10 border-amber-500/30", icon: AlertTriangle, label: "NEED MORE EVIDENCE", color: "text-amber-400" },
    deadlock:            { bg: "bg-slate-700/50 border-slate-600",  icon: AlertTriangle, label: "DEADLOCK",  color: "text-slate-400" },
  };
  const s = styles[outcome as keyof typeof styles] || styles["need_more_evidence"];
  const Icon = s.icon;
  return (
    <div className={cn("rounded-xl border p-5 space-y-3", s.bg)}>
      <div className="flex items-center gap-2">
        <Icon className={cn("h-5 w-5", s.color)} />
        <span className={cn("text-base font-bold tracking-wide", s.color)}>{s.label}</span>
        <Badge className="ml-auto text-xs border-slate-600 text-slate-400">
          {(consensus.confidence * 100).toFixed(0)}% confidence
        </Badge>
      </div>
      <p className="text-sm text-slate-300 leading-relaxed">{consensus.final_decision}</p>
      {consensus.dissenting_views.length > 0 && (
        <div className="border-t border-slate-700 pt-3">
          <p className="text-xs text-slate-500 mb-1">Dissenting views:</p>
          {consensus.dissenting_views.map((d, i) => (
            <p key={i} className="text-xs text-slate-400 italic">"{d}"</p>
          ))}
        </div>
      )}
      <p className="text-[10px] text-slate-600">{consensus.rationale.slice(0, 200)}</p>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const EXAMPLES = [
  "Build me a trading company",
  "Build me a doctor appointment company",
  "Build me an SEO content platform",
  "Build me a crypto hedge fund",
];

export default function SwarmPage() {
  const { projectId } = useActiveProject();
  const [goal, setGoal] = useState("");
  const [formLoading, setFormLoading] = useState(false);
  const [formResult, setFormResult] = useState<FormResult | null>(null);

  // Session
  const [sessionTrigger, setSessionTrigger] = useState("");
  const [sessionLoading, setSessionLoading] = useState(false);
  const [sessionResult, setSessionResult] = useState<SessionResult | null>(null);
  const [swarmId, setSwarmId] = useState<string | null>(null);

  const [expandSim, setExpandSim] = useState(false);
  const [expandTasks, setExpandTasks] = useState(false);
  const [expandPatterns, setExpandPatterns] = useState(false);

  const formSwarm = async () => {
    if (!goal.trim()) { toast.error("Describe your goal"); return; }
    if (!projectId) { toast.error("Select a project first"); return; }
    setFormLoading(true);
    setFormResult(null);
    setSessionResult(null);

    try {
      const res = await apiClient.post("/swarms/form", { project_id: projectId, goal: goal.trim() });
      setFormResult(res.data);

      // Also persist the swarm to DB
      const createRes = await apiClient.post("/swarms/create", {
        project_id: projectId,
        name: res.data.swarm_name,
        goal: goal.trim(),
        domain: res.data.domain,
        consensus_threshold: res.data.consensus_threshold,
        voting_strategy: res.data.voting_strategy,
        members: res.data.members.map((m: Member) => ({
          role: m.role, agent_name: m.agent_name,
          capabilities: m.capabilities, framework: m.framework,
          voting_weight: m.voting_weight,
        })),
      });
      setSwarmId(createRes.data.swarm_id);
      toast.success(`Swarm formed: ${res.data.swarm_name}`);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Formation failed");
    } finally {
      setFormLoading(false);
    }
  };

  const runSession = async () => {
    if (!swarmId) { toast.error("Form a swarm first"); return; }
    if (!sessionTrigger.trim()) { toast.error("Enter a decision trigger"); return; }
    setSessionLoading(true);

    try {
      // Build observations and votes from formed members
      const members = formResult?.members || [];
      const observations = members.map(m => ({
        member_id: m.agent_name,
        agent_name: m.agent_name,
        content: `${m.agent_name} observes: Based on ${m.capabilities[0] || "analysis"} — situation is ${m.role === "risk_analyst" ? "risky" : "favorable"}.`,
        obs_type: m.role === "risk_analyst" ? "risk" : m.role === "predictor" ? "signal" : "fact",
        confidence: 0.7 + m.voting_weight * 0.1,
        evidence: [],
      }));

      const voteMap: Record<string, string> = {
        researcher: "approve", predictor: "approve",
        risk_analyst: "reject", executor: "approve", observer: "abstain",
        planner: "approve", qa: "need_more_evidence", coordinator: "approve",
      };
      const votes = members.map(m => ({
        member_id: m.agent_name, agent_name: m.agent_name,
        vote: voteMap[m.role] || "approve",
        weight: m.voting_weight, confidence: 0.65,
        rationale: `${m.agent_name} votes based on ${m.role} analysis.`,
      }));

      const predictions = members
        .filter(m => m.role === "predictor")
        .map(m => ({
          member_id: m.agent_name, agent_name: m.agent_name,
          claim: `${sessionTrigger} will succeed with high probability`,
          probability: 0.78, confidence: 0.80, time_horizon: "1d",
        }));

      const res = await apiClient.post(`/swarms/${swarmId}/session`, {
        trigger: sessionTrigger.trim(),
        observations, votes, predictions,
      });
      setSessionResult(res.data);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Session failed");
    } finally {
      setSessionLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center">
            <Users className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-slate-100">Swarm Intelligence</h1>
            <p className="text-xs text-slate-500">Observe → Debate → Vote → Decide as a collective</p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="max-w-5xl mx-auto px-6 py-6 space-y-6">

          {/* ── Formation Input ─────────────────────────────────────────────── */}
          <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
            <label className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2 block">
              <Sparkles className="inline h-3 w-3 mr-1 text-violet-400" />
              Describe your goal — Aura assembles the optimal swarm
            </label>
            <div className="flex gap-3">
              <Input
                value={goal} onChange={e => setGoal(e.target.value)}
                placeholder="Build me a trading company..."
                className="bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600"
                onKeyDown={e => e.key === "Enter" && formSwarm()}
              />
              <Button onClick={formSwarm} disabled={formLoading}
                className="bg-violet-600 hover:bg-violet-700 shrink-0 min-w-[120px]">
                {formLoading
                  ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Forming…</>
                  : <><Users className="h-4 w-4 mr-2" />Form Swarm</>
                }
              </Button>
            </div>
            <div className="flex flex-wrap gap-2 mt-3">
              {EXAMPLES.map(ex => (
                <button key={ex} onClick={() => setGoal(ex)}
                  className="text-[10px] px-2.5 py-1 rounded-full bg-slate-800 text-slate-500 hover:text-violet-400 hover:bg-violet-500/10 transition-colors">
                  {ex}
                </button>
              ))}
            </div>
          </div>

          {/* ── Formation Result ─────────────────────────────────────────────── */}
          {formResult && (
            <>
              {/* Swarm meta */}
              <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-5">
                <div className="flex items-start justify-between flex-wrap gap-4">
                  <div>
                    <h2 className="text-lg font-bold text-slate-100">{formResult.swarm_name}</h2>
                    <p className="text-xs text-slate-500 mt-0.5">{formResult.domain} · {formResult.members.length} agents · {formResult.voting_strategy} voting · {(formResult.consensus_threshold * 100).toFixed(0)}% threshold</p>
                    <p className="text-xs text-slate-400 mt-2 max-w-lg">{formResult.rationale}</p>
                  </div>
                  <div className="text-right text-xs text-slate-600">
                    Formed in {formResult.processing_ms.toFixed(0)}ms
                  </div>
                </div>
              </div>

              {/* Members grid */}
              <div>
                <p className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-3">Swarm Members</p>
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
                  {formResult.members.map((m, i) => (
                    <MemberCard key={i} m={m} />
                  ))}
                </div>
              </div>

              {/* Simulation */}
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 overflow-hidden">
                <button onClick={() => setExpandSim(!expandSim)}
                  className="w-full flex items-center justify-between px-5 py-3 hover:bg-slate-800/50 transition-colors">
                  <div className="flex items-center gap-2">
                    <Activity className="h-4 w-4 text-violet-400" />
                    <span className="text-sm font-medium text-slate-200">Pre-run Simulation</span>
                    <Badge className="text-[10px] bg-green-500/20 text-green-400 border-green-500/30">
                      {(formResult.simulation.consensus_probability * 100).toFixed(0)}% consensus prob
                    </Badge>
                  </div>
                  {expandSim ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
                </button>
                {expandSim && (
                  <div className="px-5 pb-5 space-y-4">
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      {[
                        { icon: CheckCircle2, label: "Consensus Prob", value: `${(formResult.simulation.consensus_probability * 100).toFixed(0)}%`, color: "text-green-400" },
                        { icon: Clock, label: "Est. Latency", value: `${formResult.simulation.estimated_latency_ms}ms`, color: "text-blue-400" },
                        { icon: DollarSign, label: "Est. Cost", value: `$${formResult.simulation.estimated_cost_usd.toFixed(4)}`, color: "text-amber-400" },
                        { icon: Target, label: "Pred. Accuracy", value: `${(formResult.simulation.predicted_accuracy * 100).toFixed(0)}%`, color: "text-violet-400" },
                      ].map(({ icon: Icon, label, value, color }) => (
                        <div key={label} className="bg-slate-800 rounded-lg p-3">
                          <Icon className={cn("h-4 w-4 mb-1", color)} />
                          <p className={cn("text-lg font-bold", color)}>{value}</p>
                          <p className="text-[10px] text-slate-500">{label}</p>
                        </div>
                      ))}
                    </div>
                    {formResult.simulation.optimization_suggestions.length > 0 && (
                      <div>
                        <p className="text-xs text-slate-500 mb-2">Optimisation suggestions:</p>
                        {formResult.simulation.optimization_suggestions.map((s, i) => (
                          <p key={i} className="text-xs text-amber-400 flex gap-1.5 mb-1">
                            <Sparkles className="h-3 w-3 mt-0.5 shrink-0" />{s}
                          </p>
                        ))}
                      </div>
                    )}
                    {formResult.simulation.risk_factors.length > 0 && (
                      <div>
                        {formResult.simulation.risk_factors.map((r, i) => (
                          <p key={i} className="text-xs text-red-400 flex gap-1.5 mb-1">
                            <Shield className="h-3 w-3 mt-0.5 shrink-0" />{r}
                          </p>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Task decomposition */}
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 overflow-hidden">
                <button onClick={() => setExpandTasks(!expandTasks)}
                  className="w-full flex items-center justify-between px-5 py-3 hover:bg-slate-800/50 transition-colors">
                  <div className="flex items-center gap-2">
                    <GitBranch className="h-4 w-4 text-violet-400" />
                    <span className="text-sm font-medium text-slate-200">Task Decomposition</span>
                    <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-400">{formResult.tasks.length} tasks</Badge>
                  </div>
                  {expandTasks ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
                </button>
                {expandTasks && (
                  <div className="px-5 pb-5 space-y-2">
                    {formResult.tasks.map((t, i) => (
                      <div key={i} className="flex items-center gap-3 bg-slate-800 rounded-lg px-3 py-2">
                        <span className="text-[10px] font-mono text-slate-600 w-5">{i + 1}</span>
                        <span className="text-xs text-slate-300 flex-1">{t.title}</span>
                        <Badge className={cn("text-[9px] border capitalize", ROLE_COLORS[t.preferred_role] || ROLE_COLORS["observer"])}>
                          {t.preferred_role.replace("_", " ")}
                        </Badge>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Learned patterns */}
              {formResult.learned_patterns.length > 0 && (
                <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 overflow-hidden">
                  <button onClick={() => setExpandPatterns(!expandPatterns)}
                    className="w-full flex items-center justify-between px-5 py-3 hover:bg-slate-800/50 transition-colors">
                    <div className="flex items-center gap-2">
                      <Brain className="h-4 w-4 text-violet-400" />
                      <span className="text-sm font-medium text-slate-200">Learned Patterns</span>
                    </div>
                    {expandPatterns ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
                  </button>
                  {expandPatterns && (
                    <div className="px-5 pb-5 space-y-3">
                      {formResult.learned_patterns.map((p, i) => (
                        <div key={i} className="bg-slate-800 rounded-lg p-3 space-y-1">
                          <div className="flex items-center justify-between">
                            <p className="text-xs text-slate-300">{p.description}</p>
                            <Badge className="text-[10px] bg-green-500/20 text-green-400 border-green-500/30">
                              {(p.success_rate * 100).toFixed(0)}%
                            </Badge>
                          </div>
                          <p className="text-[10px] text-violet-400">→ {p.recommendation}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* ── Decision Session ─────────────────────────────────────────── */}
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                <p className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-3">
                  <MessageSquare className="inline h-3 w-3 mr-1" />
                  Run a Decision Session
                </p>
                <div className="flex gap-3">
                  <Input
                    value={sessionTrigger}
                    onChange={e => setSessionTrigger(e.target.value)}
                    placeholder="Should we buy BTC now? / Execute trading strategy?"
                    className="bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600"
                    onKeyDown={e => e.key === "Enter" && runSession()}
                  />
                  <Button onClick={runSession} disabled={sessionLoading}
                    className="bg-indigo-600 hover:bg-indigo-700 shrink-0 min-w-[120px]">
                    {sessionLoading
                      ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Running…</>
                      : <><Zap className="h-4 w-4 mr-2" />Decide</>
                    }
                  </Button>
                </div>
              </div>
            </>
          )}

          {/* ── Session Result ────────────────────────────────────────────────── */}
          {sessionResult && (
            <div className="space-y-5">
              {/* Phase bar */}
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                <p className="text-xs text-slate-500 mb-4">Collective intelligence pipeline for: <span className="text-slate-300">"{sessionResult.trigger}"</span></p>
                <div className="grid grid-cols-4 gap-3">
                  {[
                    { label: "Observe", icon: BarChart3, val: `${sessionResult.observations.total} obs`, sub: `avg ${(sessionResult.observations.avg_confidence * 100).toFixed(0)}% conf` },
                    { label: "Debate", icon: MessageSquare, val: `${sessionResult.debate.rounds} round(s)`, sub: sessionResult.debate.recommended_action },
                    { label: "Vote", icon: ThumbsUp, val: `${sessionResult.votes.approve_pct.toFixed(0)}% approve`, sub: `${sessionResult.votes.total} votes` },
                    { label: "Consensus", icon: CheckCircle2, val: sessionResult.consensus.outcome.replace("_", " ").toUpperCase(), sub: `${(sessionResult.consensus.confidence * 100).toFixed(0)}% conf` },
                  ].map(({ label, icon: Icon, val, sub }) => (
                    <div key={label} className="text-center bg-slate-800 rounded-lg p-3">
                      <Icon className="h-4 w-4 text-violet-400 mx-auto mb-1" />
                      <p className="text-xs font-medium text-slate-200">{label}</p>
                      <p className="text-sm font-bold text-slate-100 mt-1">{val}</p>
                      <p className="text-[10px] text-slate-500">{sub}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Consensus block */}
              <ConsensusBlock consensus={sessionResult.consensus} />

              {/* Leader + vote breakdown */}
              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
                  <div className="flex items-center gap-2 mb-2">
                    <Crown className="h-4 w-4 text-amber-400" />
                    <span className="text-sm font-medium text-amber-400">Session Leader</span>
                  </div>
                  <p className="text-base font-bold text-slate-100">{sessionResult.leader.name}</p>
                  <p className="text-xs text-slate-500">{sessionResult.leader.role_domain} domain</p>
                  <p className="text-xs text-slate-500 mt-2">{sessionResult.leader.reason.slice(0, 100)}</p>
                </div>
                <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                  <p className="text-sm font-medium text-slate-200 mb-3">Vote Distribution</p>
                  <div className="space-y-2">
                    {[
                      { label: "Approve", pct: sessionResult.votes.approve_pct, color: "bg-green-400" },
                      { label: "Reject",  pct: 100 - sessionResult.votes.approve_pct, color: "bg-red-400" },
                    ].map(({ label, pct, color }) => (
                      <div key={label}>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="text-slate-400">{label}</span>
                          <span className="text-slate-300">{pct.toFixed(0)}%</span>
                        </div>
                        <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                          <div className={cn("h-full rounded-full", color)}
                               style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    ))}
                    <p className="text-[10px] text-slate-600">
                      Weighted: {(sessionResult.votes.weighted_approve * 100).toFixed(1)}% · {sessionResult.votes.strategy} strategy
                    </p>
                  </div>
                </div>
              </div>

              {/* Next tasks */}
              {sessionResult.tasks.length > 0 && (
                <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                  <p className="text-sm font-medium text-slate-200 mb-3 flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-violet-400" />Execution Tasks
                  </p>
                  <div className="grid grid-cols-2 gap-2">
                    {sessionResult.tasks.map((t, i) => (
                      <div key={i} className="flex items-center gap-2 bg-slate-800 rounded-lg px-3 py-2">
                        <span className="text-[10px] font-mono text-slate-600">{i + 1}</span>
                        <span className="text-xs text-slate-300 flex-1 truncate">{t.title}</span>
                        <Badge className={cn("text-[9px] border capitalize shrink-0", ROLE_COLORS[t.role] || ROLE_COLORS["observer"])}>
                          {t.role?.replace("_", " ")}
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <p className="text-[10px] text-slate-600 text-right">
                Total processing: {sessionResult.processing_ms.toFixed(1)}ms
              </p>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
