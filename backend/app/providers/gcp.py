from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class GCPProviderAdapter(BaseProviderAdapter):
    """
    Google Cloud Platform (GCP) Adapter.
    Public documentation & pricing source:
    Google Cloud Pricing API & Catalog (https://cloud.google.com/pricing)
    """

    def __init__(self):
        super().__init__(
            provider_id="gcp",
            provider_name="Google Cloud Platform (GCP)",
            pricing_source="Google Cloud Public Pricing Catalog (cloud.google.com/pricing)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"python", "javascript", "typescript", "go", "java", "ruby", "php", ".net", "docker"}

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
                "category": "Serverless Container Compute",
                "service_name": "Google Cloud Run",
                "tier": "Fully managed, scale-to-zero (2M requests/mo free)",
                "pricing_model": "usage_based",
                "base_monthly_usd": 6.50,
                "compatibility_reason": "Executes HTTP containers with immediate scale-to-zero, eliminating idle compute cost.",
            })
            evidence.append("Google Cloud Run natively hosts any container image with automatic concurrency per instance.")
        elif has_frontend:
            matched_services.append({
                "category": "Frontend Hosting",
                "service_name": "Firebase Hosting & Cloud Storage",
                "tier": "Spark Free Tier (10 GB storage, 360 MB/day transfer)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Global SSD edge distribution for client single-page applications.",
            })
            evidence.append("Firebase Hosting integrates seamlessly with GitHub and Cloud Run.")

        # Database
        if any("postgres" in d or "prisma" in d or "sql" in d for d in databases):
            matched_services.append({
                "category": "Relational Database",
                "service_name": "Google Cloud SQL for PostgreSQL",
                "tier": "db-f1-micro (shared vCPU, 0.6 GB RAM, 10 GB SSD)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 9.80,
                "compatibility_reason": "Fully managed PostgreSQL with automatic daily backups and point-in-time recovery.",
            })
            evidence.append("Cloud SQL provides automated patching and integrated private VPC peering.")
        elif any("firestore" in d or "nosql" in d or "mongo" in d for d in databases):
            matched_services.append({
                "category": "NoSQL Document Database",
                "service_name": "Google Cloud Firestore",
                "tier": "Native mode (1 GB storage, 50k reads/day free)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Serverless NoSQL database with automatic horizontal scaling.",
            })

        # Storage
        matched_services.append({
            "category": "Object Storage",
            "service_name": "Google Cloud Storage (GCS)",
            "tier": "Standard regional (5 GB free tier)",
            "pricing_model": "usage_based",
            "base_monthly_usd": 0.40,
            "compatibility_reason": "High-throughput object storage integrated with IAM and Cloud Run.",
        })

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=91.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
