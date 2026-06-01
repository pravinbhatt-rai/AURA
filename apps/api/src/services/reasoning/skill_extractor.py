"""
Skill Extractor Service
-----------------------
Extracts reusable skills from successful patterns and repositories.
Feeds the skill_library table for cross-repository knowledge sharing.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

SKILL_PATTERNS = {
    "rag": {
        "tools": ["vector", "embed", "qdrant", "chroma", "pinecone"],
        "description": "Retrieval Augmented Generation — queries a vector store to ground LLM responses",
        "required_tools": ["vector_store", "embeddings"],
        "required_models": ["embedding_model", "chat_model"],
    },
    "research": {
        "tools": ["web_search", "arxiv", "browse", "scrape"],
        "description": "Web research — searches and synthesizes information from external sources",
        "required_tools": ["web_search"],
        "required_models": ["reasoning_model"],
    },
    "coding": {
        "tools": ["code_exec", "python_repl", "bash", "file_write"],
        "description": "Code generation and execution — writes, tests, and runs code",
        "required_tools": ["code_executor"],
        "required_models": ["coding_model"],
    },
    "data_analysis": {
        "tools": ["pandas", "dataframe", "sql", "visualiz"],
        "description": "Data analysis — processes and visualizes structured data",
        "required_tools": ["data_tools"],
        "required_models": ["reasoning_model"],
    },
    "customer_support": {
        "tools": ["ticket", "crm", "faq", "escalat"],
        "description": "Customer support — handles user inquiries and routes to resolution",
        "required_tools": ["ticketing_system"],
        "required_models": ["chat_model"],
    },
    "evaluation": {
        "tools": ["eval", "score", "judge", "assess"],
        "description": "Evaluation — assesses quality of outputs against criteria",
        "required_tools": [],
        "required_models": ["judge_model"],
    },
}


class SkillExtractorService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def extract_from_repository(self, repository_id: UUID) -> int:
        """
        Extract skills from a repository's tools and patterns.
        Returns count of skills extracted/updated.
        """
        from src.repositories.repository_repository import RepositoryRepository
        from src.repositories.reasoning_repository import ReasoningRepository
        from src.repositories.learning_repository import LearningRepository

        repo_repo = RepositoryRepository(self.session)
        reason_repo = ReasoningRepository(self.session)
        learn_repo = LearningRepository(self.session)

        tools = await repo_repo.get_tools(repository_id)
        tool_names_lower = " ".join(t.name.lower() for t in tools)

        repo = await repo_repo.get_by_id(repository_id)
        dna = await learn_repo.get_agent_dna(repository_id)

        frameworks = repo.detected_frameworks or [] if repo else []
        extracted = 0

        for skill_name, config in SKILL_PATTERNS.items():
            # Check if this repo uses this skill
            has_skill = any(
                kw in tool_names_lower for kw in config["tools"]
            )
            if not has_skill and dna:
                # Also check agent type
                has_skill = skill_name in (dna.agent_type or "")

            if not has_skill:
                continue

            # Upsert the skill
            await reason_repo.upsert_skill(skill_name, skill_name, {
                "description": config["description"],
                "canonical_implementation": f"Standard {skill_name} pattern",
                "frameworks": frameworks,
                "required_tools": config["required_tools"],
                "required_models": config["required_models"],
                "tags": [skill_name, "pattern"],
                "is_composable": True,
            })
            extracted += 1

        logger.info("Skills extracted", repository_id=str(repository_id), count=extracted)
        return extracted
