from __future__ import annotations

import json
import os
import re
from typing import Any
import httpx
from fastapi import HTTPException

# Maximum manifest download size (500 KB)
MAX_FILE_SIZE = 500 * 1024
DEFAULT_TIMEOUT = 15.0

# Common manifest & configuration paths to inspect
CONFIG_CANDIDATES = [
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "requirements.txt",
    "pyproject.toml",
    "Pipfile",
    "setup.py",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "pom.xml",
    "build.gradle",
    "go.mod",
    "Cargo.toml",
    "Gemfile",
    "next.config.js",
    "next.config.ts",
    "next.config.mjs",
    "vite.config.js",
    "vite.config.ts",
    ".env.example",
    ".env.sample",
]

SECRET_PATTERNS = [
    (re.compile(r"([A-Za-z0-9_]*(?:api[_-]?key|secret|password|token|bearer|auth|private[_-]?key)[A-Za-z0-9_]*)\s*[:=]\s*['\"]?([^'\"\s\r\n]{4,})['\"]?", re.IGNORECASE), r"\1=[REDACTED]"),
    (re.compile(r"(AKIA[0-9A-Z]{16})"), r"[REDACTED_AWS_KEY]"),
    (re.compile(r"(ghp_[A-Za-z0-9_]{36})"), r"[REDACTED_GH_TOKEN]"),
    (re.compile(r"(sk-[A-Za-z0-9]{32,})"), r"[REDACTED_KEY]"),
    (re.compile(r"(postgres(?:ql)?://[^:]+:)([^@]+)(@)", re.IGNORECASE), r"\1[REDACTED]\3"),
]


def redact_secrets(content: str) -> str:
    """Sanitize any credentials or tokens found in inspected config files."""
    cleaned = content
    for pattern, replacement in SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def parse_github_url(url: str) -> tuple[str, str]:
    """
    Extracts (owner, repo) from GitHub URLs or owner/repo shorthand.
    Validates characters to prevent path traversal or injection.
    """
    trimmed = url.strip()
    # Strip protocol and host if present
    match = re.search(r"github\.com[/:]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", trimmed, re.IGNORECASE)
    if match:
        owner, repo = match.group(1), match.group(2)
    else:
        # Check shorthand owner/repo
        parts = trimmed.split("/")
        if len(parts) == 2 and all(re.match(r"^[A-Za-z0-9_.-]+$", p) for p in parts):
            owner, repo = parts[0], parts[1]
        else:
            raise HTTPException(422, "Invalid GitHub repository URL or shorthand. Expected 'https://github.com/owner/repo' or 'owner/repo'.")

    # Strip .git suffix if present
    if repo.endswith(".git"):
        repo = repo[:-4]

    if not owner or not repo:
        raise HTTPException(422, "Invalid GitHub owner or repository name.")

    return owner, repo


def _get_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "MultiCloudCostOptimizer-RepositoryAdvisor/2.0",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def fetch_repository_metadata(client: httpx.AsyncClient, owner: str, repo: str) -> dict[str, Any]:
    url = f"https://api.github.com/repos/{owner}/{repo}"
    try:
        response = await client.get(url, headers=_get_headers(), timeout=DEFAULT_TIMEOUT)
    except httpx.RequestError as exc:
        raise HTTPException(504, f"Network timeout while connecting to GitHub: {exc}") from exc

    if response.status_code == 404:
        raise HTTPException(404, f"GitHub repository '{owner}/{repo}' not found. Please verify the URL and confirm the repository is public.")
    if response.status_code in (403, 429):
        msg = response.json().get("message", "GitHub API rate limit exceeded.")
        raise HTTPException(429, f"GitHub API limit reached: {msg}. Please try again later or configure GITHUB_TOKEN.")
    if response.status_code != 200:
        raise HTTPException(response.status_code, f"Failed to retrieve repository metadata: {response.text}")

    data = response.json()
    if data.get("private", False):
        raise HTTPException(400, "Repository is private. Only public repositories are supported in this version.")

    return {
        "name": data.get("name", repo),
        "full_name": data.get("full_name", f"{owner}/{repo}"),
        "owner": data.get("owner", {}).get("login", owner),
        "html_url": data.get("html_url", f"https://github.com/{owner}/{repo}"),
        "description": data.get("description") or "No description provided.",
        "default_branch": data.get("default_branch", "main"),
        "stars": data.get("stargazers_count", 0),
        "forks": data.get("forks_count", 0),
        "open_issues": data.get("open_issues_count", 0),
        "primary_language": data.get("language") or "Unknown",
        "license": (data.get("license") or {}).get("spdx_id") or "Not specified",
        "size_kb": data.get("size", 0),
        "updated_at": data.get("updated_at"),
    }


