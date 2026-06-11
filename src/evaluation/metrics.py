from __future__ import annotations

import math
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def binary_detection_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    scores: np.ndarray | None,
    avg_latency_seconds: float,
) -> dict[str, Any]:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    metrics: dict[str, Any] = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": None,
        "pr_auc": None,
        "avg_inference_latency_seconds_per_window": float(avg_latency_seconds),
        "confusion_matrix": {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
    }
    if scores is not None and len(np.unique(y_true)) > 1:
        try:
            roc_auc = roc_auc_score(y_true, scores)
            metrics["roc_auc"] = None if math.isnan(roc_auc) else float(roc_auc)
        except ValueError:
            metrics["roc_auc"] = None
        try:
            pr_auc = average_precision_score(y_true, scores)
            metrics["pr_auc"] = None if math.isnan(pr_auc) else float(pr_auc)
        except ValueError:
            metrics["pr_auc"] = None
    return metrics

