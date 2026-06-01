"use client"

import { useState } from "react"
import { Save, Play, Rocket, History, Sparkles, LayoutDashboard, Undo2, Redo2, Loader2, CheckCircle, Columns, Eye } from "lucide-react"
import { cn } from "@/lib/utils"
import { useStudioStore } from "@/store/studio.store"
import { studioService } from "@/services/studio.service"
import { toast } from "sonner"
import type { Workflow } from "@/types/studio"

interface Props {
  workflow: Workflow
  onSaved?: (wf: Workflow) => void
}

export function WorkflowToolbar({ workflow, onSaved }: Props) {
  const {
    canvasState, isDirty, lastSavedAt, markSaved,
    toggleLibrary, toggleProperties,
    toggleCopilot, setIsSimulating, setSimulationResult,
    undo, redo, history, historyIndex,
    libraryOpen, propertiesPanelOpen, copilotPanelOpen,
  } = useStudioStore()

  const [saving, setSaving] = useState(false)
  const [deploying, setDeploying] = useState(false)

  const handleSave = async () => {
    if (!isDirty || saving) return
    setSaving(true)
    try {
      const updated = await studioService.saveCanvas(workflow.id, canvasState)
      markSaved()
      onSaved?.(updated)
      toast.success("Workflow saved")
    } catch {
      toast.error("Failed to save workflow")
    } finally {
      setSaving(false)
    }
  }

  const handleSimulate = async () => {
    setIsSimulating(true)
    if (!useStudioStore.getState().simulationPanelOpen) {
      useStudioStore.getState().toggleSimulation()
    }
    try {
      const result = await studioService.simulate(workflow.id, canvasState)
      setSimulationResult(result)
      toast.success(`Simulation complete — estimated $${result.estimatedCostUsd.toFixed(4)}`)
    } catch {
      toast.error("Simulation failed")
    } finally {
      setIsSimulating(false)
    }
  }

  const handleDeploy = async () => {
    setDeploying(true)
    try {
      // Auto-save first
      await studioService.saveCanvas(workflow.id, canvasState)
      markSaved()
      const result = await studioService.deploy(workflow.id, workflow.projectId)
      toast.success(`Workflow deployed — execution ${result.executionId.slice(0, 8)}…`)
    } catch {
      toast.error("Deployment failed")
    } finally {
      setDeploying(false)
    }
  }

  const canUndo = historyIndex > 0
  const canRedo = historyIndex < history.length - 1

  return (
    <div className="flex h-14 items-center gap-2 border-b border-slate-700/50 bg-slate-900 px-4 shrink-0">
      {/* Left: workflow name */}
      <div className="flex items-center gap-3 min-w-0 mr-2">
        <LayoutDashboard className="h-4 w-4 text-violet-400 shrink-0" />
        <span className="text-sm font-semibold text-white truncate max-w-[200px]">{workflow.name}</span>
        <span className={cn(
          "text-[10px] rounded-full px-2 py-0.5 font-medium shrink-0",
          workflow.status === "published" ? "bg-green-500/20 text-green-400" :
          workflow.status === "draft" ? "bg-slate-700 text-slate-400" :
          "bg-amber-500/20 text-amber-400"
        )}>
          {workflow.status}
        </span>
      </div>

      {/* Divider */}
      <div className="h-6 w-px bg-slate-700 mx-1" />

      {/* Panel toggles */}
      <div className="flex items-center gap-1">
        <ToolbarButton active={libraryOpen} onClick={toggleLibrary} title="Node Library">
          <Columns className="h-4 w-4" />
        </ToolbarButton>
        <ToolbarButton active={propertiesPanelOpen} onClick={toggleProperties} title="Properties">
          <Eye className="h-4 w-4" />
        </ToolbarButton>
      </div>

      {/* Divider */}
      <div className="h-6 w-px bg-slate-700 mx-1" />

      {/* History */}
      <div className="flex items-center gap-1">
        <ToolbarButton disabled={!canUndo} onClick={undo} title="Undo (Ctrl+Z)">
          <Undo2 className="h-4 w-4" />
        </ToolbarButton>
        <ToolbarButton disabled={!canRedo} onClick={redo} title="Redo">
          <Redo2 className="h-4 w-4" />
        </ToolbarButton>
      </div>

      {/* Spacer */}
      <div className="flex-1" />

      {/* Save status */}
      {lastSavedAt && !isDirty && (
        <div className="flex items-center gap-1.5 text-xs text-slate-500 mr-2">
          <CheckCircle className="h-3 w-3 text-green-500" />
          Saved
        </div>
      )}
      {isDirty && (
        <span className="text-[10px] text-amber-400 mr-1">Unsaved changes</span>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2">
        {/* Copilot */}
        <ToolbarButton
          active={copilotPanelOpen}
          onClick={toggleCopilot}
          title="Aura Copilot — generate workflow from description"
          className="text-violet-400 hover:text-violet-300"
        >
          <Sparkles className="h-4 w-4" />
          <span className="text-xs font-medium hidden sm:inline">Copilot</span>
        </ToolbarButton>

        {/* History */}
        <ToolbarButton onClick={() => {}} title="Version history">
          <History className="h-4 w-4" />
        </ToolbarButton>

        {/* Save */}
        <button
          onClick={handleSave}
          disabled={!isDirty || saving}
          className={cn(
            "flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-all",
            isDirty
              ? "bg-slate-700 hover:bg-slate-600 text-white"
              : "bg-slate-800 text-slate-500 cursor-default",
          )}
        >
          {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
          Save
        </button>

        {/* Simulate */}
        <button
          onClick={handleSimulate}
          className="flex items-center gap-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 px-3 py-1.5 text-xs font-medium text-white transition-all"
        >
          <Play className="h-3.5 w-3.5" />
          Simulate
        </button>

        {/* Deploy */}
        <button
          onClick={handleDeploy}
          disabled={deploying}
          className="flex items-center gap-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 px-3 py-1.5 text-xs font-medium text-white transition-all disabled:opacity-60"
        >
          {deploying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Rocket className="h-3.5 w-3.5" />}
          Deploy
        </button>
      </div>
    </div>
  )
}

function ToolbarButton({ children, active, onClick, title, disabled, className }: {
  children: React.ReactNode; active?: boolean; onClick: () => void
  title?: string; disabled?: boolean; className?: string
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      title={title}
      className={cn(
        "flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm transition-all",
        active ? "bg-violet-600/20 text-violet-300" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200",
        disabled && "opacity-30 cursor-not-allowed",
        className,
      )}
    >
      {children}
    </button>
  )
}
