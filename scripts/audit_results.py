from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
FULL = "full_public_benchmark_result"
SMOKE = "smoke_test_only_not_final_paper_result"


def audit_full_table(path: Path) -> None:
    if not path.exists():
        LOGGER.warning("Full benchmark table does not exist yet: %s", path)
        return
    df = pd.read_csv(path)
    if df.empty:
        LOGGER.warning("Full benchmark table is empty: %s", path)
        return
    if "experiment_type" not in df.columns:
        raise ValueError(f"{path} has no experiment_type column.")
    bad = df[df["experiment_type"] != FULL]
    if not bad.empty:
        raise ValueError(f"{path} contains non-full rows, including: {bad['experiment_type'].unique().tolist()}")
    LOGGER.info("Full table audit passed: %s rows in %s", len(df), path)


def audit_json_metrics(metrics_dir: Path) -> None:
    for path in metrics_dir.glob("*_full_benchmarks.json"):
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("experiment_type") != FULL:
            raise ValueError(f"{path} is not tagged {FULL}")
        text = path.read_text(encoding="utf-8")
        if SMOKE in text:
            raise ValueError(f"{path} contains smoke-test marker.")
    LOGGER.info("Full JSON metric audit passed in %s", metrics_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit that smoke-test outputs are not mixed into full benchmark outputs.")
    parser.add_argument("--full_table", type=Path, default=ROOT / "results" / "tables" / "full_benchmark_results.csv")
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    args = parser.parse_args()
    configure_logging()
    try:
        audit_full_table(args.full_table)
        audit_json_metrics(args.metrics_dir)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

