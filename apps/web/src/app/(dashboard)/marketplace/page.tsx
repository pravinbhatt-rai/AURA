"use client";

import { useState, useEffect, useCallback } from "react";
import {
  Search, Star, Download, TrendingUp, DollarSign, Shield,
  Package, Zap, Filter, ChevronDown, Loader2, CheckCircle2,
  Globe, Lock, Building2, Sparkles, Crown, Medal, Award,
  BarChart3, ArrowRight, Plus, X, ExternalLink,
  Heart, ShoppingCart, Code2, MessageCircle, Network,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/axios";
import { toast } from "sonner";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Listing {
  id: string;
  name: string;
  slug: string;
  tagline: string;
  description: string;
  pricing: { model: string; price_usd?: number; per_request_usd?: number; trial_days?: number };
  license_type: string;
  frameworks: string[];
  capabilities: string[];
  tags: string[];
  avg_rating: number | null;
  review_count: number;
  install_count: number;
  is_featured: boolean;
  status: string;
  published_at: string | null;
}

interface Category {
  id: string;
  name: string;
  slug: string;
  icon: string;
  listing_count: number;
}

interface InstallResult {
  install_id: string;
  listing_name: string;
  status: string;
  install_plan: {
    steps: { step: string; status: string; message: string }[];
    secrets_needed: string[];
    auto_deployable: boolean;
  };
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const PRICING_LABELS: Record<string, { label: string; color: string }> = {
  free:        { label: "Free",        color: "bg-green-500/20 text-green-400 border-green-500/30" },
  one_time:    { label: "One-time",    color: "bg-blue-500/20 text-blue-400 border-blue-500/30" },
  monthly:     { label: "Monthly",     color: "bg-violet-500/20 text-violet-400 border-violet-500/30" },
  usage_based: { label: "Pay per use", color: "bg-amber-500/20 text-amber-400 border-amber-500/30" },
  enterprise:  { label: "Enterprise",  color: "bg-slate-500/20 text-slate-400 border-slate-600" },
};

const CERT_ICONS: Record<string, React.ElementType> = {
  elite:    Crown,
  platinum: Award,
  gold:     Medal,
  silver:   Shield,
  bronze:   Shield,
};

function PriceBadge({ pricing }: { pricing: Listing["pricing"] }) {
  const style = PRICING_LABELS[pricing.model] ?? PRICING_LABELS["free"]!;
  const label = pricing.model === "monthly" && pricing.price_usd
    ? `$${pricing.price_usd}/mo`
    : pricing.model === "one_time" && pricing.price_usd
      ? `$${pricing.price_usd}`
      : pricing.model === "usage_based" && pricing.per_request_usd
        ? `$${pricing.per_request_usd}/req`
        : style.label;
  return (
    <Badge className={cn("text-[10px] border font-medium", style.color)}>{label}</Badge>
  );
}

function StarRating({ rating, count }: { rating: number | null; count: number }) {
  if (!rating) return <span className="text-xs text-slate-600">No reviews</span>;
  return (
    <div className="flex items-center gap-1">
      <Star className="h-3 w-3 text-amber-400 fill-amber-400" />
      <span className="text-xs text-slate-300 font-medium">{rating.toFixed(1)}</span>
      <span className="text-[10px] text-slate-600">({count})</span>
    </div>
  );
}

function ListingCard({ listing, onInstall }: { listing: Listing; onInstall: (id: string, name: string) => void }) {
  const CertIcon = CERT_ICONS["silver"];
  return (
    <div className={cn(
      "rounded-xl border bg-slate-900/80 p-5 flex flex-col gap-3 hover:border-violet-500/30 transition-all duration-200 group",
      listing.is_featured ? "border-violet-500/40" : "border-slate-700/50",
    )}>
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-sm font-semibold text-slate-100 group-hover:text-white transition-colors">
              {listing.name}
            </span>
            {listing.is_featured && (
              <Badge className="text-[10px] bg-amber-500/20 text-amber-400 border-amber-500/30 px-1">
                <Crown className="h-2.5 w-2.5 mr-0.5" />Featured
              </Badge>
            )}
            <PriceBadge pricing={listing.pricing} />
          </div>
          <p className="text-xs text-slate-500 mt-0.5">{listing.tagline}</p>
        </div>
        <div className="h-10 w-10 rounded-lg bg-gradient-to-br from-violet-600/20 to-indigo-600/20 border border-violet-500/20 flex items-center justify-center shrink-0">
          <Package className="h-5 w-5 text-violet-400" />
        </div>
      </div>

      {/* Description */}
      <p className="text-xs text-slate-500 line-clamp-2">{listing.description}</p>

      {/* Capabilities */}
      {listing.capabilities && listing.capabilities.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {listing.capabilities.slice(0, 4).map(c => (
            <span key={c} className="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-500 capitalize">
              {c.replace(/_/g, " ")}
            </span>
          ))}
          {listing.capabilities.length > 4 && (
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-600">
              +{listing.capabilities.length - 4}
            </span>
          )}
        </div>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between pt-1 border-t border-slate-800">
        <div className="flex items-center gap-3">
          <StarRating rating={listing.avg_rating} count={listing.review_count} />
          <div className="flex items-center gap-1 text-[10px] text-slate-600">
            <Download className="h-3 w-3" />
            {listing.install_count.toLocaleString()}
          </div>
        </div>
        <Button size="sm"
          onClick={() => onInstall(listing.id, listing.name)}
          className="h-7 text-xs bg-violet-600 hover:bg-violet-700 px-3">
          {listing.pricing.model === "free" ? "Install" : "Get"}
        </Button>
      </div>
    </div>
  );
}

// ─── Install modal ────────────────────────────────────────────────────────────

function InstallModal({ result, onClose }: { result: InstallResult; onClose: () => void }) {
  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl p-6 w-full max-w-md">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-5 w-5 text-green-400" />
            <span className="font-semibold text-slate-100">Installing {result.listing_name}</span>
          </div>
          <button onClick={onClose} className="text-slate-500 hover:text-slate-300">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2 mb-4">
          {result.install_plan.steps.map((step, i) => (
            <div key={i} className="flex items-center gap-2 text-xs">
              <div className="h-5 w-5 rounded-full bg-violet-500/20 border border-violet-500/30 flex items-center justify-center shrink-0">
                <span className="text-[9px] text-violet-400 font-bold">{i + 1}</span>
              </div>
              <span className="text-slate-400">{step.message}</span>
            </div>
          ))}
        </div>

        {result.install_plan.secrets_needed.length > 0 && (
          <div className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 mb-4">
            <p className="text-xs font-medium text-amber-400 mb-1">Secrets required</p>
            <div className="flex flex-wrap gap-1">
              {result.install_plan.secrets_needed.map(s => (
                <code key={s} className="text-[10px] bg-slate-800 text-amber-400 px-1.5 py-0.5 rounded">{s}</code>
              ))}
            </div>
          </div>
        )}

        {result.install_plan.auto_deployable && (
          <p className="text-xs text-green-400 mb-4 flex items-center gap-1">
            <CheckCircle2 className="h-3 w-3" />Auto-deployable — no manual configuration needed
          </p>
        )}

        <Button className="w-full bg-violet-600 hover:bg-violet-700" onClick={onClose}>
          Go to Platform to Deploy
        </Button>
      </div>
    </div>
  );
}

// ─── Publish panel ────────────────────────────────────────────────────────────

function PublishPanel({ onClose }: { onClose: () => void }) {
  const [form, setForm] = useState({
    name: "", tagline: "", description: "", capabilities: "",
    tags: "", pricing_model: "free", price_usd: "",
    license_type: "mit", github_url: "",
  });
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ status: string; certification: { tier: string; badges: string[] }; issues: { message: string }[] } | null>(null);

  const submit = async () => {
    if (!form.name || !form.description) { toast.error("Name and description required"); return; }
    setLoading(true);
    try {
      const res = await apiClient.post("/marketplace/publish", {
        name: form.name.trim(),
        tagline: form.tagline.trim(),
        description: form.description.trim(),
        capabilities: form.capabilities.split(",").map(s => s.trim()).filter(Boolean),
        tags: form.tags.split(",").map(s => s.trim()).filter(Boolean),
        pricing: {
          model: form.pricing_model,
          price_usd: form.price_usd ? parseFloat(form.price_usd) : undefined,
        },
        license_type: form.license_type,
        github_url: form.github_url || undefined,
      });
      setResult(res.data);
      if (res.data.can_publish) {
        toast.success(`Published! Tier: ${res.data.certification.tier}`);
      } else {
        toast.warning("Submitted for review — fix issues to publish");
      }
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Publish failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl p-6 w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between mb-5">
          <h2 className="font-semibold text-slate-100 flex items-center gap-2">
            <Plus className="h-4 w-4 text-violet-400" />Publish Agent
          </h2>
          <button onClick={onClose}><X className="h-4 w-4 text-slate-500" /></button>
        </div>

        {result ? (
          <div className="space-y-3">
            <div className={cn("flex items-center gap-2 text-sm font-medium",
              result.status === "pending_review" ? "text-green-400" : "text-amber-400")}>
              {result.status === "pending_review"
                ? <><CheckCircle2 className="h-4 w-4" />Published successfully!</>
                : <><Shield className="h-4 w-4" />Review required</>
              }
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-400">Certification:</span>
              <Badge className="text-xs bg-violet-500/20 text-violet-400 border-violet-500/30 capitalize">
                {result.certification.tier}
              </Badge>
              {result.certification.badges.map(b => (
                <Badge key={b} variant="outline" className="text-[10px] border-slate-600 text-slate-400">{b}</Badge>
              ))}
            </div>
            {result.issues.length > 0 && (
              <div className="space-y-1">
                {result.issues.map((issue, i) => (
                  <p key={i} className="text-xs text-amber-400 flex items-start gap-1">
                    <Shield className="h-3 w-3 mt-0.5 shrink-0" />{issue.message}
                  </p>
                ))}
              </div>
            )}
            <Button className="w-full mt-2" variant="outline" onClick={onClose}>Close</Button>
          </div>
        ) : (
          <div className="space-y-3">
            {[
              { label: "Agent Name *", key: "name", placeholder: "e.g. SEO Research Agent" },
              { label: "Tagline", key: "tagline", placeholder: "One line description" },
              { label: "Description *", key: "description", placeholder: "Describe what your agent does (min 20 chars)", multiline: true },
              { label: "Capabilities (comma-sep)", key: "capabilities", placeholder: "web_search, data_analysis, write" },
              { label: "Tags (comma-sep)", key: "tags", placeholder: "seo, research, content" },
              { label: "GitHub URL", key: "github_url", placeholder: "https://github.com/..." },
            ].map(({ label, key, placeholder, multiline }) => (
              <div key={key}>
                <label className="text-xs text-slate-400 mb-1 block">{label}</label>
                {multiline
                  ? <textarea value={(form as Record<string, string>)[key]}
                      onChange={e => setForm(prev => ({ ...prev, [key]: e.target.value }))}
                      placeholder={placeholder} rows={3}
                      className="w-full bg-slate-800 border border-slate-700 rounded-md text-slate-100 text-sm px-3 py-2 resize-none" />
                  : <Input value={(form as Record<string, string>)[key]}
                      onChange={e => setForm(prev => ({ ...prev, [key]: e.target.value }))}
                      placeholder={placeholder}
                      className="bg-slate-800 border-slate-700 text-slate-100 text-sm h-8" />
                }
              </div>
            ))}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-slate-400 mb-1 block">Pricing</label>
                <select value={form.pricing_model}
                  onChange={e => setForm(p => ({ ...p, pricing_model: e.target.value }))}
                  className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-100 text-sm px-2">
                  {["free", "monthly", "one_time", "usage_based", "enterprise"].map(m =>
                    <option key={m} value={m}>{m}</option>
                  )}
                </select>
              </div>
              {form.pricing_model !== "free" && form.pricing_model !== "enterprise" && (
                <div>
                  <label className="text-xs text-slate-400 mb-1 block">
                    {form.pricing_model === "usage_based" ? "$/request" : "$/month or $/one-time"}
                  </label>
                  <Input value={form.price_usd}
                    onChange={e => setForm(p => ({ ...p, price_usd: e.target.value }))}
                    placeholder="19.00" type="number" step="0.01"
                    className="bg-slate-800 border-slate-700 text-slate-100 text-sm h-8" />
                </div>
              )}
              <div>
                <label className="text-xs text-slate-400 mb-1 block">License</label>
                <select value={form.license_type}
                  onChange={e => setForm(p => ({ ...p, license_type: e.target.value }))}
                  className="w-full h-8 bg-slate-800 border border-slate-700 rounded-md text-slate-100 text-sm px-2">
                  {["mit", "apache", "gpl", "commercial", "private", "enterprise", "custom"].map(l =>
                    <option key={l} value={l}>{l}</option>
                  )}
                </select>
              </div>
            </div>

            <Button onClick={submit} disabled={loading} className="w-full bg-violet-600 hover:bg-violet-700 mt-2">
              {loading ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Publishing…</> : "Publish Agent"}
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

const CATEGORY_ICONS: Record<string, React.ElementType> = {
  LayoutGrid: Package, Search: Search, TrendingUp: TrendingUp,
  FileText: Zap, MessageCircle: MessageCircle, Heart: Heart,
  ShoppingCart: ShoppingCart, Code2: Code2, Mail: MessageCircle, Network: Network,
};

export default function MarketplacePage() {
  const [listings, setListings] = useState<Listing[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [selectedCat, setSelectedCat] = useState("");
  const [pricingFilter, setPricingFilter] = useState("");
  const [sortBy, setSortBy] = useState("installs");
  const [installing, setInstalling] = useState<string | null>(null);
  const [installResult, setInstallResult] = useState<InstallResult | null>(null);
  const [showPublish, setShowPublish] = useState(false);
  const [copilotQ, setCopilotQ] = useState("");
  const [copilotResult, setCopilotResult] = useState<{ bundle: string; recommended_agents: string[]; explanation: string } | null>(null);
  const [tab, setTab] = useState<"browse" | "featured" | "copilot">("browse");

  const search = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        q: searchQ, category: selectedCat,
        pricing: pricingFilter, sort: sortBy, limit: "24",
      });
      const res = await apiClient.get(`/marketplace/search?${params}`);
      setListings(res.data.listings || []);
    } catch {
      // fall back to listings endpoint
      try {
        const res = await apiClient.get(`/marketplace/listings?limit=24`);
        setListings(res.data || []);
      } catch { setListings([]); }
    } finally {
      setLoading(false);
    }
  }, [searchQ, selectedCat, pricingFilter, sortBy]);

  useEffect(() => {
    search();
    apiClient.get("/marketplace/categories").then(r => setCategories(r.data || [])).catch(() => {});
  }, [search]);

  const install = async (listingId: string, name: string) => {
    setInstalling(listingId);
    try {
      const res = await apiClient.post("/marketplace/install", {
        listing_id: listingId,
        project_id: "00000000-0000-0000-0000-000000000001", // use active project
      });
      setInstallResult(res.data);
      toast.success(`${name} installed`);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Install failed");
    } finally {
      setInstalling(null);
    }
  };

  const askCopilot = async () => {
    if (!copilotQ.trim()) return;
    try {
      const res = await apiClient.get(`/marketplace/copilot/recommend?intent=${encodeURIComponent(copilotQ)}`);
      setCopilotResult(res.data);
    } catch { toast.error("Copilot failed"); }
  };

  return (
    <div className="flex flex-col h-full bg-[#0a0f1e]">
      {/* Header */}
      <div className="border-b border-slate-800 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center">
              <ShoppingCart className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-100">Agent Marketplace</h1>
              <p className="text-xs text-slate-500">Discover, install, and monetize AI agents</p>
            </div>
          </div>
          <Button onClick={() => setShowPublish(true)}
            className="bg-violet-600 hover:bg-violet-700 text-sm">
            <Plus className="h-4 w-4 mr-2" />Publish Agent
          </Button>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 mt-4">
          {(["browse", "featured", "copilot"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn("px-4 py-1.5 rounded-lg text-sm font-medium transition-colors capitalize",
                t === tab
                  ? "bg-violet-600 text-white"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800")}>
              {t === "copilot" ? "✦ Copilot" : t}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Left: categories */}
        <div className="w-[200px] shrink-0 border-r border-slate-800 overflow-y-auto p-3">
          <p className="text-[10px] text-slate-600 uppercase tracking-wider px-2 mb-2">Categories</p>
          <button
            onClick={() => { setSelectedCat(""); search(); }}
            className={cn("w-full text-left text-sm px-3 py-2 rounded-lg mb-1 transition-colors",
              !selectedCat ? "bg-violet-600/20 text-violet-400" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
            All Agents
          </button>
          {categories.map(cat => {
            const Icon = CATEGORY_ICONS[cat.icon] || Package;
            return (
              <button key={cat.id}
                onClick={() => { setSelectedCat(cat.slug); search(); }}
                className={cn("w-full text-left flex items-center gap-2 text-sm px-3 py-2 rounded-lg mb-0.5 transition-colors",
                  selectedCat === cat.slug
                    ? "bg-violet-600/20 text-violet-400"
                    : "text-slate-400 hover:bg-slate-800 hover:text-slate-200")}>
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate">{cat.name}</span>
              </button>
            );
          })}
        </div>

        {/* Main content */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {tab !== "copilot" && (
            /* Search bar */
            <div className="border-b border-slate-800 px-6 py-3 flex gap-3 items-center">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                <Input
                  value={searchQ}
                  onChange={e => setSearchQ(e.target.value)}
                  onKeyDown={e => e.key === "Enter" && search()}
                  placeholder="Search agents, capabilities, tools..."
                  className="pl-9 bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600"
                />
              </div>
              <select value={pricingFilter} onChange={e => { setPricingFilter(e.target.value); search(); }}
                className="bg-slate-800 border border-slate-700 rounded-md text-slate-300 text-sm px-3 h-9">
                <option value="">All pricing</option>
                <option value="free">Free</option>
                <option value="paid">Paid</option>
                <option value="subscription">Subscription</option>
              </select>
              <select value={sortBy} onChange={e => { setSortBy(e.target.value); search(); }}
                className="bg-slate-800 border border-slate-700 rounded-md text-slate-300 text-sm px-3 h-9">
                <option value="installs">Most installed</option>
                <option value="rating">Highest rated</option>
                <option value="newest">Newest</option>
              </select>
              <Button size="sm" onClick={search} className="bg-violet-600 hover:bg-violet-700 h-9 px-4">
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              </Button>
            </div>
          )}

          <div className="flex-1 overflow-y-auto p-6">
            {/* Copilot tab */}
            {tab === "copilot" && (
              <div className="max-w-2xl mx-auto space-y-5">
                <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-5">
                  <div className="flex items-center gap-2 mb-3">
                    <Sparkles className="h-4 w-4 text-violet-400" />
                    <span className="text-sm font-medium text-violet-400">Marketplace Copilot</span>
                  </div>
                  <div className="flex gap-3">
                    <Input
                      value={copilotQ}
                      onChange={e => setCopilotQ(e.target.value)}
                      placeholder="Build me a customer support company..."
                      className="bg-slate-800 border-slate-700 text-slate-100 placeholder:text-slate-600"
                      onKeyDown={e => e.key === "Enter" && askCopilot()}
                    />
                    <Button onClick={askCopilot} className="bg-violet-600 hover:bg-violet-700 shrink-0">
                      <ArrowRight className="h-4 w-4" />
                    </Button>
                  </div>
                  <div className="flex gap-2 mt-2">
                    {["customer support company", "doctor appointment system", "SEO platform"].map(ex => (
                      <button key={ex} onClick={() => { setCopilotQ(`Build me a ${ex}`); }}
                        className="text-[10px] px-2 py-1 rounded-full bg-slate-800 text-slate-500 hover:text-violet-400 transition-colors">
                        {ex}
                      </button>
                    ))}
                  </div>
                </div>

                {copilotResult && (
                  <div className="rounded-xl border border-slate-700 bg-slate-900 p-5 space-y-4">
                    <div>
                      <h3 className="text-base font-semibold text-slate-100">{copilotResult.bundle}</h3>
                      <p className="text-xs text-slate-400 mt-1">{copilotResult.explanation}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500 mb-2">Recommended agents:</p>
                      <div className="grid grid-cols-2 gap-2">
                        {copilotResult.recommended_agents.map(name => (
                          <div key={name} className="flex items-center justify-between bg-slate-800 rounded-lg px-3 py-2">
                            <div className="flex items-center gap-2">
                              <Package className="h-3.5 w-3.5 text-violet-400" />
                              <span className="text-xs text-slate-300">{name}</span>
                            </div>
                            <Badge variant="outline" className="text-[10px] border-slate-600 text-slate-500">search</Badge>
                          </div>
                        ))}
                      </div>
                    </div>
                    <Button className="bg-violet-600 hover:bg-violet-700 w-full text-sm"
                      onClick={() => { setTab("browse"); setSearchQ(copilotResult.bundle); search(); }}>
                      Search Marketplace
                    </Button>
                  </div>
                )}
              </div>
            )}

            {/* Browse / Featured tabs */}
            {tab !== "copilot" && (
              <>
                {loading && (
                  <div className="flex items-center justify-center h-40">
                    <Loader2 className="h-6 w-6 text-violet-400 animate-spin" />
                  </div>
                )}

                {!loading && listings.length === 0 && (
                  <div className="flex flex-col items-center justify-center h-40 text-center">
                    <Package className="h-8 w-8 text-slate-700 mb-3" />
                    <p className="text-sm text-slate-500">No agents found</p>
                    <p className="text-xs text-slate-600 mt-1">
                      Be the first to publish! Click "Publish Agent" above.
                    </p>
                  </div>
                )}

                {!loading && listings.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    {listings
                      .filter(l => tab !== "featured" || l.is_featured)
                      .map(listing => (
                        <ListingCard
                          key={listing.id}
                          listing={listing}
                          onInstall={(id, name) => install(id, name)}
                        />
                      ))
                    }
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </div>

      {/* Install result modal */}
      {installResult && (
        <InstallModal result={installResult} onClose={() => setInstallResult(null)} />
      )}

      {/* Publish panel */}
      {showPublish && <PublishPanel onClose={() => setShowPublish(false)} />}
    </div>
  );
}
