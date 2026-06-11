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


def load_config(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def full_windows_path(dataset: str) -> Path:
    return ROOT / "data" / "processed" / dataset / "windows.csv"


def run_one(dataset: str, config: dict[str, Any], metrics_dir: Path) -> Path:
    windows_path = full_windows_path(dataset)
    if not windows_path.exists():
        raise FileNotFoundError(f"Missing processed full benchmark windows: {windows_path}")
    windows = pd.read_csv(windows_path)
    if "experiment_type" in windows.columns:
        bad = windows["experiment_type"].astype(str).str.contains("smoke_test", na=False)
        if bad.any():
            raise ValueError(f"{windows_path} contains smoke-test rows; refusing full benchmark run.")
    payload = run_baselines(windows, dataset, config)
    payload["experiment_type"] = EXPERIMENT_TYPE
    payload["input_file"] = str(windows_path)
    payload["generated_at_utc"] = utc_now_iso()
    for result in payload.get("results", []):
        result["experiment_type"] = EXPERIMENT_TYPE
    ensure_dir(metrics_dir)
    metrics_path = metrics_dir / f"{dataset.lower()}_full_benchmarks.json"
    with metrics_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    LOGGER.info("Saved full benchmark metrics to %s", metrics_path)
    return metrics_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full public benchmark baselines on prepared datasets.")
    parser.add_argument("--dataset", choices=["HDFS", "BGL", "ToN_IoT", "all"], required=True)
    parser.add_argument("--config", type=Path, default=Path("baselines.json"))
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    args = parser.parse_args()
    configure_logging()
    try:
        config = load_config(args.config)
        datasets = ["HDFS", "BGL", "ToN_IoT"] if args.dataset == "all" else [args.dataset]
        for dataset in datasets:
            run_one(dataset, config, args.metrics_dir)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

