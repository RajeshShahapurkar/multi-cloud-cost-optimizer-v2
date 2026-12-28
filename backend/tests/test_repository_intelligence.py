from __future__ import annotations

import pytest
from app.services.repository_intelligence import (
    AIArchitecturalInsights,
    RepositoryIntelligenceEngine,
    redact_secrets_deeply,
    repository_intelligence_engine,
)


def test_secret_redaction_sanitizes_credentials():
    dirty_text = """
    AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
    GITHUB_TOKEN=ghp_1234567890abcdefghijklmnopqrstuvwxyz
    OPENAI_API_KEY=sk-abcdefghijklmnopqrstuvwxyz1234567890
    DATABASE_URL=postgres://appuser:SuperSecretPassword123@db.example.com:5432/production
    api_key = "super_secret_token_value_abc"
    """

    clean_text = redact_secrets_deeply(dirty_text)

    # All sensitive patterns must be replaced
    assert "AKIAIOSFODNN7EXAMPLE" not in clean_text
    assert "[REDACTED_AWS_KEY]" in clean_text
    assert "ghp_1234567890abcdefghijklmnopqrstuvwxyz" not in clean_text
    assert "[REDACTED_GH_TOKEN]" in clean_text
    assert "sk-abcdefghijklmnopqrstuvwxyz1234567890" not in clean_text
    assert "[REDACTED_KEY]" in clean_text
    assert "SuperSecretPassword123" not in clean_text
    assert "[REDACTED]" in clean_text


@pytest.mark.anyio
async def test_offline_heuristic_insights_for_nextjs_prisma():
    meta = {
        "full_name": "acme/nextjs-commerce",
        "description": "Next.js e-commerce application",
        "primary_language": "TypeScript",
    }
    classification = {
        "archetype": "fullstack_ssr",
        "label": "Full-Stack SSR Application",
        "has_frontend": True,
        "has_backend": True,
    }
    tech = {
        "frameworks": ["Next.js", "Tailwind CSS"],
        "databases": ["PostgreSQL", "Prisma ORM"],
        "containerization": {"is_dockerized": False},
    }
    manifests = {"package.json": '{"dependencies": {"next": "^14.0", "@prisma/client": "^5.0"}}'}

    insights = await repository_intelligence_engine.analyze_repository_intelligence(
        meta, manifests, classification, tech
    )

    assert isinstance(insights, AIArchitecturalInsights)
    assert "SSR" in insights.architectural_pattern
    assert len(insights.component_relationships) >= 2
    assert any("Database" in r.target_component for r in insights.component_relationships)
    assert len(insights.infrastructure_requirements) >= 2
    assert any(req.resource_category == "database" for req in insights.infrastructure_requirements)
    assert len(insights.technical_tradeoffs) > 0
    assert len(insights.missing_or_unknown_aspects) > 0


@pytest.mark.anyio
async def test_offline_heuristic_insights_for_containerized_api():
    meta = {
        "full_name": "org/fastapi-microservice",
        "description": "Containerized backend service",
        "primary_language": "Python",
    }
    classification = {
        "archetype": "containerized_service",
        "label": "Containerized Service",
        "has_frontend": False,
        "has_backend": True,
    }
    tech = {
        "frameworks": ["FastAPI"],
        "databases": ["PostgreSQL", "Redis"],
        "containerization": {"is_dockerized": True, "ports": ["8000"]},
    }
    manifests = {"Dockerfile": "FROM python:3.12-slim\nEXPOSE 8000"}

    insights = await repository_intelligence_engine.analyze_repository_intelligence(
        meta, manifests, classification, tech
    )

    assert isinstance(insights, AIArchitecturalInsights)
    assert "Containerized" in insights.architectural_pattern
    # Should identify Redis cache interaction
    assert any("Redis" in r.target_component for r in insights.component_relationships)
    # Should identify compute container requirement
    assert any(req.resource_category == "compute" and "container" in req.requirement_summary.lower() for req in insights.infrastructure_requirements)


@pytest.mark.anyio
async def test_ai_resilience_and_graceful_fallback_on_network_error():
    # Instantiate engine with dummy invalid API keys to simulate external provider failure
    engine = RepositoryIntelligenceEngine()
    engine.gemini_api_key = "invalid_gemini_key_for_testing"

    meta = {
        "full_name": "test/repo",
        "primary_language": "Go",
    }
    classification = {"archetype": "api_backend", "has_backend": True}
    tech = {"frameworks": ["Gin"], "databases": []}

    # Must NOT raise exception; must gracefully fallback to grounded heuristic engine
    insights = await engine.analyze_repository_intelligence(meta, {}, classification, tech)

    assert isinstance(insights, AIArchitecturalInsights)
    assert insights.is_fallback is True
    assert insights.ai_provider_used == "offline_heuristic_engine"
    assert len(insights.architectural_summary) > 0
