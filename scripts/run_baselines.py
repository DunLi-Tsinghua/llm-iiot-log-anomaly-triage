from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluation.tables import write_baseline_results_table  # noqa: E402
from src.models.baselines import run_baselines  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run lightweight baseline models on processed log windows.")
    parser.add_argument("--dataset", choices=["HDFS", "BGL"], required=True)
    parser.add_argument("--processed_root", type=Path, default=ROOT / "data" / "processed")
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "baselines.json")
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    args = parser.parse_args()

    configure_logging()
    try:
        config = load_config(args.config)
        processed_dir = args.processed_root / args.dataset
        windows_path = processed_dir / "windows.csv"
        if not windows_path.exists():
            raise FileNotFoundError(
                f"Missing processed windows: {windows_path}. Run "
                f"python scripts/prepare_{args.dataset.lower()}.py first."
            )

        LOGGER.info("Loading processed windows from %s", windows_path)
        windows = pd.read_csv(windows_path)
        payload = run_baselines(windows, args.dataset, config)
        payload["processed_windows_file"] = str(windows_path)
        payload["generated_at_utc"] = utc_now_iso()

        ensure_dir(args.metrics_dir)
        metrics_path = args.metrics_dir / f"{args.dataset.lower()}_baselines.json"
        with metrics_path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        LOGGER.info("Saved baseline metrics to %s", metrics_path)

        table_path = write_baseline_results_table(args.metrics_dir, args.tables_dir / "baseline_results.csv")
        LOGGER.info("Updated baseline results table at %s", table_path)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
