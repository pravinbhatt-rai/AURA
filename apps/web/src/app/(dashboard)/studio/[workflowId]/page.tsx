"use client"

import { useEffect } from "react"
import { useParams } from "next/navigation"
import { ReactFlowProvider } from "@xyflow/react"
import { Skeleton } from "@/components/ui/skeleton"
import { ArrowLeft } from "lucide-react"
import Link from "next/link"
import { useStudioStore } from "@/store/studio.store"
import { useWorkflow } from "@/features/studio/hooks/use-studio-library"
import { StudioCanvas } from "@/features/studio/components/StudioCanvas"
import { NodeLibrary } from "@/features/studio/components/NodeLibrary"
import { PropertiesPanel } from "@/features/studio/components/PropertiesPanel"
import { WorkflowToolbar } from "@/features/studio/components/WorkflowToolbar"
import { SimulationPanel } from "@/features/studio/components/SimulationPanel"

export default function WorkflowEditorPage() {
  const params = useParams()
  const workflowId = params.workflowId as string

  const {
    setActiveWorkflow, libraryOpen, propertiesPanelOpen,
    simulationPanelOpen, setSelectedNode,
  } = useStudioStore()

  const { data: workflow, isLoading, error } = useWorkflow(workflowId)

  useEffect(() => {
    if (workflow) {
      setActiveWorkflow(workflow)
    }
  }, [workflow, setActiveWorkflow])

  if (isLoading) {
    return (
      <div className="-mx-4 md:-mx-6 lg:-mx-8 flex h-[calc(100vh-4rem)] flex-col">
        <Skeleton className="h-14 w-full bg-slate-800 shrink-0" />
        <Skeleton className="flex-1 bg-slate-900 mt-0" />
      </div>
    )
  }

  if (error || !workflow) {
    return (
      <div className="flex flex-col items-center justify-center h-64 gap-4">
        <p className="text-slate-400">Workflow not found</p>
        <Link href="/studio" className="flex items-center gap-1.5 text-sm text-violet-400 hover:text-violet-300">
          <ArrowLeft className="h-4 w-4" /> Back to Studio
        </Link>
      </div>
    )
  }

  return (
    <ReactFlowProvider>
      <div className="-mx-4 md:-mx-6 lg:-mx-8 flex h-[calc(100vh-4rem)] flex-col overflow-hidden">
        {/* Toolbar */}
        <WorkflowToolbar
          workflow={workflow}
          onSaved={(updated) => setActiveWorkflow(updated)}
        />

        {/* Canvas area */}
        <div className="flex flex-1 min-h-0 relative">
          {/* Left: Node Library */}
          {libraryOpen && (
            <NodeLibrary projectId={workflow.projectId} />
          )}

          {/* Center: Canvas */}
          <div className="flex-1 min-w-0 relative">
            <StudioCanvas
              onNodeClick={(nodeId) => setSelectedNode(nodeId)}
            />
            {/* Simulation panel — bottom overlay */}
            {simulationPanelOpen && <SimulationPanel />}
          </div>

          {/* Right: Properties Panel */}
          {propertiesPanelOpen && (
            <PropertiesPanel />
          )}
        </div>
      </div>
    </ReactFlowProvider>
  )
}
