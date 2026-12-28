from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class DigitalOceanProviderAdapter(BaseProviderAdapter):
    """
    DigitalOcean Provider Adapter.
    Public documentation & pricing source:
    DigitalOcean Public Pricing Documentation (https://www.digitalocean.com/pricing)
    """

    def __init__(self):
        super().__init__(
            provider_id="digitalocean",
            provider_name="DigitalOcean",
            pricing_source="DigitalOcean Public Pricing Documentation (digitalocean.com/pricing)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"python", "node.js", "go", "php", "ruby", "docker"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        has_docker = bool(workload_profile.get("is_containerized", False))
        has_backend = bool(workload_profile.get("has_backend", False))
        has_frontend = bool(workload_profile.get("has_frontend", False))
        databases = [str(d).lower() for d in workload_profile.get("databases", [])]

        if has_docker or has_backend:
            matched_services.append({
                "category": "PaaS Application Compute",
                "service_name": "DigitalOcean App Platform",
                "tier": "Basic (1 vCPU, 512 MB to 1 GB RAM)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 5.00,
                "compatibility_reason": "Zero-friction deployment directly from GitHub with automatic buildpacks or Dockerfiles.",
            })
            evidence.append("App Platform automatically builds and provisions containers from your GitHub repo.")
        elif has_frontend:
            matched_services.append({
                "category": "Static Sites",
                "service_name": "DigitalOcean App Platform (Static)",
                "tier": "Starter tier (3 free static sites)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Free static site hosting with global CDN and automatic HTTPS.",
            })
            evidence.append("Includes 3 free static sites with continuous deployment.")

        # Database
        if any("postgres" in d or "prisma" in d or "sql" in d for d in databases):
            matched_services.append({
                "category": "Managed Database",
                "service_name": "DigitalOcean Managed PostgreSQL",
                "tier": "Basic (1 vCPU, 1 GB RAM, 10 GB disk)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 15.00,
                "compatibility_reason": "Fully managed PostgreSQL with automated daily backups and free connection pooling.",
            })
            evidence.append("Includes built-in PgBouncer connection pooling for high-concurrency Node/Python workloads.")
        elif any("redis" in d for d in databases):
            matched_services.append({
                "category": "In-Memory Cache",
                "service_name": "DigitalOcean Managed Redis",
                "tier": "1 vCPU, 1 GB RAM",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 15.00,
                "compatibility_reason": "Managed Redis key-value cache and pub/sub message broker.",
            })

        # Object Storage
        matched_services.append({
            "category": "Object Storage",
            "service_name": "DigitalOcean Spaces",
            "tier": "Standard (250 GB storage, 1 TB outbound transfer included)",
            "pricing_model": "fixed_monthly",
            "base_monthly_usd": 5.00,
            "compatibility_reason": "S3-compatible object storage with integrated global CDN.",
        })

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=87.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
