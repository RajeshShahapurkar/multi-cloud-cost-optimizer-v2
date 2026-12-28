from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class CloudflareProviderAdapter(BaseProviderAdapter):
    """
    Cloudflare Provider Adapter.
    Public documentation & pricing source:
    Cloudflare Developer Platform Documentation & Pricing
    (https://developers.cloudflare.com/workers/platform/pricing/)
    """

    def __init__(self):
        super().__init__(
            provider_id="cloudflare",
            provider_name="Cloudflare",
            pricing_source="Cloudflare Developer Platform Pricing (developers.cloudflare.com/workers/platform/pricing/)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"javascript", "typescript", "rust", "python", "wasm"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        has_docker = bool(workload_profile.get("is_containerized", False))
        has_frontend = bool(workload_profile.get("has_frontend", False))
        has_backend = bool(workload_profile.get("has_backend", False))
        databases = [str(d).lower() for d in workload_profile.get("databases", [])]

        if has_docker:
            unsupported.append("Cloudflare Workers does not natively execute arbitrary Docker containers; requires porting to V8 isolates or WebAssembly.")

        # Compute / Edge
        if has_frontend:
            matched_services.append({
                "category": "Edge Web Hosting",
                "service_name": "Cloudflare Pages",
                "tier": "Free tier (unlimited requests, 500 builds/mo)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "High-performance edge hosting for frontend static assets with instant global caching.",
            })
            evidence.append("Cloudflare Pages provides unlimited bandwidth and worldwide anycast CDN.")

        if has_backend:
            matched_services.append({
                "category": "Serverless Edge Compute",
                "service_name": "Cloudflare Workers",
                "tier": "Standard Workers (100k requests/day free; $5/mo for 10M requests)",
                "pricing_model": "usage_based",
                "base_monthly_usd": 5.00,
                "compatibility_reason": "Ultra-low latency serverless functions running in 300+ edge locations worldwide.",
            })
            evidence.append("Cloudflare Workers has 0ms cold starts via lightweight V8 isolates.")

        # Database
        if any("sql" in d or "sqlite" in d for d in databases):
            matched_services.append({
                "category": "Serverless Relational Database",
                "service_name": "Cloudflare D1 (Serverless SQL)",
                "tier": "Free tier (5 GB storage, 5M reads/day free)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Serverless SQLite database distributed at the edge with automatic replication.",
            })
            evidence.append("Cloudflare D1 provides native edge SQL without database connection limits.")
        elif any("postgres" in d for d in databases):
            matched_services.append({
                "category": "Database Accelerator",
                "service_name": "Cloudflare Hyperdrive",
                "tier": "Included in Workers Paid plan",
                "pricing_model": "usage_based",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Turns existing PostgreSQL databases into fast edge-connected databases with connection pooling.",
            })
            evidence.append("Hyperdrive accelerates PostgreSQL queries by keeping connections warm globally.")

        # Object Storage (R2)
        matched_services.append({
            "category": "Zero-Egress Object Storage",
            "service_name": "Cloudflare R2",
            "tier": "Standard tier (10 GB storage free, ZERO data egress fees)",
            "pricing_model": "free_tier_available",
            "base_monthly_usd": 0.00,
            "compatibility_reason": "S3-compatible object storage that completely eliminates bandwidth and egress charges.",
        })
        evidence.append("Cloudflare R2 eliminates all bandwidth egress fees, preventing unexpected high cloud bills.")

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=80.0 if not has_docker else 68.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
