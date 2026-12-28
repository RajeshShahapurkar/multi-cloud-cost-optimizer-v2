from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class RenderProviderAdapter(BaseProviderAdapter):
    """
    Render Provider Adapter.
    Public documentation & pricing source:
    Render Public Pricing Documentation (https://render.com/pricing)
    """

    def __init__(self):
        super().__init__(
            provider_id="render",
            provider_name="Render",
            pricing_source="Render Pricing Documentation (render.com/pricing)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"python", "node.js", "go", "ruby", "rust", "elixir", "docker"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        has_docker = bool(workload_profile.get("is_containerized", False))
        has_backend = bool(workload_profile.get("has_backend", False))
        has_frontend = bool(workload_profile.get("has_frontend", False))
        databases = [str(d).lower() for d in workload_profile.get("databases", [])]

        if has_backend or has_docker:
            matched_services.append({
                "category": "PaaS Web Service",
                "service_name": "Render Web Service",
                "tier": "Starter (0.5 vCPU, 512 MB RAM) / Standard (1 vCPU, 2 GB RAM)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 7.00,
                "compatibility_reason": "Fully managed web service with automated GitHub CD, zero SSL configuration, and health checks.",
            })
            evidence.append("Render supports direct Git push deployments or Dockerfiles with continuous deployment.")
        elif has_frontend:
            matched_services.append({
                "category": "Static Site",
                "service_name": "Render Static Site",
                "tier": "Free (100 GB bandwidth/month)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Global Fastly CDN backed static hosting with automatic pull request previews.",
            })
            evidence.append("Free unlimited static sites with custom domain support and automated SSL.")

        # Database
        if any("postgres" in d or "prisma" in d or "sql" in d for d in databases):
            matched_services.append({
                "category": "Managed Database",
                "service_name": "Render Managed PostgreSQL",
                "tier": "Basic (1 GB RAM, 10 GB disk)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 7.00,
                "compatibility_reason": "Managed PostgreSQL with automated daily backups and zero-config internal networking.",
            })
            evidence.append("Render provides zero-config private networking between web services and databases.")
        elif any("redis" in d for d in databases):
            matched_services.append({
                "category": "In-Memory Cache",
                "service_name": "Render Redis",
                "tier": "Starter (25 MB memory free; $7/mo for 256 MB)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Fully managed in-memory Redis instance with persistence.",
            })

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=88.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