async def fetch_file_content(client: httpx.AsyncClient, owner: str, repo: str, branch: str, path: str) -> str | None:
    """Safely retrieves a configuration file's text, capped at MAX_FILE_SIZE."""
    # Attempt raw GitHub user content first for speed and minimal rate-limit overhead
    raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
    headers = {"User-Agent": "MultiCloudCostOptimizer-RepositoryAdvisor/2.0"}
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"token {token}"

    try:
        res = await client.get(raw_url, headers=headers, timeout=10.0)
        if res.status_code == 200:
            if len(res.content) > MAX_FILE_SIZE:
                return res.content[:MAX_FILE_SIZE].decode("utf-8", errors="ignore")
            return res.text
    except Exception:
        pass

    # Fallback to contents API
    api_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={branch}"
    try:
        res = await client.get(api_url, headers=_get_headers(), timeout=10.0)
        if res.status_code == 200:
            data = res.json()
            if data.get("encoding") == "base64" and data.get("content"):
                import base64
                decoded = base64.b64decode(data["content"])
                return decoded[:MAX_FILE_SIZE].decode("utf-8", errors="ignore")
    except Exception:
        pass

    return None


def inspect_package_json(content: str) -> dict[str, Any]:
    info: dict[str, Any] = {"frameworks": [], "databases": [], "libraries": [], "scripts": []}
    try:
        pkg = json.loads(content)
    except Exception:
        return info

    deps = dict(pkg.get("dependencies", {}))
    deps.update(pkg.get("devDependencies", {}))

    # Detect frameworks
    if "next" in deps:
        info["frameworks"].append("Next.js")
    if "react" in deps and "next" not in deps:
        info["frameworks"].append("React")
    if "nuxt" in deps:
        info["frameworks"].append("Nuxt")
    if "vue" in deps and "nuxt" not in deps:
        info["frameworks"].append("Vue.js")
    if "@angular/core" in deps:
        info["frameworks"].append("Angular")
    if "@sveltejs/kit" in deps or "svelte" in deps:
        info["frameworks"].append("Svelte")
    if "express" in deps:
        info["frameworks"].append("Express")
    if "fastify" in deps:
        info["frameworks"].append("Fastify")
    if "@nestjs/core" in deps:
        info["frameworks"].append("NestJS")
    if "@remix-run/react" in deps:
        info["frameworks"].append("Remix")
    if "astro" in deps:
        info["frameworks"].append("Astro")
    if "vite" in deps:
        info["libraries"].append("Vite")
    if "tailwindcss" in deps:
        info["libraries"].append("Tailwind CSS")

    # Detect databases
    if "prisma" in deps or "@prisma/client" in deps:
        info["databases"].append("Prisma ORM")
    if "mongoose" in deps or "mongodb" in deps:
        info["databases"].append("MongoDB")
    if "pg" in deps or "postgres" in deps:
        info["databases"].append("PostgreSQL")
    if "mysql2" in deps or "mysql" in deps:
        info["databases"].append("MySQL")
    if "redis" in deps or "ioredis" in deps:
        info["databases"].append("Redis")
    if "@supabase/supabase-js" in deps:
        info["databases"].append("Supabase")

    # Scripts
    scripts = pkg.get("scripts", {})
    if "build" in scripts:
        info["scripts"].append("build")
    if "start" in scripts:
        info["scripts"].append("start")

    return info


