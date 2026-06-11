from __future__ import annotations

import logging
import time
import warnings
from typing import Any

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.exceptions import ConvergenceWarning
from sklearn.svm import LinearSVC

from src.evaluation.metrics import binary_detection_metrics
from src.features.representations import get_feature_spec

LOGGER = logging.getLogger(__name__)


SUPERVISED_MODELS = {"logistic_regression", "random_forest", "linear_svm"}


def _build_model(name: str, config: dict[str, Any], seed: int):
    if name == "logistic_regression":
        return LogisticRegression(
            max_iter=int(config.get("logistic_regression_max_iter", 5000)),
            class_weight="balanced",
            solver="liblinear",
            random_state=seed,
        )
    if name == "random_forest":
        return RandomForestClassifier(
            n_estimators=int(config.get("random_forest_n_estimators", 100)),
            class_weight="balanced",
            random_state=seed,
            n_jobs=-1,
        )
    if name == "linear_svm":
        return LinearSVC(
            max_iter=int(config.get("linear_svm_max_iter", 5000)),
            class_weight="balanced",
            random_state=seed,
        )
    if name == "isolation_forest":
        return IsolationForest(
            n_estimators=int(config.get("isolation_forest_n_estimators", 100)),
            contamination=config.get("isolation_forest_contamination", "auto"),
            random_state=seed,
            n_jobs=-1,
        )
    raise ValueError(f"Unknown baseline model: {name}")


def _scores_for_model(model_name: str, model, x_test) -> np.ndarray | None:
    if model_name in {"logistic_regression", "random_forest"} and hasattr(model, "predict_proba"):
        return model.predict_proba(x_test)[:, 1]
    if model_name == "linear_svm" and hasattr(model, "decision_function"):
        return model.decision_function(x_test)
    if model_name == "isolation_forest" and hasattr(model, "decision_function"):
        return -model.decision_function(x_test)
    return None


def _predict_labels(model_name: str, model, x_test) -> np.ndarray:
    raw_pred = model.predict(x_test)
    if model_name == "isolation_forest":
        return np.where(raw_pred == -1, 1, 0)
    return raw_pred.astype(int)


