from __future__ import annotations

import pytest
from app.services.pricing_engine import DynamicPricingEngine, WorkloadPricingSpec, pricing_engine


def test_pricing_engine_calculates_all_nine_providers():
    spec = WorkloadPricingSpec(
        expected_monthly_requests=75_000,
        required_vcpu=1.0,
        required_memory_gb=2.0,
        storage_gb=10.0,
        database_storage_gb=10.0,
        estimated_outbound_bandwidth_gb=20.0,
        requires_database=True,
    )
    providers = ["aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "cloudflare", "render", "vercel"]
    estimates = pricing_engine.calculate_all_providers(spec, providers)

    assert len(estimates) == 9

    for pid in providers:
        est = estimates[pid]
        assert est.provider_id == pid
        assert len(est.provider_name) > 0
        assert est.total_monthly_usd_min >= 0.0
        assert est.total_monthly_usd_max >= est.total_monthly_usd_min
        assert len(est.pricing_source) > 0
        assert len(est.retrieval_timestamp) > 0
        assert len(est.included_resources) > 0
        assert len(est.assumptions) > 0

        # Breakdown must contain compute, database, storage, network
        for category in ("compute", "database", "storage", "network"):
            assert category in est.breakdown
            assert est.breakdown[category] >= 0.0


def test_free_tier_and_always_free_allowances():
    # Light MVP workload with 1 GB storage
    spec = WorkloadPricingSpec(
        expected_monthly_requests=10_000,
        required_vcpu=1.0,
        required_memory_gb=1.0,
        storage_gb=1.0,
        database_storage_gb=0.25,
        estimated_outbound_bandwidth_gb=5.0,
        requires_database=True,
        scale_to_zero=True,
    )

    estimates = pricing_engine.calculate_all_providers(
        spec, ["oracle", "gcp", "cloudflare", "vercel"]
    )

    # Oracle Always Free covers Ampere A1 (up to 4 OCPUs, 24 GB RAM) and 20 GB Autonomous DB
    assert estimates["oracle"].total_monthly_usd_min == 0.0
    assert "Always Free" in estimates["oracle"].formatted_range

    # Cloudflare covers low traffic in free tier
    assert estimates["cloudflare"].total_monthly_usd_min == 0.0
    assert "Free" in estimates["cloudflare"].formatted_range

    # Vercel Hobby is free for personal MVP under 1 GB blob and 0.25 GB Postgres
    assert estimates["vercel"].total_monthly_usd_min == 0.0


def test_workload_spec_derivation_from_repo_profile():
    # 1. Fullstack Next.js profile
    next_profile = {
        "archetype": "fullstack_ssr",
        "primary_language": "TypeScript",
        "frameworks": ["Next.js", "Tailwind CSS"],
        "databases": ["PostgreSQL", "Prisma ORM"],
        "is_containerized": False,
        "has_frontend": True,
        "has_backend": True,
        "has_database": True,
    }
    next_spec = WorkloadPricingSpec.from_workload_profile(next_profile)
    assert next_spec.scale_to_zero is True
    assert next_spec.requires_database is True
    assert next_spec.required_vcpu == 1.0

    # 2. Containerized multi-service profile
    docker_profile = {
        "archetype": "containerized_service",
        "primary_language": "Python",
        "frameworks": ["FastAPI"],
        "databases": ["PostgreSQL", "Redis"],
        "is_containerized": True,
        "has_backend": True,
        "has_frontend": False,
        "has_database": True,
        "services": ["api", "worker", "db"],
    }
    docker_spec = WorkloadPricingSpec.from_workload_profile(docker_profile)
    assert docker_spec.required_vcpu == 2.0
    assert docker_spec.required_memory_gb == 2.0
    assert docker_spec.storage_gb == 10.0


def test_pricing_scales_with_resource_demands():
    small_spec = WorkloadPricingSpec(
        expected_monthly_requests=50_000,
        required_vcpu=1.0,
        required_memory_gb=1.0,
        storage_gb=5.0,
        requires_database=True,
    )
    large_spec = WorkloadPricingSpec(
        expected_monthly_requests=5_000_000,
        required_vcpu=4.0,
        required_memory_gb=8.0,
        storage_gb=100.0,
        database_storage_gb=50.0,
        requires_database=True,
    )

    small_aws = pricing_engine.calculate_provider_cost("aws", small_spec)
    large_aws = pricing_engine.calculate_provider_cost("aws", large_spec)

    assert large_aws.total_monthly_usd_min > small_aws.total_monthly_usd_min
    assert large_aws.breakdown["compute"] > small_aws.breakdown["compute"]
    assert large_aws.breakdown["storage"] > small_aws.breakdown["storage"]


def test_cloudflare_zero_egress_fee_guarantee():
    spec = WorkloadPricingSpec(
        expected_monthly_requests=500_000,
        required_vcpu=1.0,
        required_memory_gb=1.0,
        storage_gb=50.0,
        estimated_outbound_bandwidth_gb=500.0,  # 500 GB egress
        requires_database=False,
    )

    cf_est = pricing_engine.calculate_provider_cost("cloudflare", spec)
    aws_est = pricing_engine.calculate_provider_cost("aws", spec)

    # Cloudflare R2 has 0 egress charges
    assert cf_est.breakdown["network"] == 0.0
    # AWS charges egress beyond 100 GB
    assert aws_est.breakdown["network"] > 0.0
