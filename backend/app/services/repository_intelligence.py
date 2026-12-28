from __future__ import annotations

import json
import logging
import os
import re
from typing import Any
import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# Security: Regex patterns to scrub before any text is evaluated or sent externally
# Specific credential formats take precedence over generic key=value pairs
SECRET_PATTERNS = [
    (re.compile(r"(AKIA[0-9A-Z]{16})"), r"[REDACTED_AWS_KEY]"),
    (re.compile(r"(ghp_[A-Za-z0-9_]{20,})"), r"[REDACTED_GH_TOKEN]"),
    (re.compile(r"(sk-[A-Za-z0-9_\-]{20,})"), r"[REDACTED_KEY]"),
    (re.compile(r"(postgres(?:ql)?://[^:]+:)([^@]+)(@)", re.IGNORECASE), r"\1[REDACTED]\3"),
    (re.compile(r"(mongodb(?:\+srv)?://[^:]+:)([^@]+)(@)", re.IGNORECASE), r"\1[REDACTED]\3"),
    (re.compile(r"([A-Za-z0-9_]*(?:api[_-]?key|secret|password|token|bearer|auth|private[_-]?key)[A-Za-z0-9_]*)\s*[:=]\s*['\"]?(?!\[REDACTED)([^'\"\s\r\n]{4,})['\"]?", re.IGNORECASE), r"\1=[REDACTED]"),
]


def redact_secrets_deeply(text: str) -> str:
    """Sanitizes credentials, secrets, tokens, and connection strings from repository data."""
    cleaned = text
    for pattern, replacement in SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


class ComponentRelationship(BaseModel):
    source_component: str = Field(..., description="Originating application component (e.g., 'Next.js Frontend')")
    target_component: str = Field(..., description="Target service or dependency (e.g., 'PostgreSQL Database')")
    interaction_type: str = Field(..., description="'synchronous_http' | 'database_query' | 'queue_publish' | 'cache_lookup'")
    description: str = Field(..., description="Architectural interaction description")


class InferredInfrastructureRequirement(BaseModel):
    resource_category: str = Field(..., description="'compute' | 'database' | 'cache' | 'storage' | 'queue' | 'network'")
    requirement_summary: str = Field(..., description="Summary of the infrastructure requirement")
    confidence: str = Field(..., description="'high' | 'medium' | 'inferred'")
    evidence: str = Field(..., description="Specific detected files or dependencies that justify this requirement")


class AIArchitecturalInsights(BaseModel):
    """Structured Pydantic model for AI-powered repository architecture evaluation."""
    architectural_pattern: str = Field(..., description="High-level architectural pattern classification")
    architectural_summary: str = Field(..., description="Executive technical summary of the project architecture")
    component_relationships: list[ComponentRelationship] = Field(default_factory=list)
    infrastructure_requirements: list[InferredInfrastructureRequirement] = Field(default_factory=list)
    deployment_considerations: list[str] = Field(default_factory=list)
    technical_tradeoffs: list[str] = Field(default_factory=list)
    missing_or_unknown_aspects: list[str] = Field(default_factory=list)
    ai_provider_used: str = Field(default="offline_heuristic_engine")
    is_fallback: bool = Field(default=False)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()


