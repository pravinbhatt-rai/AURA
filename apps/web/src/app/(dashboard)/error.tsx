"use client";

import { AlertTriangle, RefreshCw, Home } from "lucide-react";
import { Button } from "@/components/ui/button";
import Link from "next/link";

interface ErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function DashboardError({ error, reset }: ErrorProps) {
  return (
    <div className="flex min-h-[60vh] items-center justify-center p-8">
      <div className="max-w-md w-full text-center space-y-6">
        <div className="flex justify-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-full bg-red-100 dark:bg-red-900/20">
            <AlertTriangle className="h-8 w-8 text-red-600 dark:text-red-400" />
          </div>
        </div>
        <div className="space-y-2">
          <h2 className="text-xl font-bold">Something went wrong</h2>
          <p className="text-sm text-muted-foreground">
            This page encountered an error. Try again or go back to the dashboard.
          </p>
          {error?.digest && (
            <p className="text-xs text-muted-foreground">
              ID: <code className="bg-muted px-1 py-0.5 rounded text-xs">{error.digest}</code>
            </p>
          )}
        </div>
        {process.env.NODE_ENV === "development" && error?.message && (
          <div className="rounded-lg border bg-muted/50 p-4 text-left">
            <p className="text-xs font-medium text-muted-foreground mb-1">Error:</p>
            <code className="text-xs text-destructive break-all">{error.message}</code>
          </div>
        )}
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <Button onClick={reset} size="sm" className="gap-2">
            <RefreshCw className="h-3.5 w-3.5" />
            Try again
          </Button>
          <Button variant="outline" size="sm" asChild>
            <Link href="/dashboard" className="gap-2">
              <Home className="h-3.5 w-3.5" />
              Dashboard
            </Link>
          </Button>
        </div>
      </div>
    </div>
  );
}