def _random_split_indices(y: np.ndarray, test_size: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    indices = np.arange(len(y))
    class_counts = pd.Series(y).value_counts()
    stratify = y if len(class_counts) > 1 and class_counts.min() >= 2 else None
    return train_test_split(
        indices,
        test_size=test_size,
        random_state=seed,
        stratify=stratify,
    )


def _chronological_split_indices(y: np.ndarray, test_size: float) -> tuple[np.ndarray, np.ndarray]:
    indices = np.arange(len(y))
    split_at = int(round(len(indices) * (1.0 - test_size)))
    split_at = min(max(split_at, 1), len(indices) - 1)
    return indices[:split_at], indices[split_at:]


def _split_indices(
    y: np.ndarray,
    test_size: float,
    seed: int,
    split_mode: str,
) -> tuple[np.ndarray, np.ndarray]:
    if split_mode == "random":
        return _random_split_indices(y, test_size, seed)
    if split_mode == "chronological":
        return _chronological_split_indices(y, test_size)
    raise ValueError(f"Unsupported split_mode '{split_mode}'. Use 'random' or 'chronological'.")


def _validation_split_indices(
    y_train: np.ndarray,
    seed: int,
    split_mode: str,
    validation_size: float,
) -> tuple[np.ndarray, np.ndarray]:
    indices = np.arange(len(y_train))
    if len(indices) < 3:
        return indices, np.array([], dtype=int)
    if split_mode == "chronological":
        split_at = int(round(len(indices) * (1.0 - validation_size)))
        split_at = min(max(split_at, 1), len(indices) - 1)
        return indices[:split_at], indices[split_at:]

    class_counts = pd.Series(y_train).value_counts()
    stratify = y_train if len(class_counts) > 1 and class_counts.min() >= 2 else None
    fit_idx, validation_idx = train_test_split(
        indices,
        test_size=validation_size,
        random_state=seed,
        stratify=stratify,
    )
    return fit_idx, validation_idx


def _best_f1_threshold(y_validation: np.ndarray, scores: np.ndarray) -> tuple[float | None, float | None]:
    if len(scores) == 0 or len(np.unique(y_validation)) < 2:
        return None, None
    candidates = np.unique(scores)
    if len(candidates) > 5000:
        candidates = np.quantile(scores, np.linspace(0.0, 1.0, 5000))
        candidates = np.unique(candidates)
    best_threshold: float | None = None
    best_f1: float | None = None
    for threshold in candidates:
        y_pred = (scores >= threshold).astype(int)
        tp = int(((y_pred == 1) & (y_validation == 1)).sum())
        fp = int(((y_pred == 1) & (y_validation == 0)).sum())
        fn = int(((y_pred == 0) & (y_validation == 1)).sum())
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        if best_f1 is None or f1 > best_f1:
            best_f1 = f1
            best_threshold = float(threshold)
    return best_threshold, best_f1


def _fit_isolation_forest(
    model,
    x_train,
    y_train: np.ndarray,
    seed: int,
    split_mode: str,
    threshold_mode: str,
    validation_size: float,
) -> dict[str, Any]:
    if threshold_mode == "default":
        normal_mask = y_train == 0
        fit_x = x_train[normal_mask] if normal_mask.any() else x_train
        if not normal_mask.any():
            LOGGER.warning("No normal windows in training split; fitting Isolation Forest on all training windows.")
        model.fit(fit_x)
        return {
            "threshold_mode": "default",
            "threshold": 0.0,
            "validation_windows": 0,
            "validation_anomaly": 0,
            "validation_f1": None,
        }

    if threshold_mode != "calibrated":
        raise ValueError(f"Unsupported threshold_mode '{threshold_mode}'.")

    fit_local_idx, validation_local_idx = _validation_split_indices(y_train, seed, split_mode, validation_size)
    y_fit = y_train[fit_local_idx]
    normal_fit_mask = y_fit == 0
    fit_x = x_train[fit_local_idx][normal_fit_mask] if normal_fit_mask.any() else x_train[fit_local_idx]
    if not normal_fit_mask.any():
        LOGGER.warning("No normal windows in Isolation Forest fit split; fitting on all fit-split windows.")
    model.fit(fit_x)

    if len(validation_local_idx) == 0:
        return {
            "threshold_mode": "calibrated",
            "threshold": None,
            "validation_windows": 0,
            "validation_anomaly": 0,
            "validation_f1": None,
            "calibration_status": "skipped_no_validation_rows",
        }

    y_validation = y_train[validation_local_idx]
    validation_scores = -model.decision_function(x_train[validation_local_idx])
    threshold, validation_f1 = _best_f1_threshold(y_validation, validation_scores)
    return {
        "threshold_mode": "calibrated",
        "threshold": threshold,
        "validation_windows": int(len(validation_local_idx)),
        "validation_anomaly": int(y_validation.sum()),
        "validation_f1": validation_f1,
        "calibration_status": "ok" if threshold is not None else "skipped_single_class_validation",
    }


def _predict_isolation_forest(model, x_test, threshold_info: dict[str, Any]) -> np.ndarray:
    if threshold_info.get("threshold_mode") == "calibrated" and threshold_info.get("threshold") is not None:
        scores = -model.decision_function(x_test)
        return (scores >= float(threshold_info["threshold"])).astype(int)
    return _predict_labels("isolation_forest", model, x_test)


def run_baselines(
    windows: pd.DataFrame,
    dataset: str,
    config: dict[str, Any],
    split_mode: str = "random",
    isolation_threshold_modes: list[str] | None = None,
) -> dict[str, Any]:
    required = {"window_id", "label", "event_id_sequence", "template_sequence"}
    missing = sorted(required.difference(windows.columns))
    if missing:
        raise ValueError(f"Processed windows are missing required columns: {missing}")

    windows = windows.copy()
    windows["label"] = windows["label"].astype(int)
    y = windows["label"].to_numpy()
    if len(windows) < 2:
        raise ValueError("At least two windows are required to run baselines.")

    seed = int(config.get("random_seed", 42))
    test_size = float(config.get("test_size", 0.3))
    validation_size = float(config.get("validation_size", 0.2))
    train_idx, test_idx = _split_indices(y, test_size, seed, split_mode)
    y_train = y[train_idx]
    y_test = y[test_idx]
    if isolation_threshold_modes is None:
        isolation_threshold_modes = ["default"]
    results: list[dict[str, Any]] = []

    for feature_name in config.get("features", []):
        spec = get_feature_spec(feature_name, config)
        vectorizer = spec.vectorizer_factory()
        train_text = windows.iloc[train_idx][spec.source_column].fillna("")
        test_text = windows.iloc[test_idx][spec.source_column].fillna("")
        LOGGER.info("Fitting %s feature vectorizer.", feature_name)
        x_train = vectorizer.fit_transform(train_text)
        x_test = vectorizer.transform(test_text)

        if not sparse.issparse(x_train):
            x_train = sparse.csr_matrix(x_train)
            x_test = sparse.csr_matrix(x_test)

        for model_name in config.get("models", []):
            threshold_modes = isolation_threshold_modes if model_name == "isolation_forest" else ["not_applicable"]
            row_base = {
                "dataset": dataset,
                "split_mode": split_mode,
                "feature": feature_name,
                "model": model_name,
                "n_train_windows": int(len(train_idx)),
                "n_test_windows": int(len(test_idx)),
                "n_train_anomaly": int(y_train.sum()),
                "n_test_anomaly": int(y_test.sum()),
                "n_features": int(x_train.shape[1]),
            }

            if model_name in SUPERVISED_MODELS and len(np.unique(y_train)) < 2:
                for threshold_mode in threshold_modes:
                    results.append(
                        {
                            **row_base,
                            "threshold_mode": threshold_mode,
                            "status": "skipped",
                            "error": "Supervised model requires both normal and anomaly labels in training split.",
                        }
                    )
                continue

            for threshold_mode in threshold_modes:
                try:
                    model = _build_model(model_name, config, seed)

                    LOGGER.info(
                        "Training %s on %s features with split=%s threshold=%s.",
                        model_name,
                        feature_name,
                        split_mode,
                        threshold_mode,
                    )
                    train_start = time.perf_counter()
                    with warnings.catch_warnings(record=True) as caught_warnings:
                        warnings.simplefilter("always", ConvergenceWarning)
                        if model_name == "isolation_forest":
                            threshold_info = _fit_isolation_forest(
                                model,
                                x_train,
                                y_train,
                                seed,
                                split_mode,
                                threshold_mode,
                                validation_size,
                            )
                        else:
                            threshold_info = {
                                "threshold_mode": threshold_mode,
                                "threshold": None,
                                "validation_windows": 0,
                                "validation_anomaly": 0,
                                "validation_f1": None,
                            }
                            model.fit(x_train, y_train)
                    train_seconds = time.perf_counter() - train_start

                    predict_start = time.perf_counter()
                    if model_name == "isolation_forest":
                        y_pred = _predict_isolation_forest(model, x_test, threshold_info)
                    else:
                        y_pred = _predict_labels(model_name, model, x_test)
                    predict_seconds = time.perf_counter() - predict_start
                    avg_latency = predict_seconds / max(len(test_idx), 1)
                    scores = _scores_for_model(model_name, model, x_test)
                    metrics = binary_detection_metrics(y_test, y_pred, scores, avg_latency)

                    warning_messages = [str(item.message) for item in caught_warnings]
                    results.append(
                        {
                            **row_base,
                            **threshold_info,
                            "status": "ok",
                            "train_seconds": float(train_seconds),
                            "warning_count": len(warning_messages),
                            "warning_messages": warning_messages,
                            **metrics,
                        }
                    )
                except Exception as exc:
                    LOGGER.exception("Baseline failed: feature=%s model=%s", feature_name, model_name)
                    results.append(
                        {
                            **row_base,
                            "threshold_mode": threshold_mode,
                            "status": "failed",
                            "error": str(exc),
                        }
                    )

    return {
        "dataset": dataset,
        "random_seed": seed,
        "test_size": test_size,
        "split_mode": split_mode,
        "n_windows": int(len(windows)),
        "n_anomaly_windows": int(windows["label"].sum()),
        "n_normal_windows": int((windows["label"] == 0).sum()),
        "results": results,
    }
