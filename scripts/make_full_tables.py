from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.io import ensure_dir  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "full_public_benchmark_result"
FULL_RESULT_COLUMNS = [
    "experiment_type",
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


def flatten_result(result: dict[str, Any]) -> dict[str, Any]:
    flat = dict(result)
    cm = flat.pop("confusion_matrix", None)
    if isinstance(cm, dict):
        for key, value in cm.items():
            flat[f"confusion_{key}"] = value
    return flat


def load_full_rows(metrics_dir: Path) -> list[dict[str, Any]]:
    rows = []
    for path in sorted(metrics_dir.glob("*_full_benchmarks.json")):
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("experiment_type") != EXPERIMENT_TYPE:
            raise ValueError(f"{path} is not tagged as {EXPERIMENT_TYPE}")
        for result in payload.get("results", []):
            rows.append(
                {
                    "experiment_type": payload["experiment_type"],
                    "metrics_file": path.name,
                    "generated_at_utc": payload.get("generated_at_utc"),
                    **flatten_result(result),
                }
            )
    return rows


def write_table(metrics_dir: Path, out_csv: Path) -> Path:
    rows = load_full_rows(metrics_dir)
    ensure_dir(out_csv.parent)
    df = pd.DataFrame(rows, columns=FULL_RESULT_COLUMNS if not rows else None)
    if not df.empty:
        preferred = FULL_RESULT_COLUMNS
        ordered = [col for col in preferred if col in df.columns]
        ordered.extend([col for col in df.columns if col not in ordered])
        df = df[ordered]
    df.to_csv(out_csv, index=False)
    return out_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate full benchmark result table from full benchmark JSON metrics.")
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    parser.add_argument("--out_csv", type=Path, default=ROOT / "results" / "tables" / "full_benchmark_results.csv")
    args = parser.parse_args()
    configure_logging()
    try:
        table = write_table(args.metrics_dir, args.out_csv)
        LOGGER.info("Saved full benchmark results table to %s", table)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
