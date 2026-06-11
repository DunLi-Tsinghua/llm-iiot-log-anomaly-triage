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
EXPERIMENT_TYPE = "smoke_test_only_not_final_paper_result"


def summarize_hdfs(path: Path, raw_file: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Missing parsed HDFS_2k file: {path}. Run python scripts/prepare_hdfs_sample.py first.")
    df = pd.read_csv(path)
    return {
        "experiment_type": EXPERIMENT_TYPE,
        "dataset": "HDFS_2k",
        "file_name": str(raw_file),
        "num_lines": int(len(df)),
        "num_templates": int(df["normalized_template"].nunique()) if "normalized_template" in df else 0,
        "num_event_ids": int(df["event_id"].nunique()) if "event_id" in df else 0,
        "num_anomaly_lines": "",
        "num_normal_lines": "",
        "label_source": "not used in smoke test; HDFS requires block/session-level label alignment",
        "usage_note": "parsing-only smoke test",
    }


def summarize_bgl(path: Path, raw_file: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Missing parsed BGL_2k file: {path}. Run python scripts/prepare_bgl_sample.py first.")
    df = pd.read_csv(path)
    return {
        "experiment_type": EXPERIMENT_TYPE,
        "dataset": "BGL_2k",
        "file_name": str(raw_file),
        "num_lines": int(len(df)),
        "num_templates": int(df["normalized_template"].nunique()) if "normalized_template" in df else 0,
        "num_event_ids": int(df["event_id"].nunique()) if "event_id" in df else 0,
        "num_anomaly_lines": int(df["label"].sum()) if "label" in df else "",
        "num_normal_lines": int((df["label"] == 0).sum()) if "label" in df else "",
        "label_source": "first column: '-' normal, otherwise alert/anomaly",
        "usage_note": "preliminary baseline smoke test only",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Stage 1A sample dataset summary table.")
    parser.add_argument("--hdfs_parsed", type=Path, default=ROOT / "data" / "processed" / "HDFS" / "hdfs_2k_parsed.csv")
    parser.add_argument("--bgl_parsed", type=Path, default=ROOT / "data" / "processed" / "BGL" / "bgl_2k_parsed.csv")
    parser.add_argument("--hdfs_raw", type=Path, default=ROOT / "data" / "raw" / "HDFS" / "HDFS_2k.log")
    parser.add_argument("--bgl_raw", type=Path, default=ROOT / "data" / "raw" / "BGL" / "BGL_2k.log")
    parser.add_argument(
        "--out_csv",
        type=Path,
        default=ROOT / "results" / "tables" / "dataset_summary_sample.csv",
    )
    args = parser.parse_args()
    configure_logging()
    try:
        rows = [
            summarize_hdfs(args.hdfs_parsed, args.hdfs_raw),
            summarize_bgl(args.bgl_parsed, args.bgl_raw),
        ]
        ensure_dir(args.out_csv.parent)
        pd.DataFrame(rows).to_csv(args.out_csv, index=False)
        LOGGER.info("Saved sample dataset summary table to %s", args.out_csv)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
