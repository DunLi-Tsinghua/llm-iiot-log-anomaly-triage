from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.ton_iot import detect_label_column, discover_csv_files  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)

FULL_FILES = {
    "HDFS.log": ROOT / "data" / "raw" / "HDFS" / "HDFS.log",
    "HDFS anomaly_label.csv": ROOT / "data" / "raw" / "HDFS" / "anomaly_label.csv",
    "BGL.log": ROOT / "data" / "raw" / "BGL" / "BGL.log",
}


def inspect_text_file(path: Path, first_lines: int = 3) -> dict:
    if not path.exists():
        return {"exists": False, "size_bytes": 0, "num_lines": None, "first_lines": []}
    lines = []
    count = 0
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            count += 1
            if len(lines) < first_lines:
                lines.append(line.rstrip("\n"))
    return {"exists": True, "size_bytes": path.stat().st_size, "num_lines": count, "first_lines": lines}


def inspect_ton_csvs(raw_dir: Path) -> list[dict]:
    rows = []
    for path in discover_csv_files(raw_dir):
        try:
            import pandas as pd

            sample = pd.read_csv(path, nrows=5)
            label_col = detect_label_column(sample.columns)
            rows.append(
                {
                    "path": str(path),
                    "exists": True,
                    "size_bytes": path.stat().st_size,
                    "columns": list(sample.columns),
                    "detected_label_column": label_col,
                }
            )
        except Exception as exc:
            rows.append({"path": str(path), "exists": True, "error": str(exc)})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify availability of Stage 1B full benchmark raw files.")
    parser.add_argument("--ton_raw_dir", type=Path, default=ROOT / "data" / "raw" / "ToN_IoT")
    parser.add_argument("--out_json", type=Path, default=ROOT / "results" / "tables" / "full_data_verification.json")
    args = parser.parse_args()
    configure_logging()

    payload = {"generated_at_utc": utc_now_iso(), "files": {}, "ton_iot_csvs": []}
    for label, path in FULL_FILES.items():
        info = inspect_text_file(path)
        payload["files"][label] = {"path": str(path), **info}
        LOGGER.info("%s: %s", label, "available" if info["exists"] else "missing")
        LOGGER.info("  path=%s size=%s lines=%s", path, info["size_bytes"], info["num_lines"])

    payload["ton_iot_csvs"] = inspect_ton_csvs(args.ton_raw_dir) if args.ton_raw_dir.exists() else []
    if payload["ton_iot_csvs"]:
        LOGGER.info("ToN_IoT CSV files detected: %d", len(payload["ton_iot_csvs"]))
        for row in payload["ton_iot_csvs"]:
            LOGGER.info("  %s label_col=%s", row["path"], row.get("detected_label_column"))
    else:
        LOGGER.info("No ToN_IoT CSV files detected under %s", args.ton_raw_dir)

    ensure_dir(args.out_json.parent)
    with args.out_json.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    LOGGER.info("Saved verification report to %s", args.out_json)


if __name__ == "__main__":
    main()

