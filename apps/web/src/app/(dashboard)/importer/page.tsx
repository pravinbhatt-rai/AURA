"use client";

import { useState, useRef, useEffect } from "react";
import {
  Github, Loader2, CheckCircle2, XCircle, AlertTriangle,
  Download, Code2, Package, ChevronDown, ChevronUp,
  Zap, Brain, Wrench, Shield, Cpu, ArrowRight,
  GitBranch, Bot, Sparkles, FileCode, Clock,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface ImportProgress {
  type: "progress" | "complete" | "error" | "ping";
  stage?: string;
  progress_pct?: number;
  message?: string;
  framework?: string;
  compatibility_score?: number;
  deployment_ready?: boolean;
  processing_ms?: number;
}

interface ImportReport {
  job_id: string;
  framework: { primary: string; confidence: number; all: {framework: string; confidence: number}[] };
  capabilities: { name: string; confidence: number }[];
  tools: { name: string; category: string; confidence: number; requires_api_key: boolean }[];
  models: { model_id: string; provider: string; is_local: boolean; estimated_cost_tier: string }[];
  memory_systems: { system: string; memory_type: string }[];
  runtime_profile: { python_version?: string; requires_docker: boolean; requires_gpu: boolean; estimated_memory_mb: number };
  secrets_required: { name: string; secret_type: string; description: string }[];
  validation: { passed: boolean; score: number; issues: { level: string; code: string; message: string }[] };
  compatibility_score: number;
  deployment_readiness: number;
  risk_factors: { level: string; code: string; message: string }[];
  recommendations: string[];
  adapter: { type: string };
  files_analyzed: number;
  lines_analyzed: number;
  quality_report: {
    scores: { readiness_label: string };
    aura_integrations: Record<string, {status: string}>;
  };
}

// ─── Stage definitions ────────────────────────────────────────────────────────

const STAGE_LABELS: Record<string, string> = {
  cloning: "Cloning repository",
  parsing: "Reading file structure",
  detecting_framework: "Detecting framework",
  extracting_capabilities: "Extracting capabilities",
  discovering_tools: "Discovering tools",
  discovering_models: "Discovering AI models",
  discovering_memory: "Discovering memory systems",
  analyzing_runtime: "Analyzing runtime",
  detecting_secrets: "Scanning for secrets",
  validating: "Validating agent",
  computing_compatibility: "Computing compatibility",
  building_package: "Building Aura package",
  generating_adapters: "Generating adapter",
  registering: "Registering with Aura",
  completing: "Finalizing report",
};

const ORDERED_STAGES = Object.keys(STAGE_LABELS);

// ─── Sub-components ───────────────────────────────────────────────────────────

function ScoreGauge({ score, label }: { score: number; label: string }) {
  const color = score >= 80 ? "#4ade80" : score >= 60 ? "#fbbf24" : "#f87171";
  const textColor = score >= 80 ? "text-green-400" : score >= 60 ? "text-amber-400" : "text-red-400";
  const r = 32; const circ = 2 * Math.PI * r;
  const dash = (score / 100) * circ;
  return (
    <div className="flex flex-col items-center gap-1">
      <div className="relative w-20 h-20">
        <svg viewBox="0 0 80 80" className="w-20 h-20 -rotate-90">
          <circle cx="40" cy="40" r={r} fill="none" stroke="#1e293b" strokeWidth="7" />
          <circle cx="40" cy="40" r={r} fill="none" stroke={color} strokeWidth="7"
            strokeDasharray={`${dash} ${circ}`} strokeLinecap="round" />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className={cn("text-xl font-bold", textColor)}>{score.toFixed(0)}</span>
        </div>
      </div>
      <span className="text-xs text-slate-400 text-center leading-tight">{label}</span>
    </div>
  );
}

function StatusBadge({ passed }: { passed: boolean }) {
  return passed
    ? <Badge className="bg-green-500/20 text-green-400 border-green-500/30">Valid</Badge>
    : <Badge className="bg-red-500/20 text-red-400 border-red-500/30">Issues Found</Badge>;
}

function ExpandableSection({ title, icon: Icon, count, children, defaultOpen = false }: {
  title: string; icon: React.ElementType; count?: number; children: React.ReactNode; defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border border-slate-700/50 rounded-lg overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-4 py-3 bg-slate-800/50 hover:bg-slate-800 transition-colors text-left"
      >
        <div className="flex items-center gap-2.5">
          <Icon className="h-4 w-4 text-violet-400" />
          <span className="text-sm font-medium text-slate-200">{title}</span>
          {count !== undefined && (
            <Badge variant="outline" className="text-xs px-1.5 py-0 border-slate-600 text-slate-400">
              {count}
            </Badge>
          )}
        </div>
        {open ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
      </button>
      {open && <div className="p-4 bg-slate-900/50">{children}</div>}
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function ImporterPage() {
  const { projectId } = useActiveProject();
  const [url, setUrl] = useState("");
  const [branch, setBranch] = useState("main");
  const [loading, setLoading] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [stages, setStages] = useState<Record<string, "pending" | "running" | "done">>({});
  const [currentStage, setCurrentStage] = useState<string>("");
  const [progressPct, setProgressPct] = useState(0);
  const [report, setReport] = useState<ImportReport | null>(null);
  const [showPackage, setShowPackage] = useState(false);
  const [showAdapter, setShowAdapter] = useState(false);
  const [packageYaml, setPackageYaml] = useState<string>("");
  const [adapterCode, setAdapterCode] = useState<string>("");
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    return () => { esRef.current?.close(); };
  }, []);

  const startImport = async () => {
    if (!url.trim()) { toast.error("Enter a GitHub URL"); return; }
    if (!projectId) { toast.error("Select a project first"); return; }

    setLoading(true);
    setReport(null);
    setJobId(null);
    setProgressPct(0);
    setCurrentStage("");
    setStages({});

    try {
      const res = await apiClient.post("/imports", {
        project_id: projectId,
        github_url: url.trim(),
        branch: branch.trim() || "main",
      });
      // camelCase transform: job_id → jobId
      const jid = res.data.jobId ?? res.data.job_id;
      setJobId(jid);

      // Read auth token from Zustand store in localStorage
      let token = "";
      try {
        const stored = localStorage.getItem("aura-auth-storage");
        if (stored) {
          const parsed = JSON.parse(stored) as { state?: { accessToken?: string } };
          token = parsed?.state?.accessToken ?? "";
        }
      } catch { /* ignore */ }

      // EventSource doesn't support auth headers — use fetch-based SSE instead
      const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
      const streamUrl = `${apiBase}/api/v1/imports/${jid}/stream`;

      const controller = new AbortController();
      esRef.current = { close: () => controller.abort() } as unknown as EventSource;

      fetch(streamUrl, {
        headers: { "Authorization": `Bearer ${token}` },
        signal: controller.signal,
      }).then(async (response) => {
        const reader = response.body?.getReader();
        const decoder = new TextDecoder();
        if (!reader) { setLoading(false); fetchReport(jid); return; }

        let buf = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          const lines = buf.split("\n");
          buf = lines.pop() ?? "";
          for (const line of lines) {
            if (!line.startsWith("data: ")) continue;
            try {
              const data: ImportProgress = JSON.parse(line.slice(6));
              if (data.type === "ping") continue;

              if (data.type === "progress" && data.stage) {
                setCurrentStage(data.stage);
                setProgressPct(data.progress_pct ?? 0);
                setStages(prev => {
                  const next = { ...prev };
                  for (const s of ORDERED_STAGES) {
                    if (s === data.stage) { next[s] = "running"; break; }
                    next[s] = "done";
                  }
                  return next;
                });
              }

              if (data.type === "complete") {
                setProgressPct(100);
                setStages(prev => {
                  const next = { ...prev };
                  for (const s of ORDERED_STAGES) next[s] = "done";
                  return next;
                });
                controller.abort();
                setLoading(false);
                fetchReport(jid);
                toast.success("Import complete!");
              }

              if (data.type === "error") {
                controller.abort();
                setLoading(false);
                toast.error(data.message ?? "Import failed");
              }
            } catch { /* malformed line */ }
          }
        }
        setLoading(false);
        fetchReport(jid);
      }).catch((err) => {
        if ((err as { name?: string })?.name !== "AbortError") {
          setLoading(false);
          if (jid) fetchReport(jid);
        }
      });

    } catch (err: unknown) {
      setLoading(false);
      const msg = err instanceof Error ? err.message : "Failed to start import";
      toast.error(msg);
    }
  };

  const fetchReport = async (jid: string) => {
    try {
      const [reportRes, pkgRes, adapterRes] = await Promise.allSettled([
        apiClient.get(`/imports/${jid}/report`),
        apiClient.get(`/imports/${jid}/package`, { responseType: "text" }),
        apiClient.get(`/imports/${jid}/adapter`, { responseType: "text" }),
      ]);
      if (reportRes.status === "fulfilled") setReport(reportRes.value.data);
      if (pkgRes.status === "fulfilled") setPackageYaml(pkgRes.value.data);
      if (adapterRes.status === "fulfilled") setAdapterCode(adapterRes.value.data);
    } catch {
      // report may not be available yet if the job failed early
    }
  };

  const downloadText = (content: string, filename: string) => {
    const blob = new Blob([content], { type: "text/plain" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
    a.download = filename; a.click();
  };

  const scoreColor = (s: number) =>
    s >= 80 ? "text-green-400" : s >= 60 ? "text-amber-400" : "text-red-400";

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600">
            <Github className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-100">Universal Agent Importer</h1>
            <p className="text-xs text-slate-500">Import any GitHub agent repo into Aura — detect, analyze, package, deploy</p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="max-w-4xl mx-auto px-6 py-6 space-y-6">

          {/* Input form */}
          <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1.5 block">
                  GitHub Repository URL
                </label>
                <div className="flex gap-3">
                  <div className="relative flex-1">
                    <Github className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <Input
                      value={url}
                      onChange={e => setUrl(e.target.value)}
                      placeholder="https://github.com/langchain-ai/langgraph"
                      className="pl-9 bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600"
                      disabled={loading}
                      onKeyDown={e => e.key === "Enter" && startImport()}
                    />
                  </div>
                  <div className="relative w-36">
                    <GitBranch className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <Input
                      value={branch}
                      onChange={e => setBranch(e.target.value)}
                      placeholder="main"
                      className="pl-9 bg-slate-800 border-slate-700 text-slate-100"
                      disabled={loading}
                    />
                  </div>
                  <Button
                    onClick={startImport}
                    disabled={loading || !url.trim()}
                    className="bg-violet-600 hover:bg-violet-700 min-w-[120px]"
                  >
                    {loading ? (
                      <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Importing…</>
                    ) : (
                      <><ArrowRight className="h-4 w-4 mr-2" />Import</>
                    )}
                  </Button>
                </div>
              </div>

              {/* Example URLs */}
              <div className="flex flex-wrap gap-2 pt-1">
                {[
                  "https://github.com/langchain-ai/langgraph",
                  "https://github.com/joaomdmoura/crewAI",
                  "https://github.com/openai/openai-agents-python",
                ].map(u => (
                  <button key={u} onClick={() => setUrl(u)}
                    className="text-xs text-violet-400/70 hover:text-violet-400 transition-colors underline-offset-2 hover:underline">
                    {u.split("github.com/")[1]}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Progress */}
          {(loading || jobId) && (
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  {loading
                    ? <Loader2 className="h-4 w-4 text-violet-400 animate-spin" />
                    : <CheckCircle2 className="h-4 w-4 text-green-400" />
                  }
                  <span className="text-sm font-medium text-slate-200">
                    {loading ? STAGE_LABELS[currentStage] || "Starting…" : "Complete"}
                  </span>
                </div>
                <span className="text-sm font-mono text-slate-400">{progressPct.toFixed(0)}%</span>
              </div>

              {/* Progress bar */}
              <div className="h-1.5 bg-slate-800 rounded-full mb-5 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-violet-600 to-indigo-500 rounded-full transition-all duration-500"
                  style={{ width: `${progressPct}%` }}
                />
              </div>

              {/* Stage list */}
              <div className="grid grid-cols-3 gap-2">
                {ORDERED_STAGES.map(s => {
                  const state = stages[s] ?? "pending";
                  return (
                    <div key={s} className={cn(
                      "flex items-center gap-2 text-xs px-2 py-1.5 rounded-md transition-colors",
                      state === "done" ? "text-green-400 bg-green-500/10" :
                      state === "running" ? "text-violet-400 bg-violet-500/10 animate-pulse" :
                      "text-slate-600",
                    )}>
                      {state === "done" ? <CheckCircle2 className="h-3 w-3 shrink-0" /> :
                       state === "running" ? <Loader2 className="h-3 w-3 shrink-0 animate-spin" /> :
                       <div className="h-3 w-3 shrink-0 rounded-full border border-slate-700" />
                      }
                      <span className="truncate">{STAGE_LABELS[s]}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Results */}
          {report && (
            <div className="space-y-4">

              {/* Score overview */}
              <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
                <div className="flex flex-col sm:flex-row sm:items-center gap-6">
                  <div className="flex gap-5">
                    <ScoreGauge score={report.compatibility_score ?? 0} label="Compatibility" />
                    <ScoreGauge score={report.deployment_readiness ?? 0} label="Deployment" />
                    <ScoreGauge score={report.validation.score ?? 0} label="Validation" />
                  </div>
                  <div className="flex-1 space-y-3">
                    <div className="flex items-center gap-2.5">
                      <Bot className="h-5 w-5 text-violet-400" />
                      <div>
                        <p className="text-lg font-semibold text-slate-100 capitalize">
                          {report.framework.primary.replace(/_/g, " ")}
                        </p>
                        <p className="text-xs text-slate-500">
                          {report.framework.confidence.toFixed(0)}% confidence · {report.files_analyzed} files · {report.lines_analyzed.toLocaleString()} lines
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <StatusBadge passed={report.validation.passed} />
                      <Badge className={cn("border", report.compatibility_score >= 80
                        ? "bg-green-500/20 text-green-400 border-green-500/30"
                        : report.compatibility_score >= 60
                          ? "bg-amber-500/20 text-amber-400 border-amber-500/30"
                          : "bg-red-500/20 text-red-400 border-red-500/30"
                      )}>
                        {report.quality_report?.scores?.readiness_label ?? "Analyzing"}
                      </Badge>
                      {report.framework.all.slice(1, 3).map(fw => (
                        <Badge key={fw.framework} variant="outline" className="text-xs border-slate-600 text-slate-500">
                          {fw.framework} {fw.confidence.toFixed(0)}%
                        </Badge>
                      ))}
                    </div>

                    {/* Recommendations */}
                    {report.recommendations.length > 0 && (
                      <ul className="space-y-1">
                        {report.recommendations.slice(0, 3).map((r, i) => (
                          <li key={i} className="flex items-start gap-1.5 text-xs text-slate-400">
                            <Sparkles className="h-3 w-3 text-violet-400 mt-0.5 shrink-0" />
                            {r}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              </div>

              {/* Aura integrations */}
              {report.quality_report?.aura_integrations && (
                <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                  <p className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-3">Aura Integrations</p>
                  <div className="grid grid-cols-5 gap-3">
                    {Object.entries(report.quality_report.aura_integrations).map(([key, val]) => (
                      <div key={key} className="flex flex-col items-center gap-1 text-center">
                        <div className={cn("h-2 w-2 rounded-full", val.status === "ready" ? "bg-green-400" : "bg-slate-600")} />
                        <span className="text-xs text-slate-400 capitalize">{key}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Risk factors */}
              {report.risk_factors.length > 0 && (
                <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                    <span className="text-sm font-medium text-amber-400">Risk Factors</span>
                  </div>
                  <div className="space-y-2">
                    {report.risk_factors.map((r, i) => (
                      <div key={i} className="flex items-start gap-2 text-xs">
                        <Badge className={cn("shrink-0", r.level === "high"
                          ? "bg-red-500/20 text-red-400 border-red-500/30"
                          : "bg-amber-500/20 text-amber-400 border-amber-500/30"
                        )}>
                          {r.level}
                        </Badge>
                        <span className="text-slate-400">{r.message}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Detail sections */}
              <div className="space-y-3">

                <ExpandableSection title="Capabilities" icon={Zap} count={report.capabilities.length} defaultOpen>
                  <div className="flex flex-wrap gap-2">
                    {report.capabilities.map(c => (
                      <div key={c.name} className="flex items-center gap-1.5 bg-violet-500/10 rounded-full px-3 py-1">
                        <span className="text-xs text-violet-300 capitalize">{c.name.replace(/_/g, " ")}</span>
                        <span className="text-[10px] text-slate-500">{(c.confidence * 100).toFixed(0)}%</span>
                      </div>
                    ))}
                    {report.capabilities.length === 0 && (
                      <p className="text-xs text-slate-500">No capabilities detected</p>
                    )}
                  </div>
                </ExpandableSection>

                <ExpandableSection title="Tools & Integrations" icon={Wrench} count={report.tools.length}>
                  <div className="grid grid-cols-2 gap-2">
                    {report.tools.map(t => (
                      <div key={t.name} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                        <div>
                          <p className="text-xs font-medium text-slate-200 capitalize">{t.name.replace(/_/g, " ")}</p>
                          <p className="text-[10px] text-slate-500">{t.category}</p>
                        </div>
                        <div className="flex items-center gap-1.5">
                          {t.requires_api_key && (
                            <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-500 px-1">key</Badge>
                          )}
                          <span className="text-[10px] text-slate-600">{(t.confidence * 100).toFixed(0)}%</span>
                        </div>
                      </div>
                    ))}
                    {report.tools.length === 0 && <p className="text-xs text-slate-500">No tools detected</p>}
                  </div>
                </ExpandableSection>

                <ExpandableSection title="AI Models" icon={Brain} count={report.models.length}>
                  <div className="space-y-2">
                    {report.models.map(m => (
                      <div key={m.model_id} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                        <div>
                          <p className="text-xs font-medium text-slate-200">{m.model_id}</p>
                          <p className="text-[10px] text-slate-500">{m.provider}</p>
                        </div>
                        <div className="flex gap-1.5">
                          {m.is_local && <Badge className="text-[10px] bg-green-500/20 text-green-400 border-green-500/30">local</Badge>}
                          <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-500">{m.estimated_cost_tier}</Badge>
                        </div>
                      </div>
                    ))}
                    {report.models.length === 0 && <p className="text-xs text-slate-500">No models detected</p>}
                  </div>
                </ExpandableSection>

                <ExpandableSection title="Secrets Required" icon={Shield} count={report.secrets_required.length}>
                  {report.secrets_required.length > 0 ? (
                    <div className="space-y-2">
                      {report.secrets_required.map(s => (
                        <div key={s.name} className="flex items-start gap-3 bg-slate-800 rounded-lg px-3 py-2">
                          <code className="text-xs font-mono text-amber-400 shrink-0">{s.name}</code>
                          <p className="text-xs text-slate-500">{s.description}</p>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-green-400">No secrets required</p>
                  )}
                </ExpandableSection>

                <ExpandableSection title="Runtime Profile" icon={Cpu}>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    {[
                      ["Python", report.runtime_profile.python_version ?? "—"],
                      ["Memory", `${report.runtime_profile.estimated_memory_mb} MB`],
                      ["Docker", report.runtime_profile.requires_docker ? "Yes" : "No"],
                      ["GPU", report.runtime_profile.requires_gpu ? "Yes" : "No"],
                    ].map(([k, v]) => (
                      <div key={k} className="flex justify-between bg-slate-800 rounded px-3 py-2">
                        <span className="text-slate-500">{k}</span>
                        <span className="text-slate-200 font-mono">{v}</span>
                      </div>
                    ))}
                  </div>
                </ExpandableSection>

                <ExpandableSection title="Validation Results" icon={CheckCircle2}>
                  <div className="space-y-2">
                    {report.validation.issues.length === 0
                      ? <p className="text-xs text-green-400">All checks passed</p>
                      : report.validation.issues.map((issue, i) => (
                        <div key={i} className={cn("flex items-start gap-2 text-xs p-2 rounded-lg",
                          issue.level === "error" ? "bg-red-500/10 text-red-400" :
                          issue.level === "warning" ? "bg-amber-500/10 text-amber-400" :
                          "bg-slate-800 text-slate-400")}>
                          {issue.level === "error" ? <XCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" /> :
                           issue.level === "warning" ? <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" /> :
                           <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5" />}
                          <span>{issue.message}</span>
                        </div>
                      ))
                    }
                  </div>
                </ExpandableSection>
              </div>

              {/* Package & Adapter downloads */}
              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <Package className="h-4 w-4 text-violet-400" />
                      <span className="text-sm font-medium text-slate-200">aura_package.yaml</span>
                    </div>
                    <div className="flex gap-2">
                      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs"
                        onClick={() => setShowPackage(!showPackage)}>
                        {showPackage ? "Hide" : "View"}
                      </Button>
                      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs"
                        onClick={() => downloadText(packageYaml, "aura_package.yaml")}>
                        <Download className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                  {showPackage && (
                    <pre className="text-[10px] font-mono text-slate-300 bg-slate-950 rounded p-3 overflow-x-auto max-h-64 overflow-y-auto">
                      {packageYaml}
                    </pre>
                  )}
                </div>

                <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <FileCode className="h-4 w-4 text-indigo-400" />
                      <span className="text-sm font-medium text-slate-200">Adapter Code</span>
                      <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-500">
                        {report.adapter.type}
                      </Badge>
                    </div>
                    <div className="flex gap-2">
                      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs"
                        onClick={() => setShowAdapter(!showAdapter)}>
                        {showAdapter ? "Hide" : "View"}
                      </Button>
                      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs"
                        onClick={() => downloadText(adapterCode, `aura_adapter_${report.adapter.type}.py`)}>
                        <Download className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                  {showAdapter && (
                    <pre className="text-[10px] font-mono text-slate-300 bg-slate-950 rounded p-3 overflow-x-auto max-h-64 overflow-y-auto">
                      {adapterCode}
                    </pre>
                  )}
                </div>
              </div>

            </div>
          )}

        </div>
      </div>
    </div>
  );
}
