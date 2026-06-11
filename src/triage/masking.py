from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class MaskResult:
    text: str
    counts: dict[str, int]

    @property
    def total_replacements(self) -> int:
        return int(sum(self.counts.values()))


MASK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("timestamp", re.compile(r"\b\d{4}-\d{2}-\d{2}[T -]\d{2}[.:]\d{2}[.:]\d{2}(?:\.\d+)?(?:\+\d{2}:\d{2}|Z)?\b")),
    ("timestamp", re.compile(r"\b\d{6}\s+\d{6}\b")),
    ("timestamp", re.compile(r"\b\d{4}[.]\d{2}[.]\d{2}\b")),
    ("ip_port", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}:\d+\b")),
    ("ip", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("block_id", re.compile(r"\bblk_-?\d+(?:\.\w+)?\b")),
    ("node_id", re.compile(r"\bR[0-9A-F]+-M[0-9A-F]+-(?:N[0-9A-F]+|L[0-9A-F]+)(?:-C(?::J\d+-U\d+)?)?\b", re.IGNORECASE)),
    ("node_id", re.compile(r"\bJ\d+-U\d+\b", re.IGNORECASE)),
    ("path", re.compile(r"(?<!\w)/(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+")),
    ("hex_address", re.compile(r"\b0x[0-9A-Fa-f]+\b")),
    ("hex_address", re.compile(r"\b(?=[0-9A-Fa-f]{6,}\b)(?=[0-9A-Fa-f]*\d)(?=[0-9A-Fa-f]*[A-Fa-f])[0-9A-Fa-f]+\b")),
    ("port", re.compile(r"(?i)\b(?:port|socket|sock|fd)[=:]\s*\d+\b")),
    ("numeric_id", re.compile(r"\b(?:pid|tid|uid|gid|errno|code|signal|line|rank|symbol|bit|core|cpu|node|task)[=:]\s*[-+]?\d+\b", re.IGNORECASE)),
    ("numeric_id", re.compile(r"(?<![A-Za-z<])[-+]?\d+(?:\.\d+)?(?![A-Za-z>])")),
]


def mask_text(text: str | None) -> MaskResult:
    masked = "" if text is None else str(text)
    counts: Counter[str] = Counter()
    for label, pattern in MASK_PATTERNS:
        masked, replacements = pattern.subn(f"<{label.upper()}>", masked)
        counts[label] += replacements
    masked = re.sub(r"(?:<NUMERIC_ID>\s*){3,}", "<NUMERIC_ID> ", masked).strip()
    return MaskResult(masked, dict(counts))


def combine_counts(items: list[dict[str, int]]) -> dict[str, int]:
    total: Counter[str] = Counter()
    for item in items:
        total.update(item)
    return dict(total)
