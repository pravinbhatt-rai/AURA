"use client"

import { X, DollarSign, Clock, Zap, AlertTriangle, ChevronRight } from "lucide-react"
import { useStudioStore } from "@/store/studio.store"

export function SimulationPanel() {
  const { simulationResult, isSimulating, toggleSimulation } = useStudioStore()

  return (
    <div className="absolute bottom-0 left-0 right-0 bg-slate-900 border-t border-slate-700 shadow-2xl z-20 max-h-80 overflow-y-auto">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-700/50 sticky top-0 bg-slate-900 z-10">
        <div className="flex items-center gap-2">
          <Zap className="h-4 w-4 text-violet-400" />
          <span className="text-sm font-semibold text-white">Simulation Results</span>
          {isSimulating && (
            <span className="text-xs text-violet-400 animate-pulse">Running…</span>
          )}
        </div>
        <button onClick={toggleSimulation} className="text-slate-500 hover:text-slate-300">
          <X className="h-4 w-4" />
        </button>
      </div>

      {isSimulating && (
        <div className="p-6 flex items-center justify-center gap-3 text-slate-400">
          <Zap className="h-5 w-5 animate-pulse text-violet-400" />
          Simulating workflow…
        </div>
      )}

      {!isSimulating && simulationResult && (
        <div className="p-4 space-y-4">
          {/* Summary */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg bg-slate-800 p-3">
              <div className="flex items-center gap-1.5 text-slate-400 text-xs mb-1">
                <DollarSign className="h-3.5 w-3.5" /> Estimated Cost
              </div>
              <p className="text-lg font-semibold text-white">${simulationResult.estimatedCostUsd.toFixed(4)}</p>
            </div>
            <div className="rounded-lg bg-slate-800 p-3">
              <div className="flex items-center gap-1.5 text-slate-400 text-xs mb-1">
                <Clock className="h-3.5 w-3.5" /> Estimated Time
              </div>
              <p className="text-lg font-semibold text-white">
                {simulationResult.estimatedLatencyMs < 1000
                  ? `${simulationResult.estimatedLatencyMs.toFixed(0)}ms`
                  : `${(simulationResult.estimatedLatencyMs / 1000).toFixed(1)}s`}
              </p>
            </div>
            <div className="rounded-lg bg-slate-800 p-3">
              <div className="flex items-center gap-1.5 text-slate-400 text-xs mb-1">
                <Zap className="h-3.5 w-3.5" /> Tool Calls
              </div>
              <p className="text-lg font-semibold text-white">{simulationResult.toolCalls.length}</p>
            </div>
            <div className="rounded-lg bg-slate-800 p-3">
              <div className="flex items-center gap-1.5 text-slate-400 text-xs mb-1">
                <Zap className="h-3.5 w-3.5" /> Model Calls
              </div>
              <p className="text-lg font-semibold text-white">{simulationResult.modelCalls.length}</p>
            </div>
          </div>

          {/* Warnings */}
          {simulationResult.warnings.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-xs font-semibold text-amber-400 flex items-center gap-1.5">
                <AlertTriangle className="h-3.5 w-3.5" /> Warnings
              </p>
              {simulationResult.warnings.map((w, i) => (
                <div key={i} className="flex items-start gap-2 rounded-lg bg-amber-500/10 border border-amber-500/20 px-3 py-2">
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
                  <p className="text-xs text-amber-300">{w}</p>
                </div>
              ))}
            </div>
          )}

          {/* Execution path */}
          {simulationResult.executionPath.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-2 flex items-center gap-1.5">
                <ChevronRight className="h-3.5 w-3.5" /> Execution Path ({simulationResult.executionPath.length} steps)
              </p>
              <div className="space-y-1">
                {simulationResult.executionPath.map((step, i) => (
                  <div key={i} className="flex items-center gap-3 text-xs">
                    <div className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-700 text-slate-400 shrink-0 text-[10px]">
                      {i + 1}
                    </div>
                    <div className="flex-1 flex items-center justify-between min-w-0">
                      <span className="text-slate-300 truncate">{step.label}</span>
                      <div className="flex items-center gap-3 shrink-0 ml-2">
                        <span className="text-slate-500">{step.estimatedLatencyMs < 1000 ? `${step.estimatedLatencyMs.toFixed(0)}ms` : `${(step.estimatedLatencyMs / 1000).toFixed(1)}s`}</span>
                        {step.estimatedCostUsd > 0 && (
                          <span className="text-slate-500">${step.estimatedCostUsd.toFixed(4)}</span>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {!isSimulating && !simulationResult && (
        <div className="p-6 text-center text-slate-600 text-sm">
          Click Simulate in the toolbar to analyze your workflow
        </div>
      )}
    </div>
  )
}
