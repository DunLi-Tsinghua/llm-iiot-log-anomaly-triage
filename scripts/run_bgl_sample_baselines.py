from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.models.baselines import run_baselines  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "smoke_test_only_not_final_paper_result"


def resolve_config(path: Path) -> Path:
    if path.exists():
        return path
    fallback = ROOT / "configs" / path.name
    if fallback.exists():
        return fallback
    raise FileNotFoundError(f"Missing config file: {path}. Also checked {fallback}.")


def load_config(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    LOGGER.info("Using baseline config %s", resolved)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _flatten_result(result: dict[str, Any]) -> dict[str, Any]:
    flat = dict(result)
    cm = flat.pop("confusion_matrix", None)
    if isinstance(cm, dict):
        for key, value in cm.items():
            flat[f"confusion_{key}"] = value
    return flat


def regenerate_table(metrics_dir: Path, out_csv: Path) -> Path:
    rows: list[dict[str, Any]] = []
    for path in sorted(metrics_dir.glob("bgl_2k_sample_baselines_w*.json")):
        match = re.search(r"_w(\d+)\.json$", path.name)
        window_size = int(match.group(1)) if match else None
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        for result in payload.get("results", []):
            rows.append(
                {
                    "experiment_type": payload.get("experiment_type", EXPERIMENT_TYPE),
                    "window_size": payload.get("window_size", window_size),
                    "metrics_file": path.name,
                    "generated_at_utc": payload.get("generated_at_utc"),
                    **_flatten_result(result),
                }
            )
    ensure_dir(out_csv.parent)
    df = pd.DataFrame(rows)
    if not df.empty:
        preferred = [
            "experiment_type",
            "dataset",
            "window_size",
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


def run_bgl_sample(window_size: int, config_path: Path, processed_dir: Path, metrics_dir: Path, table_path: Path) -> None:
    windows_path = processed_dir / f"bgl_2k_windows_w{window_size}.csv"
    if not windows_path.exists():
        raise FileNotFoundError(
            f"Missing BGL_2k window file: {windows_path}. Run python scripts/prepare_bgl_sample.py first."
        )
    config = load_config(config_path)
    windows = pd.read_csv(windows_path)
    payload = run_baselines(windows, f"BGL_2k_w{window_size}", config)
    payload["experiment_type"] = EXPERIMENT_TYPE
    payload["window_size"] = window_size
    payload["input_file"] = str(windows_path)
    payload["generated_at_utc"] = utc_now_iso()
    for result in payload.get("results", []):
        result["experiment_type"] = EXPERIMENT_TYPE
        result["window_size"] = window_size

    ensure_dir(metrics_dir)
    metrics_path = metrics_dir / f"bgl_2k_sample_baselines_w{window_size}.json"
    with metrics_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    LOGGER.info("Saved BGL_2k sample baseline metrics to %s", metrics_path)
    table = regenerate_table(metrics_dir, table_path)
    LOGGER.info("Updated BGL_2k sample baseline table at %s", table)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run preliminary smoke-test baselines on BGL_2k windows only.")
    parser.add_argument("--window_size", type=int, choices=[20, 50], required=True)
    parser.add_argument("--config", type=Path, default=Path("baselines.json"))
    parser.add_argument("--processed_dir", type=Path, default=ROOT / "data" / "processed" / "BGL")
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    parser.add_argument(
        "--table_path",
        type=Path,
        default=ROOT / "results" / "tables" / "bgl_2k_sample_baseline_results.csv",
    )
    args = parser.parse_args()
    configure_logging()
    try:
        run_bgl_sample(args.window_size, args.config, args.processed_dir, args.metrics_dir, args.table_path)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

