from __future__ import annotations

import json
import logging
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.ml.evaluation import evaluate_classifier, evaluate_regressor, format_feature_importance
from app.ml.feature_extractor import (
    CATEGORICAL_REPO_FEATURES,
    NUMERIC_REPO_FEATURES,
    PROVIDER_FEATURE_NAMES,
)

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).resolve().parent / "models"
WORKLOAD_MODEL_PATH = MODELS_DIR / "workload_classifier.joblib"
SUITABILITY_MODEL_PATH = MODELS_DIR / "provider_suitability.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.json"

MODEL_VERSION = "2.1.0-ml"
DATASET_DISCLOSURE = (
    "Synthetic architectural training dataset grounded in public cloud specifications, "
    "runtime limits, and Cloud Architecture best practices. "
    "Not physical hardware benchmark measurements."
)


def generate_synthetic_workload_dataset(n_samples: int = 1200) -> pd.DataFrame:
    """
    Generates a reproducible, structured dataset of software workload profiles.
    Each profile is deterministically labeled according to architectural characteristics.
    """
    random.seed(42)
    np.random.seed(42)

    rows = []
    languages = ["python", "typescript", "javascript", "go", "java", "c#", "php", "ruby"]
    archetypes = ["fullstack_ssr", "api_backend", "static_frontend", "containerized_service", "fullstack_multi_tier", "general_application"]

    for i in range(n_samples):
        arch = random.choice(archetypes)
        lang = random.choice(languages)

        is_docker = 1.0 if arch == "containerized_service" or random.random() > 0.45 else 0.0
        has_fe = 1.0 if arch in ("fullstack_ssr", "static_frontend", "fullstack_multi_tier") or random.random() > 0.6 else 0.0
        has_be = 1.0 if arch in ("fullstack_ssr", "api_backend", "fullstack_multi_tier", "containerized_service") or random.random() > 0.3 else 0.0
        has_db = 1.0 if arch in ("api_backend", "fullstack_ssr", "fullstack_multi_tier") or random.random() > 0.35 else 0.0
        has_cache = 1.0 if (has_be and random.random() > 0.6) else 0.0
        has_queue = 1.0 if (has_be and is_docker and random.random() > 0.7) else 0.0

        vcpu = float(random.choice([0.5, 1.0, 2.0, 4.0, 8.0]))
        memory_gb = float(vcpu * random.choice([1.0, 2.0, 4.0]))
        requests = int(10 ** random.uniform(3.0, 7.0))
        log_req = float(np.log10(requests))
        storage = float(round(random.uniform(1.0, 100.0), 1))
        db_storage = float(round(random.uniform(2.0, 80.0), 1)) if has_db else 0.0
        egress = float(round(random.uniform(2.0, 250.0), 1))
        scale_to_zero = 1.0 if arch in ("fullstack_ssr", "static_frontend") or random.random() > 0.5 else 0.0

        # Ground-truth label for Workload Classifier
        if has_queue or (vcpu >= 4.0 and has_be):
            label = "compute_intensive_batch"
        elif has_cache and memory_gb >= 4.0:
            label = "memory_heavy_cache"
        elif arch == "fullstack_ssr":
            label = "edge_ssr_frontend"
        elif arch == "static_frontend" and not has_be:
            label = "static_cdn"
        elif is_docker and has_be and has_db:
            label = "multi_tier_microservice"
        else:
            label = "stateless_web_api"

        rows.append({
            "primary_language": lang,
            "archetype": arch,
            "is_containerized": is_docker,
            "has_frontend": has_fe,
            "has_backend": has_be,
            "has_database": has_db,
            "has_cache": has_cache,
            "has_queue": has_queue,
            "framework_count": float(random.randint(1, 4)),
            "database_count": float(1 if has_db else 0 + (1 if has_cache else 0)),
            "inferred_vcpu": vcpu,
            "inferred_memory_gb": memory_gb,
            "log_monthly_requests": log_req,
            "storage_gb": storage,
            "database_storage_gb": db_storage,
            "bandwidth_egress_gb": egress,
            "scale_to_zero_eligible": scale_to_zero,
            "workload_class": label,
        })

    return pd.DataFrame(rows)


