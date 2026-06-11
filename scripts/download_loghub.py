from __future__ import annotations

import argparse
import logging
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.io import ensure_dir  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)

URLS = {
    "HDFS": "https://zenodo.org/records/8196385/files/HDFS_v1.zip?download=1",
    "BGL": "https://zenodo.org/records/8196385/files/BGL.zip?download=1",
}


def download_and_extract(dataset: str, out_dir: Path, keep_archive: bool = False) -> None:
    ensure_dir(out_dir)
    archive_path = out_dir / f"{dataset}.zip"
    url = URLS[dataset]
    LOGGER.info("Downloading %s from %s", dataset, url)
    urllib.request.urlretrieve(url, archive_path)
    LOGGER.info("Extracting %s to %s", archive_path, out_dir)
    with zipfile.ZipFile(archive_path) as archive:
        archive.extractall(out_dir)
    if not keep_archive:
        archive_path.unlink()
    LOGGER.info("Done. Inspect %s and run the corresponding prepare script.", out_dir)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Optional helper for downloading public LogHub archives from Zenodo."
    )
    parser.add_argument("--dataset", choices=sorted(URLS), required=True)
    parser.add_argument("--out_dir", type=Path, required=True)
    parser.add_argument("--keep_archive", action="store_true")
    args = parser.parse_args()
    configure_logging()
    try:
        download_and_extract(args.dataset, args.out_dir, args.keep_archive)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
