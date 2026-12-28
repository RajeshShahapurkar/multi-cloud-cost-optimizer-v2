from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.ml.provider_suitability import provider_suitability_service
from app.ml.workload_classifier import workload_classifier_service
from app.providers.registry import provider_registry
from app.services.architecture_optimizer import architecture_optimizer
from app.services.pricing_engine import WorkloadPricingSpec, pricing_engine
from app.services.recommendation_explainer import recommendation_explainer
from app.services.repository_intelligence import repository_intelligence_engine

logger = logging.getLogger(__name__)


async def generate_cloud_recommendations(
    analysis_result: dict[str, Any],
    optimization_goal: str = "balanced",
    workload_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Master Orchestration Engine for Multi-Cloud Architecture Recommendations.
    Co-ordinates:
    1. Multi-Cloud Provider Discovery (across 9 providers)
    2. Dynamic Cloud Pricing Engine (real rates & free-tier allowances)
    3. AI-Assisted Repository Intelligence (grounded source analysis with secret sanitization)
    4. Machine Learning Subsystem (workload classification & multi-attribute suitability regression)
    5. Multi-Objective Architecture Optimizer (9 architectural evaluation dimensions)
    6. Recommendation Explanation Engine (evidence vs inference separation)
    """
    repo = analysis_result.get("repository", {})
    classification = analysis_result.get("classification", {})
    tech = analysis_result.get("detected_technologies", {})
    manifests = analysis_result.get("manifest_excerpts", {})

    # Build repo profile representation
    profile = {
        "full_name": repo.get("full_name", repo.get("name", "repository")),
        "primary_language": repo.get("primary_language", "Software"),
        "archetype": classification.get("archetype", "general_application"),
        "frameworks": tech.get("frameworks", []),
        "databases": tech.get("databases", []),
        "is_containerized": tech.get("containerization", {}).get("is_dockerized", False),
        "has_frontend": classification.get("has_frontend", False),
        "has_backend": classification.get("has_backend", False),
        "has_database": classification.get("has_database", False),
        "has_background_workers": any("celery" in str(f).lower() or "worker" in str(f).lower() for f in tech.get("frameworks", [])),
    }

    # 1. Derive Workload Pricing Specification
    spec = WorkloadPricingSpec.from_workload_profile(profile, workload_override)

    # 2. Concurrently execute Provider Discovery and AI Intelligence Analysis
    discovery_task = provider_registry.evaluate_all(profile)
    ai_task = repository_intelligence_engine.analyze_repository_intelligence(
        repo_metadata=repo,
        manifests=manifests,
        classification=classification,
        detected_technologies=tech,
    )

    provider_evaluations, ai_insights = await asyncio.gather(
        discovery_task, ai_task, return_exceptions=False
    )

    # 3. Dynamic Multi-Cloud Pricing Calculation across all discovered providers
    provider_ids = list(provider_evaluations.keys())
    cost_estimates = pricing_engine.calculate_all_providers(spec, provider_ids)

    # 4. Machine Learning Workload Classification
    ml_workload_prediction = workload_classifier_service.classify_workload(profile, spec)

    # 5. Machine Learning Provider Suitability Predictions (0.0 to 100.0)
    ml_suitability_scores: dict[str, float] = {}
    ml_confidences: dict[str, float] = {}
    for pid in provider_ids:
        eval_res = provider_evaluations[pid]
        cost_est = cost_estimates.get(pid)
        pred = provider_suitability_service.predict_provider_suitability(
            repo_profile=profile,
            provider_id=pid,
            workload_spec=spec,
            provider_eval=eval_res,
            cost_estimate=cost_est,
        )
        ml_suitability_scores[pid] = pred["suitability_score"]
        ml_confidences[pid] = pred["confidence"]

    # 6. Multi-Objective Architecture Optimization (9 evaluation dimensions)
    ranked_candidates = architecture_optimizer.optimize_architectures(
        provider_evaluations=provider_evaluations,
        cost_estimates=cost_estimates,
        ml_suitability_scores=ml_suitability_scores,
        optimization_goal=optimization_goal,
    )

    winner = ranked_candidates[0]
    alternatives = ranked_candidates[1:]

    # 7. Generate Explainable Grounded Recommendation
    explanation = recommendation_explainer.generate_explanation(
        winner=winner,
        alternatives=alternatives,
        repo_profile=profile,
        ai_insights=ai_insights,
        ml_prediction=ml_workload_prediction,
        pricing_estimate=cost_estimates.get(winner.provider_id),
    )

    # 8. Ensure recommended services conform strictly to frontend RecommendedService type
    formatted_services = []
    for s in winner.services:
        formatted_services.append({
            "category": s.get("category", "General"),
            "service": s.get("service_name") or s.get("service", "Cloud Service"),
            "tier": s.get("tier", "Standard tier"),
        })

    # 9. Format alternatives for frontend comparison table
    formatted_alternatives = []
    for cand in ranked_candidates:
        formatted_alternatives.append({
            "provider": cand.provider_id,
            "provider_name": cand.provider_name,
            "primary_services": [s.get("service_name") or s.get("service", "") for s in cand.services[:3]],
            "suitability_score": cand.composite_score,
            "ml_confidence": ml_confidences.get(cand.provider_id, 0.88),
            "estimated_monthly_cost_range": cand.formatted_cost_range,
            "deployment_complexity": cand.complexity_rating,
            "scalability": cand.scalability_rating,
            "pros": [f"Scored {cand.dimension_scores.performance_suitability:.0f}/100 on performance", f"Scored {cand.dimension_scores.cost_efficiency:.0f}/100 on cost efficiency"],
            "cons": [cand.key_tradeoff],
            "dimension_scores": cand.dimension_scores,
        })

    # 10. Assemble master recommendation payload
    winning_cost = cost_estimates.get(winner.provider_id)
    pricing_breakdown = {
        "compute": getattr(winning_cost, "breakdown", {}).get("compute", 0.0),
        "database": getattr(winning_cost, "breakdown", {}).get("database", 0.0),
        "storage": getattr(winning_cost, "breakdown", {}).get("storage", 0.0),
        "network": getattr(winning_cost, "breakdown", {}).get("network", 0.0),
        "pricing_source": getattr(winning_cost, "pricing_source", "Public list rate"),
        "retrieval_timestamp": getattr(winning_cost, "retrieval_timestamp", ""),
    } if winning_cost else {}

    return {
        "recommended_provider": winner.provider_id,
        "recommended_provider_name": winner.provider_name,
        "badge": f"Top {winner.optimization_goal.replace('_', ' ').title()} Fit ({winner.composite_score:.1f}/100)",
        "composite_score": winner.composite_score,
        "deployment_complexity": winner.complexity_rating,
        "scalability": winner.scalability_rating,
        "estimated_monthly_cost": {
            "min": winner.monthly_cost_min,
            "max": winner.monthly_cost_max,
            "currency": "USD",
            "formatted_range": winner.formatted_cost_range,
            "breakdown": pricing_breakdown,
        },
        "recommended_services": formatted_services,
        "reasons": explanation["reasons"],
        "influencing_repo_characteristics": explanation["influencing_repo_characteristics"],
        "advantages": explanation["advantages"],
        "disadvantages": explanation["disadvantages"],
        "key_tradeoff": winner.key_tradeoff,
        "alternatives": formatted_alternatives,
        "evidence_vs_inference_matrix": explanation["evidence_vs_inference_matrix"],
        "assumptions": explanation["assumptions"],
        "missing_workload_questions": explanation["missing_workload_questions"],
        "ml_insights": {
            "predicted_workload_class": ml_workload_prediction.get("predicted_workload_class"),
            "confidence_score": ml_workload_prediction.get("confidence", 0.88),
            "class_probabilities": ml_workload_prediction.get("class_probabilities", {}),
            "top_features": ml_workload_prediction.get("top_influencing_features", []),
            "model_version": ml_workload_prediction.get("model_version", "2.1.0-ml"),
        },
        "ai_insights": ai_insights.to_dict() if hasattr(ai_insights, "to_dict") else ai_insights,
        "optimization_goal": winner.optimization_goal,
    }
