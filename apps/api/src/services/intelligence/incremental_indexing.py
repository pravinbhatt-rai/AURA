from __future__ import annotations

import asyncio
import hashlib
import structlog
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, and_, delete
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class IncrementalIndexingService:
    """
    Detects changes in a repository and only re-processes what changed.

    Change detection strategies (applied in order of availability):
    1. Webhook payload  — use the changed_files list from a GitHub push event.
    2. Git diff         — compare current HEAD SHA with last indexed SHA via git diff.
    3. File hashes      — compare current content hashes against the DB records.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ── Public API ────────────────────────────────────────────────────────────

    async def detect_changes(
        self,
        repository_id: UUID,
        local_path: str,
        changed_files: list[str] | None = None,
    ) -> dict:
        """
        Detect which files have changed since the last index run.

        Returns:
            {
                added:     [paths],
                modified:  [paths],
                deleted:   [paths],
                unchanged: [paths],
            }
        """
        # Strategy 1: webhook-supplied list (most reliable, fastest)
        if changed_files is not None:
            return await self._classify_webhook_files(
                repository_id, local_path, changed_files
            )

        # Strategy 2: git diff between stored SHA and current HEAD
        stored_sha = await self._get_last_indexed_sha(repository_id)
        current_sha = await self._get_current_head_sha(local_path)

        if stored_sha and current_sha and stored_sha != current_sha:
            try:
                diff = await self.get_changed_files_from_git(
                    local_path, stored_sha, current_sha
                )
                return diff
            except Exception as exc:
                logger.warning(
                    "git diff failed — falling back to hash comparison",
                    error=str(exc),
                )

        # Strategy 3: full hash comparison
        return await self.get_changed_files_from_hashes(repository_id, local_path)

    async def get_changed_files_from_git(
        self,
        local_path: str,
        from_sha: str,
        to_sha: str,
    ) -> dict:
        """
        Use 'git diff --name-status' to get the list of changed files
        between two commits.
        """
        cmd = [
            "git",
            "-C", local_path,
            "diff",
            "--name-status",
            f"{from_sha}..{to_sha}",
        ]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=60
            )
        except asyncio.TimeoutError:
            raise RuntimeError("git diff timed out")

        if proc.returncode != 0:
            err = stderr.decode(errors="replace").strip()
            raise RuntimeError(f"git diff failed: {err}")

        added: list[str] = []
        modified: list[str] = []
        deleted: list[str] = []

        for line in stdout.decode(errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t", 1)
            if len(parts) < 2:
                continue
            status_code, file_path = parts[0][0], parts[1]
            if status_code == "A":
                added.append(file_path)
            elif status_code in ("M", "R", "C"):
                modified.append(file_path)
            elif status_code == "D":
                deleted.append(file_path)

        return {
            "added": added,
            "modified": modified,
            "deleted": deleted,
            "unchanged": [],
        }

    async def get_changed_files_from_hashes(
        self,
        repository_id: UUID,
        local_path: str,
    ) -> dict:
        """
        Walk the working tree and compare each file's SHA-256 content hash
        against the hash stored in the repository_files table.
        """
        from src.modules.repositories.models import RepositoryFile

        result = await self.session.execute(
            select(RepositoryFile.path, RepositoryFile.content_hash).where(
                RepositoryFile.repository_id == repository_id
            )
        )
        stored: dict[str, str] = {row[0]: row[1] for row in result.all()}

        base = Path(local_path)
        added: list[str] = []
        modified: list[str] = []
        deleted: list[str] = []
        unchanged: list[str] = []

        # Files currently on disk
        disk_files: set[str] = set()
        for file_path in base.rglob("*"):
            if not file_path.is_file():
                continue
            relative = str(file_path.relative_to(base))
            # Skip hidden dirs and common non-source artifacts
            if any(
                part.startswith(".") or part in ("__pycache__", "node_modules", ".git")
                for part in file_path.parts
            ):
                continue
            disk_files.add(relative)

            current_hash = await self._hash_file(file_path)
            if relative not in stored:
                added.append(relative)
            elif stored[relative] != current_hash:
                modified.append(relative)
            else:
                unchanged.append(relative)

        # Files in DB but gone from disk
        for stored_path in stored:
            if stored_path not in disk_files:
                deleted.append(stored_path)

        return {
            "added": added,
            "modified": modified,
            "deleted": deleted,
            "unchanged": unchanged,
        }

    async def cleanup_deleted_files(
        self, repository_id: UUID, deleted_paths: list[str]
    ) -> None:
        """
        Remove DB records and associated Qdrant vectors for deleted files.
        Cascades: file → functions/classes/prompts (via DB cascade).
        """
        if not deleted_paths:
            return

        from src.modules.repositories.models import RepositoryFile
        from src.modules.repositories.embeddings.qdrant_store import QdrantVectorStore
        from src.core.config import get_settings

        settings = get_settings()

        try:
            # Fetch IDs of the files to be deleted (for Qdrant cleanup)
            file_result = await self.session.execute(
                select(RepositoryFile.id).where(
                    and_(
                        RepositoryFile.repository_id == repository_id,
                        RepositoryFile.path.in_(deleted_paths),
                    )
                )
            )
            file_ids = [str(row[0]) for row in file_result.all()]

            # Delete Qdrant vectors for these files (and their child records)
            if file_ids:
                store = QdrantVectorStore(
                    host=getattr(settings, "QDRANT_HOST", "localhost"),
                    port=int(getattr(settings, "QDRANT_PORT", 6333)),
                    api_key=getattr(settings, "QDRANT_API_KEY", None) or None,
                )
                await store.delete_by_source(str(repository_id), file_ids)

            # Remove DB records (cascade handles child tables)
            await self.session.execute(
                delete(RepositoryFile).where(
                    and_(
                        RepositoryFile.repository_id == repository_id,
                        RepositoryFile.path.in_(deleted_paths),
                    )
                )
            )
            await self.session.flush()

            logger.info(
                "Cleaned up deleted files",
                repository_id=str(repository_id),
                deleted_count=len(deleted_paths),
            )

        except Exception as exc:
            logger.error(
                "Failed to cleanup deleted files",
                repository_id=str(repository_id),
                error=str(exc),
            )

    async def update_file_hashes(
        self, repository_id: UUID, file_updates: list[dict]
    ) -> None:
        """
        Bulk-update stored content hashes after a successful index run.

        file_updates: list of {"path": str, "content_hash": str}
        """
        if not file_updates:
            return

        from src.modules.repositories.models import RepositoryFile

        for update in file_updates:
            path = update.get("path", "")
            new_hash = update.get("content_hash", "")
            if not path or not new_hash:
                continue
            try:
                result = await self.session.execute(
                    select(RepositoryFile).where(
                        and_(
                            RepositoryFile.repository_id == repository_id,
                            RepositoryFile.path == path,
                        )
                    ).limit(1)
                )
                file_row = result.scalar_one_or_none()
                if file_row:
                    file_row.content_hash = new_hash
            except Exception as exc:
                logger.warning(
                    "Failed to update file hash",
                    path=path,
                    error=str(exc),
                )

        try:
            await self.session.flush()
        except Exception as exc:
            logger.error("Failed to flush file hash updates", error=str(exc))

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _classify_webhook_files(
        self,
        repository_id: UUID,
        local_path: str,
        changed_files: list[str],
    ) -> dict:
        """
        Given a list of changed file paths from a webhook, classify each
        as added, modified, or deleted by checking local disk and DB state.
        """
        from src.modules.repositories.models import RepositoryFile

        base = Path(local_path)
        result = await self.session.execute(
            select(RepositoryFile.path).where(
                RepositoryFile.repository_id == repository_id
            )
        )
        indexed_paths: set[str] = {row[0] for row in result.all()}

        added: list[str] = []
        modified: list[str] = []
        deleted: list[str] = []

        for path in changed_files:
            full_path = base / path
            if not full_path.exists():
                # File removed in this push
                deleted.append(path)
            elif path not in indexed_paths:
                # File is new (not yet in DB)
                added.append(path)
            else:
                # File exists and was previously indexed → modified
                modified.append(path)

        # All other indexed files are unchanged
        unchanged = [
            p
            for p in indexed_paths
            if p not in set(added + modified + deleted)
        ]

        return {
            "added": added,
            "modified": modified,
            "deleted": deleted,
            "unchanged": unchanged,
        }

    async def _get_last_indexed_sha(self, repository_id: UUID) -> str | None:
        """Retrieve the last indexed commit SHA from the repository record."""
        from src.modules.repositories.models import Repository

        try:
            result = await self.session.execute(
                select(Repository.last_commit_sha).where(
                    Repository.id == repository_id
                )
            )
            row = result.first()
            return row[0] if row else None
        except Exception as exc:
            logger.warning(
                "Failed to get last_commit_sha", error=str(exc)
            )
            return None

    async def _get_current_head_sha(self, local_path: str) -> str | None:
        """Run 'git rev-parse HEAD' to get the current commit SHA."""
        try:
            proc = await asyncio.create_subprocess_exec(
                "git", "-C", local_path, "rev-parse", "HEAD",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
            if proc.returncode == 0:
                return stdout.decode().strip()
        except Exception as exc:
            logger.warning(
                "Failed to get current HEAD SHA", error=str(exc)
            )
        return None

    @staticmethod
    async def _hash_file(file_path: Path) -> str:
        """Compute SHA-256 of a file's content without loading all into memory."""
        sha256 = hashlib.sha256()
        try:
            # Read in 64 KiB chunks to keep memory usage flat
            with file_path.open("rb") as fh:
                while True:
                    block = fh.read(65536)
                    if not block:
                        break
                    sha256.update(block)
        except OSError as exc:
            logger.warning(
                "Could not hash file",
                path=str(file_path),
                error=str(exc),
            )
            return ""
        return sha256.hexdigest()
