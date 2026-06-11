from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

LOG_LEVELS = ("TRACE", "DEBUG", "INFO", "WARN", "WARNING", "ERROR", "FATAL", "CRITICAL")
LEVEL_RE = re.compile(r"\b(" + "|".join(LOG_LEVELS) + r")\b", re.IGNORECASE)

HDFS_LINE_RE = re.compile(
    r"^(?P<date>\d{6})\s+"
    r"(?P<time>\d{6})\s+"
    r"(?P<pid>\d+)\s+"
    r"(?P<level>[A-Z]+)\s+"
    r"(?P<component>[^:]+):\s*"
    r"(?P<message>.*)$"
)
BGL_LINE_RE = re.compile(
    r"^(?P<label>\S+)\s+"
    r"(?P<epoch>\d{10})\s+"
    r"(?P<date>\d{4}\.\d{2}\.\d{2})\s+"
    r"(?P<node>\S+)\s+"
    r"(?P<time>\d{4}-\d{2}-\d{2}-\d{2}\.\d{2}\.\d{2}(?:\.\d+)?)\s+"
    r"(?P<node_repeat>\S+)\s+"
    r"(?P<type>\S+)\s+"
    r"(?P<component>\S+)\s+"
    r"(?P<level>[A-Z]+)\s+"
    r"(?P<message>.*)$"
)

NORMALIZATION_PATTERNS = [
    # UUIDs before generic hex/number handling.
    re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"),
    re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b"),
    re.compile(r"\bblk_-?\d+(?:\.\w+)?\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}[ T-]\d{2}[:.]\d{2}[:.]\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b"),
    re.compile(r"\b\d{4}[./-]\d{2}[./-]\d{2}\b"),
    re.compile(r"\b\d{2}:\d{2}:\d{2}(?:[.,]\d+)?\b"),
    re.compile(r"\b\d{6}\s+\d{6}\b"),
    re.compile(r"\b0x[0-9A-Fa-f]+\b"),
    re.compile(r"(?<!\w)/(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+"),
    re.compile(r"\b[A-Za-z]:\\(?:[^\\\s]+\\)*[^\\\s]*"),
    re.compile(r"(?<![A-Za-z<])[-+]?\d+(?:\.\d+)?(?![A-Za-z>])"),
]


def stable_event_id(template: str) -> str:
    digest = hashlib.blake2b(template.encode("utf-8"), digest_size=8).hexdigest()
    return f"E_{digest}"


def normalize_template(message: str) -> str:
    template = message.strip()
    for pattern in NORMALIZATION_PATTERNS:
        template = pattern.sub("<*>", template)
    template = re.sub(r"\s+", " ", template)
    template = re.sub(r"(?:<\*>\s*){3,}", "<*> ", template).strip()
    return template or "<EMPTY>"


def _parse_hdfs_timestamp(date_text: str, time_text: str) -> str | None:
    try:
        dt = datetime.strptime(f"{date_text}{time_text}", "%y%m%d%H%M%S")
        return dt.replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return None


def _parse_bgl_epoch(epoch_text: str) -> str | None:
    try:
        return datetime.fromtimestamp(int(epoch_text), tz=timezone.utc).isoformat()
    except ValueError:
        return None


def detect_log_level(text: str) -> str | None:
    match = LEVEL_RE.search(text)
    if not match:
        return None
    value = match.group(1).upper()
    return "WARN" if value == "WARNING" else value


def parse_log_line(line: str) -> dict[str, Any]:
    original = line.rstrip("\n")
    hdfs_match = HDFS_LINE_RE.match(original)
    if hdfs_match:
        data = hdfs_match.groupdict()
        message = data["message"]
        timestamp = _parse_hdfs_timestamp(data["date"], data["time"])
        level = data["level"]
    else:
        bgl_match = BGL_LINE_RE.match(original)
        if bgl_match:
            data = bgl_match.groupdict()
            message = data["message"]
            timestamp = _parse_bgl_epoch(data["epoch"])
            level = data["level"]
        else:
            message = original
            timestamp = None
            level = detect_log_level(original)

    template = normalize_template(message)
    return {
        "original_line": original,
        "message": message,
        "normalized_template": template,
        "event_id": stable_event_id(template),
        "log_level": level,
        "timestamp": timestamp,
    }

