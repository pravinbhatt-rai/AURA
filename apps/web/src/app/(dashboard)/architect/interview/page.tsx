"use client";

import { useState, useRef } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Cpu, ArrowRight, CheckCircle, Loader2, ChevronRight,
  Info, RefreshCw, Sparkles, MessageSquare,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useActiveProject } from "@/hooks/use-active-project";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Question {
  question_number: number;
  total_questions: number;
  req_key: string;
  category: string;
  question: string;
  type: string;
  why: string;
  is_critical: boolean;
  choices?: { value: string; label: string }[];
  example?: string;
  placeholder?: string;
  progress: string;
}

interface InterviewState {
  interviewId: string;
  sessionId: string;
  state: string;
  domain: string;
  domainConfidence: number;
  extractedFacts: Record<string, string>;
  completeness: number;
  criticalMissing: number;
  totalQuestions: number;
  currentQuestion: Question | null;
  message: string;
  readyToFinalize: boolean;
  collectedAnswers: Record<string, string>;
  blueprint: Record<string, unknown> | null;
}

// ─── Progress bar ─────────────────────────────────────────────────────────────

function ProgressBar({ completeness, criticalMissing }: { completeness: number; criticalMissing: number }) {
  const color = completeness >= 80 ? "bg-green-500" : completeness >= 50 ? "bg-amber-500" : "bg-violet-500";
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="text-slate-400">Requirement completeness</span>
        <div className="flex items-center gap-2">
          {criticalMissing > 0 && (
            <span className="text-amber-400">{criticalMissing} critical missing</span>
          )}
          <span className={cn("font-semibold", completeness >= 80 ? "text-green-400" : "text-slate-300")}>
            {completeness.toFixed(0)}%
          </span>
        </div>
      </div>
      <div className="h-2 rounded-full bg-slate-800">
        <div className={cn("h-2 rounded-full transition-all duration-500", color)}
          style={{ width: `${completeness}%` }} />
      </div>
    </div>
  );
}

// ─── Question card ────────────────────────────────────────────────────────────

