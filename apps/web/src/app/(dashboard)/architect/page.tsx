"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import {
  Terminal, Loader2, Download, Send,
  CheckCircle, Circle, Play, Rocket, FileCode, Code2,
  Package, FileText, Bot, Cpu, RotateCcw, FlaskConical,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";
import JSZip from "jszip";

// ─── Types ────────────────────────────────────────────────────────────────────

type Stage =
  | "start"       // Initial input
  | "interview"   // LLM asking questions
  | "planning"    // LLM thinking + planning
  | "confirming"  // Show plan, wait for approval
  | "building"    // 15-phase factory running
  | "running";    // Agent is live, full runtime chat

interface ChatMessage {
  role: "user" | "assistant" | "system" | "think";
  content: string;
  streaming?: boolean;
}

interface QA { q: string; a: string; }
interface GeneratedFile { name: string; content: string; }

interface PhaseState {
  id: number;
  label: string;
  status: "idle" | "active" | "done";
}

const BUILD_PHASES: PhaseState[] = [
  { id: 1,  label: "Discovery",    status: "idle" },
  { id: 2,  label: "Requirements", status: "idle" },
  { id: 3,  label: "Research",     status: "idle" },
  { id: 4,  label: "Architecture", status: "idle" },
  { id: 5,  label: "Commands",     status: "idle" },
  { id: 6,  label: "Agent Core",   status: "idle" },
  { id: 7,  label: "CLI",          status: "idle" },
  { id: 8,  label: "Telegram",     status: "idle" },
  { id: 9,  label: "Memory",       status: "idle" },
  { id: 10, label: "Tools",        status: "idle" },
  { id: 11, label: "REST API",     status: "idle" },
  { id: 12, label: "Docker",       status: "idle" },
  { id: 13, label: "Validation",   status: "idle" },
  { id: 14, label: "Deployment",   status: "idle" },
  { id: 15, label: "Complete",     status: "idle" },
];

function fileIcon(name: string) {
  if (name.endsWith(".py"))  return <FileCode className="h-3 w-3 text-blue-400" />;
  if (name.endsWith(".md"))  return <FileText className="h-3 w-3 text-green-400" />;
  if (name === "Dockerfile") return <Package className="h-3 w-3 text-cyan-400" />;
  if (name.endsWith(".yml") || name.endsWith(".yaml")) return <Code2 className="h-3 w-3 text-amber-400" />;
  return <FileText className="h-3 w-3 text-slate-400" />;
}

// ─── Main ─────────────────────────────────────────────────────────────────────

