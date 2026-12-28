from __future__ import annotations

import math
from typing import Any

CATEGORICAL_REPO_FEATURES = ["primary_language", "archetype"]
NUMERIC_REPO_FEATURES = [
    "is_containerized",
    "has_frontend",
    "has_backend",
    "has_database",
    "has_cache",
    "has_queue",
    "framework_count",
    "database_count",
    "inferred_vcpu",
    "inferred_memory_gb",
    "log_monthly_requests",
    "storage_gb",
    "database_storage_gb",
    "bandwidth_egress_gb",
    "scale_to_zero_eligible",
]

PROVIDER_FEATURE_NAMES = [
    "provider",
    "supports_docker",
    "supports_managed_db",
    "supports_edge_ssr",
    "has_free_tier",
    "estimated_cost_usd",
]


def extract_repository_features(
    repo_profile: dict[str, Any], workload_spec: Any | None = None
) -> dict[str, Any]:
    """
    Extracts tabular features from a repository analysis and workload spec.
    Produces standardized numeric and categorical representations for ML inference.
    """
    lang = str(repo_profile.get("primary_language", "other")).lower()
    archetype = str(repo_profile.get("archetype", "general_application")).lower()

    frameworks = repo_profile.get("frameworks", [])
    databases = [str(d).lower() for d in repo_profile.get("databases", [])]

    is_docker = 1.0 if repo_profile.get("is_containerized", False) else 0.0
    has_fe = 1.0 if repo_profile.get("has_frontend", False) else 0.0
    has_be = 1.0 if repo_profile.get("has_backend", False) else 0.0
    has_db = 1.0 if (repo_profile.get("has_database", False) or len(databases) > 0) else 0.0
    has_cache = 1.0 if any("redis" in d or "memcached" in d for d in databases) else 0.0
    has_queue = 1.0 if any("celery" in f.lower() or "rabbit" in f.lower() or "sqs" in f.lower() for f in frameworks) else 0.0

    # Inferred sizing from spec if available, otherwise default
    vcpu = getattr(workload_spec, "required_vcpu", 1.0 if not is_docker else 2.0)
    memory_gb = getattr(workload_spec, "required_memory_gb", 1.0 if not is_docker else 2.0)
    requests = getattr(workload_spec, "expected_monthly_requests", 50_000)
    storage = getattr(workload_spec, "storage_gb", 5.0)
    db_storage = getattr(workload_spec, "database_storage_gb", 5.0 if has_db else 0.0)
    egress = getattr(workload_spec, "estimated_outbound_bandwidth_gb", 10.0)
    scale_to_zero = 1.0 if getattr(workload_spec, "scale_to_zero", False) or archetype in ("fullstack_ssr", "static_frontend") else 0.0

    log_requests = math.log10(max(requests, 100))

    return {
        "primary_language": lang,
        "archetype": archetype,
        "is_containerized": float(is_docker),
        "has_frontend": float(has_fe),
        "has_backend": float(has_be),
        "has_database": float(has_db),
        "has_cache": float(has_cache),
        "has_queue": float(has_queue),
        "framework_count": float(len(frameworks)),
        "database_count": float(len(databases)),
        "inferred_vcpu": float(vcpu),
        "inferred_memory_gb": float(memory_gb),
        "log_monthly_requests": float(log_requests),
        "storage_gb": float(storage),
        "database_storage_gb": float(db_storage),
        "bandwidth_egress_gb": float(egress),
        "scale_to_zero_eligible": float(scale_to_zero),
    }


def extract_provider_workload_features(
    repo_features: dict[str, Any],
    provider_id: str,
    provider_eval: Any | None = None,
    cost_estimate: Any | None = None,
) -> dict[str, Any]:
    """
    Pairs repository workload features with provider-specific capability signals
    for the Provider Suitability Regressor.
    """
    row = dict(repo_features)
    pid = provider_id.lower()

    # Provider capabilities
    supports_docker = 1.0 if pid in ("aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "render") else 0.0
    supports_managed_db = 1.0 if pid in ("aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "render", "vercel") else 0.0
    supports_edge_ssr = 1.0 if pid in ("vercel", "cloudflare", "aws") else 0.0
    has_free_tier = 1.0 if pid in ("oracle", "gcp", "cloudflare", "vercel", "aws") else 0.0

    cost = 20.0
    if cost_estimate:
        cost = getattr(cost_estimate, "total_monthly_usd_min", 20.0)

    row.update({
        "provider": pid,
        "supports_docker": float(supports_docker),
        "supports_managed_db": float(supports_managed_db),
        "supports_edge_ssr": float(supports_edge_ssr),
        "has_free_tier": float(has_free_tier),
        "estimated_cost_usd": float(cost),
    })
    return row