def generate_synthetic_suitability_dataset(base_workloads: pd.DataFrame) -> pd.DataFrame:
    """
    Generates paired (workload, provider) training samples with multi-attribute suitability scores (0-100).
    Considers container compatibility, runtime ecosystem, free tier alignment, and cost efficiency.
    """
    providers = ["aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "cloudflare", "render", "vercel"]
    rows = []

    for _, row in base_workloads.iterrows():
        for pid in providers:
            p_docker = 1.0 if pid in ("aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "render") else 0.0
            p_managed_db = 1.0 if pid in ("aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "render", "vercel") else 0.0
            p_edge = 1.0 if pid in ("vercel", "cloudflare", "aws") else 0.0
            p_free_tier = 1.0 if pid in ("oracle", "gcp", "cloudflare", "vercel", "aws") else 0.0

            # Base cost heuristic
            base_cost = 15.0
            if pid == "render":
                base_cost = 7.0 if row["inferred_vcpu"] <= 1.0 else 25.0
            elif pid == "digitalocean":
                base_cost = 10.0 if row["inferred_vcpu"] <= 1.0 else 20.0
            elif pid == "oracle" and row["inferred_vcpu"] <= 4.0:
                base_cost = 0.0
            elif pid == "gcp" and row["scale_to_zero_eligible"] == 1.0:
                base_cost = 5.0

            # Ground truth suitability score formula
            score = 75.0

            # Penalties
            if row["is_containerized"] == 1.0 and p_docker == 0.0:
                score -= 35.0  # Provider cannot run raw containers natively (e.g. Cloudflare / Vercel)
            if row["has_database"] == 1.0 and p_managed_db == 0.0:
                score -= 25.0
            if row["has_queue"] == 1.0 and pid in ("vercel", "cloudflare"):
                score -= 30.0  # Severe limitation on long-running worker tasks

            # Bonuses
            if row["archetype"] == "fullstack_ssr" and pid == "vercel":
                score += 20.0
            elif row["archetype"] == "static_frontend" and pid in ("cloudflare", "render", "vercel"):
                score += 15.0
            elif row["is_containerized"] == 1.0 and pid in ("gcp", "aws", "azure"):
                score += 15.0
            elif row["inferred_vcpu"] <= 4.0 and pid == "oracle":
                score += 12.0  # Always Free compute bonus

            # Cost affinity bonus
            if base_cost <= 10.0:
                score += 5.0

            final_score = float(max(10.0, min(98.0, round(score + random.uniform(-2.5, 2.5), 1))))

            entry = dict(row)
            entry.pop("workload_class", None)
            entry.update({
                "provider": pid,
                "supports_docker": p_docker,
                "supports_managed_db": p_managed_db,
                "supports_edge_ssr": p_edge,
                "has_free_tier": p_free_tier,
                "estimated_cost_usd": base_cost,
                "suitability_score": final_score,
            })
            rows.append(entry)

    return pd.DataFrame(rows)


def train_and_save_models() -> dict[str, Any]:
    """
    Executes the reproducible training pipeline:
    1. Synthesizes balanced datasets
    2. Builds ColumnTransformers and Random Forest pipelines
    3. Performs 5-fold cross validation
    4. Evaluates test set metrics (Accuracy, F1, MAE, R2)
    5. Serializes joblib models and metadata
    """
    logger.info("Generating synthetic training matrices...")
    workload_df = generate_synthetic_workload_dataset(n_samples=1200)
    suitability_df = generate_synthetic_suitability_dataset(workload_df)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------
    # Model 1: Workload Classifier
    # -------------------------------------------------------------
    X_wl = workload_df[CATEGORICAL_REPO_FEATURES + NUMERIC_REPO_FEATURES]
    y_wl = workload_df["workload_class"]

    wl_preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_REPO_FEATURES),
            ("num", StandardScaler(), NUMERIC_REPO_FEATURES),
        ]
    )

    wl_pipeline = Pipeline(
        steps=[
            ("preprocessor", wl_preprocessor),
            ("classifier", RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)),
        ]
    )

    X_wl_train, X_wl_test, y_wl_train, y_wl_test = train_test_split(
        X_wl, y_wl, test_size=0.2, random_state=42, stratify=y_wl
    )

    # 5-fold cross validation
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    wl_cv_scores = cross_val_score(wl_pipeline, X_wl_train, y_wl_train, cv=skf, scoring="accuracy")

    wl_pipeline.fit(X_wl_train, y_wl_train)
    wl_metrics = evaluate_classifier(wl_pipeline, X_wl_test, y_wl_test)
    wl_metrics["cv_mean_accuracy"] = float(round(np.mean(wl_cv_scores), 4))
    wl_metrics["cv_std_accuracy"] = float(round(np.std(wl_cv_scores), 4))

    wl_features = format_feature_importance(
        wl_pipeline.named_steps["preprocessor"],
        wl_pipeline.named_steps["classifier"],
        top_n=6,
    )

    # -------------------------------------------------------------
    # Model 2: Provider Suitability Regressor
    # -------------------------------------------------------------
    cat_suit = CATEGORICAL_REPO_FEATURES + ["provider"]
    num_suit = NUMERIC_REPO_FEATURES + ["supports_docker", "supports_managed_db", "supports_edge_ssr", "has_free_tier", "estimated_cost_usd"]

    X_suit = suitability_df[cat_suit + num_suit]
    y_suit = suitability_df["suitability_score"]

    suit_preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_suit),
            ("num", StandardScaler(), num_suit),
        ]
    )

    suit_pipeline = Pipeline(
        steps=[
            ("preprocessor", suit_preprocessor),
            ("regressor", RandomForestRegressor(n_estimators=100, max_depth=12, random_state=42)),
        ]
    )

    X_suit_train, X_suit_test, y_suit_train, y_suit_test = train_test_split(
        X_suit, y_suit, test_size=0.2, random_state=42
    )

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    suit_cv_scores = cross_val_score(suit_pipeline, X_suit_train, y_suit_train, cv=kf, scoring="r2")

    suit_pipeline.fit(X_suit_train, y_suit_train)
    suit_metrics = evaluate_regressor(suit_pipeline, X_suit_test, y_suit_test)
    suit_metrics["cv_mean_r2"] = float(round(np.mean(suit_cv_scores), 4))
    suit_metrics["cv_std_r2"] = float(round(np.std(suit_cv_scores), 4))

    suit_features = format_feature_importance(
        suit_pipeline.named_steps["preprocessor"],
        suit_pipeline.named_steps["regressor"],
        top_n=6,
    )

    # -------------------------------------------------------------
    # Model Persistence
    # -------------------------------------------------------------
    joblib.dump(wl_pipeline, WORKLOAD_MODEL_PATH)
    joblib.dump(suit_pipeline, SUITABILITY_MODEL_PATH)

    metadata = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_disclosure": DATASET_DISCLOSURE,
        "workload_classifier": {
            "algorithm": "RandomForestClassifier(n_estimators=100, max_depth=10)",
            "metrics": wl_metrics,
            "top_features": wl_features,
            "classes": sorted(list(y_wl.unique())),
        },
        "provider_suitability_regressor": {
            "algorithm": "RandomForestRegressor(n_estimators=100, max_depth=12)",
            "metrics": suit_metrics,
            "top_features": suit_features,
        },
    }

    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    logger.info("Models saved successfully to %s", MODELS_DIR)
    return metadata


if __name__ == "__main__":
    train_and_save_models()
