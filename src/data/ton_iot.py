from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from src.data.loghub import TEMPLATE_SEP

LOGGER = logging.getLogger(__name__)

LABEL_CANDIDATES = [
    "label",
    "Label",
    "LABEL",
    "class",
    "Class",
    "target",
    "Target",
    "attack",
    "Attack",
]
TYPE_CANDIDATES = ["type", "Type", "attack_type", "Attack", "category", "Category"]
DROP_COLUMNS = {"ts", "timestamp", "time", "date"}


def discover_csv_files(raw_dir: Path) -> list[Path]:
    return sorted(path for path in raw_dir.rglob("*.csv") if path.is_file())


def detect_label_column(columns: Iterable[str]) -> str | None:
    column_list = list(columns)
    for candidate in LABEL_CANDIDATES:
        if candidate in column_list:
            return candidate
    lower_map = {col.lower(): col for col in column_list}
    for candidate in LABEL_CANDIDATES:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None


def detect_type_column(columns: Iterable[str], label_col: str | None) -> str | None:
    column_list = [col for col in columns if col != label_col]
    for candidate in TYPE_CANDIDATES:
        if candidate in column_list:
            return candidate
    lower_map = {col.lower(): col for col in column_list}
    for candidate in TYPE_CANDIDATES:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None


def label_to_binary(value) -> int:
    if pd.isna(value):
        return 0
    text = str(value).strip().lower()
    if text in {"0", "normal", "benign", "none", "false", "no"}:
        return 0
    if text in {"1", "attack", "anomaly", "malicious", "true", "yes"}:
        return 1
    try:
        return 1 if float(text) > 0 else 0
    except ValueError:
        return 1


def stable_event_id(template: str) -> str:
    digest = hashlib.blake2b(template.encode("utf-8"), digest_size=8).hexdigest()
    return f"T_{digest}"


def row_template(row: pd.Series, feature_cols: list[str], type_col: str | None) -> str:
    pieces: list[str] = []
    if type_col and type_col in row.index and not pd.isna(row[type_col]):
        pieces.append(f"type={row[type_col]}")
    for col in feature_cols[:12]:
        value = row[col]
        if pd.isna(value):
            continue
        if isinstance(value, str):
            value_text = value.strip()
            if value_text:
                pieces.append(f"{col}={value_text}")
        elif np.issubdtype(type(value), np.number):
            pieces.append(f"{col}=<NUM>")
    return " ".join(pieces) if pieces else "ton_iot_record"


def dataframe_to_windows(df: pd.DataFrame, source_file: Path, label_col: str, window_size: int) -> pd.DataFrame:
    type_col = detect_type_column(df.columns, label_col)
    feature_cols = [
        col
        for col in df.columns
        if col != label_col and col != type_col and col.lower() not in DROP_COLUMNS
    ]
    labels = df[label_col].map(label_to_binary).astype(int)
    templates = [row_template(row, feature_cols, type_col) for _, row in df.iterrows()]
    event_ids = [stable_event_id(template) for template in templates]
    rows: list[dict] = []
    for start in range(0, len(df), window_size):
        end = min(start + window_size, len(df))
        if start >= end:
            continue
        chunk_labels = labels.iloc[start:end]
        chunk_templates = templates[start:end]
        chunk_event_ids = event_ids[start:end]
        rows.append(
            {
                "window_id": f"{source_file.stem}_w{window_size}_{len(rows):08d}",
                "source_file": str(source_file),
                "label": int(chunk_labels.max()),
                "num_events": int(end - start),
                "num_anomaly_rows": int(chunk_labels.sum()),
                "num_normal_rows": int((chunk_labels == 0).sum()),
                "event_id_sequence": " ".join(chunk_event_ids),
                "template_sequence": TEMPLATE_SEP.join(
                    template.replace(TEMPLATE_SEP, " ") for template in chunk_templates
                ),
            }
        )
    return pd.DataFrame(rows)