def inspect_python_dependencies(content: str) -> dict[str, Any]:
    info: dict[str, Any] = {"frameworks": [], "databases": [], "libraries": []}
    lowered = content.lower()

    # Frameworks
    if "fastapi" in lowered:
        info["frameworks"].append("FastAPI")
    if "django" in lowered:
        info["frameworks"].append("Django")
    if "flask" in lowered:
        info["frameworks"].append("Flask")
    if "streamlit" in lowered:
        info["frameworks"].append("Streamlit")
    if "tornado" in lowered:
        info["frameworks"].append("Tornado")
    if "starlette" in lowered and "fastapi" not in lowered:
        info["frameworks"].append("Starlette")

    # Databases & Queues
    if "psycopg" in lowered or "asyncpg" in lowered:
        info["databases"].append("PostgreSQL")
    if "sqlalchemy" in lowered:
        info["databases"].append("SQLAlchemy ORM")
    if "pymongo" in lowered or "motor" in lowered:
        info["databases"].append("MongoDB")
    if "redis" in lowered:
        info["databases"].append("Redis")
    if "celery" in lowered:
        info["libraries"].append("Celery Task Queue")
    if "pydantic" in lowered:
        info["libraries"].append("Pydantic")

    return info


def inspect_dockerfile(content: str) -> dict[str, Any]:
    info: dict[str, Any] = {"base_image": None, "ports": []}
    lines = content.splitlines()
    for line in lines:
        stripped = line.strip()
        if stripped.upper().startswith("FROM "):
            info["base_image"] = stripped.split()[1]
        elif stripped.upper().startswith("EXPOSE "):
            parts = stripped.split()[1:]
            for p in parts:
                info["ports"].append(p)
    return info


def inspect_docker_compose(content: str) -> dict[str, Any]:
    info: dict[str, Any] = {"services": [], "databases": []}
    lowered = content.lower()
    if "postgres" in lowered:
        info["databases"].append("PostgreSQL")
    if "mysql" in lowered or "mariadb" in lowered:
        info["databases"].append("MySQL")
    if "mongo" in lowered:
        info["databases"].append("MongoDB")
    if "redis" in lowered:
        info["databases"].append("Redis")
    if "rabbitmq" in lowered:
        info["databases"].append("RabbitMQ")
    return info


def classify_architecture(
    metadata: dict[str, Any],
    manifests: dict[str, Any],
    detected_frameworks: list[str],
    detected_databases: list[str],
    has_docker: bool,
) -> dict[str, Any]:
    """
    Classifies project architecture into standard patterns:
    - fullstack_ssr (Next.js, Nuxt, Remix)
    - static_frontend (React SPA, Vue, Vite, Static HTML)
    - api_backend (FastAPI, Django, Express, Flask, Spring Boot)
    - containerized_microservice (Docker compose multi-container)
    - fullstack_multi_tier (Separate frontend and backend or API + DB)
    """
    fw_lower = [f.lower() for f in detected_frameworks]

    is_ssr = any(f in fw_lower for f in ("next.js", "nuxt", "remix", "sveltekit", "astro"))
    has_frontend = is_ssr or any(f in fw_lower for f in ("react", "vue.js", "angular", "svelte", "html"))
    has_backend = any(f in fw_lower for f in ("fastapi", "django", "flask", "express", "nestjs", "spring boot", "gin", "fiber"))

    if is_ssr:
        archetype = "fullstack_ssr"
        label = "Full-Stack SSR Application"
        description = "Modern server-rendered web application with integrated frontend and server routes."
    elif has_frontend and has_backend:
        archetype = "fullstack_multi_tier"
        label = "Multi-Tier Web Application"
        description = "Client web frontend paired with a standalone backend API and database."
    elif has_backend:
        archetype = "api_backend"
        label = "Backend Web API / Microservice"
        description = "Standalone backend application providing REST/GraphQL endpoints and data processing."
    elif has_frontend:
        archetype = "static_frontend"
        label = "Static Frontend / Single Page App (SPA)"
        description = "Client-rendered web application suitable for global edge CDN distribution."
    elif has_docker:
        archetype = "containerized_service"
        label = "Containerized Service"
        description = "Application packaged with Docker for standardized container runtime deployment."
    else:
        archetype = "general_application"
        label = "Software Application"
        description = f"Standard {metadata.get('primary_language', 'software')} application codebase."

    return {
        "archetype": archetype,
        "label": label,
        "description": description,
        "has_frontend": has_frontend,
        "has_backend": has_backend,
        "has_database": len(detected_databases) > 0,
        "is_containerized": has_docker,
    }