function QuestionCard({ question, onAnswer, isLoading }: {
  question: Question;
  onAnswer: (key: string, value: string) => void;
  isLoading: boolean;
}) {
  const [selected, setSelected] = useState<string[]>([]);
  const [freeText, setFreeText] = useState("");
  const isMulti = question.type === "multi_choice";
  const isText = question.type === "free_text";

  const handleSubmit = () => {
    if (isText) {
      if (!freeText.trim()) return;
      onAnswer(question.req_key, freeText.trim());
    } else if (selected.length > 0) {
      onAnswer(question.req_key, selected.join(", "));
    }
  };

  const toggleOption = (value: string) => {
    if (isMulti) {
      setSelected(prev => prev.includes(value) ? prev.filter(v => v !== value) : [...prev, value]);
    } else {
      setSelected([value]);
    }
  };

  const canSubmit = (isText && freeText.trim().length > 0) || selected.length > 0;

  return (
    <div className="rounded-2xl border border-slate-700 bg-slate-900 p-6 space-y-5">
      {/* Header */}
      <div className="space-y-2">
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <span className="font-medium text-violet-400">{question.progress}</span>
          <span>·</span>
          <span className="capitalize">{question.category.replace(/_/g, " ")}</span>
          {question.is_critical && (
            <span className="bg-red-500/20 text-red-400 rounded-full px-2 py-0.5 text-[10px] font-medium">Critical</span>
          )}
        </div>
        <h2 className="text-xl font-semibold text-white leading-snug">{question.question}</h2>
        {isMulti && <p className="text-xs text-slate-500">Select all that apply</p>}
      </div>

      {/* Why asking */}
      {question.why && (
        <div className="flex items-start gap-2 rounded-lg bg-slate-800/50 border border-slate-700/50 px-3 py-2">
          <Info className="h-3.5 w-3.5 text-blue-400 shrink-0 mt-0.5" />
          <p className="text-[11px] text-slate-400">{question.why}</p>
        </div>
      )}

      {/* Input area */}
      <div className="space-y-2">
        {(question.choices && !isText) ? (
          <div className="grid gap-2">
            {question.choices.map((choice) => (
              <button
                key={choice.value}
                onClick={() => toggleOption(choice.value)}
                disabled={isLoading}
                className={cn(
                  "flex items-center gap-3 rounded-xl border px-4 py-3 text-left transition-all",
                  selected.includes(choice.value)
                    ? "border-violet-500/60 bg-violet-500/10 text-violet-200"
                    : "border-slate-700 hover:border-slate-600 text-slate-300 hover:text-white",
                )}
              >
                <div className={cn(
                  "h-4 w-4 rounded-full border-2 shrink-0 flex items-center justify-center transition-all",
                  selected.includes(choice.value) ? "border-violet-500 bg-violet-500" : "border-slate-500",
                )}>
                  {selected.includes(choice.value) && <div className="h-2 w-2 rounded-full bg-white" />}
                </div>
                <span className="text-sm font-medium">{choice.label}</span>
              </button>
            ))}
          </div>
        ) : (
          <textarea
            value={freeText}
            onChange={(e) => setFreeText(e.target.value)}
            rows={3}
            placeholder={question.placeholder || `e.g., ${question.example?.replace("e.g., ", "") || ""}`}
            className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-white placeholder-slate-500 resize-none focus:outline-none focus:border-violet-500/60"
            disabled={isLoading}
            onKeyDown={(e) => e.key === "Enter" && e.ctrlKey && handleSubmit()}
          />
        )}

        {question.example && !isText && (
          <p className="text-[10px] text-slate-600">{question.example}</p>
        )}
      </div>

      {/* Submit */}
      <div className="flex items-center justify-between">
        <p className="text-[10px] text-slate-600">
          {isText ? "Ctrl+Enter to submit" : isMulti ? "Select multiple, then confirm" : "Click an option to continue"}
        </p>
        <Button
          onClick={handleSubmit}
          disabled={!canSubmit || isLoading}
          className="bg-violet-600 hover:bg-violet-500 gap-2"
        >
          {isLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
          {isLoading ? "Processing…" : "Continue"}
        </Button>
      </div>
    </div>
  );
}

// ─── Blueprint Preview ────────────────────────────────────────────────────────

function BlueprintPreview({ blueprint, score, onGoToArchitect }: {
  blueprint: Record<string, unknown>;
  score: Record<string, number>;
  onGoToArchitect: () => void;
}) {
  return (
    <div className="rounded-2xl border border-green-500/30 bg-green-500/5 p-6 space-y-5">
      <div className="flex items-center gap-3">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-green-500/10 border border-green-500/20">
          <CheckCircle className="h-6 w-6 text-green-400" />
        </div>
        <div>
          <h2 className="text-lg font-semibold text-white">Architecture Ready!</h2>
          <p className="text-sm text-slate-400">Requirements collected · Design score: {score.overall?.toFixed(0) ?? "—"}/100</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
        {[
          { label: "Capabilities", value: (blueprint.capabilities as string[])?.length ?? 0 },
          { label: "Agents", value: (blueprint.agents as unknown[])?.length ?? 0 },
          { label: "Tools", value: (blueprint.tools as unknown[])?.length ?? 0 },
          { label: "Workflows", value: (blueprint.workflows as unknown[])?.length ?? 0 },
        ].map(({ label, value }) => (
          <div key={label} className="rounded-lg bg-slate-800 p-3">
            <p className="text-slate-500">{label}</p>
            <p className="text-xl font-bold text-white">{value}</p>
          </div>
        ))}
      </div>

      <div className="flex gap-2">
        <Button onClick={onGoToArchitect} className="bg-violet-600 hover:bg-violet-500 gap-2 flex-1">
          <Sparkles className="h-4 w-4" /> View Full Architecture
        </Button>
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function ArchitectInterviewPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { projectId } = useActiveProject();
  const [requirement, setRequirement] = useState(searchParams.get("req") || "");
  const [interviewState, setInterviewState] = useState<InterviewState | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const topRef = useRef<HTMLDivElement>(null);

  const startInterview = async () => {
    if (!requirement.trim() || !projectId) return;
    setIsLoading(true);
    try {
      const r = await apiClient.post("/architect/start", {
        projectId, requirement: requirement.trim(),
      });
      const d = r.data as Record<string, unknown>;
      setInterviewState({
        interviewId: d.interview_id as string,
        sessionId: d.session_id as string,
        state: d.state as string,
        domain: d.domain as string,
        domainConfidence: (d.domain_confidence as number) ?? 0,
        extractedFacts: (d.extracted_facts as Record<string, string>) ?? {},
        completeness: (d.completeness as number) ?? 0,
        criticalMissing: (d.critical_missing as number) ?? 0,
        totalQuestions: (d.total_questions as number) ?? 0,
        currentQuestion: (d.current_question as Question) ?? null,
        message: d.message as string,
        readyToFinalize: (d.ready_to_finalize as boolean) ?? false,
        collectedAnswers: (d.extracted_facts as Record<string, string>) ?? {},
        blueprint: null,
      });
      topRef.current?.scrollIntoView({ behavior: "smooth" });
    } catch {
      toast.error("Failed to start interview");
    } finally {
      setIsLoading(false);
    }
  };

  const submitAnswer = async (reqKey: string, answer: string) => {
    if (!interviewState) return;
    setIsLoading(true);
    try {
      const r = await apiClient.post("/architect/answer", {
        interviewId: interviewState.interviewId,
        reqKey,
        answer,
      });
      const d = r.data as Record<string, unknown>;
      const answered = (d.answered as Record<string, string>) ?? {};
      setInterviewState(prev => prev ? {
        ...prev,
        state: d.state as string,
        completeness: (d.completeness as number) ?? prev.completeness,
        criticalMissing: (d.critical_missing as number) ?? 0,
        currentQuestion: (d.next_question as Question) ?? null,
        message: d.message as string,
        readyToFinalize: (d.ready_to_finalize as boolean) ?? false,
        collectedAnswers: { ...prev.collectedAnswers, ...answered },
      } : null);
    } catch {
      toast.error("Failed to submit answer");
    } finally {
      setIsLoading(false);
    }
  };

  const finalizeInterview = async () => {
    if (!interviewState) return;
    setIsLoading(true);
    try {
      const r = await apiClient.post(`/architect/finalize/${interviewState.interviewId}`);
      const d = r.data as Record<string, unknown>;
      setInterviewState(prev => prev ? {
        ...prev,
        state: "finalized",
        completeness: 100,
        blueprint: d.blueprint as Record<string, unknown>,
        message: d.message as string,
      } : null);
      toast.success("Architecture generated!");
    } catch {
      toast.error("Failed to generate architecture");
    } finally {
      setIsLoading(false);
    }
  };

  const score = (interviewState?.blueprint as Record<string, Record<string, number>>)?.score ?? {};

  return (
    <div className="max-w-2xl mx-auto space-y-6 animate-fade-in" ref={topRef}>
      {/* Header */}
      {!interviewState && (
        <div className="text-center space-y-3 py-4">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600 to-indigo-600 mx-auto shadow-lg shadow-violet-500/30">
            <MessageSquare className="h-7 w-7 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-white">Architect Interview</h1>
          <p className="text-slate-400 text-sm">
            Describe your system. Aura will ask only the questions that matter.
          </p>
        </div>
      )}

      {/* Input */}
      {!interviewState ? (
        <div className="rounded-2xl border border-slate-700 bg-slate-900 p-6 space-y-4">
          <textarea
            value={requirement}
            onChange={(e) => setRequirement(e.target.value)}
            placeholder="Describe the system you want to build..."
            rows={4}
            className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-white placeholder-slate-500 resize-none focus:outline-none focus:border-violet-500/60"
            onKeyDown={(e) => e.key === "Enter" && e.ctrlKey && startInterview()}
          />
          <Button
            onClick={startInterview}
            disabled={!requirement.trim() || !projectId || isLoading}
            className="w-full bg-violet-600 hover:bg-violet-500 gap-2 h-11"
          >
            {isLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ChevronRight className="h-4 w-4" />}
            {isLoading ? "Analysing requirement…" : "Start Interview"}
          </Button>
        </div>
      ) : (
        <>
          {/* Domain banner */}
          <div className="flex items-center gap-3 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3">
            <Cpu className="h-4 w-4 text-violet-400 shrink-0" />
            <div className="flex-1 min-w-0">
              <p className="text-xs text-slate-500 truncate">&ldquo;{requirement.slice(0, 80)}{requirement.length > 80 ? "…" : ""}&rdquo;</p>
              <p className="text-sm font-medium text-white capitalize">{interviewState.domain.replace(/_/g, " ")} System</p>
            </div>
            {Object.keys(interviewState.extractedFacts).length > 0 && (
              <span className="text-[10px] bg-green-500/15 text-green-400 rounded-full px-2 py-0.5 shrink-0">
                {Object.keys(interviewState.extractedFacts).length} facts extracted
              </span>
            )}
          </div>

          {/* Progress */}
          <ProgressBar
            completeness={interviewState.completeness}
            criticalMissing={interviewState.criticalMissing}
          />

          {/* Blueprint result */}
          {interviewState.state === "finalized" && interviewState.blueprint && (
            <BlueprintPreview
              blueprint={interviewState.blueprint}
              score={score}
              onGoToArchitect={() => router.push("/architect")}
            />
          )}

          {/* Current question */}
          {interviewState.currentQuestion && interviewState.state !== "finalized" && (
            <QuestionCard
              question={interviewState.currentQuestion}
              onAnswer={submitAnswer}
              isLoading={isLoading}
            />
          )}

          {/* Collected summary */}
          {Object.keys(interviewState.collectedAnswers).length > 0 && (
            <details className="rounded-xl border border-slate-700 bg-slate-900">
              <summary className="px-4 py-3 text-xs text-slate-400 cursor-pointer hover:text-slate-200 select-none">
                Collected requirements ({Object.keys(interviewState.collectedAnswers).length})
              </summary>
              <div className="px-4 pb-3 space-y-1">
                {Object.entries(interviewState.collectedAnswers).map(([k, v]) => (
                  <div key={k} className="flex items-center gap-2 text-xs">
                    <CheckCircle className="h-3 w-3 text-green-500 shrink-0" />
                    <span className="text-slate-500 font-mono">{k.replace(/_/g, " ")}</span>
                    <span className="text-slate-300">{v}</span>
                  </div>
                ))}
              </div>
            </details>
          )}

          {/* Ready to finalize */}
          {interviewState.readyToFinalize && interviewState.state !== "finalized" && (
            <div className="rounded-xl border border-violet-500/30 bg-violet-500/5 p-5 text-center space-y-3">
              <CheckCircle className="h-8 w-8 text-violet-400 mx-auto" />
              <p className="text-white font-semibold">Requirement Collection Complete!</p>
              <p className="text-sm text-slate-400">{interviewState.completeness.toFixed(0)}% complete · Ready to generate architecture</p>
              <Button
                onClick={finalizeInterview}
                disabled={isLoading}
                className="bg-violet-600 hover:bg-violet-500 gap-2"
              >
                {isLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                Generate Architecture
              </Button>
            </div>
          )}

          {/* Restart */}
          <div className="text-center">
            <button
              onClick={() => { setInterviewState(null); setRequirement(""); }}
              className="text-xs text-slate-600 hover:text-slate-400 transition-colors flex items-center gap-1 mx-auto"
            >
              <RefreshCw className="h-3 w-3" /> Start over
            </button>
          </div>
        </>
      )}
    </div>
  );
}
