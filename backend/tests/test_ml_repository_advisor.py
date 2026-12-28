from __future__ import annotations

import json
from pathlib import Path
import pytest
from app.ml.feature_extractor import extract_provider_workload_features, extract_repository_features
from app.ml.provider_suitability import provider_suitability_service
from app.ml.workload_classifier import workload_classifier_service


def test_feature_extractor_produces_consistent_keys():
    repo_profile = {
        "primary_language": "Python",
        "archetype": "containerized_service",
        "frameworks": ["FastAPI", "Celery"],
        "databases": ["PostgreSQL", "Redis"],
        "is_containerized": True,
        "has_backend": True,
        "has_frontend": False,
    }

    features = extract_repository_features(repo_profile)

    assert features["primary_language"] == "python"
    assert features["archetype"] == "containerized_service"
    assert features["is_containerized"] == 1.0
    assert features["has_cache"] == 1.0
    assert features["has_queue"] == 1.0
    assert features["inferred_vcpu"] == 2.0
    assert "log_monthly_requests" in features

    paired = extract_provider_workload_features(features, "aws")
    assert paired["provider"] == "aws"
    assert paired["supports_docker"] == 1.0
    assert "estimated_cost_usd" in paired


def test_workload_classifier_inference_and_confidence():
    # 1. Next.js SSR workload profile
    next_profile = {
        "primary_language": "TypeScript",
        "archetype": "fullstack_ssr",
        "frameworks": ["Next.js"],
        "databases": ["PostgreSQL"],
        "is_containerized": False,
        "has_frontend": True,
        "has_backend": True,
    }
    pred_next = workload_classifier_service.classify_workload(next_profile)
    assert pred_next["status"] == "ml_evaluated"
    assert pred_next["predicted_workload_class"] == "edge_ssr_frontend"
    assert pred_next["confidence"] > 0.60
    assert len(pred_next["class_probabilities"]) >= 5

    # 2. Batch / queue-heavy Python workload profile
    batch_profile = {
        "primary_language": "Python",
        "archetype": "containerized_service",
        "frameworks": ["Celery", "FastAPI"],
        "databases": ["Redis"],
        "is_containerized": True,
        "has_backend": True,
    }
    pred_batch = workload_classifier_service.classify_workload(batch_profile)
    assert pred_batch["predicted_workload_class"] == "compute_intensive_batch"


def test_provider_suitability_predictions_and_tradeoffs():
    # Dockerized FastAPI service with Celery queue
    docker_profile = {
        "primary_language": "Python",
        "archetype": "containerized_service",
        "frameworks": ["FastAPI", "Celery"],
        "databases": ["PostgreSQL", "Redis"],
        "is_containerized": True,
        "has_backend": True,
    }

    pred_aws = provider_suitability_service.predict_provider_suitability(docker_profile, "aws")
    pred_gcp = provider_suitability_service.predict_provider_suitability(docker_profile, "gcp")
    pred_vercel = provider_suitability_service.predict_provider_suitability(docker_profile, "vercel")
    pred_cloudflare = provider_suitability_service.predict_provider_suitability(docker_profile, "cloudflare")

    # AWS and GCP natively support containers and background workers, so they should score higher
    assert pred_aws["suitability_score"] > pred_vercel["suitability_score"]
    assert pred_gcp["suitability_score"] > pred_cloudflare["suitability_score"]

    # All scores must be strictly bounded between 5.0 and 99.0
    for res in (pred_aws, pred_gcp, pred_vercel, pred_cloudflare):
        assert 5.0 <= res["suitability_score"] <= 99.0
        assert 0.50 <= res["confidence"] <= 0.99
        assert len(res["dataset_disclosure"]) > 0


def test_rank_all_providers_ordering():
    # Next.js web application
    next_profile = {
        "primary_language": "TypeScript",
        "archetype": "fullstack_ssr",
        "frameworks": ["Next.js"],
        "databases": ["PostgreSQL"],
        "is_containerized": False,
        "has_frontend": True,
        "has_backend": True,
    }
    mock_evals = {
        pid: type("MockEval", (), {"provider_name": pid.upper(), "status": "evaluated", "unsupported_features": []})()
        for pid in ["aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "cloudflare", "render", "vercel"]
    }
    mock_costs = {
        pid: type("MockCost", (), {"total_monthly_usd_min": 10.0, "total_monthly_usd_max": 25.0, "formatted_range": "$10 - $25 / month"})()
        for pid in mock_evals
    }

    ranked = provider_suitability_service.rank_all_providers(
        repo_profile=next_profile,
        provider_evals=mock_evals,
        cost_estimates=mock_costs,
    )

    assert len(ranked) == 9
    # Rankings must be strictly in descending order of suitability_score
    scores = [r["suitability_score"] for r in ranked]
    assert scores == sorted(scores, reverse=True)
    # Vercel should be near the very top for Next.js SSR
    top_providers = [r["provider_id"] for r in ranked[:3]]
    assert "vercel" in top_providers


def test_model_metadata_contains_validation_metrics_and_disclosure():
    meta_path = Path("backend/app/ml/models/model_metadata.json")
    assert meta_path.exists()

    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    assert "model_version" in meta
    assert "dataset_disclosure" in meta
    assert "Synthetic" in meta["dataset_disclosure"]

    wl_metrics = meta["workload_classifier"]["metrics"]
    assert wl_metrics["accuracy"] >= 0.90
    assert wl_metrics["cv_mean_accuracy"] >= 0.90

    suit_metrics = meta["provider_suitability_regressor"]["metrics"]
    assert suit_metrics["r2_score"] >= 0.90
    assert suit_metrics["cv_mean_r2"] >= 0.90
