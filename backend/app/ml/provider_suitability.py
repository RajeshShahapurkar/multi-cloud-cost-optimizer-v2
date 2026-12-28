from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.ml.evaluation import compute_prediction_confidence
from app.ml.feature_extractor import (
    extract_provider_workload_features,
    extract_repository_features,
)

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).resolve().parent / "models"
SUITABILITY_MODEL_PATH = MODELS_DIR / "provider_suitability.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.json"


class ProviderSuitabilityService:
    """
    ML Service for predicting multi-cloud provider suitability scores (0-100)
    using a trained Random Forest Regressor Pipeline with inter-tree variance confidence.
    """

    def __init__(self):
        self._model = None
        self._metadata = None
        self._load_model_if_available()

    def _load_model_if_available(self) -> None:
        if SUITABILITY_MODEL_PATH.exists():
            try:
                self._model = joblib.load(SUITABILITY_MODEL_PATH)
            except Exception as exc:
                logger.warning("Could not load provider suitability artifact: %s", exc)

        if METADATA_PATH.exists():
            try:
                with open(METADATA_PATH, "r", encoding="utf-8") as f:
                    self._metadata = json.load(f)
            except Exception as exc:
                logger.warning("Could not load model metadata: %s", exc)

    def is_available(self) -> bool:
        return self._model is not None

    def predict_provider_suitability(
        self,
        repo_profile: dict[str, Any],
        provider_id: str,
        workload_spec: Any | None = None,
        provider_eval: Any | None = None,
        cost_estimate: Any | None = None,
    ) -> dict[str, Any]:
        """
        Predicts suitability score (0.0 to 100.0) and confidence score for a given provider.
        """
        if not self._model:
            from app.ml.training_pipeline import train_and_save_models
            train_and_save_models()
            self._load_model_if_available()

        repo_features = extract_repository_features(repo_profile, workload_spec)
        row = extract_provider_workload_features(
            repo_features, provider_id, provider_eval, cost_estimate
        )
        df = pd.DataFrame([row])

        if self._model:
            raw_score = float(self._model.predict(df)[0])
            score = float(max(5.0, min(99.0, round(raw_score, 1))))
            confidence = compute_prediction_confidence(self._model, df)

            top_features = []
            if self._metadata:
                top_features = self._metadata.get("provider_suitability_regressor", {}).get("top_features", [])

            return {
                "provider_id": provider_id,
                "suitability_score": score,
                "confidence": confidence,
                "status": "ml_evaluated",
                "top_features": top_features,
                "dataset_disclosure": self._metadata.get("dataset_disclosure", "") if self._metadata else "",
                "model_version": self._metadata.get("model_version", "2.1.0-ml") if self._metadata else "2.1.0-ml",
            }

        return {
            "provider_id": provider_id,
            "suitability_score": 75.0,
            "confidence": 0.50,
            "status": "ml_unavailable",
            "model_version": "unavailable",
        }

    def rank_all_providers(
        self,
        repo_profile: dict[str, Any],
        provider_evals: dict[str, Any],
        cost_estimates: dict[str, Any],
        workload_spec: Any | None = None,
    ) -> list[dict[str, Any]]:
        """
        Ranks all evaluated cloud providers using ML suitability predictions.
        """
        ranked = []
        for pid, eval_res in provider_evals.items():
            cost_est = cost_estimates.get(pid)
            pred = self.predict_provider_suitability(
                repo_profile=repo_profile,
                provider_id=pid,
                workload_spec=workload_spec,
                provider_eval=eval_res,
                cost_estimate=cost_est,
            )
            ranked.append({
                "provider_id": pid,
                "provider_name": getattr(eval_res, "provider_name", pid.upper()),
                "suitability_score": pred["suitability_score"],
                "confidence": pred["confidence"],
                "status": pred["status"],
                "evaluation_status": getattr(eval_res, "status", "evaluated"),
                "unsupported_features": getattr(eval_res, "unsupported_features", []),
                "monthly_cost_min": getattr(cost_est, "total_monthly_usd_min", 0.0) if cost_est else 0.0,
                "monthly_cost_max": getattr(cost_est, "total_monthly_usd_max", 0.0) if cost_est else 0.0,
                "formatted_range": getattr(cost_est, "formatted_range", "N/A") if cost_est else "N/A",
            })

        # Sort descending by suitability score
        ranked.sort(key=lambda x: x["suitability_score"], reverse=True)
        return ranked


# Global singleton instance
provider_suitability_service = ProviderSuitabilityService()
