"use client";

import { useState, useEffect } from "react";
import { CheckCircle, XCircle, Loader2, Cpu, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiClient } from "@/lib/axios";
import { cn } from "@/lib/utils";

const STORAGE_KEY = "aura-ollama-base-url";
const DEFAULT_URL = "http://localhost:11434";

interface ModelsResponse {
  models: string[];
  default: string;
  ollamaRunning: boolean;
  baseUrl: string;
}

function useOllamaStore() {
  const [url, setUrlState] = useState<string>(DEFAULT_URL);

  useEffect(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) setUrlState(stored);
  }, []);

  const save = (value: string) => {
    const trimmed = value.trim() || DEFAULT_URL;
    localStorage.setItem(STORAGE_KEY, trimmed);
    setUrlState(trimmed);
  };

  return { url, save };
}

export function OllamaSettings() {
  const { url, save } = useOllamaStore();
  const [draft, setDraft] = useState(url);
  const [status, setStatus] = useState<"idle" | "testing" | "ok" | "error">("idle");
  const [models, setModels] = useState<string[]>([]);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => { setDraft(url); }, [url]);

  const test = async () => {
    setStatus("testing");
    setErrorMsg("");
    try {
      const base = draft.trim().replace(/\/+$/, "");
      const res = await apiClient.get<ModelsResponse>("/copilot/models", {
        params: { base_url: base + "/v1" },
      });
      const data = res.data;
      if (data.ollamaRunning) {
        setModels(data.models ?? []);
        setStatus("ok");
        save(base);
      } else {
        setErrorMsg("Ollama is not running at that URL.");
        setStatus("error");
      }
    } catch {
      setErrorMsg("Could not reach the server. Check the URL and that Ollama is running.");
      setStatus("error");
    }
  };

  const reset = () => {
    setDraft(DEFAULT_URL);
    save(DEFAULT_URL);
    setStatus("idle");
    setModels([]);
  };

  return (
    <div className="space-y-6">
      {/* Ollama URL */}
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-violet-500" />
          <Label className="text-sm font-medium">Ollama base URL</Label>
        </div>
        <p className="text-xs text-muted-foreground">
          The URL where Ollama is running. Default is{" "}
          <code className="bg-muted px-1 py-0.5 rounded text-xs">{DEFAULT_URL}</code>.
          Change this if Ollama runs on a different host or port.
        </p>
        <div className="flex gap-2">
          <Input
            value={draft}
            onChange={(e) => { setDraft(e.target.value); setStatus("idle"); }}
            placeholder="http://localhost:11434"
            className="font-mono text-sm"
          />
          <Button
            onClick={test}
            disabled={status === "testing" || !draft.trim()}
            variant="outline"
            className="shrink-0"
          >
            {status === "testing" ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              "Test"
            )}
          </Button>
        </div>

        {/* Status feedback */}
        {status === "ok" && (
          <div className="flex items-start gap-2 rounded-lg border border-green-500/30 bg-green-500/10 p-3">
            <CheckCircle className="h-4 w-4 text-green-500 shrink-0 mt-0.5" />
            <div className="text-sm">
              <p className="font-medium text-green-700 dark:text-green-400">Connected — URL saved</p>
              {models.length > 0 ? (
                <p className="text-muted-foreground mt-0.5">
                  Available models: {models.join(", ")}
                </p>
              ) : (
                <p className="text-muted-foreground mt-0.5">
                  Ollama is running but no models are pulled yet.
                </p>
              )}
            </div>
          </div>
        )}

        {status === "error" && (
          <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3">
            <XCircle className="h-4 w-4 text-red-500 shrink-0 mt-0.5" />
            <div className="text-sm">
              <p className="font-medium text-red-700 dark:text-red-400">Connection failed</p>
              <p className="text-muted-foreground mt-0.5">{errorMsg}</p>
            </div>
          </div>
        )}
      </div>

      {/* Pull model help */}
      <div className={cn(
        "rounded-lg border p-4 space-y-2",
        models.length === 0 && status === "ok"
          ? "border-amber-500/30 bg-amber-500/5"
          : "border-border bg-muted/30"
      )}>
        <p className="text-xs font-medium">Install a model with Ollama</p>
        <p className="text-xs text-muted-foreground">
          Run one of these commands in your terminal to pull a model:
        </p>
        <div className="space-y-1.5">
          {[
            { cmd: "ollama pull qwen2.5:3b", note: "3B — fast, good for code" },
            { cmd: "ollama pull gemma3:4b", note: "4B — great quality" },
            { cmd: "ollama pull llama3.2:3b", note: "3B — general purpose" },
          ].map(({ cmd, note }) => (
            <div key={cmd} className="flex items-center justify-between gap-2">
              <code className="text-xs bg-background border rounded px-2 py-1 flex-1 font-mono">
                {cmd}
              </code>
              <span className="text-xs text-muted-foreground shrink-0">{note}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Reset */}
      <div className="flex items-center justify-between pt-1">
        <p className="text-xs text-muted-foreground">
          Current saved URL:{" "}
          <code className="bg-muted px-1 py-0.5 rounded">{url}</code>
        </p>
        <Button variant="ghost" size="sm" onClick={reset} className="text-xs text-muted-foreground">
          Reset to default
        </Button>
      </div>

      {/* Ollama install link */}
      <div className="text-xs text-muted-foreground">
        Don&apos;t have Ollama?{" "}
        <a
          href="https://ollama.com/download"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 text-violet-500 hover:text-violet-400"
        >
          Download from ollama.com <ExternalLink className="h-3 w-3" />
        </a>
      </div>
    </div>
  );
}
