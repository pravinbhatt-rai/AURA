from __future__ import annotations

import asyncio
import hmac
import hashlib
import re
import structlog
from typing import Optional
from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.exceptions.base import UnauthorizedError, NotFoundError, ConflictError

logger = structlog.get_logger(__name__)

GITHUB_API_BASE = "https://api.github.com"


class GitHubService:
    """
    GitHub integration service.
    Handles OAuth, repository listing, cloning, and webhook processing.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    # ── OAuth ─────────────────────────────────────────────────────────────────

    def get_oauth_url(self, state: str) -> str:
        """Generate GitHub OAuth authorization URL."""
        client_id = getattr(self.settings, "GITHUB_CLIENT_ID", "")
        if not client_id:
            logger.warning("GITHUB_CLIENT_ID is not configured")
        params = {
            "client_id": client_id,
            "scope": "repo,read:org",
            "state": state,
        }
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return f"https://github.com/login/oauth/authorize?{query}"

    async def exchange_code(self, code: str) -> dict:
        """
        Exchange OAuth code for access token.
        Returns {access_token, token_type, scope}.
        """
        client_id = getattr(self.settings, "GITHUB_CLIENT_ID", "")
        client_secret = getattr(self.settings, "GITHUB_CLIENT_SECRET", "")

        if not client_id or not client_secret:
            raise UnauthorizedError(
                "GitHub OAuth credentials are not configured"
            )

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://github.com/login/oauth/access_token",
                json={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": code,
                },
                headers={"Accept": "application/json"},
            )
            response.raise_for_status()
            data = response.json()

        if "error" in data:
            raise UnauthorizedError(
                f"GitHub OAuth error: {data.get('error_description', data['error'])}"
            )

        return {
            "access_token": data.get("access_token", ""),
            "token_type": data.get("token_type", "bearer"),
            "scope": data.get("scope", ""),
        }

    async def get_authenticated_user(self, access_token: str) -> dict:
        """Get GitHub user info for the authenticated user."""
        return await self._github_get(f"{GITHUB_API_BASE}/user", access_token)

    # ── Repository Listing ─────────────────────────────────────────────────────

    async def list_repositories(
        self,
        access_token: str,
        page: int = 1,
        per_page: int = 30,
        visibility: str = "all",
    ) -> list[dict]:
        """
        List repositories accessible to the authenticated user.
        visibility: "all", "public", or "private".
        """
        url = (
            f"{GITHUB_API_BASE}/user/repos"
            f"?visibility={visibility}&per_page={per_page}&page={page}"
            f"&sort=updated&direction=desc"
        )
        try:
            result = await self._github_get(url, access_token)
            if isinstance(result, list):
                return result
            # Wrap single dict in list (shouldn't happen, but be safe)
            return [result] if result else []
        except Exception as exc:
            logger.error("Failed to list repositories", error=str(exc))
            raise

    async def get_repository(
        self, access_token: str, owner: str, repo: str
    ) -> dict:
        """Get details for a specific repository."""
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
        result = await self._github_get(url, access_token)
        if not result:
            raise NotFoundError("Repository", f"{owner}/{repo}")
        return result

    async def list_branches(
        self, access_token: str, owner: str, repo: str
    ) -> list[dict]:
        """List branches for a repository."""
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/branches?per_page=100"
        result = await self._github_get(url, access_token)
        if isinstance(result, list):
            return result
        return []

    async def get_latest_commit(
        self,
        access_token: str,
        owner: str,
        repo: str,
        branch: str = "main",
    ) -> str:
        """Get latest commit SHA for a branch."""
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/commits/{branch}"
        data = await self._github_get(url, access_token)
        sha = data.get("sha", "")
        if not sha:
            raise NotFoundError(
                "Commit", f"{owner}/{repo}@{branch}"
            )
        return sha

    # ── Repository Cloning ─────────────────────────────────────────────────────

    async def clone_repository(
        self,
        github_url: str,
        branch: str,
        target_dir: str,
        access_token: str | None = None,
    ) -> str:
        """
        Clone a repository to target_dir using asyncio subprocess.
        Uses an authenticated HTTPS URL when access_token is provided.
        Returns the local path.
        """
        import os

        # Build clone URL with embedded credentials if available
        if access_token:
            # Transform https://github.com/owner/repo
            # → https://x-access-token:<token>@github.com/owner/repo
            clone_url = github_url.replace(
                "https://", f"https://x-access-token:{access_token}@"
            )
        else:
            clone_url = github_url

        os.makedirs(target_dir, exist_ok=True)

        cmd = [
            "git",
            "clone",
            "--depth", "1",
            "--branch", branch,
            "--single-branch",
            clone_url,
            target_dir,
        ]

        logger.info(
            "Cloning repository",
            github_url=github_url,
            branch=branch,
            target_dir=target_dir,
        )

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=300  # 5-minute cap
            )

            if proc.returncode != 0:
                error_msg = stderr.decode(errors="replace").strip()
                # Strip credentials from logged messages
                safe_msg = re.sub(r"x-access-token:[^@]+@", "<token>@", error_msg)
                logger.error(
                    "git clone failed",
                    return_code=proc.returncode,
                    error=safe_msg,
                )
                raise RuntimeError(
                    f"git clone exited with code {proc.returncode}: {safe_msg}"
                )

            logger.info("Repository cloned successfully", target_dir=target_dir)
            return target_dir

        except asyncio.TimeoutError:
            logger.error("git clone timed out", github_url=github_url)
            raise RuntimeError("git clone timed out after 300 seconds")

    # ── Webhooks ───────────────────────────────────────────────────────────────

    def verify_webhook_signature(
        self, payload: bytes, signature: str, secret: str
    ) -> bool:
        """Verify X-Hub-Signature-256 header using HMAC-SHA256."""
        expected = (
            "sha256="
            + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        )
        return hmac.compare_digest(expected, signature)

    async def process_webhook(self, event_type: str, payload: dict) -> None:
        """
        Process GitHub webhook events.

        push           → trigger incremental reindex for changed files
        installation   → handle GitHub App install / uninstall
        ping           → acknowledge the webhook is working
        """
        logger.info("Processing GitHub webhook", event_type=event_type)

        if event_type == "ping":
            logger.info("GitHub webhook ping received")
            return

        if event_type == "push":
            await self._handle_push_event(payload)
            return

        if event_type in ("installation", "installation_repositories"):
            await self._handle_installation_event(event_type, payload)
            return

        logger.debug("Unhandled GitHub webhook event", event_type=event_type)

    async def register_webhook(
        self,
        access_token: str,
        owner: str,
        repo: str,
        webhook_url: str,
        secret: str,
    ) -> dict:
        """Register a webhook on a GitHub repository."""
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/hooks"
        data = {
            "name": "web",
            "active": True,
            "events": ["push", "pull_request"],
            "config": {
                "url": webhook_url,
                "content_type": "json",
                "insecure_ssl": "0",
                "secret": secret,
            },
        }
        try:
            result = await self._github_post(url, access_token, data)
            logger.info(
                "Webhook registered",
                owner=owner,
                repo=repo,
                hook_id=result.get("id"),
            )
            return result
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 422:
                raise ConflictError(
                    f"Webhook already exists for {owner}/{repo}"
                )
            raise

    # ── Private helpers ────────────────────────────────────────────────────────

    async def _github_get(self, url: str, access_token: str) -> dict | list:
        """Make an authenticated GitHub API GET request."""
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers=headers)

        if response.status_code == 401:
            raise UnauthorizedError("GitHub token is invalid or expired")
        if response.status_code == 404:
            raise NotFoundError("GitHub resource", url)

        response.raise_for_status()
        return response.json()

    async def _github_post(
        self, url: str, access_token: str, data: dict
    ) -> dict:
        """Make an authenticated GitHub API POST request."""
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=data, headers=headers)

        if response.status_code == 401:
            raise UnauthorizedError("GitHub token is invalid or expired")

        response.raise_for_status()
        return response.json()

    def _parse_github_url(self, url: str) -> tuple[str, str]:
        """
        Parse 'https://github.com/owner/repo' or 'git@github.com:owner/repo.git'
        → (owner, repo).
        """
        # Normalise .git suffix
        url = url.rstrip("/")
        if url.endswith(".git"):
            url = url[:-4]

        # HTTPS form
        match = re.match(
            r"https?://(?:www\.)?github\.com/([^/]+)/([^/]+)", url
        )
        if match:
            return match.group(1), match.group(2)

        # SSH form
        match = re.match(r"git@github\.com:([^/]+)/(.+)", url)
        if match:
            return match.group(1), match.group(2)

        raise ValueError(f"Cannot parse GitHub URL: {url!r}")

    # ── Webhook sub-handlers ──────────────────────────────────────────────────

    async def _handle_push_event(self, payload: dict) -> None:
        """
        Handle a GitHub push event.
        Locates the matching Repository record and enqueues incremental reindex.
        """
        from sqlalchemy import select
        from src.modules.repositories.models import Repository

        repo_data = payload.get("repository", {})
        html_url = repo_data.get("html_url", "")
        default_branch = repo_data.get("default_branch", "main")
        ref = payload.get("ref", "")
        pushed_branch = ref.replace("refs/heads/", "")

        # Only reindex pushes to the default branch
        if pushed_branch != default_branch:
            logger.debug(
                "Push to non-default branch — skipping reindex",
                branch=pushed_branch,
                default_branch=default_branch,
            )
            return

        # Extract changed file paths from the push commits
        changed_files: list[str] = []
        for commit in payload.get("commits", []):
            changed_files.extend(commit.get("added", []))
            changed_files.extend(commit.get("modified", []))
            changed_files.extend(commit.get("removed", []))
        changed_files = list(set(changed_files))

        # Locate repository in DB
        try:
            result = await self.session.execute(
                select(Repository).where(Repository.github_url == html_url)
            )
            repo = result.scalar_one_or_none()
            if repo is None:
                logger.warning(
                    "Push event for unknown repository",
                    github_url=html_url,
                )
                return

            # Enqueue incremental reindex task
            from src.workers.repository_tasks import incremental_reindex_task

            incremental_reindex_task.delay(
                str(repo.id), changed_files if changed_files else None
            )
            logger.info(
                "Incremental reindex enqueued",
                repository_id=str(repo.id),
                changed_files_count=len(changed_files),
            )
        except Exception as exc:
            logger.error(
                "Failed to handle push event",
                github_url=html_url,
                error=str(exc),
            )

    async def _handle_installation_event(
        self, event_type: str, payload: dict
    ) -> None:
        """Handle GitHub App installation events."""
        action = payload.get("action", "")
        installation = payload.get("installation", {})
        installation_id = str(installation.get("id", ""))
        account = installation.get("account", {})
        account_login = account.get("login", "")

        logger.info(
            "GitHub App installation event",
            event_type=event_type,
            action=action,
            installation_id=installation_id,
            account=account_login,
        )
        # Future: persist installation record, revoke tokens on uninstall, etc.
