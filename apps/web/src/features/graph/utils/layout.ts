import dagre from 'dagre'
import type { LayoutType } from '@/types/graph'

const NODE_WIDTH = 160
const NODE_HEIGHT = 72

export function computeLayout(
  nodes: { id: string }[],
  edges: { source: string; target: string }[],
  layout: LayoutType,
): Map<string, { x: number; y: number }> {
  if (layout === 'force') {
    return forceLayout(nodes, edges)
  }
  if (layout === 'radial') {
    return radialLayout(nodes, edges)
  }
  return dagreLayout(nodes, edges, layout)
}

function dagreLayout(
  nodes: { id: string }[],
  edges: { source: string; target: string }[],
  layout: LayoutType,
): Map<string, { x: number; y: number }> {
  const g = new dagre.graphlib.Graph()

  g.setDefaultEdgeLabel(() => ({}))

  const rankdir =
    layout === 'tree'
      ? 'TB'
      : layout === 'hierarchical'
        ? 'TB'
        : 'LR'

  g.setGraph({
    rankdir,
    ranksep: 80,
    nodesep: 40,
    edgesep: 20,
    marginx: 20,
    marginy: 20,
  })

  nodes.forEach((node) => {
    g.setNode(node.id, { width: NODE_WIDTH, height: NODE_HEIGHT })
  })

  edges.forEach((edge) => {
    if (g.hasNode(edge.source) && g.hasNode(edge.target)) {
      g.setEdge(edge.source, edge.target)
    }
  })

  dagre.layout(g)

  const positions = new Map<string, { x: number; y: number }>()
  nodes.forEach((node) => {
    const pos = g.node(node.id)
    if (pos) {
      positions.set(node.id, {
        x: pos.x - NODE_WIDTH / 2,
        y: pos.y - NODE_HEIGHT / 2,
      })
    }
  })

  return positions
}

function radialLayout(
  nodes: { id: string }[],
  edges: { source: string; target: string }[],
): Map<string, { x: number; y: number }> {
  const positions = new Map<string, { x: number; y: number }>()

  if (nodes.length === 0) return positions

  // Build adjacency for BFS
  const adj = new Map<string, string[]>()
  nodes.forEach((n) => adj.set(n.id, []))
  edges.forEach((e) => {
    adj.get(e.source)?.push(e.target)
  })

  // Find root (node with no incoming edges or first node)
  const hasIncoming = new Set(edges.map((e) => e.target))
  const root =
    nodes.find((n) => !hasIncoming.has(n.id))?.id ?? nodes[0]?.id ?? ''

  // BFS to assign levels
  const levels = new Map<string, number>()
  const queue = [root]
  levels.set(root, 0)
  const visited = new Set<string>([root])

  while (queue.length > 0) {
    const current = queue.shift()!
    const children = adj.get(current) ?? []
    children.forEach((child) => {
      if (!visited.has(child)) {
        visited.add(child)
        levels.set(child, (levels.get(current) ?? 0) + 1)
        queue.push(child)
      }
    })
  }

  // Nodes not reached by BFS get assigned last level
  const maxLevel = Math.max(0, ...Array.from(levels.values()))
  nodes.forEach((n) => {
    if (!levels.has(n.id)) levels.set(n.id, maxLevel + 1)
  })

  // Group by level
  const byLevel = new Map<number, string[]>()
  levels.forEach((level, id) => {
    if (!byLevel.has(level)) byLevel.set(level, [])
    byLevel.get(level)!.push(id)
  })

  const centerX = 0
  const centerY = 0
  const radiusStep = 200

  byLevel.forEach((nodeIds, level) => {
    if (level === 0) {
      const firstId = nodeIds[0]
      if (firstId) positions.set(firstId, { x: centerX, y: centerY })
      return
    }
    const radius = level * radiusStep
    nodeIds.forEach((id, i) => {
      const angle = (2 * Math.PI * i) / nodeIds.length - Math.PI / 2
      positions.set(id, {
        x: centerX + radius * Math.cos(angle),
        y: centerY + radius * Math.sin(angle),
      })
    })
  })

  return positions
}

function forceLayout(
  nodes: { id: string }[],
  edges: { source: string; target: string }[],
): Map<string, { x: number; y: number }> {
  const positions = new Map<string, { x: number; y: number }>()

  if (nodes.length === 0) return positions

  // Initialize with random positions
  const state = new Map(
    nodes.map((n, i) => [
      n.id,
      {
        x: Math.cos((2 * Math.PI * i) / nodes.length) * 300,
        y: Math.sin((2 * Math.PI * i) / nodes.length) * 300,
        vx: 0,
        vy: 0,
      },
    ]),
  )

  const REPULSION = 8000
  const SPRING_LENGTH = 200
  const SPRING_K = 0.05
  const DAMPING = 0.9
  const ITERATIONS = 100

  for (let iter = 0; iter < ITERATIONS; iter++) {
    // Repulsion between all nodes
    const nodeIds = nodes.map((n) => n.id)
    for (let i = 0; i < nodeIds.length; i++) {
      for (let j = i + 1; j < nodeIds.length; j++) {
        const idA = nodeIds[i]
        const idB = nodeIds[j]
        if (!idA || !idB) continue
        const a = state.get(idA)!
        const b = state.get(idB)!
        const dx = a.x - b.x
        const dy = a.y - b.y
        const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1)
        const force = REPULSION / (dist * dist)
        const fx = (dx / dist) * force
        const fy = (dy / dist) * force
        a.vx += fx
        a.vy += fy
        b.vx -= fx
        b.vy -= fy
      }
    }

    // Spring forces for edges
    edges.forEach((edge) => {
      const a = state.get(edge.source)
      const b = state.get(edge.target)
      if (!a || !b) return
      const dx = b.x - a.x
      const dy = b.y - a.y
      const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1)
      const force = SPRING_K * (dist - SPRING_LENGTH)
      const fx = (dx / dist) * force
      const fy = (dy / dist) * force
      a.vx += fx
      a.vy += fy
      b.vx -= fx
      b.vy -= fy
    })

    // Update positions
    state.forEach((node) => {
      node.vx *= DAMPING
      node.vy *= DAMPING
      node.x += node.vx
      node.y += node.vy
    })
  }

  state.forEach((pos, id) => {
    positions.set(id, { x: pos.x, y: pos.y })
  })

  return positions
}
