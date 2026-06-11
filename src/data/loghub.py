from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

TEMPLATE_SEP = " ||| "
HDFS_BLOCK_RE = re.compile(r"\bblk_-?\d+(?:\.\w+)?\b")
HDFS_RE = re.compile(
    r"^(?P<date>\d{6})\s+"
    r"(?P<time>\d{6})\s+"
    r"(?P<pid>\d+)\s+"
    r"(?P<level>[A-Z]+)\s+"
    r"(?P<component>[^:]+):\s*"
    r"(?P<content>.*)$"
)


def event_sequence_join(items: list[str]) -> str:
    return " ".join(items)


def template_sequence_join(items: list[str]) -> str:
    return TEMPLATE_SEP.join(item.replace(TEMPLATE_SEP, " ") for item in items)


def sequence_from_event_ids(event_ids: list[str], id_to_template: dict[str, str]) -> str:
    return template_sequence_join([id_to_template[event_id] for event_id in event_ids])


def _recursive_file(raw_dir: Path, names: list[str]) -> Path | None:
    lowered = {name.lower() for name in names}
    for path in raw_dir.rglob("*"):
        if path.is_file() and path.name.lower() in lowered:
            return path
    return None


def find_hdfs_log(raw_dir: Path) -> Path | None:
    return _recursive_file(raw_dir, ["HDFS.log"])


def find_hdfs_sample_log(raw_dir: Path) -> Path | None:
    return _recursive_file(raw_dir, ["HDFS_2k.log"])


def find_hdfs_labels(raw_dir: Path) -> Path | None:
    exact = _recursive_file(
        raw_dir,
        ["anomaly_label.csv", "HDFS.anomaly_label.csv", "HDFS_anomaly_label.csv"],
    )
    if exact:
        return exact
    for path in raw_dir.rglob("*.csv"):
        name = path.name.lower()
        if "label" in name and "hdfs" in name:
            return path
    return None


def find_bgl_log(raw_dir: Path) -> Path | None:
    return _recursive_file(raw_dir, ["BGL.log"])


def find_bgl_sample_log(raw_dir: Path) -> Path | None:
    return _recursive_file(raw_dir, ["BGL_2k.log"])


def hdfs_missing_message(raw_dir: Path) -> str:
    return (
        f"Missing HDFS raw data under {raw_dir}. Expected HDFS.log and "
        "anomaly_label.csv from LogHub HDFS_v1. Download manually from "
        "https://zenodo.org/records/8196385/files/HDFS_v1.zip?download=1 "
        "or run scripts/download_loghub.py --dataset HDFS --out_dir data/raw/HDFS."
    )


def bgl_missing_message(raw_dir: Path) -> str:
    return (
        f"Missing BGL raw data under {raw_dir}. Expected BGL.log from LogHub. "
        "Download manually from "
        "https://zenodo.org/records/8196385/files/BGL.zip?download=1 "
        "or run scripts/download_loghub.py --dataset BGL --out_dir data/raw/BGL."
    )


def label_to_binary(value: Any) -> int:
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "anomaly", "anomalous", "abnormal", "alert"}:
        return 1
    return 0


def load_hdfs_labels(path: Path) -> dict[str, int]:
    df = pd.read_csv(path)
    lower_to_col = {col.lower(): col for col in df.columns}
    block_col = lower_to_col.get("blockid") or lower_to_col.get("block_id")
    label_col = lower_to_col.get("label") or lower_to_col.get("labels")
    if block_col is None or label_col is None:
        raise ValueError(
            f"Cannot parse {path}. Expected columns like BlockId and Label; "
            f"found {list(df.columns)}."
        )
    labels = {
        str(row[block_col]).strip(): label_to_binary(row[label_col])
        for _, row in df.iterrows()
    }
    if not labels:
        raise ValueError(f"No HDFS labels were loaded from {path}.")
    return labels


def parse_hdfs_timestamp(date_text: str, time_text: str) -> str | None:
    try:
        dt = datetime.strptime(f"{date_text}{time_text}", "%y%m%d%H%M%S")
        return dt.replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return None


def parse_hdfs_line(line: str) -> dict[str, str | None]:
    match = HDFS_RE.match(line)
    if not match:
        return {
            "date": None,
            "time": None,
            "timestamp": None,
            "pid": None,
            "level": None,
            "component": None,
            "content": line.strip(),
        }
    data = match.groupdict()
    return {
        "date": data["date"],
        "time": data["time"],
        "timestamp": parse_hdfs_timestamp(data["date"], data["time"]),
        "pid": data["pid"],
        "level": data["level"],
        "component": data["component"],
        "content": data["content"],
    }


def extract_hdfs_block_ids(text: str) -> list[str]:
    return list(dict.fromkeys(HDFS_BLOCK_RE.findall(text)))


def parse_bgl_line(line: str) -> dict[str, str | int | None]:
    parts = line.rstrip("\n").split(maxsplit=9)
    if len(parts) < 10:
        return {
            "raw_label": None,
            "label": None,
            "timestamp_epoch": None,
            "date": None,
            "node": None,
            "time": None,
            "node_repeat": None,
            "type": None,
            "component": None,
            "level": None,
            "content": line.strip(),
        }
    raw_label, ts, date, node, time_text, node_repeat, typ, component, level, content = parts
    try:
        timestamp_epoch = int(ts)
    except ValueError:
        timestamp_epoch = None
    return {
        "raw_label": raw_label,
        "label": 0 if raw_label == "-" else 1,
        "timestamp_epoch": timestamp_epoch,
        "date": date,
        "node": node,
        "time": time_text,
        "node_repeat": node_repeat,
        "type": typ,
        "component": component,
        "level": level,
        "content": content,
    }


def parse_bgl_line_v2(line: str) -> dict[str, str | int | None]:
    parts = line.rstrip("\n").split(maxsplit=9)
    if len(parts) < 9:
        return {
            "raw_label": None,
            "label": None,
            "timestamp_epoch": None,
            "date": None,
            "node": None,
            "time": None,
            "node_repeat": None,
            "type": None,
            "component": None,
            "level": None,
            "content": line.strip(),
        }
    if len(parts) == 9:
        raw_label, ts, date, node, time_text, node_repeat, typ, component, level = parts
        content = ""
    else:
        raw_label, ts, date, node, time_text, node_repeat, typ, component, level, content = parts
    try:
        timestamp_epoch = int(ts)
    except ValueError:
        timestamp_epoch = None
    return {
        "raw_label": raw_label,
        "label": 0 if raw_label == "-" else 1,
        "timestamp_epoch": timestamp_epoch,
        "date": date,
        "node": node,
        "time": time_text,
        "node_repeat": node_repeat,
        "type": typ,
        "component": component,
        "level": level,
        "content": content,
    }


def epoch_to_iso(timestamp_epoch: int | None) -> str | None:
    if timestamp_epoch is None:
        return None
    return datetime.fromtimestamp(timestamp_epoch, tz=timezone.utc).isoformat()