class RepositoryIntelligenceEngine:
    """
    Intelligent AI layer for repository understanding.
    Supports Google Gemini API, OpenAI API, and an offline grounded heuristic engine.
    Guarantees:
    - Never leaks repository secrets or credentials.
    - Never fabricates nonexistent cloud specs.
    - Gracefully falls back to deterministic heuristic intelligence if API keys are absent or fail.
    """

    def __init__(self):
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()

    async def analyze_repository_intelligence(
        self,
        repo_metadata: dict[str, Any],
        manifests: dict[str, Any],
        classification: dict[str, Any],
        detected_technologies: dict[str, Any],
    ) -> AIArchitecturalInsights:
        """
        Executes AI analysis with automatic fallback to offline heuristic intelligence.
        """
        # 1. Sanitize all incoming manifest texts
        sanitized_manifests = {
            k: redact_secrets_deeply(str(v)) for k, v in manifests.items()
        }

        # 2. Try configured external AI provider if credentials exist
        if self.gemini_api_key:
            try:
                insights = await self._query_gemini(
                    repo_metadata, sanitized_manifests, classification, detected_technologies
                )
                if insights:
                    return insights
            except Exception as exc:
                logger.warning("Gemini AI analysis failed, switching to fallback engine: %s", exc)

        if self.openai_api_key:
            try:
                insights = await self._query_openai(
                    repo_metadata, sanitized_manifests, classification, detected_technologies
                )
                if insights:
                    return insights
            except Exception as exc:
                logger.warning("OpenAI analysis failed, switching to fallback engine: %s", exc)

        # 3. Grounded Offline Heuristic Intelligence Engine
        return self._generate_grounded_heuristic_insights(
            repo_metadata, sanitized_manifests, classification, detected_technologies
        )

    async def _query_gemini(
        self,
        meta: dict[str, Any],
        manifests: dict[str, Any],
        classification: dict[str, Any],
        tech: dict[str, Any],
    ) -> AIArchitecturalInsights | None:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.gemini_api_key}"
        prompt = self._build_prompt(meta, manifests, classification, tech)

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }

        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                logger.warning("Gemini API returned status %s: %s", resp.status_code, resp.text)
                return None

            data = resp.json()
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed_json = json.loads(raw_text)
            parsed_json["ai_provider_used"] = "gemini-1.5-flash"
            parsed_json["is_fallback"] = False
            return AIArchitecturalInsights.model_validate(parsed_json)

    async def _query_openai(
        self,
        meta: dict[str, Any],
        manifests: dict[str, Any],
        classification: dict[str, Any],
        tech: dict[str, Any],
    ) -> AIArchitecturalInsights | None:
        url = "https://api.openai.com/v1/chat/completions"
        prompt = self._build_prompt(meta, manifests, classification, tech)

        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are an expert cloud software architect. Output only valid JSON conforming strictly to the requested schema."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }

        headers = {"Authorization": f"Bearer {self.openai_api_key}"}

        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                logger.warning("OpenAI API returned status %s: %s", resp.status_code, resp.text)
                return None

            data = resp.json()
            raw_text = data["choices"][0]["message"]["content"]
            parsed_json = json.loads(raw_text)
            parsed_json["ai_provider_used"] = "gpt-4o-mini"
            parsed_json["is_fallback"] = False
            return AIArchitecturalInsights.model_validate(parsed_json)

    def _build_prompt(
        self,
        meta: dict[str, Any],
        manifests: dict[str, Any],
        classification: dict[str, Any],
        tech: dict[str, Any],
    ) -> str:
        return f"""
Analyze this software repository's architecture and produce a structured deployment profile.
Do NOT invent nonexistent requirements. Ground your conclusions in the evidence provided.

Repository: {meta.get('full_name')}
Description: {meta.get('description')}
Primary Language: {meta.get('primary_language')}
Archetype: {classification.get('archetype')} ({classification.get('label')})
Detected Frameworks: {tech.get('frameworks')}
Detected Databases: {tech.get('databases')}
Containerized: {tech.get('containerization', {}).get('is_dockerized')}

Available Manifest Excerpts:
{json.dumps({k: v[:600] for k, v in manifests.items()}, indent=2)}

Return a JSON object conforming strictly to this structure:
{{
  "architectural_pattern": "string",
  "architectural_summary": "string (2-3 sentences)",
  "component_relationships": [
    {{"source_component": "string", "target_component": "string", "interaction_type": "string", "description": "string"}}
  ],
  "infrastructure_requirements": [
    {{"resource_category": "compute|database|cache|storage|queue|network", "requirement_summary": "string", "confidence": "high|medium|inferred", "evidence": "string"}}
  ],
  "deployment_considerations": ["string"],
  "technical_tradeoffs": ["string"],
  "missing_or_unknown_aspects": ["string"]
}}
"""

    def _generate_grounded_heuristic_insights(
        self,
        meta: dict[str, Any],
        manifests: dict[str, Any],
        classification: dict[str, Any],
        tech: dict[str, Any],
    ) -> AIArchitecturalInsights:
        """
        Deterministic, grounded intelligence engine providing deep architectural insights
        when external AI APIs are unconfigured or unavailable.
        """
        archetype = classification.get("archetype", "general_application")
        frameworks = tech.get("frameworks", [])
        databases = tech.get("databases", [])
        is_docker = tech.get("containerization", {}).get("is_dockerized", False)
        lang = meta.get("primary_language", "Software")

        relationships: list[ComponentRelationship] = []
        requirements: list[InferredInfrastructureRequirement] = []
        considerations: list[str] = []
        tradeoffs: list[str] = []
        missing_aspects: list[str] = []

        # 1. Analyze Component Relationships
        has_fe = classification.get("has_frontend", False)
        has_be = classification.get("has_backend", False)
        has_db = len(databases) > 0

        if has_fe and has_be:
            relationships.append(
                ComponentRelationship(
                    source_component=f"Web Frontend ({', '.join(frameworks) if frameworks else 'Client App'})",
                    target_component=f"Backend API ({lang})",
                    interaction_type="synchronous_http",
                    description="Client UI issues REST or GraphQL API requests to backend endpoints.",
                )
            )

        if has_be and has_db:
            relationships.append(
                ComponentRelationship(
                    source_component=f"Backend Service ({lang})",
                    target_component=f"Database ({', '.join(databases)})",
                    interaction_type="database_query",
                    description=f"Backend establishes pooled connection queries to manage application state in {', '.join(databases)}.",
                )
            )

        if any("redis" in str(d).lower() for d in databases):
            relationships.append(
                ComponentRelationship(
                    source_component=f"Application Core ({lang})",
                    target_component="Redis In-Memory Store",
                    interaction_type="cache_lookup",
                    description="Utilized for low-latency session caching, rate limiting, or pub/sub queuing.",
                )
            )

        # 2. Infrastructure Requirements
        if is_docker:
            requirements.append(
                InferredInfrastructureRequirement(
                    resource_category="compute",
                    requirement_summary="OCI/Docker container runtime supporting Linux AMD64 or ARM64",
                    confidence="high",
                    evidence="Dockerfile / docker-compose manifest detected in repository",
                )
            )
        else:
            requirements.append(
                InferredInfrastructureRequirement(
                    resource_category="compute",
                    requirement_summary=f"Managed {lang} application runtime with automated process supervision",
                    confidence="high",
                    evidence=f"Primary language {lang} detected in source files",
                )
            )

        if has_db:
            requirements.append(
                InferredInfrastructureRequirement(
                    resource_category="database",
                    requirement_summary=f"Managed persistent {', '.join(databases)} instance with daily automated backups",
                    confidence="high",
                    evidence=f"Database dependencies identified: {', '.join(databases)}",
                )
            )

        requirements.append(
            InferredInfrastructureRequirement(
                resource_category="network",
                requirement_summary="TLS/SSL termination with automated certificate renewal and DDoS mitigation",
                confidence="high",
                evidence="Standard production HTTPS requirement for web applications",
            )
        )

        # 3. Deployment Considerations & Trade-Offs
        if archetype == "fullstack_ssr":
            pattern = "Full-Stack Server-Side Rendered (SSR) Architecture"
            summary = f"Modern full-stack web application built with {', '.join(frameworks) or 'SSR framework'}, coupling client rendering with server-side API execution."
            considerations.append("Serverless edge runtimes provide instant scale and zero idle costs for dynamic routes.")
            considerations.append("Cold starts on complex serverless routes can introduce 150-300ms latency without connection pooling.")
            tradeoffs.append("Edge hosting reduces server maintenance to zero, but database connections must use connection poolers (e.g., PgBouncer / Prisma Accelerate).")
        elif archetype == "containerized_service":
            pattern = "Containerized Microservice Architecture"
            summary = f"Modular {lang} application containerized with Docker, standardizing packaging across development and multi-cloud production runtimes."
            considerations.append("Containerized execution enables effortless portability across AWS App Runner, GCP Cloud Run, Azure Container Apps, or Kubernetes.")
            tradeoffs.append("Provides complete environment control and vendor independence at the cost of managing container base image security patches.")
        elif archetype == "api_backend":
            pattern = "Decoupled Web API Backend Service"
            summary = f"Dedicated {lang} RESTful API backend handling data persistence, business logic, and client authentication."
            considerations.append("Stateless container execution allows horizontal autoscaling behind a cloud application load balancer.")
            tradeoffs.append("Running on managed serverless containers eliminates idle compute fees, while fixed VMs provide predictable flat monthly costs for sustained high-volume traffic.")
        elif archetype == "static_frontend":
            pattern = "Static Single-Page Application (SPA)"
            summary = f"Client-rendered web application with static build assets optimized for global edge CDN distribution."
            considerations.append("Zero compute servers required; can be hosted at near-zero cost on Cloudflare Pages, Vercel, or Render.")
            tradeoffs.append("High performance and low hosting cost, but SEO and social media previews require client-side hydration or pre-rendering.")
        else:
            pattern = f"Multi-Tier {lang} Application"
            summary = f"Standard {lang} software project designed for modular fullstack or enterprise deployment."
            considerations.append("Straightforward cloud VM or container deployment with standard HTTP reverse proxy.")
            tradeoffs.append("Monolithic structure simplifies continuous delivery initially, but independent component scaling is limited compared to microservices.")

        missing_aspects.append("Production traffic volume (monthly visitors/requests) cannot be inferred from source code alone.")
        missing_aspects.append("Database storage growth trajectory requires user operational estimates.")

        return AIArchitecturalInsights(
            architectural_pattern=pattern,
            architectural_summary=summary,
            component_relationships=relationships,
            infrastructure_requirements=requirements,
            deployment_considerations=considerations,
            technical_tradeoffs=tradeoffs,
            missing_or_unknown_aspects=missing_aspects,
            ai_provider_used="offline_heuristic_engine",
            is_fallback=True,
        )


# Global singleton instance
repository_intelligence_engine = RepositoryIntelligenceEngine()
