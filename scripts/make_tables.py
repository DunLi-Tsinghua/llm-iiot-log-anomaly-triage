from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluation.tables import write_baseline_results_table  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate CSV tables from saved metric JSON files.")
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    parser.add_argument("--out_csv", type=Path, default=ROOT / "results" / "tables" / "baseline_results.csv")
    args = parser.parse_args()
    configure_logging()
    try:
        table_path = write_baseline_results_table(args.metrics_dir, args.out_csv)
        LOGGER.info("Wrote %s", table_path)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
