from __future__ import annotations

import argparse
import logging
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.io import ensure_dir  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)

DATASETS = {
    "HDFS": {
        "url": "https://zenodo.org/records/8196385/files/HDFS_v1.zip?download=1",
        "out_dir": ROOT / "data" / "raw" / "HDFS",
        "archive_name": "HDFS_v1.zip",
        "required": ["HDFS.log", "anomaly_label.csv"],
    },
    "BGL": {
        "url": "https://zenodo.org/records/8196385/files/BGL.zip?download=1",
        "out_dir": ROOT / "data" / "raw" / "BGL",
        "archive_name": "BGL.zip",
        "required": ["BGL.log"],
    },
}


def has_required_files(out_dir: Path, names: list[str]) -> bool:
    found = {path.name for path in out_dir.rglob("*") if path.is_file()}
    return all(name in found for name in names)


def download_dataset(dataset: str, keep_archive: bool = False, overwrite: bool = False) -> None:
    spec = DATASETS[dataset]
    out_dir = ensure_dir(spec["out_dir"])
    if has_required_files(out_dir, spec["required"]) and not overwrite:
        LOGGER.info("%s full files already available under %s", dataset, out_dir)
        return
    archive_path = out_dir / spec["archive_name"]
    tmp_path = archive_path.with_suffix(archive_path.suffix + ".tmp")
    try:
        LOGGER.info("Downloading %s full archive from %s", dataset, spec["url"])
        urllib.request.urlretrieve(spec["url"], tmp_path)
        tmp_path.replace(archive_path)
        LOGGER.info("Extracting %s", archive_path)
        with zipfile.ZipFile(archive_path) as archive:
            archive.extractall(out_dir)
        if not keep_archive:
            archive_path.unlink()
        if not has_required_files(out_dir, spec["required"]):
            raise RuntimeError(f"Archive extracted, but required files were not found: {spec['required']}")
        LOGGER.info("%s full files ready under %s", dataset, out_dir)
    except (urllib.error.URLError, OSError, RuntimeError, zipfile.BadZipFile) as exc:
        if tmp_path.exists():
            tmp_path.unlink()
        LOGGER.error("Failed to download/extract %s: %s", dataset, exc)
        LOGGER.error("Manual download URL: %s", spec["url"])
        LOGGER.error("Place required files under %s: %s", out_dir, ", ".join(spec["required"]))
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download full HDFS/BGL LogHub archives from Zenodo.")
    parser.add_argument("--dataset", choices=["HDFS", "BGL", "all"], required=True)
    parser.add_argument("--keep_archive", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    configure_logging()
    targets = ["HDFS", "BGL"] if args.dataset == "all" else [args.dataset]
    for dataset in targets:
        download_dataset(dataset, keep_archive=args.keep_archive, overwrite=args.overwrite)


if __name__ == "__main__":
    main()

