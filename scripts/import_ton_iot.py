from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.ton_iot import dataframe_to_windows, detect_label_column, discover_csv_files, label_to_binary  # noqa: E402
from src.utils.io import ensure_dir, update_dataset_summary, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "full_public_benchmark_result"


def import_ton_iot(raw_dir: Path, out_dir: Path, window_size: int, max_rows_per_file: int | None = None) -> None:
    csv_files = discover_csv_files(raw_dir)
    if not csv_files:
        raise FileNotFoundError(
            f"No ToN_IoT CSV files found under {raw_dir}. Place official/public processed or Train_Test CSV files there."
        )

    ensure_dir(out_dir)
    all_windows = []
    manifest_rows = []
    total_rows = 0
    total_anomaly = 0
    for csv_path in csv_files:
        LOGGER.info("Reading ToN_IoT CSV %s", csv_path)
        df = pd.read_csv(csv_path, nrows=max_rows_per_file)
        label_col = detect_label_column(df.columns)
        if label_col is None:
            raise ValueError(f"Could not detect a label column in {csv_path}. Columns: {list(df.columns)}")
        labels = df[label_col].map(label_to_binary).astype(int)
        windows = dataframe_to_windows(df, csv_path, label_col, window_size)
        windows.insert(0, "experiment_type", EXPERIMENT_TYPE)
        all_windows.append(windows)
        total_rows += len(df)
        total_anomaly += int(labels.sum())
        manifest_rows.append(
            {
                "source_file": str(csv_path),
                "num_rows": len(df),
                "label_column": label_col,
                "num_anomaly_rows": int(labels.sum()),
                "num_normal_rows": int((labels == 0).sum()),
                "num_windows": len(windows),
            }
        )

    combined = pd.concat(all_windows, ignore_index=True)
    windows_path = out_dir / "windows.csv"
    manifest_path = out_dir / "import_manifest.csv"
    combined.to_csv(windows_path, index=False)
    pd.DataFrame(manifest_rows).to_csv(manifest_path, index=False)

    update_dataset_summary(
        ROOT,
        {
            "experiment_type": EXPERIMENT_TYPE,
            "dataset": "ToN_IoT",
            "raw_log_file": str(raw_dir),
            "label_file": "detected CSV label columns",
            "window_type": f"row_windows_{window_size}",
            "n_log_lines": total_rows,
            "n_windows": len(combined),
            "n_normal_windows": int((combined["label"] == 0).sum()),
            "n_anomaly_windows": int(combined["label"].sum()),
            "n_anomaly_events": total_anomaly,
            "n_source_csv_files": len(csv_files),
            "parser": "official_processed_csv_manual_import",
            "generated_at_utc": utc_now_iso(),
        },
    )
    LOGGER.info("Saved ToN_IoT windows to %s", windows_path)
    LOGGER.info("Saved ToN_IoT import manifest to %s", manifest_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Import official/public ToN_IoT processed or Train_Test CSV files.")
    parser.add_argument("--raw_dir", type=Path, default=ROOT / "data" / "raw" / "ToN_IoT")
    parser.add_argument("--out_dir", type=Path, default=ROOT / "data" / "processed" / "ToN_IoT")
    parser.add_argument("--window_size", type=int, default=1)
    parser.add_argument("--max_rows_per_file", type=int, default=None, help="Optional dev-only limit; omit for full benchmark.")
    args = parser.parse_args()
    configure_logging()
    try:
        import_ton_iot(args.raw_dir, args.out_dir, args.window_size, args.max_rows_per_file)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

