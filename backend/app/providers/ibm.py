from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class IBMProviderAdapter(BaseProviderAdapter):
    """
    IBM Cloud Provider Adapter.
    Public documentation & pricing source:
    IBM Cloud Global Catalog & Cost Estimator (https://cloud.ibm.com/catalog)
    """

    def __init__(self):
        super().__init__(
            provider_id="ibm",
            provider_name="IBM Cloud",
            pricing_source="IBM Cloud Global Catalog & Cost Estimator (cloud.ibm.com/catalog)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"python", "node.js", "java", "go", "docker"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        has_docker = bool(workload_profile.get("is_containerized", False))
        has_backend = bool(workload_profile.get("has_backend", False))
        databases = [str(d).lower() for d in workload_profile.get("databases", [])]

        if has_docker or has_backend:
            matched_services.append({
                "category": "Serverless Container Runtime",
                "service_name": "IBM Cloud Code Engine",
                "tier": "Pay-per-use (100k vCPU-seconds free/month)",
                "pricing_model": "usage_based",
                "base_monthly_usd": 10.00,
                "compatibility_reason": "Run any source code or container image as a scalable web app, batch job, or function.",
            })
            evidence.append("IBM Cloud Code Engine handles source-to-container builds and scales down to zero when idle.")
        else:
            matched_services.append({
                "category": "Virtual Server",
                "service_name": "IBM Cloud VPC Virtual Servers",
                "tier": "cx2-2x4 (2 vCPU, 4 GB RAM)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 28.00,
                "compatibility_reason": "Dedicated compute with high-speed virtual private cloud isolation.",
            })

        # Database
        if any("postgres" in d or "prisma" in d or "sql" in d for d in databases):
            matched_services.append({
                "category": "Relational Database",
                "service_name": "IBM Cloud Databases for PostgreSQL",
                "tier": "Standard deployment (1 vCPU, 2 GB RAM, 20 GB disk)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 24.50,
                "compatibility_reason": "Enterprise-grade managed PostgreSQL with independent CPU/RAM scaling.",
            })
            evidence.append("IBM Cloud Databases features native multi-zone replication and encrypted backups.")

        # Storage
        matched_services.append({
            "category": "Object Storage",
            "service_name": "IBM Cloud Object Storage",
            "tier": "Smart Tier (25 GB free tier)",
            "pricing_model": "free_tier_available",
            "base_monthly_usd": 0.00,
            "compatibility_reason": "S3-compatible API with built-in geo-dispersed data durability.",
        })

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=79.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
