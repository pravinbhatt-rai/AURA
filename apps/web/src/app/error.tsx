"use client";

import { AlertTriangle, RefreshCw, Home } from "lucide-react";
import { Button } from "@/components/ui/button";
import Link from "next/link";

interface ErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function Error({ error, reset }: ErrorProps) {
  // NOTE: Do NOT call console.error here.
  // Next.js dev mode overrides console.error to show its own overlay,
  // which triggers another render of this component → infinite loop.

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <div className="max-w-md w-full text-center space-y-6">
        {/* Icon */}
        <div className="flex justify-center">
          <div className="flex h-20 w-20 items-center justify-center rounded-full bg-red-100 dark:bg-red-900/30">
            <AlertTriangle className="h-10 w-10 text-red-600 dark:text-red-400" />
          </div>
        </div>

        {/* Content */}
        <div className="space-y-2">
          <h1 className="text-2xl font-bold">Something went wrong</h1>
          <p className="text-muted-foreground text-sm">
            An unexpected error occurred. Our team has been notified. Please try again.
          </p>
          {error?.digest && (
            <p className="text-xs text-muted-foreground">
              Error ID: <code className="bg-muted px-1 py-0.5 rounded">{error.digest}</code>
            </p>
          )}
        </div>

        {/* Error details (dev only) */}
        {process.env.NODE_ENV === "development" && (
          <div className="rounded-lg border bg-muted/50 p-4 text-left">
            <p className="text-xs font-medium text-muted-foreground mb-1">Error details:</p>
            <code className="text-xs text-destructive break-all">{error?.message ?? 'Unknown error'}</code>
          </div>
        )}

        {/* Actions */}
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <Button onClick={reset} className="gap-2">
            <RefreshCw className="h-4 w-4" />
            Try again
          </Button>
          <Button variant="outline" asChild>
            <Link href="/" className="gap-2">
              <Home className="h-4 w-4" />
              Go home
            </Link>
          </Button>
        </div>
      </div>
    </div>
  );
}
