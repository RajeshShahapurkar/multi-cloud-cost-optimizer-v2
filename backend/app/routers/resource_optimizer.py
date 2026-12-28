from __future__ import annotations

import logging
from typing import Any
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services.cloud_catalogue import CLOUD_SERVICE_CATALOGUE
from app.services.github_analyzer import analyze_repository
from app.services.resource_scorer import decompose_components, generate_architecture_recommendations, DEFAULT_WORKLOAD
from app.services.supabase_rest import get_supabase_client_from_authorization

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Resource Architecture Optimizer"])


class DecomposeRequest(BaseModel):
    repo_url: str | None = Field(default=None, description="GitHub repository URL or owner/repo shorthand")
    analysis_data: dict[str, Any] | None = Field(default=None, description="Pre-computed analysis payload")


class WorkloadAssumptionsInput(BaseModel):
    monthly_requests: int | None = Field(default=100000, ge=1000, le=100000000)
    active_hours_per_month: int | None = Field(default=730, ge=1, le=730)
    backend_vcpu: float | None = Field(default=1.0, ge=0.25, le=32.0)
    backend_memory_gb: float | None = Field(default=2.0, ge=0.5, le=128.0)
    database_storage_gb: float | None = Field(default=10.0, ge=1.0, le=5000.0)
    object_storage_gb: float | None = Field(default=20.0, ge=0.0, le=100000.0)
    cache_memory_gb: float | None = Field(default=1.0, ge=0.25, le=64.0)
    monthly_active_users: int | None = Field(default=2000, ge=10, le=10000000)


class ArchitectureRecommendRequest(BaseModel):
    components: list[dict[str, Any]] = Field(..., min_length=1)
    workload: WorkloadAssumptionsInput | None = Field(default=None)
    repo_meta: dict[str, Any] | None = Field(default=None)


@router.get("/resource-optimizer/catalogue")
def get_service_catalogue() -> dict[str, Any]:
    """Returns the full cloud service catalogue across AWS, Azure, GCP, and managed platforms."""
    return {"catalogue": CLOUD_SERVICE_CATALOGUE}


@router.post("/resource-optimizer/decompose")
async def decompose_repository(payload: DecomposeRequest) -> dict[str, Any]:
    """
    Decomposes a project into discrete application components (Frontend, Backend, Database, Storage, Cache, Auth, Queue).
    Accepts either a GitHub repository URL or a pre-computed analysis payload.
    """
    analysis = payload.analysis_data
    if not analysis and payload.repo_url:
        analysis = await analyze_repository(payload.repo_url)

    if not analysis:
        raise HTTPException(422, "Please supply either a 'repo_url' or 'analysis_data'.")

    components = decompose_components(analysis)
    return {
        "repository": analysis.get("repository", {}),
        "classification": analysis.get("classification", {}),
        "components": components,
        "default_workload": DEFAULT_WORKLOAD,
    }


@router.post("/resource-optimizer/recommend")
async def recommend_architecture_endpoint(
    payload: ArchitectureRecommendRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """
    Generates single-cloud and multi-cloud architecture recommendations based on active components
    and workload assumptions. Evaluates compatibility, cost, complexity, and scalability.
    """
    workload_dict = payload.workload.model_dump() if payload.workload else DEFAULT_WORKLOAD
    recommendations = generate_architecture_recommendations(payload.components, workload_dict)

    result = {
        **recommendations,
        "saved": False,
        "architecture_id": None,
    }

    # If user is authenticated, persist architecture analysis to workspace
    if authorization and authorization.lower().startswith("bearer "):
        try:
            db, user = await get_supabase_client_from_authorization(authorization)
            user_id = user["id"]
            best_arch = recommendations["architectures"]["multi_cloud"]

            created = await db.request(
                "POST", "/rest/v1/architecture_analysis",
                json={
                    "user_id": user_id,
                    "title": payload.repo_meta.get("full_name", "Application Architecture Plan") if payload.repo_meta else "Application Architecture Plan",
                    "architecture_mode": "multi_cloud",
                    "workload_assumptions": workload_dict,
                    "components": payload.components,
                    "total_estimated_monthly_cost": best_arch["total_monthly_cost"],
                    "currency": "USD",
                },
                prefer="return=representation",
            )
            if created:
                arch_id = created[0]["id"] if isinstance(created, list) else created.get("id")
                result["saved"] = True
                result["architecture_id"] = arch_id

                # Save individual component recommendations
                rec_rows = []
                for item in best_arch["mapping"]:
                    rec_rows.append({
                        "user_id": user_id,
                        "architecture_analysis_id": arch_id,
                        "component_name": item["component_name"],
                        "component_type": item["category"],
                        "selected_provider": item["selected_service"]["provider"],
                        "selected_service": item["selected_service"]["service_name"],
                        "estimated_monthly_cost": item["selected_service"]["monthly_cost_estimate"],
                        "currency": "USD",
                        "suitability_score": item["selected_service"]["composite_score"],
                        "alternatives": item.get("alternatives", []),
                        "reasoning": item["rationale"],
                    })

                if rec_rows:
                    await db.request("POST", "/rest/v1/resource_recommendations", json=rec_rows, prefer="return=minimal")
        except Exception as exc:
            logger.warning("Could not persist architecture to workspace: %s", exc)
            result["db_warning"] = "Architecture generated successfully, but could not be persisted to your workspace."

    return result


@router.get("/resource-optimizer/history")
async def get_architecture_history(authorization: str | None = Header(default=None)):
    """Retrieves saved architecture plans for the signed-in user."""
    db, user = await get_supabase_client_from_authorization(authorization)

    plans = await db.request(
        "GET", "/rest/v1/architecture_analysis",
        params={
            "select": "id,title,architecture_mode,total_estimated_monthly_cost,currency,workload_assumptions,created_at",
            "order": "created_at.desc",
            "limit": "20",
        },
    )

    return {"architectures": plans or []}
