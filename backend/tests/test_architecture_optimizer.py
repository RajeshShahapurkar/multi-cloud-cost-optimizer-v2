from __future__ import annotations

import pytest
from app.services.architecture_optimizer import (
    CandidateArchitecture,
    DimensionScores,
    architecture_optimizer,
)
from app.services.recommendation_explainer import recommendation_explainer


@pytest.fixture
def mock_evaluation_data():
    providers = ["aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "cloudflare", "render", "vercel"]
    evals = {
        pid: type("MockEval", (), {
            "provider_name": pid.upper(),
            "services": [{"category": "compute", "service_name": f"{pid.upper()} Compute"}],
            "status": "evaluated",
        })()
        for pid in providers
    }
    costs = {
        "aws": type("MockCost", (), {"total_monthly_usd_min": 24.50, "total_monthly_usd_max": 65.0, "formatted_range": "$24.50 - $65.00 / month"})(),
        "azure": type("MockCost", (), {"total_monthly_usd_min": 28.00, "total_monthly_usd_max": 72.0, "formatted_range": "$28.00 - $72.00 / month"})(),
        "gcp": type("MockCost", (), {"total_monthly_usd_min": 15.00, "total_monthly_usd_max": 45.0, "formatted_range": "$15.00 - $45.00 / month"})(),
        "oracle": type("MockCost", (), {"total_monthly_usd_min": 0.00, "total_monthly_usd_max": 15.0, "formatted_range": "Always Free - $15.00 / month"})(),
        "ibm": type("MockCost", (), {"total_monthly_usd_min": 32.00, "total_monthly_usd_max": 80.0, "formatted_range": "$32.00 - $80.00 / month"})(),
        "digitalocean": type("MockCost", (), {"total_monthly_usd_min": 10.00, "total_monthly_usd_max": 25.0, "formatted_range": "$10.00 - $25.00 / month"})(),
        "cloudflare": type("MockCost", (), {"total_monthly_usd_min": 5.00, "total_monthly_usd_max": 15.0, "formatted_range": "$5.00 - $15.00 / month"})(),
        "render": type("MockCost", (), {"total_monthly_usd_min": 7.00, "total_monthly_usd_max": 20.0, "formatted_range": "$7.00 - $20.00 / month"})(),
        "vercel": type("MockCost", (), {"total_monthly_usd_min": 0.00, "total_monthly_usd_max": 20.0, "formatted_range": "Free - $20.00 / month"})(),
    }
    ml_scores = {
        "aws": 93.0,
        "azure": 85.0,
        "gcp": 92.0,
        "oracle": 82.0,
        "ibm": 78.0,
        "digitalocean": 86.0,
        "cloudflare": 78.0,
        "render": 87.0,
        "vercel": 89.0,
    }
    return evals, costs, ml_scores


def test_optimizer_ranks_all_nine_clouds(mock_evaluation_data):
    evals, costs, ml_scores = mock_evaluation_data
    candidates = architecture_optimizer.optimize_architectures(
        evals, costs, ml_scores, optimization_goal="balanced"
    )

    assert len(candidates) == 9
    for idx, c in enumerate(candidates, start=1):
        assert c.rank == idx
        assert 10.0 <= c.composite_score <= 100.0
        assert c.complexity_rating in ("low", "medium", "high")
        assert c.scalability_rating in ("low", "medium", "high")

        # Verify all 9 dimension scores
        dims = c.dimension_scores
        for val in (
            dims.cost_efficiency,
            dims.performance_suitability,
            dims.scalability,
            dims.reliability,
            dims.security,
            dims.deployment_simplicity,
            dims.maintenance_simplicity,
            dims.technical_compatibility,
            dims.regional_availability,
        ):
            assert 0.0 <= val <= 100.0


def test_lowest_cost_goal_favors_zero_cost_and_budget_clouds(mock_evaluation_data):
    evals, costs, ml_scores = mock_evaluation_data
    candidates = architecture_optimizer.optimize_architectures(
        evals, costs, ml_scores, optimization_goal="lowest_cost"
    )

    top_three = [c.provider_id for c in candidates[:3]]
    # Oracle Always Free or Vercel Free or Render $7 should be at the top
    assert any(p in top_three for p in ("oracle", "vercel", "render", "gcp"))


def test_simplicity_goal_favors_developer_paas(mock_evaluation_data):
    evals, costs, ml_scores = mock_evaluation_data
    candidates = architecture_optimizer.optimize_architectures(
        evals, costs, ml_scores, optimization_goal="simplicity"
    )

    top_three = [c.provider_id for c in candidates[:3]]
    # PaaS platforms with high deployment_simplicity should be top ranked
    assert any(p in top_three for p in ("render", "vercel", "digitalocean"))


def test_enterprise_goal_favors_hyperscalers(mock_evaluation_data):
    evals, costs, ml_scores = mock_evaluation_data
    candidates = architecture_optimizer.optimize_architectures(
        evals, costs, ml_scores, optimization_goal="enterprise"
    )

    top_three = [c.provider_id for c in candidates[:3]]
    # Enterprise security and scalability favors AWS, Azure, GCP
    assert any(p in top_three for p in ("aws", "gcp", "azure"))


def test_recommendation_explainer_generates_grounded_structure(mock_evaluation_data):
    evals, costs, ml_scores = mock_evaluation_data
    candidates = architecture_optimizer.optimize_architectures(
        evals, costs, ml_scores, optimization_goal="balanced"
    )

    winner = candidates[0]
    alts = candidates[1:]

    repo_profile = {
        "full_name": "tiangolo/fastapi",
        "primary_language": "Python",
        "archetype": "api_backend",
        "frameworks": ["FastAPI"],
        "databases": ["PostgreSQL"],
        "is_containerized": True,
    }

    ml_prediction = {
        "predicted_workload_class": "stateless_web_api",
        "confidence": 0.91,
    }

    explanation = recommendation_explainer.generate_explanation(
        winner=winner,
        alternatives=alts,
        repo_profile=repo_profile,
        ml_prediction=ml_prediction,
    )

    assert explanation["recommended_provider"] == winner.provider_id
    assert len(explanation["reasons"]) >= 2
    assert len(explanation["advantages"]) >= 2
    assert len(explanation["disadvantages"]) >= 1
    assert len(explanation["influencing_repo_characteristics"]) >= 3
    assert len(explanation["alternatives"]) == 8

    # Verify Evidence vs Inference vs Assumption separation
    matrix = explanation["evidence_vs_inference_matrix"]
    assert len(matrix["detected_facts"]) >= 4
    assert len(matrix["ml_inferences"]) >= 3
    assert len(matrix["operational_assumptions"]) >= 3
    assert any("Python" in f for f in matrix["detected_facts"])
    assert any("stateless_web_api" in inf for inf in matrix["ml_inferences"])
