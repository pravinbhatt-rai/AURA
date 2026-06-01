"use client"

import { useCallback, useEffect, useRef } from "react"
import type { Node as RFNode, Edge as RFEdge } from "@xyflow/react"
import {
  ReactFlow, Background, BackgroundVariant, Controls, MiniMap,
  // useReactFlow removed — not needed in callbacks
  addEdge, useNodesState, useEdgesState,
  type Connection, type NodeChange, type EdgeChange,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import { useStudioStore } from "@/store/studio.store"
import { AgentNode } from "../nodes/AgentNode"
import { ToolNode } from "../nodes/ToolNode"
import {
  MemoryNode, ConditionNode, LoopNode, ParallelNode, MergeNode,
  HumanApprovalNode, InputNode, OutputNode, NoteNode,
} from "../nodes/UtilityNodes"
import type { StudioNode, StudioEdge } from "@/types/studio"

const NODE_TYPES = {
  agent: AgentNode,
  tool: ToolNode,
  memory: MemoryNode,
  condition: ConditionNode,
  loop: LoopNode,
  parallel: ParallelNode,
  merge: MergeNode,
  humanApproval: HumanApprovalNode,
  input: InputNode,
  output: OutputNode,
  note: NoteNode,
}

const EDGE_COLORS: Record<string, string> = {
  task_flow: "#8b5cf6",
  message_flow: "#3b82f6",
  memory_flow: "#06b6d4",
  dependency_flow: "#f59e0b",
  conditional: "#f87171",
}

interface Props {
  onNodeClick?: (nodeId: string) => void
  readOnly?: boolean
}

export function StudioCanvas({ onNodeClick, readOnly = false }: Props) {
  const {
    canvasState, setNodes, setEdges, setViewport, setSelectedNode,
    setSelectedEdge, pushHistory,
  } = useStudioStore()

  const [nodes, setLocalNodes, nodesHandlers] = useNodesState(canvasState.nodes as unknown as RFNode[])
  const [edges, setLocalEdges, edgesHandlers] = useEdgesState(canvasState.edges as unknown as RFEdge[])
  // unused viewport ref
  const saveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Sync from store → local RF state when workflow changes
  useEffect(() => {
    setLocalNodes(canvasState.nodes as unknown as RFNode[])
    setLocalEdges(canvasState.edges as unknown as RFEdge[])
  }, [canvasState.nodes, canvasState.edges, setLocalNodes, setLocalEdges])

  // Debounced save to store
  const debouncedSave = useCallback((newNodes: StudioNode[], newEdges: StudioEdge[]) => {
    if (saveTimerRef.current) clearTimeout(saveTimerRef.current)
    saveTimerRef.current = setTimeout(() => {
      setNodes(newNodes as unknown as StudioNode[])
      setEdges(newEdges)
      pushHistory({ nodes: newNodes, edges: newEdges, viewport: canvasState.viewport })
    }, 500)
  }, [setNodes, setEdges, pushHistory, canvasState.viewport])

  const onNodesChange = useCallback((changes: NodeChange[]) => {
    nodesHandlers(changes)
    const updated = nodes as StudioNode[]
    debouncedSave(updated, edges as unknown as StudioEdge[])
  }, [nodesHandlers, nodes, edges, debouncedSave])

  const onEdgesChange = useCallback((changes: EdgeChange[]) => {
    edgesHandlers(changes)
    debouncedSave(nodes as unknown as StudioNode[], edges as unknown as StudioEdge[])
  }, [edgesHandlers, nodes, edges, debouncedSave])

  const onConnect = useCallback((connection: Connection) => {
    const newEdges = addEdge({
      ...connection,
      animated: true,
      style: { stroke: EDGE_COLORS.task_flow, strokeWidth: 2 },
      data: { edgeType: "task_flow" },
    }, edges)
    setLocalEdges(newEdges)
    setEdges(newEdges as unknown as StudioEdge[])
    pushHistory({ nodes: nodes as unknown as StudioNode[], edges: newEdges as unknown as StudioEdge[], viewport: canvasState.viewport })
  }, [edges, setLocalEdges, setEdges, nodes, pushHistory, canvasState.viewport])

  const onNodeClickHandler = useCallback((_: React.MouseEvent, node: RFNode) => {
    setSelectedNode(node.id)
    onNodeClick?.(node.id)
  }, [setSelectedNode, onNodeClick])

  const onPaneClick = useCallback(() => {
    setSelectedNode(null)
    setSelectedEdge(null)
  }, [setSelectedNode, setSelectedEdge])

  const onEdgeClick = useCallback((_: React.MouseEvent, edge: RFEdge) => {
    setSelectedEdge(edge.id)
  }, [setSelectedEdge])

  const onMoveEnd = useCallback((_: unknown, viewport: { x: number; y: number; zoom: number }) => {
    setViewport(viewport)
  }, [setViewport])

  // Handle drop from NodeLibrary
  const onDrop = useCallback((event: React.DragEvent) => {
    event.preventDefault()
    const nodeData = event.dataTransfer.getData("application/aura-studio-node")
    if (!nodeData) return

    try {
      const parsed = JSON.parse(nodeData)
      const position = { x: event.clientX - 200, y: event.clientY - 100 }

      const newNode: StudioNode = {
        id: `${parsed.type}-${Date.now()}`,
        type: parsed.type,
        position,
        data: {
          label: parsed.label,
          nodeType: parsed.type,
          config: parsed.config ?? {},
          ...parsed.data,
        },
      }
      const newNodes = [...nodes, newNode] as StudioNode[]
      setLocalNodes(newNodes as unknown as RFNode[])
      setNodes(newNodes as unknown as StudioNode[])
      setSelectedNode(newNode.id)
    } catch {
      // invalid drag data
    }
  }, [nodes, setLocalNodes, setNodes, setSelectedNode])

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = "move"
  }, [])

  return (
    <div className="h-full w-full bg-slate-950">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        onNodesChange={!readOnly ? onNodesChange : undefined}
        onEdgesChange={!readOnly ? onEdgesChange : undefined}
        onConnect={!readOnly ? onConnect : undefined}
        onNodeClick={onNodeClickHandler}
        onPaneClick={onPaneClick}
        onEdgeClick={onEdgeClick}
        onMoveEnd={onMoveEnd}
        onDrop={!readOnly ? onDrop : undefined}
        onDragOver={!readOnly ? onDragOver : undefined}
        defaultViewport={canvasState.viewport}
        fitView={!canvasState.nodes.length}
        proOptions={{ hideAttribution: true }}
        deleteKeyCode="Delete"
        multiSelectionKeyCode="Shift"
        className="!bg-slate-950"
        defaultEdgeOptions={{
          animated: true,
          style: { stroke: "#8b5cf6", strokeWidth: 2 },
        }}
        onlyRenderVisibleElements
      >
        <Background
          variant={BackgroundVariant.Dots}
          gap={24}
          size={1}
          color="#1e293b"
        />
        <Controls
          showInteractive={false}
          className="!bg-slate-800 !border-slate-700 !shadow-lg [&>button]:!bg-slate-800 [&>button]:!border-slate-700 [&>button]:!text-slate-400 [&>button:hover]:!bg-slate-700"
        />
        <MiniMap
          nodeColor={(node) => {
            const type = node.type as string
            if (type === "agent") return "#8b5cf6"
            if (type === "tool") return "#3b82f6"
            if (type === "memory") return "#06b6d4"
            if (type === "condition") return "#f59e0b"
            if (type === "humanApproval") return "#f97316"
            return "#64748b"
          }}
          className="!bg-slate-900 !border-slate-700"
          maskColor="rgba(15, 23, 42, 0.7)"
        />
      </ReactFlow>
    </div>
  )
}
