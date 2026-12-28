from __future__ import annotations

import logging
from typing import Any
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services.github_analyzer import analyze_repository
from app.services.cloud_recommender import generate_cloud_recommendations
from app.services.supabase_rest import get_supabase_client_from_authorization

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Repository Cloud Advisor"])


class RepositoryAnalysisRequest(BaseModel):
    repo_url: str = Field(..., min_length=3, max_length=500, description="GitHub repository URL or owner/repo shorthand")
    optimization_goal: str = Field(default="balanced", description="Optimization preference: 'balanced' | 'lowest_cost' | 'highest_scalability' | 'simplicity' | 'enterprise'")
    workload_override: dict[str, Any] | None = Field(default=None, description="Optional workload tuning parameters (requests, vCPU, RAM, storage)")


@router.post("/repository-advisor/analyze")
async def analyze_repo_endpoint(
    payload: RepositoryAnalysisRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """
    Publicly analyzes a GitHub repository URL, detects technologies, classifies architecture,
    and returns transparent cloud provider recommendations.
    If authenticated, securely persists the analysis in the user's workspace.
    """
    try:
        analysis = await analyze_repository(payload.repo_url)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Repository analysis failed: %s", exc)
        raise HTTPException(500, f"Analysis failed: {str(exc)}") from exc

    recommendation = await generate_cloud_recommendations(
        analysis,
        optimization_goal=payload.optimization_goal,
        workload_override=payload.workload_override,
    )

    result = {
        **analysis,
        "recommendation": recommendation,
        "saved": False,
        "ids": {},
    }

    # If caller provided Supabase authorization token, persist to workspace database
    if authorization and authorization.lower().startswith("bearer "):
        try:
            db, user = await get_supabase_client_from_authorization(authorization)
            repo_meta = analysis["repository"]
            user_id = user["id"]

            # 1. Upsert github_repositories
            existing_repos = await db.request(
                "GET", "/rest/v1/github_repositories",
                params={
                    "select": "id",
                    "repo_owner": f"eq.{repo_meta['owner']}",
                    "repo_name": f"eq.{repo_meta['name']}",
                    "limit": "1",
                },
            )

            repo_id = None
            if existing_repos and len(existing_repos) > 0:
                repo_id = existing_repos[0]["id"]
                await db.request(
                    "PATCH", "/rest/v1/github_repositories",
                    params={"id": f"eq.{repo_id}"},
                    json={
                        "stars": repo_meta.get("stars", 0),
                        "primary_language": repo_meta.get("primary_language"),
                        "description": repo_meta.get("description"),
                        "default_branch": repo_meta.get("default_branch", "main"),
                    },
                )
            else:
                created_repo = await db.request(
                    "POST", "/rest/v1/github_repositories",
                    json={
                        "user_id": user_id,
                        "repo_url": repo_meta["html_url"],
                        "repo_owner": repo_meta["owner"],
                        "repo_name": repo_meta["name"],
                        "description": repo_meta.get("description"),
                        "default_branch": repo_meta.get("default_branch", "main"),
                        "stars": repo_meta.get("stars", 0),
                        "primary_language": repo_meta.get("primary_language"),
                        "is_private": False,
                    },
                    prefer="return=representation",
                )
                if created_repo:
                    repo_id = created_repo[0]["id"] if isinstance(created_repo, list) else created_repo.get("id")

            if repo_id:
                # 2. Insert repository_analysis
                created_analysis = await db.request(
                    "POST", "/rest/v1/repository_analysis",
                    json={
                        "user_id": user_id,
                        "repository_id": repo_id,
                        "architecture_type": analysis["classification"]["archetype"],
                        "detected_technologies": analysis["detected_technologies"],
                        "inspected_files": analysis["inspected_files"],
                        "status": "completed",
                    },
                    prefer="return=representation",
                )
                analysis_id = created_analysis[0]["id"] if isinstance(created_analysis, list) else (created_analysis.get("id") if created_analysis else None)

                if analysis_id:
                    # 3. Insert deployment_recommendations
                    rec_meta = recommendation
                    created_rec = await db.request(
                        "POST", "/rest/v1/deployment_recommendations",
                        json={
                            "user_id": user_id,
                            "analysis_id": analysis_id,
                            "recommended_provider": rec_meta["recommended_provider"],
                            "recommended_services": rec_meta["recommended_services"],
                            "estimated_monthly_cost_min": rec_meta["estimated_monthly_cost"]["min"],
                            "estimated_monthly_cost_max": rec_meta["estimated_monthly_cost"]["max"],
                            "currency": "USD",
                            "deployment_complexity": rec_meta["deployment_complexity"],
                            "scalability": rec_meta["scalability"],
                            "reasons": rec_meta["reasons"],
                            "alternatives": rec_meta["alternatives"],
                            "assumptions": rec_meta["assumptions"],
                        },
                        prefer="return=representation",
                    )
                    rec_id = created_rec[0]["id"] if isinstance(created_rec, list) else (created_rec.get("id") if created_rec else None)

                    result["saved"] = True
                    result["ids"] = {
                        "repository_id": repo_id,
                        "analysis_id": analysis_id,
                        "recommendation_id": rec_id,
                    }
        except Exception as db_exc:
            logger.warning("Could not persist analysis to user workspace: %s", db_exc)
            # Do not fail user request if database logging encounters an issue
            result["db_warning"] = "Analysis completed, but could not be persisted to your workspace."

    return result


@router.get("/repository-advisor/history")
async def get_history_endpoint(authorization: str | None = Header(default=None)):
    """Retrieves all past analyzed repositories and recommendations for the signed-in user."""
    db, user = await get_supabase_client_from_authorization(authorization)

    repos = await db.request(
        "GET", "/rest/v1/github_repositories",
        params={
            "select": "id,repo_owner,repo_name,repo_url,description,stars,primary_language,created_at,updated_at",
            "order": "created_at.desc",
            "limit": "25",
        },
    )

    analyses = await db.request(
        "GET", "/rest/v1/repository_analysis",
        params={
            "select": "id,repository_id,architecture_type,detected_technologies,inspected_files,created_at",
            "order": "created_at.desc",
            "limit": "25",
        },
    )

    recs = await db.request(
        "GET", "/rest/v1/deployment_recommendations",
        params={
            "select": "id,analysis_id,recommended_provider,estimated_monthly_cost_min,estimated_monthly_cost_max,deployment_complexity,scalability,created_at",
            "order": "created_at.desc",
            "limit": "25",
        },
    )

    return {
        "repositories": repos or [],
        "analyses": analyses or [],
        "recommendations": recs or [],
    }