export default function ArchitectPage() {
  const { projectId } = useActiveProject();

  // ── Global state ──────────────────────────────────────────────────────────
  const [stage, setStage] = useState<Stage>("start");

  // Start input
  const [initDesc, setInitDesc] = useState("");

  // Interview
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [qaHistory, setQaHistory] = useState<QA[]>([]);
  const [currentQuestion, setCurrentQuestion] = useState("");
  const [input, setInput] = useState("");
  const [aiWorking, setAiWorking] = useState(false);

  // Planning
  const [planText, setPlanText] = useState("");
  const [agentName, setAgentName] = useState("");
  const [, setPlanThinking] = useState("");

  // Builder
  const [phases, setPhases] = useState<PhaseState[]>(BUILD_PHASES.map(p => ({ ...p })));
  const [buildLogs, setBuildLogs] = useState<string[]>([]);
  const [files, setFiles] = useState<GeneratedFile[]>([]);
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const [streamingFile, setStreamingFile] = useState("");
  const [builderOpen, setBuilderOpen] = useState(false);

  // Runtime
  const [deployJson, setDeployJson] = useState<Record<string, unknown> | null>(null);
  const [runtimeHistory, setRuntimeHistory] = useState<{ role: string; content: string }[]>([]);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const fileBuffers = useRef<Record<string, string[]>>({});

  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

  const getToken = useCallback(() => {
    try {
      const s = localStorage.getItem("aura-auth-storage");
      return s ? (JSON.parse(s) as { state?: { accessToken?: string } }).state?.accessToken ?? "" : "";
    } catch { return ""; }
  }, []);

  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);
  useEffect(() => { logsEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [buildLogs]);

  const addMsg = (role: ChatMessage["role"], content: string, streaming = false) => {
    setMessages(prev => [...prev, { role, content, streaming }]);
  };

  const updateLastMsg = (content: string, done = false) => {
    setMessages(prev => {
      const next = [...prev];
      const last = next[next.length - 1];
      if (last?.streaming) next[next.length - 1] = { ...last, content, streaming: !done };
      return next;
    });
  };

  // ── Stream helper ─────────────────────────────────────────────────────────
  const streamSSE = async (
    endpoint: string,
    body: Record<string, unknown>,
    onEvent: (evt: Record<string, unknown>) => void,
  ) => {
    const resp = await fetch(`${apiBase}/api/v1/architect/${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Authorization": `Bearer ${getToken()}` },
      body: JSON.stringify(body),
    });
    if (!resp.ok) throw new Error(`${resp.status} ${resp.statusText}`);
    const reader = resp.body?.getReader();
    const decoder = new TextDecoder();
    if (!reader) return;
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const lines = buf.split("\n");
      buf = lines.pop() ?? "";
      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        try { onEvent(JSON.parse(line.slice(6))); } catch { /* skip */ }
      }
    }
  };

  // ── STAGE: start ──────────────────────────────────────────────────────────
  const beginInterview = async () => {
    if (!initDesc.trim()) return;
    setStage("interview");
    setMessages([
      { role: "system", content: `Building: **${initDesc}**` },
      { role: "assistant", content: "Let me understand your requirements before we start building. I'll ask a few targeted questions.", streaming: false },
    ]);
    setAiWorking(true);
    try {
      await askNextQuestion([]);
    } finally {
      setAiWorking(false);
    }
  };

  const askNextQuestion = async (currentQA: QA[]) => {
    setAiWorking(true);
    addMsg("assistant", "", true);
    let question = "";

    await streamSSE("interview", { description: initDesc, previous_answers: currentQA }, (evt) => {
      const e = evt as { type: string; content: string };
      if (e.type === "think") { updateLastMsg(`*${e.content}*`); }
      if (e.type === "question") {
        question = e.content;
        updateLastMsg(e.content, true);
        setCurrentQuestion(e.content);
      }
      if (e.type === "summary") {
        question = "__summary__";
        updateLastMsg(e.content, true);
        setCurrentQuestion("__summary__");
      }
    });

    if (question === "__summary__") {
      addMsg("assistant", "I have everything I need. Let me create a build plan now.", false);
      setStage("planning");
      await runPlanning(currentQA);
    }
    setAiWorking(false);
  };

  // ── STAGE: interview ──────────────────────────────────────────────────────
  const submitAnswer = async () => {
    if (!input.trim() || aiWorking) return;
    const answer = input.trim();
    setInput("");
    addMsg("user", answer);
    const newQA = [...qaHistory, { q: currentQuestion, a: answer }];
    setQaHistory(newQA);
    await askNextQuestion(newQA);
  };

  // ── STAGE: planning ───────────────────────────────────────────────────────
  const runPlanning = async (qa: QA[]) => {
    setStage("planning");
    addMsg("assistant", "", true);
    let thinkBuf = "";
    let planBuf = "";
    let tokenBuf = "";

    await streamSSE("plan", { description: initDesc, answers: qa }, (evt) => {
      const e = evt as { type?: string; content?: string };
      if (e.type === "token") {
        tokenBuf += e.content ?? "";
        updateLastMsg(`\`\`\`thinking\n${tokenBuf}\n\`\`\``);
      }
      if (e.type === "thinking") { thinkBuf = e.content ?? ""; setPlanThinking(thinkBuf); }
      if (e.type === "plan") {
        planBuf = e.content ?? "";
        setPlanText(planBuf);
        updateLastMsg(`**My plan:**\n\`\`\`\n${planBuf}\n\`\`\``, true);
      }
      if (e.type === "agent_name" && e.content) { setAgentName(e.content); }
    });

    addMsg("assistant", "Does this look right? Type **build** to start, or tell me what to change.", false);
    setStage("confirming");
  };

  // ── STAGE: confirming ─────────────────────────────────────────────────────
  const handleConfirmInput = async () => {
    if (!input.trim() || aiWorking) return;
    const val = input.trim().toLowerCase();
    setInput("");
    addMsg("user", val);

    if (val === "build" || val === "yes" || val === "go" || val === "ok" || val === "start") {
      addMsg("assistant", `Starting build of **${agentName || "your agent"}**. Opening builder terminal…`, false);
      setBuilderOpen(true);
      setStage("building");
      await runFactory();
    } else {
      // User wants changes — restart planning with the feedback
      const revised = [...qaHistory, { q: "Revision request", a: val }];
      setQaHistory(revised);
      addMsg("assistant", "Got it, revising the plan…", false);
      setStage("planning");
      await runPlanning(revised);
    }
  };

  // ── STAGE: building ───────────────────────────────────────────────────────
  const runFactory = async () => {
    setBuildLogs([]);
    setFiles([]);
    setPhases(BUILD_PHASES.map(p => ({ ...p })));
    fileBuffers.current = {};

    const addLog = (text: string) => setBuildLogs(prev => [...prev, text]);

    try {
      await streamSSE("factory", {
        project_id: projectId ?? "00000000-0000-0000-0000-000000000000",
        description: initDesc,
        include_telegram: true,
        include_rest: true,
        scale: "single",
      }, (evt) => {
        const e = evt as { phase?: number; label?: string; type?: string; content?: string; filename?: string; agent_name?: string; deploy_json?: Record<string, unknown> };

        if (e.phase) {
          setPhases(prev => prev.map(p => {
            if (p.id === e.phase) return { ...p, status: "active" };
            if (p.id < (e.phase ?? 0)) return { ...p, status: "done" };
            return p;
          }));
        }

        if (e.type === "log" && e.content) addLog(e.content);

        if (e.type === "token" && e.filename) {
          setStreamingFile(e.filename);
          const key = e.filename;
          if (!fileBuffers.current[key]) fileBuffers.current[key] = [];
          fileBuffers.current[key].push(e.content ?? "");
          const full = fileBuffers.current[key].join("");
          setFiles(prev => {
            const idx = prev.findIndex(f => f.name === key);
            if (idx >= 0) { const n = [...prev]; n[idx] = { name: key, content: full }; return n; }
            return [...prev, { name: key, content: full }];
          });
          setSelectedFile(sf => sf ?? key);
        }

        if (e.type === "file" && e.filename && e.content) {
          setStreamingFile("");
          setFiles(prev => {
            const idx = prev.findIndex(f => f.name === e.filename!);
            if (idx >= 0) { const n = [...prev]; n[idx] = { name: e.filename!, content: e.content! }; return n; }
            return [...prev, { name: e.filename!, content: e.content! }];
          });
          setSelectedFile(sf => sf ?? e.filename!);
        }

        if (e.type === "done") {
          setPhases(prev => prev.map(p => ({ ...p, status: "done" })));
          if (e.agent_name) setAgentName(e.agent_name);
          if (e.deploy_json) setDeployJson(e.deploy_json);
          setStreamingFile("");
          addLog("");
          addLog("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
          addLog(`  ${e.agent_name ?? agentName} is READY`);
          addLog("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");

          setStage("running");
          addMsg("assistant", [
            `✅ **${e.agent_name ?? agentName} is built and ready.**`,
            "",
            "You can now talk to your agent directly here. Try:",
            "- `/start` — Initialize the agent",
            "- `/status` — Show runtime status",
            "- `/help` — List all commands",
            "- `/task <anything>` — Execute a task",
            "",
            "Or just type naturally — I'll handle it.",
          ].join("\n"), false);
        }
      });
    } catch (e: unknown) {
      addLog(`Error: ${e instanceof Error ? e.message : String(e)}`);
      toast.error("Build failed");
      setStage("confirming");
    }
  };

  // ── STAGE: running — chat with the agent ──────────────────────────────────
  const sendRuntimeMessage = async () => {
    if (!input.trim() || aiWorking) return;
    const msg = input.trim();
    setInput("");
    addMsg("user", msg);
    setAiWorking(true);
    addMsg("assistant", "", true);
    let buf = "";

    const newHistory = [...runtimeHistory, { role: "user", content: msg }];
    setRuntimeHistory(newHistory);

    try {
      await streamSSE("runtime-chat", {
        message: msg,
        agent_name: agentName || "agent",
        agent_description: initDesc,
        agent_plan: planText,
        history: newHistory.slice(-10),
      }, (evt) => {
        const e = evt as { content?: string; done?: boolean };
        if (e.content) {
          buf += e.content;
          updateLastMsg(buf);
        }
        if (e.done) {
          updateLastMsg(buf, true);
          setRuntimeHistory(prev => [...prev, { role: "assistant", content: buf }]);
        }
      });
    } catch {
      updateLastMsg("Agent unreachable.", true);
    } finally {
      setAiWorking(false);
    }
  };

  const handleSend = () => {
    if (stage === "interview") submitAnswer();
    else if (stage === "confirming") handleConfirmInput();
    else if (stage === "running") sendRuntimeMessage();
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  };

  const reset = () => {
    setStage("start"); setInitDesc(""); setMessages([]); setQaHistory([]);
    setCurrentQuestion(""); setInput(""); setPlanText(""); setAgentName("");
    setPlanThinking(""); setPhases(BUILD_PHASES.map(p => ({ ...p, status: "idle" })));
    setBuildLogs([]); setFiles([]); setSelectedFile(null); setStreamingFile("");
    setBuilderOpen(false); setDeployJson(null); setRuntimeHistory([]);
    fileBuffers.current = {};
  };

  // ── Download all files as a zip ───────────────────────────────────────────
  const downloadAll = async () => {
    if (files.length === 0) { toast.error("No files to download yet"); return; }
    try {
      const zip = new JSZip();
      const folder = zip.folder(agentName || "agent") ?? zip;
      files.forEach(({ name, content }) => folder.file(name, content));
      const blob = await zip.generateAsync({ type: "blob", compression: "DEFLATE" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${agentName || "agent"}.zip`;
      a.click();
      toast.success(`Downloaded ${files.length} files as ${agentName || "agent"}.zip`);
    } catch (e: unknown) {
      // Fallback: sequential single-file downloads with delay
      toast.error("Zip failed, downloading individually…");
      for (let i = 0; i < files.length; i++) {
        const f = files[i];
        if (!f) continue;
        await new Promise(r => setTimeout(r, i * 300));
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([f.content], { type: "text/plain" }));
        a.download = f.name; a.click();
      }
    }
  };

  // ── Deploy to Aura ────────────────────────────────────────────────────────
  const [deploying, setDeploying] = useState(false);
  const [deployedUrl, setDeployedUrl] = useState<string>("");

  const deployNow = async () => {
    if (!projectId) { toast.error("Select a project first"); return; }
    setDeploying(true);
    try {
      // Build a proper CreateDeploymentBody payload
      // Spread deployJson first, then override critical fields with live values
      const payload = Object.assign(
        {
          framework: "custom",
          deployment_type: "service",
          sandbox_profile: "tool_user",
          tool_names: [] as string[],
          memory_scopes: ["workspace"],
          replica_count: 1,
        },
        deployJson ?? {},
        {
          // Always override with correct live values
          project_id: projectId,
          agent_name: agentName || "generated-agent",
          description: initDesc.slice(0, 200),
        }
      );
      const r = await apiClient.post("/deployments", payload);
      const url: string = r.data?.publicUrl ?? r.data?.public_url ?? r.data?.endpoint_url ?? "";
      setDeployedUrl(url || agentName);
      addMsg("assistant", [
        `✅ **${agentName} deployed successfully!**`,
        url ? `\n🌐 Endpoint: \`${url}\`` : "",
        `\nDeployment ID: \`${r.data?.deploymentId ?? r.data?.id ?? "created"}\``,
        `\nYou can now interact with it here or hit the endpoint directly.`,
      ].filter(Boolean).join(""), false);
      toast.success(`Deployed: ${url || agentName}`);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Deploy failed";
      toast.error(msg);
      addMsg("assistant", `❌ Deploy failed: ${msg}\n\nYou can still run the agent locally:\n\`\`\`\ndocker-compose up -d\npython -m cli\n\`\`\``, false);
    } finally {
      setDeploying(false);
    }
  };

  // ── Quick-test the agent inline ───────────────────────────────────────────
  const runQuickTest = async () => {
    if (aiWorking) return;
    // Send /start directly as a runtime message
    addMsg("user", "/start");
    setAiWorking(true);
    addMsg("assistant", "", true);
    let buf = "";
    const newHistory = [...runtimeHistory, { role: "user", content: "/start" }];
    setRuntimeHistory(newHistory);
    try {
      await streamSSE("runtime-chat", {
        message: "/start",
        agent_name: agentName || "agent",
        agent_description: initDesc,
        agent_plan: planText,
        history: newHistory.slice(-10),
      }, (evt) => {
        const e = evt as { content?: string; done?: boolean };
        if (e.content) { buf += e.content; updateLastMsg(buf); }
        if (e.done) {
          updateLastMsg(buf, true);
          setRuntimeHistory(prev => [...prev, { role: "assistant", content: buf }]);
        }
      });
    } catch { updateLastMsg("Agent test failed.", true); }
    finally { setAiWorking(false); }
  };

  const selectedContent = files.find(f => f.name === selectedFile)?.content ?? "";

  // ─── RENDER ──────────────────────────────────────────────────────────────

  const stageLabel: Record<Stage, string> = {
    start: "Aura Architect v2", interview: "Interview",
    planning: "Planning", confirming: "Plan Review",
    building: "Building", running: "Runtime",
  };

  return (
    <div className="flex h-full bg-[#080d18] font-mono overflow-hidden">

      {/* ══ LEFT: Chat panel ══════════════════════════════════════════════════ */}
      <div className={cn(
        "flex flex-col transition-all duration-500 border-r border-slate-800",
        builderOpen ? "w-[420px] shrink-0" : "flex-1",
      )}>

        {/* Header */}
        <div className="border-b border-slate-800 px-4 py-3 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center">
              <Cpu className="h-4 w-4 text-white" />
            </div>
            <span className="text-sm font-semibold text-slate-100">{stageLabel[stage]}</span>
            {stage === "running" && agentName && (
              <span className="text-[10px] text-green-400 bg-green-500/10 border border-green-500/20 rounded-full px-2 py-0.5">
                {agentName} ● LIVE
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {stage === "running" && (
              <>
                {/* Test agent inline */}
                <Button onClick={runQuickTest} size="sm" variant="ghost"
                  className="h-6 text-[11px] text-violet-400 hover:bg-violet-500/10 px-2 border border-violet-500/20">
                  <FlaskConical className="h-3 w-3 mr-1" />Test
                </Button>
                {/* Deploy to Aura */}
                <Button onClick={deployNow} disabled={deploying} size="sm"
                  className="bg-green-700 hover:bg-green-600 h-6 text-[11px] px-2">
                  {deploying
                    ? <Loader2 className="h-3 w-3 animate-spin mr-1" />
                    : <Rocket className="h-3 w-3 mr-1" />}
                  {deployedUrl ? "Re-deploy" : "Deploy"}
                </Button>
                {/* Download zip */}
                <Button onClick={downloadAll} size="sm" variant="ghost"
                  className="h-6 text-[11px] text-slate-500 px-2">
                  <Download className="h-3 w-3 mr-1" />.zip
                </Button>
              </>
            )}
            {stage === "building" && files.length > 0 && (
              <Button onClick={downloadAll} size="sm" variant="ghost"
                className="h-6 text-[11px] text-slate-600 px-2">
                <Download className="h-3 w-3 mr-1" />{files.length} files
              </Button>
            )}
            {stage !== "start" && (
              <Button onClick={reset} size="sm" variant="ghost"
                className="h-6 text-[11px] text-slate-600 px-2">
                <RotateCcw className="h-3 w-3" />
              </Button>
            )}
          </div>
        </div>

        {/* ── START state ─────────────────────────────────────────────────── */}
        {stage === "start" && (
          <div className="flex-1 flex flex-col items-center justify-center p-6 space-y-6">
            <div className="text-center space-y-2">
              <div className="flex items-center justify-center gap-2 mb-4">
                <Bot className="h-8 w-8 text-violet-400" />
              </div>
              <h2 className="text-lg font-bold text-slate-100">Autonomous Agent Factory</h2>
              <p className="text-xs text-slate-500 max-w-sm">
                Describe your agent. I'll interview you to understand the requirements,
                plan the system, then build everything — CLI, Telegram, REST, Docker.
              </p>
            </div>
            <div className="w-full max-w-md space-y-3">
              <textarea
                value={initDesc}
                onChange={e => setInitDesc(e.target.value)}
                placeholder="What do you want to build? e.g. 'doctor appointment system with SMS and calendar'"
                rows={3}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 resize-none focus:outline-none focus:border-violet-500/60 font-mono"
                onKeyDown={e => e.key === "Enter" && e.ctrlKey && beginInterview()}
              />
              <div className="flex flex-wrap gap-1.5">
                {["doctor appointment scheduling", "AI trading assistant", "customer support bot", "research assistant"].map(ex => (
                  <button key={ex} onClick={() => setInitDesc(ex)}
                    className="text-[10px] border border-slate-700 hover:border-violet-500/40 text-slate-600 hover:text-violet-400 rounded px-2 py-1 transition-colors">
                    {ex}
                  </button>
                ))}
              </div>
              <Button onClick={beginInterview} disabled={!initDesc.trim() || !projectId}
                className="w-full bg-gradient-to-r from-violet-700 to-indigo-700 hover:from-violet-600 hover:to-indigo-600 font-mono h-9">
                <Play className="h-4 w-4 mr-2" />Start Interview
              </Button>
              <p className="text-[10px] text-slate-700 text-center">Ctrl+Enter to start · Requires a project selected</p>
            </div>
          </div>
        )}

        {/* ── Chat messages (interview / planning / confirming / running) ──── */}
        {stage !== "start" && (
          <>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {messages.map((msg, i) => (
                <div key={i} className={cn(
                  "flex",
                  msg.role === "user" ? "justify-end" : "justify-start",
                  msg.role === "system" ? "justify-center" : "",
                )}>
                  {msg.role === "system" && (
                    <div className="text-[10px] text-slate-600 bg-slate-800/50 rounded-full px-3 py-1">
                      {msg.content}
                    </div>
                  )}
                  {msg.role === "user" && (
                    <div className="bg-violet-600/20 border border-violet-500/30 rounded-xl rounded-tr-sm px-3 py-2 max-w-[80%]">
                      <p className="text-sm text-slate-200 whitespace-pre-wrap">{msg.content}</p>
                    </div>
                  )}
                  {(msg.role === "assistant" || msg.role === "think") && (
                    <div className="flex items-start gap-2 max-w-[90%]">
                      <div className={cn(
                        "h-6 w-6 rounded-full shrink-0 flex items-center justify-center mt-0.5",
                        stage === "running" ? "bg-green-600/20" : "bg-violet-600/20",
                      )}>
                        {stage === "running"
                          ? <Bot className="h-3.5 w-3.5 text-green-400" />
                          : <Cpu className="h-3.5 w-3.5 text-violet-400" />
                        }
                      </div>
                      <div className="space-y-1">
                        {msg.streaming && !msg.content && (
                          <div className="flex items-center gap-1 text-slate-500">
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            <span className="text-xs">thinking…</span>
                          </div>
                        )}
                        {msg.content && (
                          <div className={cn(
                            "text-sm whitespace-pre-wrap rounded-xl rounded-tl-sm px-3 py-2",
                            msg.role === "think"
                              ? "bg-slate-800/50 text-slate-500 italic border border-slate-700/50"
                              : "bg-slate-800 text-slate-200",
                          )}>
                            {/* Render simple bold/code markdown */}
                            {msg.content.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, j) => {
                              if (part.startsWith("**") && part.endsWith("**"))
                                return <strong key={j} className="text-slate-100">{part.slice(2, -2)}</strong>;
                              if (part.startsWith("`") && part.endsWith("`"))
                                return <code key={j} className="text-violet-300 bg-slate-900 rounded px-1">{part.slice(1, -1)}</code>;
                              return <span key={j}>{part}</span>;
                            })}
                            {msg.streaming && <span className="animate-pulse text-violet-400">▋</span>}
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              ))}
              <div ref={messagesEndRef} />
            </div>

            {/* Input bar */}
            {(stage === "interview" || stage === "confirming" || stage === "running") && (
              <div className="border-t border-slate-800 p-3 flex gap-2 shrink-0">
                <input
                  ref={inputRef}
                  value={input}
                  onChange={e => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  disabled={aiWorking}
                  placeholder={
                    stage === "interview" ? "Your answer…" :
                    stage === "confirming" ? "Type 'build' to start, or request changes…" :
                    `/task … or /help or just type…`
                  }
                  className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/60 font-mono"
                />
                <Button onClick={handleSend}
                  disabled={aiWorking || !input.trim()}
                  size="sm" className="bg-violet-700 hover:bg-violet-600 h-9 px-3">
                  {aiWorking ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                </Button>
              </div>
            )}

            {/* Building state — show progress in chat too */}
            {stage === "building" && (
              <div className="border-t border-slate-800 p-3 flex items-center gap-2 text-xs text-slate-500 shrink-0">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-violet-400" />
                <span>Building {agentName || "agent"}… see terminal →</span>
              </div>
            )}
          </>
        )}
      </div>

      {/* ══ RIGHT: Builder terminal (slides in) ═══════════════════════════════ */}
      {builderOpen && (
        <div className="flex-1 flex flex-col overflow-hidden">

          {/* Builder header */}
          <div className="border-b border-slate-800 px-4 py-3 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2">
              <Terminal className="h-4 w-4 text-green-400" />
              <span className="text-sm text-slate-300 font-semibold">Builder Terminal</span>
              {agentName && <span className="text-[10px] text-slate-600">— {agentName}</span>}
            </div>
            {files.length > 0 && (
              <Button onClick={downloadAll} size="sm" variant="ghost"
                className="h-6 text-[11px] text-slate-500">
                <Download className="h-3 w-3 mr-1" />Download All ({files.length})
              </Button>
            )}
          </div>

          <div className="flex-1 flex overflow-hidden">
            {/* Phase list */}
            <div className="w-[140px] shrink-0 border-r border-slate-800 py-2 overflow-y-auto">
              {phases.map(p => (
                <div key={p.id} className={cn(
                  "flex items-center gap-1.5 px-3 py-1.5 text-[10px] transition-all",
                  p.status === "done" ? "text-green-400" :
                  p.status === "active" ? "text-violet-300" : "text-slate-700",
                )}>
                  {p.status === "done" ? <CheckCircle className="h-3 w-3 shrink-0" /> :
                   p.status === "active" ? <Loader2 className="h-3 w-3 animate-spin shrink-0 text-violet-400" /> :
                   <Circle className="h-3 w-3 shrink-0" />}
                  <span>{p.id}. {p.label}</span>
                </div>
              ))}
            </div>

            {/* Terminal output + file viewer */}
            <div className="flex-1 flex flex-col overflow-hidden">
              {/* Terminal log */}
              <div className="h-[180px] shrink-0 overflow-y-auto bg-[#060b14] border-b border-slate-800 p-3">
                {buildLogs.map((log, i) => (
                  <div key={i} className={cn("text-[11px] font-mono leading-relaxed",
                    log.startsWith("  ") && log.includes("READY") ? "text-green-400 font-bold" :
                    log.startsWith("━") ? "text-slate-700" :
                    log.startsWith("  ✓") || log.startsWith("✓") ? "text-green-400" :
                    log.startsWith("  ") ? "text-slate-300" :
                    "text-slate-500",
                  )}>{log}</div>
                ))}
                {streamingFile && (
                  <div className="text-[11px] text-violet-400 animate-pulse">[llm] writing {streamingFile}… ▋</div>
                )}
                <div ref={logsEndRef} />
              </div>

              {/* File tabs */}
              {files.length > 0 && (
                <>
                  <div className="flex gap-0.5 px-2 pt-2 pb-1 overflow-x-auto border-b border-slate-800 shrink-0">
                    {files.map(f => (
                      <button key={f.name} onClick={() => setSelectedFile(f.name)}
                        className={cn(
                          "flex items-center gap-1 px-2 py-1 rounded text-[10px] whitespace-nowrap font-mono transition-colors",
                          selectedFile === f.name
                            ? "bg-slate-700 text-slate-100"
                            : "text-slate-600 hover:bg-slate-800 hover:text-slate-300",
                        )}>
                        {fileIcon(f.name)}{f.name}
                        {streamingFile === f.name && <span className="text-violet-400 animate-pulse text-[8px]">●</span>}
                      </button>
                    ))}
                  </div>
                  <div className="flex-1 overflow-y-auto relative">
                    <button
                      onClick={() => {
                        const f = files.find(f => f.name === selectedFile);
                        if (!f) return;
                        const a = document.createElement("a");
                        a.href = URL.createObjectURL(new Blob([f.content], { type: "text/plain" }));
                        a.download = selectedFile!; a.click();
                      }}
                      className="absolute top-2 right-3 z-10 text-[10px] text-slate-700 hover:text-slate-400 flex items-center gap-1 bg-slate-900 border border-slate-800 rounded px-2 py-1">
                      <Download className="h-3 w-3" />dl
                    </button>
                    <pre className="p-3 text-[11px] text-slate-300 font-mono leading-relaxed whitespace-pre-wrap">
                      {selectedContent}
                      {streamingFile === selectedFile && <span className="text-violet-400 animate-pulse">▋</span>}
                    </pre>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
