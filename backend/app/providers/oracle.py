from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult


class OracleProviderAdapter(BaseProviderAdapter):
    """
    Oracle Cloud Infrastructure (OCI) Adapter.
    Public documentation & pricing source:
    Oracle Cloud Infrastructure Cost Estimator & Price List
    (https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/pricingoverview.htm)
    """

    def __init__(self):
        super().__init__(
            provider_id="oracle",
            provider_name="Oracle Cloud Infrastructure (OCI)",
            pricing_source="OCI Public Pricing List & Cost Estimator (oracle.com/cloud/price-list/)",
        )

    def get_supported_runtimes(self) -> set[str]:
        return {"python", "java", "javascript", "typescript", "go", "c#", ".net", "docker"}

    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        evidence: list[str] = []
        unsupported: list[str] = []
        matched_services: list[dict[str, Any]] = []

        has_docker = bool(workload_profile.get("is_containerized", False))
        has_backend = bool(workload_profile.get("has_backend", False))
        databases = [str(d).lower() for d in workload_profile.get("databases", [])]

        # Compute
        if has_docker:
            matched_services.append({
                "category": "Serverless Container Compute",
                "service_name": "OCI Container Instances",
                "tier": "Serverless shape (1 OCPU, 2 GB RAM)",
                "pricing_model": "usage_based",
                "base_monthly_usd": 8.50,
                "compatibility_reason": "Run serverless containers instantly without managing VM clusters.",
            })
            evidence.append("OCI Container Instances provides instant container launching without Kubernetes overhead.")
        elif has_backend:
            matched_services.append({
                "category": "Virtual Machine Compute",
                "service_name": "OCI Ampere A1 Compute",
                "tier": "VM.Standard.A1.Flex (Up to 4 OCPUs, 24 GB RAM in Always Free tier)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Generous Always Free ARM-based compute instances suitable for production backends.",
            })
            evidence.append("OCI offers an industry-leading Always Free tier (4 ARM OCPUs, 24 GB memory).")

        # Database
        if any("postgres" in d or "prisma" in d or "sql" in d for d in databases):
            matched_services.append({
                "category": "Relational Database",
                "service_name": "OCI Database with PostgreSQL",
                "tier": "PostgreSQL.Standard.1 (1 OCPU, 16 GB RAM)",
                "pricing_model": "fixed_monthly",
                "base_monthly_usd": 22.00,
                "compatibility_reason": "Managed PostgreSQL with automated backups and optimized storage performance.",
            })
            evidence.append("OCI managed PostgreSQL provides automated crash recovery and performance scaling.")
        else:
            matched_services.append({
                "category": "Autonomous Database",
                "service_name": "Oracle Autonomous Transaction Processing",
                "tier": "Always Free (20 GB storage, 1 OCPU)",
                "pricing_model": "free_tier_available",
                "base_monthly_usd": 0.00,
                "compatibility_reason": "Self-tuning, self-repairing SQL database with free tier availability.",
            })

        # Storage
        matched_services.append({
            "category": "Object Storage",
            "service_name": "OCI Object Storage",
            "tier": "Standard tier (10 GB Always Free)",
            "pricing_model": "free_tier_available",
            "base_monthly_usd": 0.00,
            "compatibility_reason": "High-durability object storage with low data egress pricing ($0.0085/GB beyond 10 TB free).",
        })

        return ProviderEvaluationResult(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            status="evaluated",
            services=matched_services,
            compatibility_evidence=evidence,
            unsupported_features=unsupported,
            suitability_score=83.0,
            pricing_available=True,
            pricing_data_source=self.pricing_source,
            last_retrieved=datetime.now(timezone.utc).isoformat(),
        )
