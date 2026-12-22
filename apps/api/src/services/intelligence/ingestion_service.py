from __future__ import annotations

import asyncio
import tempfile
import shutil
import structlog
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.modules.repositories.models import IngestionStatus
from src.modules.repositories.parsers import PythonParser, TypeScriptParser, ConfigParser
from src.modules.repositories.parsers.base import ParsedFile, Language
from src.modules.repositories.detectors import (
    LangGraphDetector, CrewAIDetector, OpenAIAgentsDetector,
    PydanticAIDetector, GenericPythonDetector, ModelDetector, PromptDetector,
)
from src.modules.repositories.graph.builder import RepositoryGraphBuilder
from src.repositories.repository_repository import RepositoryRepository
from .file_discovery import FileDiscovery

logger = structlog.get_logger(__name__)
_settings = get_settings()


class IngestionService:
    """
    Orchestrates the full repository ingestion pipeline:
    1. Clone → 2. Scan → 3. Parse → 4. Detect → 5. Extract → 6. Graph → 7. Summary → 8. Embeddings
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo_repo = RepositoryRepository(session)
        self.parsers = [PythonParser(), TypeScriptParser(), ConfigParser()]
        self.detectors = [
            LangGraphDetector(), CrewAIDetector(), OpenAIAgentsDetector(),
            PydanticAIDetector(), GenericPythonDetector(),
        ]
        self.model_detector = ModelDetector()
        self.prompt_detector = PromptDetector()
        self.file_discovery = FileDiscovery()

    # ── Public entry point ────────────────────────────────────────────────────

    async def ingest(self, repository_id: UUID) -> None:
        repo = await self.repo_repo.get_by_id(repository_id)
        if not repo:
            logger.error("Repository not found for ingestion", id=str(repository_id))
            return

        log = logger.bind(repo_id=str(repository_id), name=repo.name)
        clone_dir: str | None = None

        try:
            # Step 1: Clone
            await self._update(repository_id, IngestionStatus.cloning, started=True)
            clone_dir = await self._clone(repo.github_url or "", repo.github_default_branch or "main")

            # Step 2: Scan and parse
            await self._update(repository_id, IngestionStatus.scanning)
            parsed_files, file_stats = await self._scan_and_parse(clone_dir, repository_id)

            # Step 3: Detect frameworks
            await self._update(repository_id, IngestionStatus.parsing)
            frameworks = await self._detect_frameworks(parsed_files)

            # Step 4: Extract agents, tools, models, prompts
            agents = await self._extract_agents(parsed_files, frameworks)
            tools = await self._extract_tools(parsed_files)
            models = await self._extract_models(parsed_files)
            prompts = await self._extract_prompts(parsed_files)

            # Step 5: Persist extracted artifacts
            await self._store_artifacts(repository_id, agents, tools, models, prompts)

            # Step 6: Build and store knowledge graph
            await self._update(repository_id, IngestionStatus.graph_building)
            await self._build_graph(repository_id, parsed_files, agents, tools, models)

            # Step 7: Generate architecture summary (template-based, no LLM cost)
            await self._update(repository_id, IngestionStatus.summarizing)
            await self._generate_summary(repository_id, repo.name, file_stats, frameworks, agents, tools, models)

            # Step 8: Queue embeddings
            await self._update(repository_id, IngestionStatus.embedding)
            self._queue_embeddings(str(repository_id))

            # Step 9: Mark ready
            now = datetime.now(timezone.utc)
            await self.repo_repo.update_ingestion_status(
                repository_id,
                status=IngestionStatus.ready,
                completed_at=now,
                primary_language=file_stats.get("primary_language"),
                detected_frameworks=frameworks,
                file_count=file_stats.get("total_files", 0),
                total_lines=file_stats.get("total_lines_estimated", 0),
                last_indexed_at=now,
            )
            log.info("Ingestion completed", frameworks=frameworks, files=file_stats.get("total_files"))

        except Exception as exc:
            log.error("Ingestion failed", error=str(exc), exc_info=True)
            await self.repo_repo.update_ingestion_status(
                repository_id,
                status=IngestionStatus.failed,
                error=str(exc)[:2000],
            )
        finally:
            if clone_dir:
                try:
                    shutil.rmtree(clone_dir, ignore_errors=True)
                except Exception:
                    pass

    async def incremental_reindex(
        self,
        repository_id: UUID,
        changed_files: list[str] | None = None,
    ) -> None:
        """Reindex only changed files."""
        repo = await self.repo_repo.get_by_id(repository_id)
        if not repo or not repo.github_url:
            return

        clone_dir = None
        try:
            await self._update(repository_id, IngestionStatus.scanning)
            clone_dir = await self._clone(repo.github_url, repo.github_default_branch or "main")

            if changed_files:
                target_paths = set(changed_files)
                all_files = list(self.file_discovery.discover(clone_dir))
                files_to_process = [f for f in all_files if f["relative_path"] in target_paths]
            else:
                files_to_process = list(self.file_discovery.discover(clone_dir))

            parsed: list[ParsedFile] = []
            for file_info in files_to_process:
                content = self.file_discovery.read_content(file_info["absolute_path"])
                if not content:
                    continue
                pf = self._parse_file(file_info["relative_path"], content)
                if pf:
                    parsed.append(pf)

            # Re-extract and update
            frameworks = await self._detect_frameworks(parsed)
            agents = await self._extract_agents(parsed, frameworks)
            tools = await self._extract_tools(parsed)
            models = await self._extract_models(parsed)
            prompts = await self._extract_prompts(parsed)

            await self._store_artifacts(repository_id, agents, tools, models, prompts)
            self._queue_embeddings(str(repository_id))

            await self.repo_repo.update_ingestion_status(
                repository_id,
                status=IngestionStatus.ready,
                last_indexed_at=datetime.now(timezone.utc),
            )

        except Exception as exc:
            logger.error("Incremental reindex failed", repo_id=str(repository_id), error=str(exc))
            await self.repo_repo.update_ingestion_status(
                repository_id, status=IngestionStatus.failed, error=str(exc)[:2000]
            )
        finally:
            if clone_dir:
                shutil.rmtree(clone_dir, ignore_errors=True)

    # ── Private pipeline steps ────────────────────────────────────────────────

    async def _clone(self, github_url: str, branch: str) -> str:
        import os as _os
        _os.makedirs(_settings.CLONE_BASE_PATH, exist_ok=True)
        clone_dir = tempfile.mkdtemp(prefix="aura_repo_", dir=_settings.CLONE_BASE_PATH)
        cmd = ["git", "clone", "--depth=1", "--branch", branch, github_url, clone_dir]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)

        if proc.returncode != 0:
            shutil.rmtree(clone_dir, ignore_errors=True)
            err = stderr.decode(errors="replace")[:500] if stderr else "git clone failed"
            raise RuntimeError(f"git clone failed: {err}")

        return clone_dir

    async def _scan_and_parse(
        self, local_path: str, repository_id: UUID
    ) -> tuple[list[ParsedFile], dict]:
        all_file_info = list(self.file_discovery.discover(local_path))
        stats = self.file_discovery.get_statistics(all_file_info)

        parsed: list[ParsedFile] = []
        for file_info in all_file_info:
            content = self.file_discovery.read_content(file_info["absolute_path"])
            if not content:
                continue

            content_hash = self.file_discovery.compute_hash(content)

            # Upsert file record
            await self.repo_repo.upsert_file(
                repository_id=repository_id,
                path=file_info["relative_path"],
                language=file_info["language"],
                size_bytes=file_info["size_bytes"],
                line_count=content.count("\n") + 1,
                content_hash=content_hash,
                file_type=file_info["file_type"],
                content_preview=content[:2000] if len(content) <= 50_000 else "",
            )

            pf = self._parse_file(file_info["relative_path"], content)
            if pf:
                parsed.append(pf)

        return parsed, stats

    def _parse_file(self, path: str, content: str) -> ParsedFile | None:
        for parser in self.parsers:
            if parser.can_parse(path):
                try:
                    return parser.parse(path, content)
                except Exception as exc:
                    logger.warning("Parser error", path=path, error=str(exc))
                    return None
        return None

    async def _detect_frameworks(self, parsed_files: list[ParsedFile]) -> list[str]:
        found = []
        for detector in self.detectors:
            try:
                if detector.can_detect(parsed_files):
                    found.append(detector.framework_name)
            except Exception as exc:
                logger.warning("Detector error", framework=detector.framework_name, error=str(exc))
        return found

    async def _extract_agents(self, parsed_files, frameworks):
        agents = []
        for detector in self.detectors:
            if detector.framework_name in frameworks or detector.can_detect(parsed_files):
                try:
                    agents.extend(detector.detect_agents(parsed_files))
                except Exception as exc:
                    logger.warning("Agent extraction error", error=str(exc))
        return agents

    async def _extract_tools(self, parsed_files):
        tools = []
        for detector in self.detectors:
            try:
                tools.extend(detector.detect_tools(parsed_files))
            except Exception:
                pass
        return tools

    async def _extract_models(self, parsed_files):
        try:
            return self.model_detector.detect(parsed_files)
        except Exception as exc:
            logger.warning("Model extraction error", error=str(exc))
            return []

    async def _extract_prompts(self, parsed_files):
        try:
            return self.prompt_detector.detect(parsed_files)
        except Exception as exc:
            logger.warning("Prompt extraction error", error=str(exc))
            return []

    async def _store_artifacts(self, repository_id, agents, tools, models, prompts):
        for agent in agents:
            try:
                await self.repo_repo.upsert_agent(repository_id, agent)
            except Exception as exc:
                logger.warning("Failed to store agent", name=agent.name, error=str(exc))

        for tool in tools:
            try:
                await self.repo_repo.upsert_tool(repository_id, tool)
            except Exception as exc:
                logger.warning("Failed to store tool", name=tool.name, error=str(exc))

        for model in models:
            try:
                await self.repo_repo.upsert_model_usage(repository_id, model)
            except Exception as exc:
                logger.warning("Failed to store model", model=model.model_identifier, error=str(exc))

        for prompt in prompts:
            try:
                await self.repo_repo.upsert_prompt(repository_id, prompt)
            except Exception as exc:
                logger.warning("Failed to store prompt", error=str(exc))

    async def _build_graph(self, repository_id, parsed_files, agents, tools, models):
        builder = RepositoryGraphBuilder(repository_id)
        nodes, edges = builder.build_from_parsed_files(parsed_files, agents, tools, models)
        await self.repo_repo.clear_graph(repository_id)
        if nodes:
            await self.repo_repo.bulk_create_nodes(repository_id, [n.to_dict() for n in nodes])
        if edges:
            await self.repo_repo.bulk_create_edges(repository_id, [e.to_dict() for e in edges])

    async def _generate_summary(self, repository_id, name, stats, frameworks, agents, tools, models):
        from src.services.intelligence.summary_service import SummaryService
        svc = SummaryService(self.session)
        await svc.generate_architecture_summary(
            repository_id=repository_id,
            name=name,
            stats=stats,
            frameworks=frameworks,
            agents=agents,
            tools=tools,
            models=models,
        )

    def _queue_embeddings(self, repository_id: str) -> None:
        try:
            from src.workers.repository_tasks import generate_embeddings_task
            generate_embeddings_task.delay(repository_id)
        except Exception as exc:
            logger.warning("Failed to queue embeddings task", error=str(exc))

    async def _update(
        self,
        repository_id: UUID,
        status: IngestionStatus,
        started: bool = False,
        error: str | None = None,
    ) -> None:
        kwargs: dict = {"status": status}
        if started:
            kwargs["started_at"] = datetime.now(timezone.utc)
        if error:
            kwargs["error"] = error
        await self.repo_repo.update_ingestion_status(repository_id, **kwargs)
