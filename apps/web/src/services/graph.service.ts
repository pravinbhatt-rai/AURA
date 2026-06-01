import { apiClient } from '@/lib/axios'
import type {
  GraphData,
  GraphNode,
  GraphStats,
  GraphFinding,
  ArchMetrics,
  GraphMode,
} from '@/types/graph'

export async function getRepositoryGraph(
  repoId: string,
  mode: GraphMode,
): Promise<GraphData> {
  if (mode === 'repository') {
    const res = await apiClient.get<GraphData>(`/graph/repository/${repoId}`)
    return res.data
  }
  // For agent/tools/models modes, use observability endpoints
  const res = await apiClient.get<GraphData>(`/graph/repository/${repoId}`, {
    params: { mode },
  })
  return res.data
}

export async function getSubgraph(
  repoId: string,
  nodeId: string,
): Promise<GraphData> {
  const res = await apiClient.get<GraphData>(
    `/graph/repository/${repoId}/subgraph/${nodeId}`,
  )
  return res.data
}

export async function searchNodes(
  repoId: string,
  query: string,
): Promise<GraphNode[]> {
  const res = await apiClient.get<GraphNode[]>(
    `/graph/repository/${repoId}/search`,
    { params: { q: query } },
  )
  return res.data
}

export async function getStats(repoId: string): Promise<GraphStats> {
  const res = await apiClient.get<GraphStats>(
    `/graph/repository/${repoId}/stats`,
  )
  return res.data
}

export async function getArchitectureMetrics(
  repoId: string,
): Promise<ArchMetrics> {
  const res = await apiClient.get<ArchMetrics>(
    `/reasoning/architecture/${repoId}`,
  )
  return res.data
}

export async function getAnalysisFindings(
  repoId: string,
): Promise<GraphFinding[]> {
  const res = await apiClient.get<{ items: GraphFinding[] }>(
    `/analysis/runs`,
    { params: { repository_id: repoId } },
  )
  return res.data.items ?? []
}
