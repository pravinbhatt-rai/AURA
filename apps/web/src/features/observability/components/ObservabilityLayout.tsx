"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity } from "lucide-react";
import { cn } from "@/lib/utils";
import { PeriodSelector } from "./PeriodSelector";
import { FilterBar } from "./FilterBar";

const NAV_TABS = [
  { label: "Overview",      href: "/observability" },
  { label: "Cost",          href: "/observability/cost" },
  { label: "Tokens",        href: "/observability/tokens" },
  { label: "Traces",        href: "/observability/traces" },
  { label: "Models",        href: "/observability/models" },
  { label: "Tools",         href: "/observability/tools" },
  { label: "Hallucinations",href: "/observability/hallucinations" },
  { label: "Reliability",   href: "/observability/reliability" },
  { label: "Agents",        href: "/observability/agents" },
  { label: "Deployments",   href: "/observability/deployments" },
];

interface ObservabilityLayoutProps {
  children: React.ReactNode;
}

export function ObservabilityLayout({ children }: ObservabilityLayoutProps) {
  const pathname = usePathname();

  const isActive = (href: string) => {
    if (href === "/observability") return pathname === "/observability";
    return pathname.startsWith(href);
  };

  return (
    <div className="-mx-4 md:-mx-6 lg:-mx-8 flex flex-col min-h-screen">
      {/* Top bar */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-700/50 bg-slate-900/50 backdrop-blur-sm shrink-0">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/10 border border-violet-500/20">
            <Activity className="h-4 w-4 text-violet-400" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-white">Observability</h1>
            <p className="text-xs text-slate-500">Monitor your AI agents in real-time</p>
          </div>
        </div>
        <PeriodSelector />
      </div>

      {/* Navigation tabs */}
      <div className="flex items-center gap-0 border-b border-slate-700/50 px-6 overflow-x-auto shrink-0 scrollbar-none">
        {NAV_TABS.map((tab) => (
          <Link
            key={tab.href}
            href={tab.href}
            className={cn(
              "px-3.5 py-3 text-sm font-medium whitespace-nowrap border-b-2 transition-all duration-150 shrink-0",
              isActive(tab.href)
                ? "border-violet-500 text-violet-400"
                : "border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-600",
            )}
          >
            {tab.label}
          </Link>
        ))}
      </div>

      {/* Global filter bar */}
      <FilterBar />

      {/* Page content */}
      <div className="flex-1 min-h-0">
        {children}
      </div>
    </div>
  );
}
