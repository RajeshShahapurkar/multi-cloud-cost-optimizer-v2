from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class VercelProviderAdapter(BaseProviderAdapter):
    """
    Vercel Platform Adapter.
    Public documentation & pricing source:
    Vercel Platform Pricing (https://vercel.com/pricing)
    """

    def __init__(self):
        super().__init__(
            provider_id="vercel",
            provider_name="Vercel",
            pricing_source="Vercel Platform Pricing (vercel.com/pricing)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"javascript", "typescript", "python", "go", "ruby"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        frameworks = [str(f).lower() for f in workload_profile.get("frameworks", [])]
        is_nextjs = any("next.js" in f for f in frameworks)
        has_docker = bool(workload_profile.get("is_containerized", False))
        has_background_workers = bool(workload_profile.get("has_background_workers", False))

        if has_docker:
            unsupported.append("Vercel is a serverless application platform and does not support long-running Docker background daemons or custom TCP listeners.")
        if has_background_workers:
            unsupported.append("Long-running background workers exceeding 60-second execution limits require external compute or queue workers.")

        # Compute
        matched_services.append({
            "category": "Edge & Serverless Compute",
            "service_name": "Vercel Edge Network & Serverless Functions",
            "tier": "Hobby (Free) / Pro ($20/user/mo)",
            "pricing_model": "free_tier_available",
            "base_monthly_usd": 0.00 if is_nextjs else 20.00,
            "compatibility_reason": "Zero-configuration deployment for frontend frameworks with automatic Server-Side Rendering (SSR) and edge caching.",
        })
        if is_nextjs:
            evidence.append("Native zero-config deployment for Next.js with automatic SSR, ISR, and API route routing.")
        else:
            evidence.append("Global Edge Network provides automatic atomic deployments and preview URLs.")

        # Database (Vercel Postgres via Neon integration)
        matched_services.append({
            "category": "Serverless Relational Database",
            "service_name": "Vercel Postgres (Neon-backed)",
            "tier": "Free Starter (0.25 GB storage, scales to zero)",
            "pricing_model": "free_tier_available",
            "base_monthly_usd": 0.00,
            "compatibility_reason": "Serverless PostgreSQL designed to work seamlessly with serverless connection pooling.",
        })
        evidence.append("Vercel Postgres eliminates connection exhaustion issues in serverless runtimes.")

        # Blob Storage
        matched_services.append({
            "category": "Asset Storage",
            "service_name": "Vercel Blob Storage",
            "tier": "1 GB free storage",
            "pricing_model": "free_tier_available",
            "base_monthly_usd": 0.00,
            "compatibility_reason": "Global fast object storage designed for media uploads and static client assets.",
        })

        score = 94.0 if is_nextjs else (74.0 if not has_docker else 58.0)

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=score,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
