"use client";

import { TrendingUp, TrendingDown, Minus } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: LucideIcon;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
  color?: "violet" | "blue" | "green" | "red" | "amber" | "cyan";
  loading?: boolean;
  className?: string;
}

const colorMap = {
  violet: "text-violet-400 bg-violet-500/10",
  blue: "text-blue-400 bg-blue-500/10",
  green: "text-emerald-400 bg-emerald-500/10",
  red: "text-red-400 bg-red-500/10",
  amber: "text-amber-400 bg-amber-500/10",
  cyan: "text-cyan-400 bg-cyan-500/10",
};

const trendColorMap = {
  up: "text-emerald-400",
  down: "text-red-400",
  neutral: "text-slate-400",
};

export function MetricCard({
  title,
  value,
  subtitle,
  icon: Icon,
  trend,
  trendValue,
  color = "violet",
  loading = false,
  className,
}: MetricCardProps) {
  const TrendIcon =
    trend === "up" ? TrendingUp : trend === "down" ? TrendingDown : Minus;

  if (loading) {
    return (
      <div
        className={cn(
          "rounded-xl border border-slate-700 bg-slate-800/50 p-5",
          className,
        )}
      >
        <div className="flex items-start justify-between">
          <Skeleton className="h-4 w-28 bg-slate-700" />
          <Skeleton className="h-9 w-9 rounded-lg bg-slate-700" />
        </div>
        <Skeleton className="mt-4 h-8 w-32 bg-slate-700" />
        <Skeleton className="mt-2 h-3 w-24 bg-slate-700" />
      </div>
    );
  }

  return (
    <div
      className={cn(
        "rounded-xl border border-slate-700 bg-slate-800/50 p-5 transition-all hover:border-slate-600 hover:bg-slate-800",
        className,
      )}
    >
      <div className="flex items-start justify-between">
        <p className="text-sm font-medium text-slate-400">{title}</p>
        {Icon && (
          <div className={cn("rounded-lg p-2", colorMap[color])}>
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>

      <div className="mt-3">
        <p className="text-2xl font-bold text-white tabular-nums">
          {value}
        </p>
        {(subtitle || trendValue) && (
          <div className="mt-1.5 flex items-center gap-2">
            {trend && trendValue && (
              <span
                className={cn(
                  "flex items-center gap-0.5 text-xs font-medium",
                  trendColorMap[trend],
                )}
              >
                <TrendIcon className="h-3 w-3" />
                {trendValue}
              </span>
            )}
            {subtitle && (
              <span className="text-xs text-slate-500">{subtitle}</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