async def analyze_repository(repo_url: str) -> dict[str, Any]:
    """
    Primary entrypoint for repository analysis.
    Safely retrieves repository metadata and scans configuration files.
    """
    owner, repo = parse_github_url(repo_url)

    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        metadata = await fetch_repository_metadata(client, owner, repo)
        branch = metadata["default_branch"]

        inspected_files = []
        frameworks: set[str] = set()
        databases: set[str] = set()
        libraries: set[str] = set()
        exposed_ports: set[str] = set()
        has_docker = False
        docker_info: dict[str, Any] = {}

        # Scan configuration files
        for path in CONFIG_CANDIDATES:
            content = await fetch_file_content(client, owner, repo, branch, path)
            if content is not None:
                inspected_files.append(path)
                redacted = redact_secrets(content)

                if path == "package.json":
                    res = inspect_package_json(redacted)
                    frameworks.update(res["frameworks"])
                    databases.update(res["databases"])
                    libraries.update(res["libraries"])

                elif path in ("requirements.txt", "pyproject.toml", "Pipfile"):
                    res = inspect_python_dependencies(redacted)
                    frameworks.update(res["frameworks"])
                    databases.update(res["databases"])
                    libraries.update(res["libraries"])

                elif path == "Dockerfile":
                    has_docker = True
                    d_res = inspect_dockerfile(redacted)
                    docker_info = d_res
                    exposed_ports.update(d_res.get("ports", []))

                elif path in ("docker-compose.yml", "docker-compose.yaml"):
                    has_docker = True
                    dc_res = inspect_docker_compose(redacted)
                    databases.update(dc_res.get("databases", []))

                elif path == "go.mod":
                    frameworks.add("Go")
                    if "gin-gonic" in content:
                        frameworks.add("Gin")
                    if "gofiber" in content:
                        frameworks.add("Fiber")

                elif path == "pom.xml" or path == "build.gradle":
                    frameworks.add("Java")
                    if "spring-boot" in content:
                        frameworks.add("Spring Boot")

                elif path == "Cargo.toml":
                    frameworks.add("Rust")
                    if "actix" in content:
                        frameworks.add("Actix")
                    if "axum" in content:
                        frameworks.add("Axum")

        # Fallback primary language if no frameworks detected
        if not frameworks and metadata.get("primary_language") and metadata["primary_language"] != "Unknown":
            frameworks.add(metadata["primary_language"])

        classification = classify_architecture(
            metadata=metadata,
            manifests={"inspected": inspected_files},
            detected_frameworks=sorted(frameworks),
            detected_databases=sorted(databases),
            has_docker=has_docker,
        )

        return {
            "repository": metadata,
            "inspected_files": inspected_files,
            "detected_technologies": {
                "languages": [metadata["primary_language"]] if metadata["primary_language"] != "Unknown" else [],
                "frameworks": sorted(frameworks),
                "databases": sorted(databases),
                "libraries": sorted(libraries),
                "containerization": {
                    "is_dockerized": has_docker,
                    "ports": sorted(exposed_ports),
                    "base_image": docker_info.get("base_image"),
                },
            },
            "classification": classification,
        }
