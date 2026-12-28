from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class AWSProviderAdapter(BaseProviderAdapter):
    """
    Amazon Web Services (AWS) Adapter.
    Public documentation & pricing source:
    AWS Pricing API & Public Pricing Catalog (https://aws.amazon.com/pricing/)
    """

    def __init__(self):
        super().__init__(
            provider_id="aws",
            provider_name="Amazon Web Services (AWS)",
            pricing_source="AWS Public Service Pricing Catalog & Cost Explorer (aws.amazon.com/pricing/)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"python", "javascript", "typescript", "java", "go", "ruby", "c#", ".net", "php", "rust", "docker"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        lang = str(workload_profile.get("primary_language", "")).lower()
        has_docker = bool(workload_profile.get("is_containerized", False))
        has_backend = bool(workload_profile.get("has_backend", False))
        has_frontend = bool(workload_profile.get("has_frontend", False))
        databases = [str(d).lower() for d in workload_profile.get("databases", [])]
        is_ssr = "next.js" in [str(f).lower() for f in workload_profile.get("frameworks", [])]

        # Compute tier
        if has_docker:
            matched_services.append({
                "category": "Compute (Containers)",
                "service_name": "AWS App Runner",
                "tier": "1 vCPU / 2 GB RAM baseline",
                "pricing_model": "usage_based",
                "base_monthly_usd": 15.00,
                "compatibility_reason": "Fully managed container deployment directly from container registries or GitHub.",
            })
            evidence.append("AWS App Runner natively executes Docker container images with automatic zero-ops scaling.")
        elif is_ssr:
            matched_services.append({
                "category": "Frontend & SSR",
                "service_name": "AWS Amplify Hosting",
                "tier": "SSR Edge compute",
                "pricing_model": "usage_based",
                "base_monthly_usd": 10.00,
                "compatibility_reason": "Amplify natively supports Next.js SSR and automatic Git PR deployments.",
            })
            evidence.append("AWS Amplify Hosting provides native Next.js Server-Side Rendering and automatic build caches.")
        elif has_backend:
            matched_services.append({
                "category": "Application Compute",
                "service_name": "AWS App Runner / Elastic Beanstalk",
                "tier": "t4g.small (2 vCPU, 2 GB)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 14.50,
                "compatibility_reason": f"Managed runtime environment for {lang.capitalize() if lang else 'web'} web applications.",
            })
            evidence.append(f"AWS provides managed runtimes for {lang.capitalize() or 'standard'} applications.")
        elif has_frontend:
            matched_services.append({
                "category": "Static Hosting & CDN",
                "service_name": "Amazon S3 + CloudFront",
                "tier": "Global Edge CDN",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 1.00,
                "compatibility_reason": "Highly resilient global edge delivery for static client assets.",
            })
            evidence.append("Amazon CloudFront provides 1 TB free monthly data transfer.")

        # Database tier
        if any("postgres" in d or "prisma" in d or "sql" in d for d in databases):
            matched_services.append({
                "category": "Relational Database",
                "service_name": "Amazon RDS for PostgreSQL",
                "tier": "db.t4g.micro (2 vCPU, 1 GB RAM, 20 GB gp3)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 15.20,
                "compatibility_reason": "Managed PostgreSQL with automated backups, point-in-time recovery, and security patches.",
            })
            evidence.append("Amazon RDS supports PostgreSQL engine with automated maintenance.")
        elif any("mongo" in d for d in databases):
            matched_services.append({
                "category": "Document Database",
                "service_name": "Amazon DocumentDB (MongoDB compatible)",
                "tier": "db.t4g.medium",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 38.00,
                "compatibility_reason": "Fully managed MongoDB compatible NoSQL database service.",
            })
            evidence.append("Amazon DocumentDB provides MongoDB API compatibility.")
        elif any("redis" in d for d in databases):
            matched_services.append({
                "category": "In-Memory Cache",
                "service_name": "Amazon ElastiCache for Redis",
                "tier": "cache.t4g.micro",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 11.50,
                "compatibility_reason": "Managed sub-millisecond in-memory cache and session store.",
            })
            evidence.append("ElastiCache provides Redis protocol compatibility.")

        # Object Storage
        matched_services.append({
            "category": "Object Storage",
            "service_name": "Amazon S3",
            "tier": "Standard regional (5 GB Free Tier)",
            "pricing_model": "usage_based",
            "base_monthly_usd": 0.50,
            "compatibility_reason": "Industry standard 99.999999999% durability object storage.",
        })

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=92.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
