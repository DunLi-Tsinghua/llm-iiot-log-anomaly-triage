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

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from src.models.baselines import run_baselines  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "full_public_benchmark_result"
VALIDATION_TYPE = "stage1b_plus_split_comparison"


def load_config(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_full_windows(dataset: str) -> tuple[Path, pd.DataFrame]:
    path = ROOT / "data" / "processed" / dataset / "windows.csv"
    path_text = str(path).lower()
    if "2k" in path_text or "sample" in path_text or "smoke" in path_text:
        raise ValueError(f"Refusing non-full windows path: {path}")
    if not path.exists():
        raise FileNotFoundError(f"Missing processed full windows file: {path}")
    windows = pd.read_csv(path)
    if "experiment_type" in windows.columns:
        bad = windows["experiment_type"].astype(str).str.contains("smoke|2k|sample", case=False, regex=True, na=False)
        if bad.any():
            raise ValueError(f"{path} contains smoke/sample rows; refusing split comparison.")
    return path, windows


def flatten_results(payloads: list[dict[str, Any]], metrics_dir: Path) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for payload in payloads:
        metrics_file = f"{payload['dataset'].lower()}_split_comparison.json"
        for result in payload.get("results", []):
            row = dict(result)
            confusion = row.pop("confusion_matrix", {}) or {}
            row["confusion_tn"] = confusion.get("tn")
            row["confusion_fp"] = confusion.get("fp")
            row["confusion_fn"] = confusion.get("fn")
            row["confusion_tp"] = confusion.get("tp")
            row["experiment_type"] = payload.get("experiment_type")
            row["validation_type"] = payload.get("validation_type")
            row["metrics_file"] = metrics_file
            row["generated_at_utc"] = payload.get("generated_at_utc")
            rows.append(row)
    return pd.DataFrame(rows)


def run_dataset(dataset: str, config: dict[str, Any], metrics_dir: Path) -> dict[str, Any]:
    windows_path, windows = load_full_windows(dataset)
    payload = {
        "dataset": dataset,
        "experiment_type": EXPERIMENT_TYPE,
        "validation_type": VALIDATION_TYPE,
        "input_file": str(windows_path),
        "generated_at_utc": utc_now_iso(),
        "split_modes": [],
        "results": [],
    }
    for split_mode in ["random", "chronological"]:
        LOGGER.info("Running %s split comparison for %s.", split_mode, dataset)
        split_payload = run_baselines(
            windows,
            dataset,
            config,
            split_mode=split_mode,
            isolation_threshold_modes=["default", "calibrated"],
        )
        split_payload["experiment_type"] = EXPERIMENT_TYPE
        split_payload["validation_type"] = VALIDATION_TYPE
        split_payload["input_file"] = str(windows_path)
        split_payload["generated_at_utc"] = payload["generated_at_utc"]
        for result in split_payload.get("results", []):
            result["experiment_type"] = EXPERIMENT_TYPE
            result["validation_type"] = VALIDATION_TYPE
        payload["split_modes"].append(
            {
                key: split_payload[key]
                for key in [
                    "split_mode",
                    "random_seed",
                    "test_size",
                    "n_windows",
                    "n_anomaly_windows",
                    "n_normal_windows",
                ]
            }
        )
        payload["results"].extend(split_payload["results"])

    ensure_dir(metrics_dir)
    metrics_path = metrics_dir / f"{dataset.lower()}_split_comparison.json"
    with metrics_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    LOGGER.info("Saved split comparison metrics to %s", metrics_path)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run random-vs-chronological full benchmark split validation.")
    parser.add_argument("--dataset", choices=["HDFS", "BGL", "all"], default="all")
    parser.add_argument("--config", type=Path, default=Path("baselines.json"))
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    args = parser.parse_args()

    configure_logging()
    config = load_config(args.config)
    datasets = ["HDFS", "BGL"] if args.dataset == "all" else [args.dataset]
    payloads = [run_dataset(dataset, config, args.metrics_dir) for dataset in datasets]
    table = flatten_results(payloads, args.metrics_dir)
    ensure_dir(args.tables_dir)
    table_path = args.tables_dir / "full_baseline_split_comparison.csv"
    table.to_csv(table_path, index=False)
    LOGGER.info("Saved split comparison table to %s", table_path)


if __name__ == "__main__":
    main()
