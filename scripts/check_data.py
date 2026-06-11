from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)

FILES = [
    ("sample", "HDFS_2k", ROOT / "data" / "raw" / "HDFS" / "HDFS_2k.log"),
    ("sample", "BGL_2k", ROOT / "data" / "raw" / "BGL" / "BGL_2k.log"),
    ("full", "HDFS.log", ROOT / "data" / "raw" / "HDFS" / "HDFS.log"),
    ("full", "HDFS anomaly labels", ROOT / "data" / "raw" / "HDFS" / "anomaly_label.csv"),
    ("full", "BGL.log", ROOT / "data" / "raw" / "BGL" / "BGL.log"),
]


def inspect_file(path: Path) -> dict:
    if not path.exists():
        return {"exists": False, "size_bytes": 0, "num_lines": None, "first_three_lines": []}
    first_three: list[str] = []
    num_lines = 0
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            num_lines += 1
            if len(first_three) < 3:
                first_three.append(line.rstrip("\n"))
    return {
        "exists": True,
        "size_bytes": path.stat().st_size,
        "num_lines": num_lines,
        "first_three_lines": first_three,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Check Stage 1A sample and full dataset file availability.")
    parser.parse_args()
    configure_logging()

    sample_available = []
    full_available = []
    full_missing = []

    for kind, label, path in FILES:
        info = inspect_file(path)
        status = "exists" if info["exists"] else "missing"
        LOGGER.info("[%s] %s: %s", kind, label, status)
        LOGGER.info("  path: %s", path)
        LOGGER.info("  size_bytes: %s", info["size_bytes"])
        LOGGER.info("  num_lines: %s", info["num_lines"] if info["num_lines"] is not None else "N/A")
        if info["exists"]:
            LOGGER.info("  first_three_lines:")
            for idx, line in enumerate(info["first_three_lines"], start=1):
                LOGGER.info("    %d: %s", idx, line)
        if kind == "sample" and info["exists"]:
            sample_available.append(label)
        if kind == "full" and info["exists"]:
            full_available.append(label)
        if kind == "full" and not info["exists"]:
            full_missing.append(label)

    LOGGER.info("Sample files available: %s", ", ".join(sample_available) if sample_available else "none")
    LOGGER.info("Full dataset files available: %s", ", ".join(full_available) if full_available else "none")
    LOGGER.info("Full dataset files missing: %s", ", ".join(full_missing) if full_missing else "none")


if __name__ == "__main__":
    main()

