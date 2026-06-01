"use client";

import { useState, useEffect } from "react";
import {
  Brain, Search, Plus, Clock, Star, History,
  RefreshCw, Loader2, CheckCircle2, Trash2,
  ChevronDown, ChevronUp, Database, Activity,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

interface AgentMemory {
  id: string; agent_id: string; memory_type: string; memory_scope: string;
  title: string; content_preview: string; importance_score: number;
  access_count: number; version: number; keywords: string[] | null;
  is_archived: boolean; created_at: string; updated_at: string;
}

interface SearchResult {
  memory_id: string; title: string; content_snippet: string;
  memory_type: string; relevance_score: number; importance_score: number;
  access_count: number; created_at: string;
}

const TYPE_STYLES: Record<string, { badge: string; icon: string }> = {
  working:    { badge: "bg-violet-500/20 text-violet-400 border-violet-500/30", icon: "⚡" },
  task:       { badge: "bg-blue-500/20 text-blue-400 border-blue-500/30",       icon: "📋" },
  short_term: { badge: "bg-cyan-500/20 text-cyan-400 border-cyan-500/30",       icon: "⏱" },
  episodic:   { badge: "bg-amber-500/20 text-amber-400 border-amber-500/30",    icon: "📚" },
  long_term:  { badge: "bg-green-500/20 text-green-400 border-green-500/30",    icon: "🗄️" },
  knowledge:  { badge: "bg-orange-500/20 text-orange-400 border-orange-500/30", icon: "💡" },
};

export default function AgentMemoryPage() {
  const [agentId, setAgentId] = useState("agent_research_001");
  const [memories, setMemories] = useState<AgentMemory[]>([]);
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [tab, setTab] = useState<"memories" | "search" | "store" | "context">("memories");
  const [expanded, setExpanded] = useState<string | null>(null);

  // Store form
  const [storeForm, setStoreForm] = useState({
    title: "", content: "", type: "long_term", scope: "private", importance: "0.7"
  });
  const [storeLoading, setStoreLoading] = useState(false);

  // Context
  const [context, setContext] = useState<{ memories_loaded: number; token_count: number; context: { type: string; title: string; content: string }[] } | null>(null);

  const loadMemories = async () => {
    if (!agentId.trim()) return;
    setLoading(true);
    try {
      const res = await apiClient.get(`/memory/agent/${agentId}?limit=30`);
      setMemories(res.data || []);
    } finally { setLoading(false); }
  };

  const search = async () => {
    if (!searchQuery.trim() || !agentId.trim()) return;
    try {
      const res = await apiClient.post("/memory/search", {
        agent_id: agentId, query: searchQuery, max_results: 10,
      });
      setSearchResults(res.data || []);
    } catch { toast.error("Search failed"); }
  };

  const storeMemory = async () => {
    if (!storeForm.title || !storeForm.content) { toast.error("Title and content required"); return; }
    setStoreLoading(true);
    try {
      await apiClient.post("/memory/store", {
        agent_id: agentId, memory_type: storeForm.type,
        memory_scope: storeForm.scope, title: storeForm.title,
        content: storeForm.content, importance_score: parseFloat(storeForm.importance),
      });
      toast.success("Memory stored permanently");
      loadMemories();
      setStoreForm({ title: "", content: "", type: "long_term", scope: "private", importance: "0.7" });
    } catch (err: unknown) { toast.error(err instanceof Error ? err.message : "Failed"); }
    finally { setStoreLoading(false); }
  };

  const deleteMemory = async (id: string) => {
    try {
      await apiClient.delete(`/memory/${id}`);
      toast.success("Memory archived");
      loadMemories();
    } catch { toast.error("Failed"); }
  };

  const loadContext = async () => {
    try {
      const res = await apiClient.get(`/memory/agent/${agentId}/context?max_tokens=4000`);
      setContext(res.data);
    } catch { toast.error("Failed to load context"); }
  };

  const restoreMemory = async () => {
    try {
      await apiClient.post(`/memory/restore/${agentId}?deployment_id=dep_001`);
      toast.success("Memory context restored after restart");
      loadMemories();
    } catch { toast.error("Restore failed"); }
  };

  useEffect(() => { loadMemories(); }, [agentId]);

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-purple-600 to-indigo-600 flex items-center justify-center">
              <Brain className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Persistent Agent Memory</h1>
              <p className="text-xs text-slate-500">Memory survives restarts · Searchable · Versioned</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Input value={agentId} onChange={e => setAgentId(e.target.value)}
              placeholder="Agent ID" className="bg-slate-800 border-slate-700 text-slate-200 text-xs h-8 w-48" />
            <Button size="sm" variant="ghost" onClick={loadMemories} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
        <div className="flex gap-1 mt-3">
          {(["memories", "search", "store", "context"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn("px-3 py-1.5 text-xs font-medium rounded-lg capitalize transition-colors",
                tab === t ? "bg-violet-600 text-white" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
              {t === "context" ? "Context Loader" : t}
              {t === "memories" && memories.length > 0 && (
                <span className="ml-1.5 text-[9px] bg-violet-500/30 text-violet-300 px-1 rounded-full">{memories.length}</span>
              )}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">

        {tab === "memories" && (
          <>
            <div className="flex items-center justify-between">
              <p className="text-xs text-slate-400">{memories.length} memories for <code className="text-violet-400">{agentId}</code></p>
              <Button size="sm" variant="ghost" onClick={restoreMemory} className="h-7 text-xs text-amber-400">
                <History className="h-3.5 w-3.5 mr-1" />Restore on Restart
              </Button>
            </div>
            <div className="space-y-2">
              {memories.map(m => {
                const s = TYPE_STYLES[m.memory_type] ?? TYPE_STYLES["long_term"]!;
                const isExp = expanded === m.id;
                return (
                  <div key={m.id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 overflow-hidden">
                    <div className="flex items-start gap-3 p-4 cursor-pointer" onClick={() => setExpanded(isExp ? null : m.id)}>
                      <span className="text-lg shrink-0">{s.icon}</span>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-slate-200">{m.title}</p>
                        <p className="text-[10px] text-slate-500 truncate">{m.content_preview}</p>
                      </div>
                      <div className="flex flex-col items-end gap-1 shrink-0">
                        <Badge className={cn("text-[9px] border", s.badge)}>{m.memory_type}</Badge>
                        <div className="flex items-center gap-1">
                          <Star className="h-3 w-3 text-amber-400" />
                          <span className="text-[9px] text-slate-500">{(m.importance_score * 100).toFixed(0)}%</span>
                        </div>
                      </div>
                      {isExp ? <ChevronUp className="h-4 w-4 text-slate-500 shrink-0" /> :
                               <ChevronDown className="h-4 w-4 text-slate-500 shrink-0" />}
                    </div>
                    {isExp && (
                      <div className="border-t border-slate-800 px-4 pb-4 space-y-2">
                        <p className="text-xs text-slate-300 leading-relaxed">{m.content_preview}</p>
                        <div className="flex flex-wrap gap-1">
                          {(m.keywords || []).slice(0, 6).map(k => (
                            <span key={k} className="text-[9px] bg-slate-800 text-slate-500 px-1.5 py-0.5 rounded-full">{k}</span>
                          ))}
                        </div>
                        <div className="flex items-center justify-between text-[10px] text-slate-600">
                          <span>v{m.version} · {m.access_count} accesses · {m.memory_scope}</span>
                          <Button size="sm" variant="ghost" onClick={() => deleteMemory(m.id)}
                            className="h-6 px-2 text-red-400 hover:text-red-300">
                            <Trash2 className="h-3 w-3" />
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
              {memories.length === 0 && !loading && (
                <div className="text-center py-10">
                  <Brain className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                  <p className="text-sm text-slate-500">No memories yet</p>
                  <p className="text-xs text-slate-600 mt-1">Store memories in the "Store" tab</p>
                </div>
              )}
            </div>
          </>
        )}

        {tab === "search" && (
          <div className="space-y-4">
            <div className="flex gap-3">
              <Input value={searchQuery} onChange={e => setSearchQuery(e.target.value)}
                placeholder="Search memories by keyword..." className="bg-slate-800 border-slate-700 text-slate-200"
                onKeyDown={e => e.key === "Enter" && search()} />
              <Button onClick={search} className="bg-violet-600 hover:bg-violet-700 shrink-0">
                <Search className="h-4 w-4 mr-2" />Search
              </Button>
            </div>
            <div className="space-y-2">
              {searchResults.map(r => {
                const s = TYPE_STYLES[r.memory_type] ?? TYPE_STYLES["long_term"]!;
                return (
                  <div key={r.memory_id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-2">
                    <div className="flex items-start justify-between">
                      <div>
                        <p className="text-sm font-medium text-slate-200">{r.title}</p>
                        <p className="text-xs text-slate-400 mt-1">{r.content_snippet}</p>
                      </div>
                      <div className="flex flex-col gap-1 shrink-0 ml-3">
                        <Badge className={cn("text-[9px] border", s.badge)}>{r.memory_type}</Badge>
                        <span className="text-[9px] text-slate-600 text-right">
                          rel: {(r.relevance_score * 100).toFixed(0)}%
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
              {searchResults.length === 0 && searchQuery && (
                <p className="text-sm text-slate-500 text-center py-4">No memories found for "{searchQuery}"</p>
              )}
            </div>
          </div>
        )}

        {tab === "store" && (
          <div className="max-w-lg space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
              <p className="text-sm font-medium text-slate-200">Store Memory</p>
              <p className="text-xs text-slate-500">Stored memories survive deployment restarts indefinitely.</p>
              <div>
                <label className="text-xs text-slate-400 mb-1 block">Title *</label>
                <Input value={storeForm.title} onChange={e => setStoreForm(p => ({...p, title: e.target.value}))}
                  placeholder="e.g. BTC Momentum Strategy" className="bg-slate-800 border-slate-700 text-slate-200" />
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1 block">Content *</label>
                <textarea value={storeForm.content} onChange={e => setStoreForm(p => ({...p, content: e.target.value}))}
                  rows={4} placeholder="What should the agent remember?"
                  className="w-full bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-sm px-3 py-2 resize-none" />
              </div>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { label: "Type", key: "type", opts: ["long_term","short_term","knowledge","episodic","task","working"] },
                  { label: "Scope", key: "scope", opts: ["private","workspace","swarm","organization"] },
                ].map(({ label, key, opts }) => (
                  <div key={key} className="col-span-1">
                    <label className="text-xs text-slate-400 mb-1 block">{label}</label>
                    <select value={(storeForm as Record<string, string>)[key]}
                      onChange={e => setStoreForm(p => ({...p, [key]: e.target.value}))}
                      className="w-full h-8 bg-slate-800 border border-slate-700 rounded text-slate-200 text-xs px-2">
                      {opts.map(o => <option key={o} value={o}>{o}</option>)}
                    </select>
                  </div>
                ))}
                <div>
                  <label className="text-xs text-slate-400 mb-1 block">Importance</label>
                  <Input value={storeForm.importance} onChange={e => setStoreForm(p => ({...p, importance: e.target.value}))}
                    type="number" min="0" max="1" step="0.1"
                    className="bg-slate-800 border-slate-700 text-slate-200 text-xs h-8" />
                </div>
              </div>
              <Button onClick={storeMemory} disabled={storeLoading} className="w-full bg-purple-600 hover:bg-purple-700">
                {storeLoading ? <><Loader2 className="h-4 w-4 animate-spin mr-2" />Storing…</> :
                  <><Database className="h-4 w-4 mr-2" />Store Memory</>}
              </Button>
            </div>
          </div>
        )}

        {tab === "context" && (
          <div className="max-w-lg space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-3">
              <p className="text-sm font-medium text-slate-200">Load Agent Context</p>
              <p className="text-xs text-slate-500">Loads most relevant memories into working context before task execution.</p>
              <Button onClick={loadContext} className="bg-indigo-600 hover:bg-indigo-700 w-full">
                <Brain className="h-4 w-4 mr-2" />Load Context for {agentId}
              </Button>
            </div>
            {context && (
              <div className="rounded-xl border border-green-500/20 bg-green-500/5 p-4 space-y-3">
                <div className="flex items-center gap-2 text-green-400">
                  <CheckCircle2 className="h-4 w-4" />
                  {context.memories_loaded} memories loaded ({context.token_count} tokens)
                </div>
                <div className="space-y-2">
                  {context.context.map((item, i) => {
                    const s = TYPE_STYLES[item.type] ?? TYPE_STYLES["long_term"]!;
                    return (
                      <div key={i} className="bg-slate-800 rounded-lg p-3 space-y-1">
                        <div className="flex items-center gap-2">
                          <Badge className={cn("text-[9px] border", s.badge)}>{item.type}</Badge>
                          <span className="text-xs font-medium text-slate-200">{item.title}</span>
                        </div>
                        <p className="text-[10px] text-slate-500 truncate">{item.content.slice(0, 100)}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
