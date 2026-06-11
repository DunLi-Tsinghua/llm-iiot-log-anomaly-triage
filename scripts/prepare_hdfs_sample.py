from __future__ import annotations

import argparse
import logging
import re
import sys
from pathlib import Path

import pandas as pd
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.parsing.template_parser import parse_log_line  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
BLOCK_RE = re.compile(r"\bblk_-?\d+(?:\.\w+)?\b")
EXPERIMENT_TYPE = "smoke_test_only_not_final_paper_result"


def prepare_hdfs_sample(input_path: Path, out_path: Path, summary_path: Path) -> None:
    if not input_path.exists():
        raise FileNotFoundError(
            f"Missing HDFS sample file: {input_path}. Run python scripts/download_samples.py first."
        )
    ensure_dir(out_path.parent)
    rows: list[dict] = []
    with input_path.open("r", encoding="utf-8", errors="replace") as handle:
        for line_id, line in enumerate(tqdm(handle, desc="Parsing HDFS_2k", unit="line"), start=1):
            parsed = parse_log_line(line)
            block_ids = BLOCK_RE.findall(parsed["original_line"])
            rows.append(
                {
                    "experiment_type": EXPERIMENT_TYPE,
                    "line_id": line_id,
                    "timestamp": parsed["timestamp"],
                    "log_level": parsed["log_level"],
                    "message": parsed["message"],
                    "normalized_template": parsed["normalized_template"],
                    "event_id": parsed["event_id"],
                    "block_ids": " ".join(dict.fromkeys(block_ids)),
                    "num_block_ids": len(set(block_ids)),
                    "original_line": parsed["original_line"],
                }
            )

    df = pd.DataFrame(rows)
    df.to_csv(out_path, index=False)
    ensure_dir(summary_path.parent)
    summary = pd.DataFrame(
        [
            {
                "experiment_type": EXPERIMENT_TYPE,
                "dataset": "HDFS_2k",
                "file_name": str(input_path),
                "num_lines": len(df),
                "num_templates": int(df["normalized_template"].nunique()) if not df.empty else 0,
                "num_event_ids": int(df["event_id"].nunique()) if not df.empty else 0,
                "num_lines_with_block_ids": int((df["num_block_ids"] > 0).sum()) if not df.empty else 0,
                "num_unique_block_ids": int(
                    len({block_id for value in df.get("block_ids", []) for block_id in str(value).split()})
                )
                if not df.empty
                else 0,
                "generated_at_utc": utc_now_iso(),
                "usage_note": "parsing-only smoke test",
            }
        ]
    )
    summary.to_csv(summary_path, index=False)
    LOGGER.info("Saved HDFS sample parsed data to %s", out_path)
    LOGGER.info("Saved HDFS sample parse summary to %s", summary_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare LogHub HDFS_2k as a parsing-only smoke test.")
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "raw" / "HDFS" / "HDFS_2k.log")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "processed" / "HDFS" / "hdfs_2k_parsed.csv")
    parser.add_argument(
        "--summary",
        type=Path,
        default=ROOT / "results" / "tables" / "hdfs_2k_sample_parse_summary.csv",
    )
    args = parser.parse_args()
    configure_logging()
    try:
        prepare_hdfs_sample(args.input, args.output, args.summary)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

