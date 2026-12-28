from __future__ import annotations

import pytest
from app.services.cloud_recommender import generate_cloud_recommendations


def make_repo_analysis(
    name: str,
    lang: str,
    archetype: str,
    frameworks: list[str],
    databases: list[str],
    is_docker: bool = False,
    manifests: dict[str, str] | None = None,
):
    return {
        "repository": {
            "name": name,
            "full_name": f"test-org/{name}",
            "owner": "test-org",
            "html_url": f"https://github.com/test-org/{name}",
            "description": f"Test suite {name} codebase",
            "default_branch": "main",
            "stars": 450,
            "forks": 42,
            "primary_language": lang,
            "license": "MIT",
            "size_kb": 2048,
            "updated_at": "2026-11-20T10:00:00Z",
        },
        "inspected_files": list((manifests or {"package.json": "{}"}).keys()),
        "detected_technologies": {
            "languages": [lang],
            "frameworks": frameworks,
            "databases": databases,
            "libraries": [],
            "containerization": {"is_dockerized": is_docker, "ports": ["8080"] if is_docker else [], "base_image": None},
        },
        "classification": {
            "archetype": archetype,
            "label": f"{name} Architecture",
            "description": "Architectural classification description",
            "has_frontend": archetype in ("fullstack_ssr", "static_frontend", "fullstack_multi_tier"),
            "has_backend": archetype in ("fullstack_ssr", "api_backend", "fullstack_multi_tier", "containerized_service", "general_application"),
            "has_database": len(databases) > 0,
            "is_containerized": is_docker,
        },
        "manifest_excerpts": manifests or {},
    }


# 1. Next.js full-stack application
@pytest.mark.anyio
async def test_archetype_nextjs_fullstack():
    analysis = make_repo_analysis(
        "nextjs-storefront", "TypeScript", "fullstack_ssr",
        frameworks=["Next.js", "Tailwind CSS"], databases=["PostgreSQL", "Prisma ORM"],
        manifests={"package.json": '{"dependencies": {"next": "^14.0", "@prisma/client": "^5.0"}}'}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="simplicity")

    assert rec["recommended_provider"] in ("vercel", "render", "gcp")
    assert rec["deployment_complexity"] in ("low", "medium")
    assert rec["ml_insights"]["predicted_workload_class"] == "edge_ssr_frontend"
    assert rec["ml_insights"]["confidence_score"] >= 0.70
    assert len(rec["alternatives"]) == 9


# 2. React / Vite frontend-only application
@pytest.mark.anyio
async def test_archetype_react_vite_frontend_only():
    analysis = make_repo_analysis(
        "react-vite-dashboard", "JavaScript", "static_frontend",
        frameworks=["React", "Vite"], databases=[],
        manifests={"package.json": '{"dependencies": {"react": "^18.2", "vite": "^5.0"}}'}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="lowest_cost")

    assert rec["recommended_provider"] in ("cloudflare", "render", "vercel", "oracle", "gcp")
    assert rec["estimated_monthly_cost"]["min"] == 0.0
    assert rec["deployment_complexity"] == "low"


# 3. Django application
@pytest.mark.anyio
async def test_archetype_django_application():
    analysis = make_repo_analysis(
        "django-portal", "Python", "api_backend",
        frameworks=["Django"], databases=["PostgreSQL"],
        manifests={"requirements.txt": "Django==5.0\npsycopg2-binary==2.9"}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="balanced")

    assert rec["recommended_provider"] in ("aws", "gcp", "azure", "render", "digitalocean", "oracle")
    assert rec["scalability"] in ("medium", "high")
    assert len(rec["recommended_services"]) >= 2


# 4. FastAPI backend
@pytest.mark.anyio
async def test_archetype_fastapi_backend():
    analysis = make_repo_analysis(
        "fastapi-service", "Python", "api_backend",
        frameworks=["FastAPI"], databases=["PostgreSQL"],
        manifests={"requirements.txt": "fastapi==0.115\nasyncpg==0.29\nsqlalchemy==2.0"}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="enterprise")

    # Enterprise goal favors enterprise hyperscalers (AWS, Azure, GCP, Oracle)
    assert rec["recommended_provider"] in ("aws", "gcp", "azure", "oracle")
    assert rec["scalability"] in ("medium", "high")


# 5. Node.js / Express application
@pytest.mark.anyio
async def test_archetype_express_mongodb():
    analysis = make_repo_analysis(
        "express-rest-api", "JavaScript", "api_backend",
        frameworks=["Express"], databases=["MongoDB"],
        manifests={"package.json": '{"dependencies": {"express": "^4.19", "mongoose": "^8.0"}}'}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="simplicity")

    assert rec["recommended_provider"] in ("render", "digitalocean", "gcp", "aws", "vercel")
    assert rec["deployment_complexity"] in ("low", "medium")


# 6. Dockerized microservices application
@pytest.mark.anyio
async def test_archetype_dockerized_microservices():
    analysis = make_repo_analysis(
        "dockerized-worker", "Python", "containerized_service",
        frameworks=["FastAPI", "Celery"], databases=["PostgreSQL", "Redis"],
        is_docker=True,
        manifests={"Dockerfile": "FROM python:3.12-slim\nEXPOSE 8080"}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="highest_scalability")

    # Containers + queue workloads must penalize serverless platforms without raw Docker daemon support
    assert rec["recommended_provider"] in ("aws", "gcp", "azure", "digitalocean", "oracle", "render")
    assert rec["recommended_provider"] not in ("cloudflare",)
    assert rec["ml_insights"]["predicted_workload_class"] == "compute_intensive_batch"


# 7. Python monorepository (e.g. OptScale)
@pytest.mark.anyio
async def test_archetype_python_monorepo():
    analysis = make_repo_analysis(
        "optscale-platform", "Python", "general_application",
        frameworks=[], databases=["PostgreSQL"],
        manifests={"setup.py": "from setuptools import setup; setup(name='optscale')"}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="balanced")

    assert rec["recommended_provider"] in ("aws", "gcp", "azure", "oracle", "digitalocean", "render")
    assert rec["estimated_monthly_cost"]["max"] > 0
    assert len(rec["alternatives"]) == 9


# 8. Application using PostgreSQL and Redis
@pytest.mark.anyio
async def test_archetype_postgres_and_redis():
    analysis = make_repo_analysis(
        "cached-api", "Python", "api_backend",
        frameworks=["FastAPI"], databases=["PostgreSQL", "Redis"],
        manifests={"requirements.txt": "fastapi\nredis\npsycopg2"}
    )
    rec = await generate_cloud_recommendations(analysis, optimization_goal="balanced")

    # Should identify both Relational DB and In-Memory Cache requirements
    service_categories = [s["category"].lower() for s in rec["recommended_services"]]
    assert any("database" in cat or "relational" in cat for cat in service_categories)
    assert "evidence_vs_inference_matrix" in rec
    facts = rec["evidence_vs_inference_matrix"]["detected_facts"]
    assert any("PostgreSQL" in f and "Redis" in f for f in facts)
