"""
Registry Service
----------------
Core publish/search/install operations for the Agent Registry.
Think: npm publish / npm install / npm search — but for AI agents.
"""
from __future__ import annotations

import secrets
import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from .package_validator import PackageValidator

logger = structlog.get_logger(__name__)


class RegistryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.validator = PackageValidator()

    async def publish(
        self,
        manifest: dict,
        publisher_id: UUID,
        project_id: UUID | None = None,
        readme: str | None = None,
        changelog: str | None = None,
        is_public: bool = True,
        license_str: str = "MIT",
        source_url: str | None = None,
    ) -> dict:
        """
        Publish an agent to the registry.
        1. Validate manifest
        2. Create/update package record
        3. Create version record
        4. Log audit event
        """
        from src.repositories.registry_repository import RegistryRepository
        repo = RegistryRepository(self.session)

        # Validate
        result = self.validator.validate(manifest)
        if not result.valid:
            raise ValueError(f"Manifest validation failed: {'; '.join(result.errors)}")

        name = manifest["name"]
        version = manifest["version"]
        slug = self.validator.generate_slug(name, version)

        # Get or create package
        pkg = await repo.get_package_by_name(name)
        if pkg is None:
            pkg = await repo.create_package({
                "publisher_id": str(publisher_id),
                "project_id": str(project_id) if project_id else None,
                "name": name,
                "slug": slug,
                "description": manifest.get("description", ""),
                "status": "published",
                "category": self._infer_category(manifest),
                "tags": manifest.get("tags", []),
                "is_public": is_public,
                "license": license_str,
                "source_url": source_url,
                "readme": readme,
                "latest_version": version,
            })
        else:
            # Update latest version
            await repo.update_package(pkg.id, latest_version=version)

        # Create version
        ver = await repo.create_version(pkg.id, {
            "version": version,
            "manifest": manifest,
            "runtime_python": manifest.get("runtime", {}).get("python", "3.12"),
            "entrypoint": manifest.get("entrypoint", "app/main.py"),
            "permissions": manifest.get("permissions", []),
            "models": manifest.get("models", []),
            "tools": manifest.get("tools", []),
            "memory_type": manifest.get("memory", {}).get("type") if isinstance(manifest.get("memory"), dict) else manifest.get("memory"),
            "min_memory_mb": manifest.get("resources", {}).get("memory_mb", 256),
            "changelog": changelog,
        })

        # Audit
        await repo.log_action(
            user_id=str(publisher_id),
            action="publish",
            resource_type="package",
            resource_id=str(pkg.id),
            details={"name": name, "version": version},
        )

        logger.info("Package published", name=name, version=version, package_id=str(pkg.id))

        return {
            "package_id": str(pkg.id),
            "version_id": str(ver.id),
            "name": name,
            "version": version,
            "status": "published",
            "warnings": result.warnings,
        }

    async def install(
        self,
        package_name: str,
        project_id: UUID,
        installed_by: UUID,
        version: str | None = None,
        alias: str | None = None,
        config_overrides: dict | None = None,
    ) -> dict:
        """
        Install a package to a project.
        Creates installation record + runtime profile.
        """
        from src.repositories.registry_repository import RegistryRepository
        repo = RegistryRepository(self.session)

        pkg = await repo.get_package_by_name(package_name)
        if not pkg:
            raise ValueError(f"Package '{package_name}' not found in registry")

        # Resolve version
        if version:
            ver = await repo.get_version(pkg.id, version)
            if not ver:
                raise ValueError(f"Version '{version}' not found for '{package_name}'")
        else:
            ver = await repo.get_latest_version(pkg.id)
            if not ver:
                raise ValueError(f"No published version found for '{package_name}'")

        # Create installation
        installation = await repo.create_installation({
            "package_id": str(pkg.id),
            "version_id": str(ver.id),
            "project_id": str(project_id),
            "installed_by": str(installed_by),
            "status": "installing",
            "alias": alias or package_name,
            "config_overrides": config_overrides or {},
            "version_pinned": ver.version,
        })

        # Update status to running (simulated — real runtime in Phase B)
        await repo.update_installation_status(installation.id, "running")

        # Audit
        await repo.log_action(
            user_id=str(installed_by),
            action="install",
            resource_type="installation",
            resource_id=str(installation.id),
            details={"package": package_name, "version": ver.version},
        )

        # Update download count
        from sqlalchemy import update
        from src.modules.registry.models import RegistryVersion
        await self.session.execute(
            update(RegistryVersion)
            .where(RegistryVersion.id == ver.id)
            .values(download_count=RegistryVersion.download_count + 1)
        )
        await self.session.commit()

        logger.info("Package installed", package=package_name, project=str(project_id))

        return {
            "installation_id": str(installation.id),
            "package_name": package_name,
            "version": ver.version,
            "status": "running",
            "alias": alias or package_name,
        }

    def _infer_category(self, manifest: dict) -> str:
        """Infer package category from manifest tools/models."""
        tools = " ".join(manifest.get("tools", [])).lower()
        name = manifest.get("name", "").lower()
        desc = manifest.get("description", "").lower()
        text = tools + " " + name + " " + desc

        if any(kw in text for kw in ["search", "web", "browser", "research"]):
            return "research"
        if any(kw in text for kw in ["code", "python", "debug", "compiler"]):
            return "coding"
        if any(kw in text for kw in ["rag", "vector", "embed", "retrieval"]):
            return "rag"
        if any(kw in text for kw in ["support", "customer", "ticket", "help"]):
            return "customer_support"
        if any(kw in text for kw in ["workflow", "pipeline", "orchestrat"]):
            return "workflow"
        return "general"
