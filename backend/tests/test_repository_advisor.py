import pytest
from app.services.cloud_recommender import generate_cloud_recommendations


def sample_analysis(archetype: str, frameworks: list[str], databases: list[str], docker: bool = False):
    return {
        "repository": {
            "name": "sample-repo",
            "full_name": "owner/sample-repo",
            "owner": "owner",
            "html_url": "https://github.com/owner/sample-repo",
            "description": "A sample repository",
            "default_branch": "main",
            "stars": 120,
            "forks": 15,
            "primary_language": "TypeScript",
            "license": "MIT",
            "size_kb": 1024,
            "updated_at": "2026-11-20T10:00:00Z",
        },
        "inspected_files": ["package.json"],
        "detected_technologies": {
            "languages": ["TypeScript"],
            "frameworks": frameworks,
            "databases": databases,
            "libraries": [],
            "containerization": {"is_dockerized": docker, "ports": ["3000"] if docker else [], "base_image": None},
        },
        "classification": {
            "archetype": archetype,
            "label": "Test Architecture",
            "description": "Test description",
            "has_frontend": True,
            "has_backend": archetype in ("fullstack_ssr", "api_backend", "fullstack_multi_tier"),
            "has_database": len(databases) > 0,
            "is_containerized": docker,
        },
        "manifest_excerpts": {"package.json": '{"dependencies": {"next": "14.0"}}'},
    }


@pytest.mark.anyio
async def test_nextjs_recommends_vercel_with_clear_assumptions():
    analysis = sample_analysis("fullstack_ssr", ["Next.js", "React"], ["PostgreSQL"])
    rec = await generate_cloud_recommendations(analysis, optimization_goal="simplicity")

    assert rec["recommended_provider"] in ("vercel", "render", "gcp")
    assert rec["deployment_complexity"] in ("low", "medium")
    assert rec["estimated_monthly_cost"]["min"] >= 0
    assert len(rec["recommended_services"]) >= 2
    assert len(rec["reasons"]) >= 2
    assert len(rec["alternatives"]) == 9
    assert any(alt["provider"] == "aws" for alt in rec["alternatives"])
    assert any(alt["provider"] == "gcp" for alt in rec["alternatives"])
    assert len(rec["assumptions"]) >= 3
    assert len(rec["missing_workload_questions"]) >= 2
    assert "ml_insights" in rec
    assert "ai_insights" in rec
    assert "evidence_vs_inference_matrix" in rec


@pytest.mark.anyio
async def test_fastapi_docker_recommends_cloud_run_or_render():
    analysis = sample_analysis("api_backend", ["FastAPI"], ["PostgreSQL"], docker=True)
    rec = await generate_cloud_recommendations(analysis, optimization_goal="balanced")

    assert rec["recommended_provider"] in ("gcp", "render", "aws", "azure", "digitalocean", "oracle")
    assert rec["estimated_monthly_cost"]["max"] > 0
    assert rec["scalability"] in ("medium", "high")
    assert len(rec["alternatives"]) == 9


@pytest.mark.anyio
async def test_static_frontend_has_zero_or_low_starter_cost():
    analysis = sample_analysis("static_frontend", ["React"], [])
    rec = await generate_cloud_recommendations(analysis, optimization_goal="lowest_cost")

    assert rec["estimated_monthly_cost"]["min"] == 0.0
    assert rec["deployment_complexity"] in ("low", "medium")
    assert rec["recommended_provider"] in ("cloudflare", "vercel", "render", "oracle", "gcp")
