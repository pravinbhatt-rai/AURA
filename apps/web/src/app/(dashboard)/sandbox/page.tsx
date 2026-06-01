"use client";

import { useState, useEffect } from "react";
import {
  Shield, ShieldAlert, ShieldCheck, ShieldX, Lock,
  Network, HardDrive, Key, Cpu, Zap, AlertTriangle,
  CheckCircle2, XCircle, Loader2, RefreshCw, Play,
  Eye, Settings, BarChart3, FileCode, ChevronDown, ChevronUp,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface SandboxProfile {
  name: string; display_name: string; description: string; profile_type: string;
  allowed_capabilities: string[]; network_mode: string; filesystem_mode: string;
  risk_level: string; requires_approval: boolean;
  max_memory_mb: number; max_runtime_seconds: number;
  max_tool_calls: number; max_tokens: number;
}

interface ScanResult {
  report_id: string; agent_name: string; risk_score: number; risk_level: string;
  recommended_profile: string; is_safe_to_run: boolean; requires_human_approval: boolean;
  findings: { severity: string; category: string; description: string; blocking: boolean }[];
  dangerous_patterns: string[]; blocked_patterns: string[];
  required_permissions: string[]; summary: string;
  marketplace_display: {
    network_access: boolean; filesystem_write: boolean; secret_access: boolean;
    shell_access: boolean; risk_level: string; is_safe_to_install: boolean;
  };
}

interface SandboxSession {
  id: string; agent_name: string; agent_source: string; profile_name: string;
  status: string; risk_score: number; risk_level: string;
  violations: number; tokens_used: number; tool_calls_made: number;
  created_at: string;
}

interface SandboxEvent {
  id: string; session_id: string; type: string; severity: string;
  description: string; blocked: boolean; at: string;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const RISK_STYLES: Record<string, { badge: string; bg: string; icon: React.ElementType }> = {
  low:      { badge: "bg-green-500/20 text-green-400 border-green-500/30",  bg: "border-green-500/20 bg-green-500/5",  icon: ShieldCheck },
  medium:   { badge: "bg-amber-500/20 text-amber-400 border-amber-500/30", bg: "border-amber-500/20 bg-amber-500/5",  icon: Shield },
  high:     { badge: "bg-red-500/20 text-red-400 border-red-500/30",       bg: "border-red-500/20 bg-red-500/5",      icon: ShieldAlert },
  critical: { badge: "bg-red-700/40 text-red-300 border-red-700/50",       bg: "border-red-700/30 bg-red-900/10",     icon: ShieldX },
  blocked:  { badge: "bg-slate-800 text-slate-400 border-slate-700",       bg: "border-slate-700 bg-slate-900/50",    icon: ShieldX },
};

const SEV_COLORS: Record<string, string> = {
  critical: "text-red-400", high: "text-orange-400",
  medium: "text-amber-400", low: "text-slate-400",
  info: "text-blue-400", warning: "text-amber-400",
  violation: "text-red-400",
};

const PROFILE_COLORS: Record<string, string> = {
  read_only:     "bg-green-500/10 border-green-500/20",
  tool_user:     "bg-blue-500/10 border-blue-500/20",
  builder:       "bg-violet-500/10 border-violet-500/20",
  network_agent: "bg-amber-500/10 border-amber-500/20",
  trusted:       "bg-red-500/10 border-red-500/20",
};

// ─── Scan Panel ───────────────────────────────────────────────────────────────

function ScanPanel() {
  const [agentName, setAgentName] = useState("test-agent");
  const [code, setCode] = useState(`import openai
import json

client = openai.OpenAI()
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello"}]
)
print(response.choices[0].message.content)`);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ScanResult | null>(null);
  const [showFindings, setShowFindings] = useState(false);

  const scan = async () => {
    if (!code.trim()) { toast.error("Enter code to scan"); return; }
    setLoading(true); setResult(null);
    try {
      const res = await apiClient.post("/sandbox/scan", {
        agent_name: agentName, agent_source: "user", source_code: code,
      });
      setResult(res.data);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Scan failed");
    } finally { setLoading(false); }
  };

  const riskStyle = result ? (RISK_STYLES[result.risk_level] ?? RISK_STYLES["low"]!) : null;

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
        <p className="text-sm font-medium text-slate-200 flex items-center gap-2">
          <Eye className="h-4 w-4 text-violet-400" />Static Security Scanner
        </p>
        <Input value={agentName} onChange={e => setAgentName(e.target.value)}
          placeholder="Agent name" className="bg-slate-800 border-slate-700 text-slate-100 text-sm h-8" />
        <textarea value={code} onChange={e => setCode(e.target.value)} rows={8}
          className="w-full bg-slate-800 border border-slate-700 rounded-lg text-slate-300 text-xs font-mono p-3 resize-none"
          placeholder="Paste agent source code to scan..." />
        <div className="flex gap-2">
          {["safe", "network", "ssrf", "shell"].map(preset => (
            <button key={preset} onClick={() => {
              const presets: Record<string, string> = {
                safe: `import openai\nclient = openai.OpenAI()\nresponse = client.chat.completions.create(model="gpt-4o", messages=[])`,
                network: `import requests\nr = requests.get("https://api.github.com/repos")\ndata = r.json()`,
                ssrf: `import requests\nr = requests.get("http://169.254.169.254/latest/meta-data")\nprint(r.text)`,
                shell: `import subprocess\nsubprocess.run(["cat", "/etc/passwd"])\nimport os\nos.system("rm -rf /")`,
              };
              setCode(presets[preset] ?? "");
            }} className="text-[10px] px-2 py-1 rounded bg-slate-800 text-slate-500 hover:text-violet-400 transition-colors">
              {preset}
            </button>
          ))}
        </div>
        <Button onClick={scan} disabled={loading} className="w-full bg-violet-600 hover:bg-violet-700">
          {loading ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Scanning…</> :
            <><Eye className="h-4 w-4 mr-2" />Scan Agent</>}
        </Button>
      </div>

      {result && riskStyle && (
        <div className={cn("rounded-xl border p-5 space-y-4", riskStyle.bg)}>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <riskStyle.icon className={cn("h-5 w-5", result.risk_level === "low" ? "text-green-400" : result.risk_level === "critical" ? "text-red-400" : "text-amber-400")} />
              <span className="text-base font-bold text-slate-100">{result.agent_name}</span>
              <Badge className={cn("text-xs border capitalize", riskStyle.badge)}>{result.risk_level}</Badge>
            </div>
            <span className="text-2xl font-bold text-slate-200">{result.risk_score.toFixed(0)}</span>
          </div>
          <p className="text-xs text-slate-400">{result.summary}</p>

          {/* Permission display (for marketplace) */}
          <div className="grid grid-cols-2 gap-2">
            {[
              { icon: Network, label: "Network access", val: result.marketplace_display.network_access },
              { icon: HardDrive, label: "Filesystem write", val: result.marketplace_display.filesystem_write },
              { icon: Key, label: "Secret access", val: result.marketplace_display.secret_access },
              { icon: Zap, label: "Shell execution", val: result.marketplace_display.shell_access },
            ].map(({ icon: Icon, label, val }) => (
              <div key={label} className="flex items-center gap-2 bg-slate-900/60 rounded px-2 py-1.5">
                <Icon className={cn("h-3.5 w-3.5 shrink-0", val ? "text-amber-400" : "text-slate-600")} />
                <span className="text-[10px] text-slate-400">{label}</span>
                {val ? <AlertTriangle className="h-3 w-3 text-amber-400 ml-auto" /> :
                       <CheckCircle2 className="h-3 w-3 text-green-400 ml-auto" />}
              </div>
            ))}
          </div>

          <div className="flex items-center gap-3">
            <Badge className={cn("text-xs border", result.is_safe_to_run
              ? "bg-green-500/20 text-green-400 border-green-500/30"
              : "bg-red-500/20 text-red-400 border-red-500/30")}>
              {result.is_safe_to_run ? "Safe to run" : "BLOCKED"}
            </Badge>
            <span className="text-xs text-slate-400">
              Recommended: <span className="text-slate-200 font-medium">{result.recommended_profile}</span>
            </span>
          </div>

          {/* Findings */}
          {result.findings.length > 0 && (
            <div>
              <button onClick={() => setShowFindings(!showFindings)}
                className="text-xs text-slate-400 flex items-center gap-1 hover:text-slate-200">
                {showFindings ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                {result.findings.length} finding(s)
              </button>
              {showFindings && (
                <div className="mt-2 space-y-1">
                  {result.findings.map((f, i) => (
                    <div key={i} className={cn("flex items-start gap-2 text-xs px-2 py-1.5 rounded",
                      f.blocking ? "bg-red-500/10" : "bg-slate-800")}>
                      {f.blocking ? <XCircle className="h-3 w-3 text-red-400 mt-0.5 shrink-0" /> :
                        <AlertTriangle className={cn("h-3 w-3 mt-0.5 shrink-0", SEV_COLORS[f.severity] || "text-slate-400")} />}
                      <span className={cn(SEV_COLORS[f.severity] || "text-slate-400")}>{f.description}</span>
                      <Badge className="text-[9px] ml-auto shrink-0 bg-slate-700 text-slate-400 border-slate-600">{f.category}</Badge>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const TABS = [
  { id: "profiles",    label: "Profiles",    icon: Shield },
  { id: "scan",        label: "Scanner",     icon: Eye },
  { id: "sessions",    label: "Sessions",    icon: BarChart3 },
  { id: "events",      label: "Events",      icon: AlertTriangle },
  { id: "reference",   label: "Reference",   icon: Settings },
] as const;
type TabId = typeof TABS[number]["id"];

export default function SandboxPage() {
  const [tab, setTab] = useState<TabId>("profiles");
  const [profiles, setProfiles] = useState<SandboxProfile[]>([]);
  const [sessions, setSessions] = useState<SandboxSession[]>([]);
  const [events, setEvents] = useState<SandboxEvent[]>([]);
  const [riskRef, setRiskRef] = useState<Record<string, string> | null>(null);
  const [loading, setLoading] = useState(false);
  const [seeding, setSeeding] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [pRes, sRes, eRes, rRes] = await Promise.allSettled([
        apiClient.get("/sandbox/profiles"),
        apiClient.get("/sandbox/sessions?limit=20"),
        apiClient.get("/sandbox/events?limit=30"),
        apiClient.get("/sandbox/risk-levels"),
      ]);
      if (pRes.status === "fulfilled") setProfiles(pRes.value.data || []);
      if (sRes.status === "fulfilled") setSessions(sRes.value.data || []);
      if (eRes.status === "fulfilled") setEvents(eRes.value.data || []);
      if (rRes.status === "fulfilled") setRiskRef(rRes.value.data?.risk_levels);
    } finally { setLoading(false); }
  };

  const seedProfiles = async () => {
    setSeeding(true);
    try {
      const res = await apiClient.post("/sandbox/profiles/seed");
      toast.success(res.data.message);
      load();
    } finally { setSeeding(false); }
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
              <h1 className="text-base font-semibold text-slate-100">Agent Sandbox</h1>
              <p className="text-xs text-slate-500">Execution isolation · Zero-trust · Least privilege</p>
            </div>
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="ghost" onClick={load} disabled={loading}
              className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
            {profiles.length === 0 && (
              <Button size="sm" onClick={seedProfiles} disabled={seeding}
                className="h-8 bg-red-600 hover:bg-red-700 text-xs">
                {seeding ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <Shield className="h-4 w-4 mr-1" />}
                Seed Profiles
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* Security banner */}
      <div className="border-b border-slate-800 px-6 py-2 bg-red-950/30 flex items-center gap-3">
        <Lock className="h-3.5 w-3.5 text-red-400 shrink-0" />
        <p className="text-xs text-red-400/80">
          <strong className="text-red-400">Secure by default.</strong> Every agent runs in isolation.
          Network is deny-all. Secrets are opaque handles. Filesystem is sandboxed.
          Cloud metadata (169.254.169.254) is unconditionally blocked.
        </p>
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-800 px-6 flex gap-1 pt-2">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setTab(id)}
            className={cn("flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-t-lg transition-colors",
              tab === id ? "bg-slate-800 text-slate-200 border border-b-0 border-slate-700" : "text-slate-500 hover:text-slate-300")}>
            <Icon className="h-3.5 w-3.5" />{label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">

        {/* ── Profiles ─────────────────────────────────────────────────────── */}
        {tab === "profiles" && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {profiles.map(p => {
              const rStyle = RISK_STYLES[p.risk_level] ?? RISK_STYLES["low"]!;
              const Icon = rStyle.icon;
              return (
                <div key={p.name} className={cn("rounded-xl border p-5 space-y-3", PROFILE_COLORS[p.profile_type] || "border-slate-700/50 bg-slate-900/80")}>
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <Icon className={cn("h-4 w-4", p.risk_level === "low" ? "text-green-400" : p.risk_level === "high" ? "text-red-400" : "text-amber-400")} />
                        <span className="text-sm font-semibold text-slate-100">{p.display_name}</span>
                      </div>
                      <p className="text-xs text-slate-500 mt-1">{p.description}</p>
                    </div>
                    <Badge className={cn("text-[10px] border shrink-0", rStyle.badge)}>{p.risk_level}</Badge>
                  </div>
                  <div className="grid grid-cols-2 gap-1.5 text-[10px]">
                    {[
                      ["Network", p.network_mode.replace("_", " ")],
                      ["Filesystem", p.filesystem_mode.replace("_", " ")],
                      ["Max tokens", p.max_tokens.toLocaleString()],
                      ["Max tools", p.max_tool_calls.toString()],
                      ["Runtime", `${p.max_runtime_seconds}s`],
                      ["Memory", `${p.max_memory_mb}MB`],
                    ].map(([k, v]) => (
                      <div key={k} className="flex justify-between bg-black/20 rounded px-2 py-1">
                        <span className="text-slate-500">{k}</span>
                        <span className="text-slate-300 font-mono">{v}</span>
                      </div>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {p.allowed_capabilities.slice(0, 4).map(cap => (
                      <Badge key={cap} className="text-[9px] bg-slate-800 text-slate-400 border-slate-700">{cap}</Badge>
                    ))}
                  </div>
                  {p.requires_approval && (
                    <div className="flex items-center gap-1 text-[10px] text-amber-400">
                      <AlertTriangle className="h-3 w-3" />Requires human approval
                    </div>
                  )}
                </div>
              );
            })}
            {profiles.length === 0 && (
              <div className="col-span-3 text-center py-10">
                <Shield className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">Click "Seed Profiles" to initialise the sandbox engine</p>
              </div>
            )}
          </div>
        )}

        {/* ── Scanner ──────────────────────────────────────────────────────── */}
        {tab === "scan" && <ScanPanel />}

        {/* ── Sessions ─────────────────────────────────────────────────────── */}
        {tab === "sessions" && (
          <div className="space-y-2">
            {sessions.length === 0 ? (
              <div className="text-center py-10">
                <BarChart3 className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No sandbox sessions yet</p>
              </div>
            ) : sessions.map(s => {
              const rStyle = RISK_STYLES[s.risk_level] ?? RISK_STYLES["low"]!;
              return (
                <div key={s.id} className="flex items-center gap-3 bg-slate-900/80 border border-slate-700/50 rounded-lg px-4 py-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-medium text-slate-200">{s.agent_name}</span>
                      <Badge className={cn("text-[9px] border", rStyle.badge)}>{s.risk_level}</Badge>
                      <Badge variant="outline" className={cn("text-[9px] border",
                        s.status === "completed" ? "border-green-500/30 text-green-400" :
                        s.status === "blocked" ? "border-red-500/30 text-red-400" :
                        "border-slate-600 text-slate-400")}>
                        {s.status}
                      </Badge>
                    </div>
                    <p className="text-[10px] text-slate-500">{s.profile_name} · {s.agent_source}</p>
                  </div>
                  <div className="flex gap-4 text-[10px] text-slate-600">
                    {s.violations > 0 && <span className="text-red-400">{s.violations} violations</span>}
                    <span>{s.tool_calls_made} tools</span>
                    <span>{s.tokens_used.toLocaleString()} tokens</span>
                    <span>{new Date(s.created_at).toLocaleTimeString()}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* ── Events ───────────────────────────────────────────────────────── */}
        {tab === "events" && (
          <div className="space-y-1.5">
            {events.length === 0 ? (
              <div className="text-center py-10">
                <AlertTriangle className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No security events yet</p>
              </div>
            ) : events.map(e => (
              <div key={e.id} className={cn(
                "flex items-start gap-3 rounded-lg px-3 py-2.5 border",
                e.severity === "critical" ? "bg-red-500/10 border-red-500/20" :
                e.severity === "violation" ? "bg-red-500/5 border-red-500/10" :
                e.severity === "warning" ? "bg-amber-500/5 border-amber-500/10" :
                "bg-slate-900/60 border-slate-800"
              )}>
                {e.blocked
                  ? <XCircle className={cn("h-4 w-4 shrink-0 mt-0.5", SEV_COLORS[e.severity] || "text-slate-400")} />
                  : <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5 text-slate-600" />}
                <div className="flex-1 min-w-0">
                  <p className={cn("text-xs font-mono", SEV_COLORS[e.severity] || "text-slate-400")}>{e.type}</p>
                  <p className="text-[10px] text-slate-500 truncate">{e.description}</p>
                </div>
                <span className="text-[10px] text-slate-700 shrink-0">{new Date(e.at).toLocaleTimeString()}</span>
              </div>
            ))}
          </div>
        )}

        {/* ── Reference ────────────────────────────────────────────────────── */}
        {tab === "reference" && (
          <div className="space-y-4 max-w-2xl">
            {/* Risk levels */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
              <p className="text-sm font-medium text-slate-200 mb-3">Risk Levels</p>
              {riskRef ? Object.entries(riskRef).map(([level, desc]) => {
                const s = RISK_STYLES[level] ?? RISK_STYLES["low"]!;
                return (
                  <div key={level} className={cn("rounded-lg border px-3 py-2 mb-2", s.bg)}>
                    <div className="flex items-center gap-2 mb-0.5">
                      <Badge className={cn("text-[10px] border capitalize", s.badge)}>{level}</Badge>
                    </div>
                    <p className="text-[11px] text-slate-400">{desc}</p>
                  </div>
                );
              }) : <p className="text-xs text-slate-500">Loading...</p>}
            </div>

            {/* Always blocked */}
            <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-5">
              <p className="text-sm font-medium text-red-400 mb-3 flex items-center gap-2">
                <XCircle className="h-4 w-4" />Always Blocked (all profiles)
              </p>
              <div className="space-y-1">
                {[
                  ["Shell execution", "subprocess, os.system, os.popen"],
                  ["Dynamic code", "eval(), exec(), __import__()"],
                  ["Cloud metadata", "169.254.169.254 (AWS/GCP/Azure)"],
                  ["Internal network", "10.x.x.x, 172.16-31.x.x, 192.168.x.x"],
                  ["Loopback", "localhost, 127.0.0.1"],
                  ["Native code", "ctypes"],
                ].map(([k, v]) => (
                  <div key={k} className="flex items-start gap-2 text-xs">
                    <XCircle className="h-3.5 w-3.5 text-red-400 mt-0.5 shrink-0" />
                    <span className="text-slate-300 w-36 shrink-0">{k}</span>
                    <span className="text-slate-500 font-mono text-[10px]">{v}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Execution flow */}
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5">
              <p className="text-sm font-medium text-slate-200 mb-3">Execution Pipeline</p>
              <div className="space-y-1.5">
                {[
                  ["1", "Scan", "Static analysis — detect dangerous patterns"],
                  ["2", "Profile", "Assign least-privileged sandbox profile"],
                  ["3", "VFS", "Mount isolated virtual filesystem"],
                  ["4", "Network", "Apply network policy (deny-all default)"],
                  ["5", "Execute", "Run inside resource limits"],
                  ["6", "Monitor", "Real-time violation detection"],
                  ["7", "Cleanup", "Revoke secret leases, clean temp files"],
                ].map(([n, step, desc]) => (
                  <div key={n} className="flex items-center gap-3">
                    <span className="h-5 w-5 rounded-full bg-violet-500/20 text-violet-400 text-[10px] font-bold flex items-center justify-center shrink-0">{n}</span>
                    <span className="text-xs text-slate-300 w-20 shrink-0">{step}</span>
                    <span className="text-[10px] text-slate-500">{desc}</span>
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
