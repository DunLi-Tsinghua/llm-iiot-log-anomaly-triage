from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def update_dataset_summary(project_root: Path, row: dict[str, Any]) -> Path:
    """Upsert one dataset row in results/tables/dataset_summary.csv."""
    out_path = project_root / "results" / "tables" / "dataset_summary.csv"
    ensure_dir(out_path.parent)
    clean_row = {key: "" if value is None else value for key, value in row.items()}
    new_df = pd.DataFrame([clean_row])

    if out_path.exists():
        old_df = pd.read_csv(out_path, dtype=str)
        if "dataset" in old_df.columns and "dataset" in clean_row:
            old_df = old_df[old_df["dataset"] != str(clean_row["dataset"])]
        df = pd.concat([old_df, new_df], ignore_index=True, sort=False)
    else:
        df = new_df

    df.to_csv(out_path, index=False)
    return out_path

