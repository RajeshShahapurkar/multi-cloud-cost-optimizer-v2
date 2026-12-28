import pytest
from app.services.github_analyzer import (
    parse_github_url,
    redact_secrets,
    inspect_package_json,
    inspect_python_dependencies,
    inspect_dockerfile,
    inspect_docker_compose,
    classify_architecture,
)
from fastapi import HTTPException


def test_parse_github_url_valid_formats():
    assert parse_github_url("https://github.com/vercel/next.js") == ("vercel", "next.js")
    assert parse_github_url("https://github.com/owner/repo.git") == ("owner", "repo")
    assert parse_github_url("http://github.com/org/project/") == ("org", "project")
    assert parse_github_url("owner/repo") == ("owner", "repo")
    assert parse_github_url("user-name/repo_name.v2") == ("user-name", "repo_name.v2")


def test_parse_github_url_rejects_invalid_inputs():
    with pytest.raises(HTTPException) as exc:
        parse_github_url("https://malicious.com/notgithub")
    assert exc.value.status_code == 422

    with pytest.raises(HTTPException):
        parse_github_url("justoneword")

    with pytest.raises(HTTPException):
        parse_github_url("../../path/traversal")


def test_redact_secrets_removes_sensitive_tokens():
    sample = (
        "DATABASE_URL=postgres://user:supersecretpass@db:5432/mydb\n"
        "AWS_KEY=AKIA1234567890ABCDEF\n"
        "GITHUB_TOKEN=ghp_1234567890abcdefghijklmnopqrstuvwxyz\n"
        "OPENAI_KEY=sk-1234567890abcdefghijklmnopqrstuvwxyz1234\n"
    )
    sanitized = redact_secrets(sample)
    assert "AKIA1234567890ABCDEF" not in sanitized
    assert "ghp_1234567890abcdef" not in sanitized
    assert "[REDACTED]" in sanitized


def test_inspect_package_json_detects_frameworks_and_databases():
    manifest = """{
        "name": "sample-app",
        "dependencies": {
            "next": "14.2.0",
            "react": "^18.2.0",
            "@prisma/client": "^5.0.0",
            "ioredis": "^5.3.0"
        },
        "scripts": {
            "build": "next build"
        }
    }"""
    info = inspect_package_json(manifest)
    assert "Next.js" in info["frameworks"]
    assert "Prisma ORM" in info["databases"]
    assert "Redis" in info["databases"]
    assert "build" in info["scripts"]


def test_inspect_python_dependencies():
    reqs = "fastapi==0.110.0\nuvicorn\nsqlalchemy>=2.0\npsycopg2-binary\ncelery\n"
    info = inspect_python_dependencies(reqs)
    assert "FastAPI" in info["frameworks"]
    assert "SQLAlchemy ORM" in info["databases"]
    assert "PostgreSQL" in info["databases"]
    assert "Celery Task Queue" in info["libraries"]


def test_inspect_dockerfile_ports_and_image():
    dockerfile = "FROM python:3.11-slim\nWORKDIR /app\nEXPOSE 8000 8080\nCMD ['uvicorn']\n"
    info = inspect_dockerfile(dockerfile)
    assert info["base_image"] == "python:3.11-slim"
    assert "8000" in info["ports"]
    assert "8080" in info["ports"]


def test_classify_architecture_archetypes():
    # 1. Fullstack SSR
    c1 = classify_architecture(
        metadata={"primary_language": "TypeScript"},
        manifests={},
        detected_frameworks=["Next.js", "React"],
        detected_databases=["PostgreSQL"],
        has_docker=False,
    )
    assert c1["archetype"] == "fullstack_ssr"
    assert c1["has_frontend"] is True

    # 2. Standalone API
    c2 = classify_architecture(
        metadata={"primary_language": "Python"},
        manifests={},
        detected_frameworks=["FastAPI"],
        detected_databases=["PostgreSQL"],
        has_docker=True,
    )
    assert c2["archetype"] == "api_backend"
    assert c2["has_backend"] is True
    assert c2["is_containerized"] is True

    # 3. Static frontend
    c3 = classify_architecture(
        metadata={"primary_language": "JavaScript"},
        manifests={},
        detected_frameworks=["React"],
        detected_databases=[],
        has_docker=False,
    )
    assert c3["archetype"] == "static_frontend"
    assert c3["has_backend"] is False
