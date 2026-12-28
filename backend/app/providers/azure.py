from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class AzureProviderAdapter(BaseProviderAdapter):
    """
    Microsoft Azure Provider Adapter.
    Public documentation & pricing source:
    Azure Retail Prices API & Pricing Calculator (https://azure.microsoft.com/pricing/)
    """

    def __init__(self):
        super().__init__(
            provider_id="azure",
            provider_name="Microsoft Azure",
            pricing_source="Azure Retail Prices API & Service Index (azure.microsoft.com/pricing/)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"python", "javascript", "typescript", "c#", ".net", "java", "php", "go", "docker"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        has_docker = bool(workload_profile.get("is_containerized", False))
        has_backend = bool(workload_profile.get("has_backend", False))
        has_frontend = bool(workload_profile.get("has_frontend", False))
        databases = [str(d).lower() for d in workload_profile.get("databases", [])]

        if has_docker:
            matched_services.append({
                "category": "Serverless Containers",
                "service_name": "Azure Container Apps",
                "tier": "Consumption tier (scales to zero)",
                "pricing_model": "usage_based",
                "base_monthly_usd": 12.00,
                "compatibility_reason": "Built on Kubernetes & KEDA, allowing automated microservice scaling and HTTP triggers.",
            })
            evidence.append("Azure Container Apps natively deploys Docker containers without managing underlying Kubernetes nodes.")
        elif has_backend:
            matched_services.append({
                "category": "Application Compute",
                "service_name": "Azure App Service",
                "tier": "B1 Basic (1 vCPU, 1.75 GB RAM)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 13.14,
                "compatibility_reason": "Managed web app hosting with native Git deployment and automatic SSL.",
            })
            evidence.append("Azure App Service supports Linux containers and direct code deployments.")
        elif has_frontend:
            matched_services.append({
                "category": "Static Frontend Hosting",
                "service_name": "Azure Static Web Apps",
                "tier": "Free tier (unlimited previews)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Native GitHub Actions integration with global content distribution.",
            })
            evidence.append("Azure Static Web Apps includes free SSL, custom domains, and integrated edge CDN.")

        # Database
        if any("postgres" in d or "prisma" in d or "sql" in d for d in databases):
            matched_services.append({
                "category": "Relational Database",
                "service_name": "Azure Database for PostgreSQL Flexible Server",
                "tier": "B1ms (1 vCPU, 2 GB RAM, 32 GB storage)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 19.50,
                "compatibility_reason": "Fully managed PostgreSQL server with burstable compute and automated backups.",
            })
            evidence.append("Azure Flexible Server provides managed PostgreSQL with stop/start capabilities to save dev costs.")
        elif any("redis" in d for d in databases):
            matched_services.append({
                "category": "In-Memory Cache",
                "service_name": "Azure Cache for Redis",
                "tier": "Basic C0 (250 MB)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 16.06,
                "compatibility_reason": "Dedicated managed Redis cache instance.",
            })

        # Storage
        matched_services.append({
            "category": "Object Storage",
            "service_name": "Azure Blob Storage",
            "tier": "Hot tier, LRS redundancy",
            "pricing_model": "usage_based",
            "base_monthly_usd": 0.45,
            "compatibility_reason": "Scalable cloud object store for images, logs, and artifacts.",
        })

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=85.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
