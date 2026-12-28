from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.ml.feature_extractor import extract_repository_features

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).resolve().parent / "models"
WORKLOAD_MODEL_PATH = MODELS_DIR / "workload_classifier.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.json"


class WorkloadClassifierService:
    """
    ML Service for classifying software repository workloads
    using a trained Random Forest Pipeline.
    """

    def __init__(self):
        self._model = None
        self._metadata = None
        self._load_model_if_available()

    def _load_model_if_available(self) -> None:
        if WORKLOAD_MODEL_PATH.exists():
            try:
                self._model = joblib.load(WORKLOAD_MODEL_PATH)
            except Exception as exc:
                logger.warning("Could not load workload classifier artifact: %s", exc)

        if METADATA_PATH.exists():
            try:
                with open(METADATA_PATH, "r", encoding="utf-8") as f:
                    self._metadata = json.load(f)
            except Exception as exc:
                logger.warning("Could not load model metadata: %s", exc)

    def is_available(self) -> bool:
        return self._model is not None

    def classify_workload(
        self, repo_profile: dict[str, Any], workload_spec: Any | None = None
    ) -> dict[str, Any]:
        """
        Extracts features and predicts the primary workload category along with probabilities.
        """
        features = extract_repository_features(repo_profile, workload_spec)
        df = pd.DataFrame([features])

        if not self._model:
            # If model is not on disk, train on demand or indicate unavailable
            from app.ml.training_pipeline import train_and_save_models
            train_and_save_models()
            self._load_model_if_available()

        if self._model:
            predicted_class = self._model.predict(df)[0]
            classes = self._model.classes_
            probs = self._model.predict_proba(df)[0]
            prob_dict = {cls: float(round(p, 4)) for cls, p in zip(classes, probs)}
            confidence = float(round(max(probs), 3))

            top_features = []
            if self._metadata:
                top_features = self._metadata.get("workload_classifier", {}).get("top_features", [])

            return {
                "predicted_workload_class": predicted_class,
                "confidence": confidence,
                "class_probabilities": prob_dict,
                "top_influencing_features": top_features,
                "status": "ml_evaluated",
                "model_version": self._metadata.get("model_version", "2.1.0-ml") if self._metadata else "2.1.0-ml",
            }

        return {
            "predicted_workload_class": "stateless_web_api",
            "confidence": 0.50,
            "status": "ml_unavailable",
            "model_version": "unavailable",
        }


# Global singleton instance
workload_classifier_service = WorkloadClassifierService()
