"""
Package Validator
-----------------
Validates agent.yaml manifests and package integrity.
Zero LLM calls — pure structural + rule-based validation.
"""
from __future__ import annotations

import re
import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)

ALLOWED_PERMISSIONS = {
    "internet", "filesystem", "memory", "database",
    "email", "browser", "voice", "external_api",
}

KNOWN_RUNTIMES = {"3.10", "3.11", "3.12", "3.13"}

KNOWN_FRAMEWORKS = {
    "langgraph", "crewai", "openai_agents", "pydantic_ai",
    "langchain", "autogen", "custom",
}

NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,48}[a-z0-9]$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(-[a-zA-Z0-9.]+)?(\+[a-zA-Z0-9.]+)?$")


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    score: float = 0.0  # 0-100

    def add_error(self, msg: str) -> None:
        self.errors.append(msg)
        self.valid = False

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)


class PackageValidator:
    """Validates agent.yaml manifests before publishing."""

    def validate(self, manifest: dict) -> ValidationResult:
        result = ValidationResult(valid=True)

        # Required fields
        for field_name in ("name", "version", "description"):
            if not manifest.get(field_name):
                result.add_error(f"'{field_name}' is required")

        if result.errors:
            return result

        # Name validation
        name = manifest["name"]
        if not NAME_RE.match(name):
            result.add_error(
                f"Name '{name}' is invalid. Must be 3-50 chars, lowercase letters, "
                "numbers, and hyphens. Must start and end with alphanumeric."
            )

        # Version validation
        version = manifest["version"]
        if not SEMVER_RE.match(version):
            result.add_error(f"Version '{version}' must be valid semver (e.g. 1.0.0)")

        # Description
        desc = manifest.get("description", "")
        if len(desc) < 10:
            result.add_warning("Description is very short — add more detail for registry discoverability")
        if len(desc) > 500:
            result.add_error("Description must be 500 characters or less")

        # Runtime
        runtime = manifest.get("runtime", {})
        python_ver = runtime.get("python", "3.12")
        if python_ver not in KNOWN_RUNTIMES:
            result.add_warning(f"Python {python_ver} is not a tested runtime. Supported: {KNOWN_RUNTIMES}")

        # Entrypoint
        entrypoint = manifest.get("entrypoint", "")
        if not entrypoint:
            result.add_warning("No entrypoint specified — defaulting to 'app/main.py'")
        elif not entrypoint.endswith(".py"):
            result.add_error("Entrypoint must be a Python file (.py)")

        # Permissions
        permissions = manifest.get("permissions", [])
        invalid_perms = [p for p in permissions if p not in ALLOWED_PERMISSIONS]
        if invalid_perms:
            result.add_error(f"Unknown permissions: {invalid_perms}. Allowed: {sorted(ALLOWED_PERMISSIONS)}")

        # Security checks
        if "filesystem" in permissions and "internet" in permissions:
            result.add_warning("Agent has both filesystem and internet access — review if both are needed")

        # Resources
        resources = manifest.get("resources", {})
        memory_mb = resources.get("memory_mb", 256)
        if memory_mb > 4096:
            result.add_warning(f"High memory requirement ({memory_mb}MB) — ensure this is necessary")

        # Score
        deductions = len(result.errors) * 20 + len(result.warnings) * 5
        result.score = max(0.0, 100.0 - deductions)

        return result

    def generate_slug(self, name: str, version: str) -> str:
        """Generate URL-safe slug from name + version."""
        safe_version = version.replace(".", "-").replace("+", "-")
        return f"{name}-{safe_version}"
