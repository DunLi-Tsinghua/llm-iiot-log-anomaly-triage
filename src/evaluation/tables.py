from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


def _flatten_result(result: dict[str, Any]) -> dict[str, Any]:
    flat = dict(result)
    cm = flat.pop("confusion_matrix", None)
    if isinstance(cm, dict):
        for key, value in cm.items():
            flat[f"confusion_{key}"] = value
    return flat


def load_baseline_metrics(metrics_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(metrics_dir.glob("*_baselines.json")):
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        generated_at = payload.get("generated_at_utc")
        for result in payload.get("results", []):
            rows.append(
                {
                    "metrics_file": path.name,
                    "generated_at_utc": generated_at,
                    **_flatten_result(result),
                }
            )
    return rows


def write_baseline_results_table(metrics_dir: Path, out_csv: Path) -> Path:
    rows = load_baseline_metrics(metrics_dir)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    if not df.empty:
        preferred = [
            "dataset",
            "feature",
            "model",
            "status",
            "accuracy",
            "precision",
            "recall",
            "f1",
            "roc_auc",
            "pr_auc",
            "avg_inference_latency_seconds_per_window",
            "confusion_tn",
            "confusion_fp",
            "confusion_fn",
            "confusion_tp",
            "n_train_windows",
            "n_test_windows",
            "n_train_anomaly",
            "n_test_anomaly",
            "n_features",
            "train_seconds",
            "error",
            "metrics_file",
            "generated_at_utc",
        ]
        ordered = [col for col in preferred if col in df.columns]
        ordered.extend([col for col in df.columns if col not in ordered])
        df = df[ordered]
    df.to_csv(out_csv, index=False)
    return out_csv

