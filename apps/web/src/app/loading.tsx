import { Bot } from "lucide-react";

export default function Loading() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background">
      <div className="flex flex-col items-center gap-6">
        {/* Logo with pulse animation */}
        <div className="relative">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600 to-indigo-600 shadow-lg shadow-violet-500/30">
            <Bot className="h-8 w-8 text-white" />
          </div>
          {/* Ripple rings */}
          <div className="absolute inset-0 rounded-2xl animate-ping bg-violet-500/20" />
        </div>

        {/* Brand name */}
        <div className="text-center">
          <p className="text-xl font-bold gradient-text">Aura</p>
          <p className="text-xs text-muted-foreground mt-1">Loading...</p>
        </div>

        {/* Progress dots */}
        <div className="flex items-center gap-1.5">
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              className="h-1.5 w-1.5 rounded-full bg-violet-500/60 animate-pulse"
              style={{ animationDelay: `${i * 150}ms` }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
