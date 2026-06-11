from __future__ import annotations

import argparse
import logging
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.io import ensure_dir  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)

SAMPLES = {
    "HDFS_2k": {
        "url": "https://raw.githubusercontent.com/logpai/loghub/master/HDFS/HDFS_2k.log",
        "path": ROOT / "data" / "raw" / "HDFS" / "HDFS_2k.log",
    },
    "BGL_2k": {
        "url": "https://raw.githubusercontent.com/logpai/loghub/master/BGL/BGL_2k.log",
        "path": ROOT / "data" / "raw" / "BGL" / "BGL_2k.log",
    },
}


def _manual_instructions() -> str:
    return "\n".join(
        [
            "Manual download instructions:",
            "- Save https://raw.githubusercontent.com/logpai/loghub/master/HDFS/HDFS_2k.log to data/raw/HDFS/HDFS_2k.log",
            "- Save https://raw.githubusercontent.com/logpai/loghub/master/BGL/BGL_2k.log to data/raw/BGL/BGL_2k.log",
        ]
    )


def download_one(name: str, url: str, out_path: Path, overwrite: bool = False) -> None:
    ensure_dir(out_path.parent)
    if out_path.exists() and not overwrite:
        LOGGER.info("%s already exists at %s; keeping existing file.", name, out_path)
        return

    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
    try:
        LOGGER.info("Downloading %s from %s", name, url)
        urllib.request.urlretrieve(url, tmp_path)
        if tmp_path.stat().st_size == 0:
            raise RuntimeError(f"Downloaded empty file for {name}.")
        tmp_path.replace(out_path)
        LOGGER.info("Saved %s (%d bytes)", out_path, out_path.stat().st_size)
    except (urllib.error.URLError, OSError, RuntimeError) as exc:
        if tmp_path.exists():
            tmp_path.unlink()
        LOGGER.error("Failed to download %s: %s", name, exc)
        LOGGER.error(_manual_instructions())
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download LogHub 2k sample log files for Stage 1A.")
    parser.add_argument("--overwrite", action="store_true", help="Re-download even if files already exist.")
    args = parser.parse_args()
    configure_logging()
    for name, sample in SAMPLES.items():
        download_one(name, sample["url"], sample["path"], overwrite=args.overwrite)


if __name__ == "__main__":
    main()

