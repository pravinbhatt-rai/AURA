"""
Repository Fingerprint Generator.

Creates a deterministic, comparable fingerprint for any repository.
Fingerprints enable:
  - Similarity search ("find repos like this")
  - Clustering by domain
  - Change detection across versions
  - Registry deduplication
"""
from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .pipeline import ExtractionResult


class FingerprintGenerator:

    def generate(self, result: "ExtractionResult") -> dict:
        """Generate a complete fingerprint from extraction results."""
        cap_vector = {
            item.name: round(item.confidence, 3)
            for item in result.capabilities
        }
        skill_vector = {
            item.name: round(item.confidence, 3)
            for item in result.skills
        }
        tool_vector = {
            item.name: round(item.confidence, 3)
            for item in result.tools
        }
        model_vector = {
            item.name: round(item.confidence, 3)
            for item in result.models
        }
        role_vector = {
            item.name: round(item.confidence, 3)
            for item in result.roles
        }

        # Sort for determinism
        cap_vector = dict(sorted(cap_vector.items()))
        skill_vector = dict(sorted(skill_vector.items()))
        tool_vector = dict(sorted(tool_vector.items()))
        model_vector = dict(sorted(model_vector.items()))
        role_vector = dict(sorted(role_vector.items()))

        # Generate hash from capability + tool vectors (most stable)
        hash_input = json.dumps({
            "capabilities": cap_vector,
            "tools": tool_vector,
        }, sort_keys=True)
        fingerprint_hash = hashlib.sha256(hash_input.encode()).hexdigest()[:16]

        # Similarity group: top 3 capabilities by confidence
        top_caps = sorted(cap_vector.items(), key=lambda x: -x[1])[:3]
        similarity_group = "_".join(c[0] for c in top_caps) if top_caps else "unknown"

        # Coverage score: how many signals we found
        coverage = min(
            (len(cap_vector) * 5 + len(skill_vector) * 3 + len(tool_vector) * 2) / 100,
            1.0,
        )

        # Complexity score: depth of workflow + number of roles
        complexity = min(
            (len(result.workflows) * 0.2 + len(result.roles) * 0.1 + len(result.tools) * 0.05),
            1.0,
        )

        # Secondary domains
        from src.services.capabilities.taxonomy import get_lookups
        lookups = get_lookups()
        domain_scores: dict[str, float] = {}
        for cap_name, conf in cap_vector.items():
            entry = lookups["by_name"].get(cap_name)
            if entry and entry.parent:
                parent = lookups["by_name"].get(entry.parent)
                if parent and parent.category == "domain":
                    domain_scores[entry.parent] = domain_scores.get(entry.parent, 0.0) + conf

        secondary_domains = [
            k for k, v in sorted(domain_scores.items(), key=lambda x: -x[1])
            if k != result.primary_domain
        ][:3]

        return {
            "capability_vector": cap_vector,
            "skill_vector": skill_vector,
            "tool_vector": tool_vector,
            "model_vector": model_vector,
            "role_vector": role_vector,
            "fingerprint_hash": fingerprint_hash,
            "similarity_group": similarity_group[:64],
            "primary_domain": result.primary_domain,
            "secondary_domains": secondary_domains,
            "coverage_score": round(coverage, 3),
            "complexity_score": round(complexity, 3),
        }

    @staticmethod
    def cosine_similarity(vec_a: dict, vec_b: dict) -> float:
        """Compare two fingerprint vectors using cosine similarity."""
        keys = set(vec_a.keys()) | set(vec_b.keys())
        if not keys:
            return 0.0
        dot = sum(vec_a.get(k, 0.0) * vec_b.get(k, 0.0) for k in keys)
        mag_a = sum(v ** 2 for v in vec_a.values()) ** 0.5
        mag_b = sum(v ** 2 for v in vec_b.values()) ** 0.5
        if mag_a == 0 or mag_b == 0:
            return 0.0
        return round(dot / (mag_a * mag_b), 4)
