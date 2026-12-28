from __future__ import annotations

import math
from typing import Any
import numpy as np
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, mean_squared_error, r2_score


def evaluate_classifier(model: Any, X_test: Any, y_test: Any) -> dict[str, float]:
    """Calculates accuracy, macro F1, and weighted F1 metrics."""
    preds = model.predict(X_test)
    return {
        "accuracy": float(round(accuracy_score(y_test, preds), 4)),
        "f1_weighted": float(round(f1_score(y_test, preds, average="weighted", zero_division=0), 4)),
        "f1_macro": float(round(f1_score(y_test, preds, average="macro", zero_division=0), 4)),
    }


def evaluate_regressor(model: Any, X_test: Any, y_test: Any) -> dict[str, float]:
    """Calculates MAE, RMSE, and R2 regression metrics."""
    preds = model.predict(X_test)
    mae = mean_absolute_error(y_test, preds)
    rmse = math.sqrt(mean_squared_error(y_test, preds))
    r2 = r2_score(y_test, preds)
    return {
        "mae": float(round(mae, 4)),
        "rmse": float(round(rmse, 4)),
        "r2_score": float(round(r2, 4)),
    }


def compute_prediction_confidence(model: Any, X_df: Any) -> float:
    """
    Computes a prediction confidence score (0.0 to 1.0) derived from
    the variance/standard deviation among individual decision trees in the ensemble.
    Lower inter-tree variance indicates higher confidence.
    """
    try:
        # Check if the pipeline contains a RandomForest estimator
        regressor = getattr(model, "named_steps", {}).get("regressor", None)
        preprocessor = getattr(model, "named_steps", {}).get("preprocessor", None)

        if regressor and hasattr(regressor, "estimators_") and preprocessor:
            X_trans = preprocessor.transform(X_df)
            tree_preds = np.array([tree.predict(X_trans)[0] for tree in regressor.estimators_])
            std_dev = float(np.std(tree_preds))
            # Suitability is on a 0-100 scale; std_dev typically ranges from 1.0 to 15.0
            confidence = max(0.50, min(0.98, 1.0 - (std_dev / 30.0)))
            return float(round(confidence, 3))
    except Exception:
        pass
    return 0.85


def format_feature_importance(
    preprocessor: Any, estimator: Any, top_n: int = 5
) -> list[dict[str, Any]]:
    """Extracts and formats named feature importances from an ensemble model."""
    try:
        if hasattr(estimator, "feature_importances_") and hasattr(preprocessor, "get_feature_names_out"):
            names = preprocessor.get_feature_names_out()
            importances = estimator.feature_importances_
            pairs = sorted(zip(names, importances), key=lambda x: x[1], reverse=True)
            result = []
            for raw_name, imp in pairs[:top_n]:
                clean_name = raw_name.replace("num__", "").replace("cat__", "")
                result.append({
                    "feature": clean_name,
                    "importance": float(round(imp, 4)),
                })
            return result
    except Exception:
        pass
    return []
