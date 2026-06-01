"use client";

import { useState, useEffect } from "react";
import {
  Network, Radio, Send, Wifi, WifiOff, Activity,
  Zap, Brain, Search, RefreshCw, Loader2,
  CheckCircle2, XCircle, AlertTriangle, Plus,
  ArrowRight, Globe, MessageSquare,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

interface NetworkNode {
  id: string; address: string; name: string; type: string;
  status: string; health_score: number; capabilities: string[];
  tags: string[]; avg_latency_ms: number | null;
  messages_sent: number; messages_received: number; last_seen: string | null;
}

interface NetworkMessage {
  id: string; message_id: string; from: string; to: string;
  type: string; status: string; latency_ms: number | null; at: string;
}

const STATUS_STYLES: Record<string, { dot: string; text: string }> = {
  online:   { dot: "bg-green-400", text: "text-green-400" },
  offline:  { dot: "bg-slate-600", text: "text-slate-500" },
  degraded: { dot: "bg-amber-400", text: "text-amber-400" },
};

export default function NetworkPage() {
  const [nodes, setNodes] = useState<NetworkNode[]>([]);
  const [messages, setMessages] = useState<NetworkMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<"nodes" | "messages" | "discover" | "send">("nodes");
  const [discovery, setDiscovery] = useState<NetworkNode[]>([]);
  const [discoverCapability, setDiscoverCapability] = useState("");

  // Send message form
  const [sendForm, setSendForm] = useState({ source: "", dest: "", payload: "{}" });
  const [sendResult, setSendResult] = useState<{ message_id: string; delivery_status: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [nRes, mRes] = await Promise.allSettled([
        apiClient.get("/network/nodes?limit=30"),
        apiClient.get("/network/messages?limit=30"),
      ]);
      if (nRes.status === "fulfilled") setNodes(nRes.value.data || []);
      if (mRes.status === "fulfilled") setMessages(mRes.value.data || []);
    } finally { setLoading(false); }
  };

  const discover = async () => {
    if (!discoverCapability.trim()) return;
    try {
      const res = await apiClient.get(`/network/discover?capability=${discoverCapability}`);
      setDiscovery(res.data || []);
    } catch { toast.error("Discovery failed"); }
  };

  const sendMessage = async () => {
    try {
      let payload: Record<string, unknown> = {};
      try { payload = JSON.parse(sendForm.payload); } catch { /* use empty */ }
      const res = await apiClient.post("/network/send", {
        source: sendForm.source, destination: sendForm.dest,
        payload, workspace_id: "default",
      });
      setSendResult(res.data);
      toast.success(`Message delivered: ${res.data.message_id}`);
      load();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Send failed");
    }
  };

  useEffect(() => { load(); }, []);

  const online = nodes.filter(n => n.status === "online").length;

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-cyan-600 to-blue-600 flex items-center justify-center">
              <Network className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Agent Network</h1>
              <p className="text-xs text-slate-500">Addressing · Messaging · Discovery · Broadcast</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5">
              <div className="h-2 w-2 rounded-full bg-green-400 animate-pulse" />
              <span className="text-xs text-slate-400">{online} online</span>
            </div>
            <Button size="sm" variant="ghost" onClick={load} disabled={loading} className="h-8 text-slate-400">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
          </div>
        </div>
        <div className="flex gap-1 mt-3">
          {(["nodes", "messages", "discover", "send"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn("px-3 py-1.5 text-xs font-medium rounded-lg capitalize transition-colors",
                tab === t ? "bg-violet-600 text-white" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {tab === "nodes" && (
          <>
            {nodes.length === 0 && (
              <div className="text-center py-10">
                <Network className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No nodes registered yet</p>
                <p className="text-xs text-slate-600 mt-1">Deploy agents to auto-register them on the network</p>
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {nodes.map(node => {
                const s = STATUS_STYLES[node.status] ?? STATUS_STYLES["offline"]!;
                return (
                  <div key={node.id} className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-4 space-y-3">
                    <div className="flex items-start justify-between">
                      <div className="flex items-center gap-2">
                        <div className={cn("h-2 w-2 rounded-full shrink-0 mt-1", s.dot)} />
                        <div>
                          <p className="text-sm font-medium text-slate-200">{node.name}</p>
                          <p className="text-[10px] font-mono text-slate-500 truncate max-w-[200px]">{node.address}</p>
                        </div>
                      </div>
                      <Badge className={cn("text-[9px] border shrink-0",
                        node.health_score >= 0.7 ? "bg-green-500/20 text-green-400 border-green-500/30" :
                        node.health_score >= 0.3 ? "bg-amber-500/20 text-amber-400 border-amber-500/30" :
                        "bg-slate-700 text-slate-400 border-slate-600")}>
                        {(node.health_score * 100).toFixed(0)}%
                      </Badge>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {node.capabilities.slice(0, 4).map(c => (
                        <span key={c} className="text-[9px] bg-slate-800 text-slate-500 px-1.5 py-0.5 rounded-full">{c}</span>
                      ))}
                    </div>
                    <div className="flex gap-3 text-[10px] text-slate-600">
                      <span>↑ {node.messages_sent}</span>
                      <span>↓ {node.messages_received}</span>
                      {node.avg_latency_ms && <span>{node.avg_latency_ms.toFixed(0)}ms</span>}
                    </div>
                  </div>
                );
              })}
            </div>
          </>
        )}

        {tab === "messages" && (
          <div className="space-y-2">
            {messages.map(m => (
              <div key={m.id} className="flex items-center gap-3 bg-slate-900/80 border border-slate-700/50 rounded-lg px-4 py-2.5">
                <Badge variant="outline" className={cn("text-[9px] border shrink-0",
                  m.type === "broadcast" ? "border-violet-500/30 text-violet-400" :
                  m.type === "capability" ? "border-blue-500/30 text-blue-400" :
                  "border-slate-600 text-slate-400")}>
                  {m.type}
                </Badge>
                <span className="text-[10px] font-mono text-slate-400 truncate flex-1">
                  {m.from.split("/").pop()} → {m.to.split("/").pop() || m.to.slice(-20)}
                </span>
                <Badge className={cn("text-[9px] border shrink-0",
                  m.status === "delivered" || m.status === "sent"
                    ? "bg-green-500/20 text-green-400 border-green-500/30"
                    : "bg-red-500/20 text-red-400 border-red-500/30")}>
                  {m.status}
                </Badge>
                <span className="text-[10px] text-slate-600 shrink-0">{new Date(m.at).toLocaleTimeString()}</span>
              </div>
            ))}
            {messages.length === 0 && (
              <div className="text-center py-10">
                <MessageSquare className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No messages yet</p>
              </div>
            )}
          </div>
        )}

        {tab === "discover" && (
          <div className="max-w-lg space-y-4">
            <div className="flex gap-3">
              <Input value={discoverCapability} onChange={e => setDiscoverCapability(e.target.value)}
                placeholder="e.g. research, trading, write..."
                className="bg-slate-800 border-slate-700 text-slate-100"
                onKeyDown={e => e.key === "Enter" && discover()} />
              <Button onClick={discover} className="bg-violet-600 hover:bg-violet-700 shrink-0">
                <Search className="h-4 w-4 mr-2" />Discover
              </Button>
            </div>
            <div className="space-y-2">
              {discovery.map(n => (
                <div key={n.address} className="flex items-center gap-3 bg-slate-800 rounded-lg px-3 py-2.5">
                  <div className={cn("h-2 w-2 rounded-full shrink-0",
                    (STATUS_STYLES[n.status] ?? STATUS_STYLES["offline"]!).dot)} />
                  <div className="flex-1">
                    <p className="text-xs text-slate-200">{n.name}</p>
                    <p className="text-[10px] font-mono text-slate-500">{n.address}</p>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {n.capabilities.slice(0, 3).map(c => (
                      <Badge key={c} className="text-[9px] bg-violet-500/20 text-violet-400 border-violet-500/30">{c}</Badge>
                    ))}
                  </div>
                </div>
              ))}
              {discovery.length === 0 && discoverCapability && (
                <p className="text-sm text-slate-500 text-center py-4">No agents found with that capability</p>
              )}
            </div>
          </div>
        )}

        {tab === "send" && (
          <div className="max-w-lg space-y-4">
            <div className="rounded-xl border border-slate-700/50 bg-slate-900/80 p-5 space-y-3">
              <p className="text-sm font-medium text-slate-200">Send Message</p>
              {[
                { label: "Source address", key: "source", ph: "agent://workspace/my-agent" },
                { label: "Destination address", key: "dest", ph: "agent://workspace/writer-agent or capability://workspace/research" },
              ].map(({ label, key, ph }) => (
                <div key={key}>
                  <label className="text-xs text-slate-500 mb-1 block">{label}</label>
                  <Input value={(sendForm as Record<string, string>)[key]}
                    onChange={e => setSendForm(p => ({...p, [key]: e.target.value}))}
                    placeholder={ph} className="bg-slate-800 border-slate-700 text-slate-200 text-xs font-mono" />
                </div>
              ))}
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Payload (JSON)</label>
                <textarea value={sendForm.payload}
                  onChange={e => setSendForm(p => ({...p, payload: e.target.value}))}
                  rows={3} className="w-full bg-slate-800 border border-slate-700 rounded-md text-slate-200 text-xs font-mono px-3 py-2 resize-none"
                  placeholder='{"message": "Hello from Research Agent"}' />
              </div>
              <Button onClick={sendMessage} className="w-full bg-violet-600 hover:bg-violet-700">
                <Send className="h-4 w-4 mr-2" />Send Message
              </Button>
            </div>
            {sendResult && (
              <div className="rounded-lg border border-green-500/30 bg-green-500/5 p-3">
                <div className="flex items-center gap-2 text-green-400 text-sm">
                  <CheckCircle2 className="h-4 w-4" />Message delivered
                </div>
                <p className="text-[10px] font-mono text-slate-500 mt-1">ID: {sendResult.message_id}</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
