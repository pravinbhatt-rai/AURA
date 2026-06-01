from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.reasoning.models import (
    AgentPackage,
    MemoryLayer,
    RepositoryMemory,
    RepositorySnapshot,
    RRArchitectureMetric,
    RRGraphView,
    RRNodeIndex,
    RRReasoningSession,
    RRTreeEdge,
    RRTreeNode,
    SkillCategory,
    SkillLibrary,
    SkillVersion,
    WorkspaceContext,
)


class ReasoningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ─── Tree ─────────────────────────────────────────────────────────────────

    async def create_tree_node(self, data: dict) -> RRTreeNode:
        node = RRTreeNode(**data)
        self.session.add(node)
        await self.session.flush()
        await self.session.refresh(node)
        return node

    async def bulk_create_tree_nodes(self, nodes: list[dict]) -> int:
        objs = [RRTreeNode(**n) for n in nodes]
        self.session.add_all(objs)
        await self.session.flush()
        return len(objs)

    async def get_tree_nodes(
        self,
        repo_id: uuid.UUID,
        node_type: Optional[str] = None,
        depth_max: Optional[int] = None,
    ) -> list[RRTreeNode]:
        stmt = select(RRTreeNode).where(RRTreeNode.repository_id == repo_id)
        if node_type is not None:
            stmt = stmt.where(RRTreeNode.node_type == node_type)
        if depth_max is not None:
            stmt = stmt.where(RRTreeNode.depth <= depth_max)
        stmt = stmt.order_by(RRTreeNode.depth, RRTreeNode.sibling_order)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_node_by_qualified_name(
        self, repo_id: uuid.UUID, qualified_name: str
    ) -> Optional[RRTreeNode]:
        result = await self.session.execute(
            select(RRTreeNode).where(
                and_(
                    RRTreeNode.repository_id == repo_id,
                    RRTreeNode.qualified_name == qualified_name,
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_tree_node_by_id(
        self, node_id: uuid.UUID
    ) -> Optional[RRTreeNode]:
        result = await self.session.execute(
            select(RRTreeNode).where(RRTreeNode.id == node_id)
        )
        return result.scalar_one_or_none()

    async def get_children(self, node_id: uuid.UUID) -> list[RRTreeNode]:
        result = await self.session.execute(
            select(RRTreeNode)
            .where(RRTreeNode.parent_id == node_id)
            .order_by(RRTreeNode.sibling_order)
        )
        return list(result.scalars().all())

    async def clear_tree(self, repo_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(RRTreeNode).where(RRTreeNode.repository_id == repo_id)
        )

    # ─── PageIndex ────────────────────────────────────────────────────────────

    async def upsert_node_index(
        self, tree_node_id: uuid.UUID, data: dict
    ) -> RRNodeIndex:
        result = await self.session.execute(
            select(RRNodeIndex).where(RRNodeIndex.tree_node_id == tree_node_id)
        )
        existing = result.scalar_one_or_none()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = RRNodeIndex(tree_node_id=tree_node_id, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_node_index(
        self, tree_node_id: uuid.UUID
    ) -> Optional[RRNodeIndex]:
        result = await self.session.execute(
            select(RRNodeIndex).where(RRNodeIndex.tree_node_id == tree_node_id)
        )
        return result.scalar_one_or_none()

    async def bulk_upsert_node_index(self, entries: list[dict]) -> int:
        count = 0
        for entry in entries:
            tree_node_id = entry.pop("tree_node_id")
            await self.upsert_node_index(tree_node_id, entry)
            count += 1
        return count

    async def search_node_index(
        self,
        repo_id: uuid.UUID,
        concepts: list[str],
        limit: int = 10,
    ) -> list[RRNodeIndex]:
        """
        Search node index for nodes whose key_concepts contain any of the given terms.
        Uses text-based search on the JSONB column — simple and reliable.
        """
        from sqlalchemy import String, cast, or_

        if not concepts:
            stmt = (
                select(RRNodeIndex)
                .where(RRNodeIndex.repository_id == repo_id)
                .order_by(RRNodeIndex.confidence_score.desc())
                .limit(limit)
            )
        else:
            # Cast JSONB to text and use ILIKE for each concept
            key_concepts_text = cast(RRNodeIndex.key_concepts, String)
            conditions = [
                key_concepts_text.ilike(f'%"{concept}"%')
                for concept in concepts
            ]
            stmt = (
                select(RRNodeIndex)
                .where(
                    and_(
                        RRNodeIndex.repository_id == repo_id,
                        or_(*conditions),
                    )
                )
                .order_by(RRNodeIndex.confidence_score.desc())
                .limit(limit)
            )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    # ─── Memory ───────────────────────────────────────────────────────────────

    async def upsert_memory(
        self,
        repo_id: uuid.UUID,
        layer: str,
        key: str,
        data: dict,
    ) -> RepositoryMemory:
        result = await self.session.execute(
            select(RepositoryMemory).where(
                and_(
                    RepositoryMemory.repository_id == repo_id,
                    RepositoryMemory.layer == layer,
                    RepositoryMemory.key == key,
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = RepositoryMemory(
            repository_id=repo_id, layer=layer, key=key, **data
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_memory(
        self,
        repo_id: uuid.UUID,
        layer: Optional[str] = None,
    ) -> list[RepositoryMemory]:
        stmt = select(RepositoryMemory).where(
            RepositoryMemory.repository_id == repo_id
        )
        if layer is not None:
            stmt = stmt.where(RepositoryMemory.layer == layer)
        stmt = stmt.order_by(RepositoryMemory.importance.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_memory_by_key(
        self, repo_id: uuid.UUID, layer: str, key: str
    ) -> Optional[RepositoryMemory]:
        result = await self.session.execute(
            select(RepositoryMemory).where(
                and_(
                    RepositoryMemory.repository_id == repo_id,
                    RepositoryMemory.layer == layer,
                    RepositoryMemory.key == key,
                )
            )
        )
        return result.scalar_one_or_none()

    # ─── Snapshots ────────────────────────────────────────────────────────────

    async def create_snapshot(
        self,
        repo_id: uuid.UUID,
        snapshot_type: str,
        state: dict,
        **kwargs: Any,
    ) -> RepositorySnapshot:
        obj = RepositorySnapshot(
            repository_id=repo_id,
            snapshot_type=snapshot_type,
            state=state,
            **kwargs,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def list_snapshots(
        self, repo_id: uuid.UUID, limit: int = 10
    ) -> list[RepositorySnapshot]:
        result = await self.session.execute(
            select(RepositorySnapshot)
            .where(RepositorySnapshot.repository_id == repo_id)
            .order_by(RepositorySnapshot.taken_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    # ─── Reasoning Sessions ───────────────────────────────────────────────────

    async def log_reasoning_session(self, data: dict) -> RRReasoningSession:
        obj = RRReasoningSession(**data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    # ─── Architecture Metrics ─────────────────────────────────────────────────

    async def upsert_architecture_metrics(
        self, repo_id: uuid.UUID, data: dict
    ) -> RRArchitectureMetric:
        result = await self.session.execute(
            select(RRArchitectureMetric).where(
                RRArchitectureMetric.repository_id == repo_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = RRArchitectureMetric(repository_id=repo_id, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_architecture_metrics(
        self, repo_id: uuid.UUID
    ) -> Optional[RRArchitectureMetric]:
        result = await self.session.execute(
            select(RRArchitectureMetric).where(
                RRArchitectureMetric.repository_id == repo_id
            )
        )
        return result.scalar_one_or_none()

    # ─── Graph Views ──────────────────────────────────────────────────────────

    async def upsert_graph_view(
        self,
        repo_id: uuid.UUID,
        view_type: str,
        nodes: list,
        edges: list,
        **kwargs: Any,
    ) -> RRGraphView:
        result = await self.session.execute(
            select(RRGraphView).where(
                and_(
                    RRGraphView.repository_id == repo_id,
                    RRGraphView.view_type == view_type,
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.nodes = nodes
            existing.edges = edges
            existing.node_count = len(nodes)
            existing.edge_count = len(edges)
            for k, v in kwargs.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = RRGraphView(
            repository_id=repo_id,
            view_type=view_type,
            nodes=nodes,
            edges=edges,
            node_count=len(nodes),
            edge_count=len(edges),
            **kwargs,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_graph_view(
        self, repo_id: uuid.UUID, view_type: str
    ) -> Optional[RRGraphView]:
        result = await self.session.execute(
            select(RRGraphView).where(
                and_(
                    RRGraphView.repository_id == repo_id,
                    RRGraphView.view_type == view_type,
                )
            )
        )
        return result.scalar_one_or_none()

    # ─── Skills ───────────────────────────────────────────────────────────────

    async def upsert_skill(
        self, name: str, category: str, data: dict
    ) -> SkillLibrary:
        result = await self.session.execute(
            select(SkillLibrary).where(
                and_(
                    SkillLibrary.name == name,
                    SkillLibrary.category == category,
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = SkillLibrary(name=name, category=category, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_skills(
        self, category: Optional[str] = None
    ) -> list[SkillLibrary]:
        stmt = select(SkillLibrary)
        if category is not None:
            stmt = stmt.where(SkillLibrary.category == category)
        stmt = stmt.order_by(SkillLibrary.success_rate.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_skill_versions(
        self, skill_id: uuid.UUID
    ) -> list[SkillVersion]:
        result = await self.session.execute(
            select(SkillVersion)
            .where(SkillVersion.skill_id == skill_id)
            .order_by(SkillVersion.created_at.desc())
        )
        return list(result.scalars().all())

    async def add_skill_version(
        self,
        skill_id: uuid.UUID,
        version: str,
        changes: str,
        **kwargs: Any,
    ) -> SkillVersion:
        obj = SkillVersion(
            skill_id=skill_id, version=version, changes=changes, **kwargs
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    # ─── Memory Layer (alias kept for batch-8 compatibility) ──────────────────

    async def upsert_repository_memory(
        self,
        repo_id: uuid.UUID,
        layer: str,
        key: str,
        data: dict,
    ) -> RepositoryMemory:
        return await self.upsert_memory(repo_id, layer, key, data)

    # ─── Workspace ────────────────────────────────────────────────────────────

    async def upsert_workspace_context(
        self,
        project_id: uuid.UUID,
        context_type: str,
        key: str,
        value: dict,
    ) -> WorkspaceContext:
        result = await self.session.execute(
            select(WorkspaceContext).where(
                and_(
                    WorkspaceContext.project_id == project_id,
                    WorkspaceContext.context_type == context_type,
                    WorkspaceContext.key == key,
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.value = value
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = WorkspaceContext(
            project_id=project_id,
            context_type=context_type,
            key=key,
            value=value,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_workspace_context(
        self,
        project_id: uuid.UUID,
        context_type: Optional[str] = None,
    ) -> list[WorkspaceContext]:
        stmt = select(WorkspaceContext).where(
            WorkspaceContext.project_id == project_id
        )
        if context_type is not None:
            stmt = stmt.where(WorkspaceContext.context_type == context_type)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    # ─── Agent Packages ───────────────────────────────────────────────────────

    async def register_package(self, data: dict) -> AgentPackage:
        obj = AgentPackage(**data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_node_index_for_repo(self, repo_id: uuid.UUID) -> list[RRNodeIndex]:
        """Return all node index entries for a repository."""
        stmt = select(RRNodeIndex).where(RRNodeIndex.repository_id == repo_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_node_by_id(self, node_id: uuid.UUID) -> Optional[RRTreeNode]:
        """Return a tree node by its primary key."""
        result = await self.session.execute(
            select(RRTreeNode).where(RRTreeNode.id == node_id)
        )
        return result.scalar_one_or_none()

    async def get_packages(
        self, project_id: Optional[uuid.UUID] = None
    ) -> list[AgentPackage]:
        stmt = select(AgentPackage)
        if project_id is not None:
            stmt = stmt.where(AgentPackage.project_id == project_id)
        stmt = stmt.order_by(AgentPackage.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
