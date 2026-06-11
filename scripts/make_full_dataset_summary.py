from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.io import ensure_dir  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "full_public_benchmark_result"
SUMMARY_COLUMNS = [
    "experiment_type",
    "dataset",
    "processed_file",
    "num_windows",
    "num_anomaly_windows",
    "num_normal_windows",
    "num_templates",
    "num_event_ids",
]


def summarize_windows(dataset: str, path: Path) -> dict | None:
    if not path.exists():
        return None
    df = pd.read_csv(path, usecols=lambda col: col in {"label", "event_id_sequence", "template_sequence"})
    templates = set()
    event_ids = set()
    for value in df.get("event_id_sequence", pd.Series(dtype=str)).fillna(""):
        event_ids.update(str(value).split())
    from src.data.loghub import TEMPLATE_SEP

    for value in df.get("template_sequence", pd.Series(dtype=str)).fillna(""):
        templates.update(item for item in str(value).split(TEMPLATE_SEP) if item)
    return {
        "experiment_type": EXPERIMENT_TYPE,
        "dataset": dataset,
        "processed_file": str(path),
        "num_windows": int(len(df)),
        "num_anomaly_windows": int(df["label"].astype(int).sum()),
        "num_normal_windows": int((df["label"].astype(int) == 0).sum()),
        "num_templates": len(templates),
        "num_event_ids": len(event_ids),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate full benchmark dataset summary from processed windows.")
    parser.add_argument("--out_csv", type=Path, default=ROOT / "results" / "tables" / "dataset_summary_full.csv")
    args = parser.parse_args()
    configure_logging()
    rows = []
    for dataset in ["HDFS", "BGL", "ToN_IoT"]:
        row = summarize_windows(dataset, ROOT / "data" / "processed" / dataset / "windows.csv")
        if row is not None:
            rows.append(row)
    ensure_dir(args.out_csv.parent)
    pd.DataFrame(rows, columns=SUMMARY_COLUMNS).to_csv(args.out_csv, index=False)
    LOGGER.info("Saved full dataset summary table to %s", args.out_csv)


if __name__ == "__main__":
    main()
