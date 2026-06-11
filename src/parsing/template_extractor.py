from __future__ import annotations

import logging
import re
from collections import Counter

import pandas as pd

LOGGER = logging.getLogger(__name__)


class RegexTemplateExtractor:
    """Deterministic fallback template normalizer.

    It intentionally favors conservative normalization over aggressive clustering:
    IPs, paths, HDFS block IDs, hex values, and standalone numbers become <*>.
    """

    _patterns = [
        re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b"),
        re.compile(r"\bblk_-?\d+(?:\.\w+)?\b"),
        re.compile(r"\b0x[0-9A-Fa-f]+\b"),
        re.compile(r"(?<!\w)/(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+"),
        re.compile(r"(?<![A-Za-z<])[-+]?\d+(?:\.\d+)?(?![A-Za-z>])"),
    ]

    def __init__(self) -> None:
        self.template_to_id: dict[str, str] = {}
        self.id_to_template: dict[str, str] = {}
        self.counts: Counter[str] = Counter()

    def normalize(self, content: str) -> str:
        template = content.strip()
        for pattern in self._patterns:
            template = pattern.sub("<*>", template)
        template = re.sub(r"\s+", " ", template)
        template = re.sub(r"(?:<\*>\s*){3,}", "<*> ", template).strip()
        return template or "<EMPTY>"

    def add(self, content: str) -> tuple[str, str]:
        template = self.normalize(content)
        event_id = self.template_to_id.get(template)
        if event_id is None:
            event_id = f"E{len(self.template_to_id) + 1}"
            self.template_to_id[template] = event_id
            self.id_to_template[event_id] = template
        self.counts[event_id] += 1
        return event_id, template

    def to_frame(self) -> pd.DataFrame:
        rows = [
            {
                "event_id": event_id,
                "template": self.id_to_template[event_id],
                "count": self.counts[event_id],
            }
            for event_id in sorted(self.id_to_template, key=lambda x: int(x[1:]))
        ]
        return pd.DataFrame(rows)


class RegexV2TemplateExtractor(RegexTemplateExtractor):
    """More aggressive regex normalizer for BGL parser-stability checks.

    This is intentionally opt-in. It targets variable identifiers observed in
    BGL register dumps, machine addresses, node IDs, timestamps, ports, paths,
    generated core files, and numeric codes.
    """

    _v2_patterns = [
        re.compile(r"\bR\d+-M\d+-N\d+-C(?::J\d+-U\d+)?\b"),
        re.compile(r"\bJ\d+-U\d+\b"),
        re.compile(r"\b\d{4}[.-]\d{2}[.-]\d{2}(?:[- T]\d{2}[.:]\d{2}[.:]\d{2}(?:\.\d+)?)?\b"),
        re.compile(r"\b\d{2}:\d{2}:\d{2}(?:\.\d+)?\b"),
        re.compile(r"\bcore\.[A-Za-z0-9_.-]+\b", re.IGNORECASE),
        re.compile(r"\b(?:sock(?:et)?|fd|port|errno|code|signal|line|rank|symbol|bit|cpu|core|node|task|pid|tid|uid|gid)[=:]\s*[-+]?[A-Za-z0-9_.:-]+\b", re.IGNORECASE),
        re.compile(r"\b(?:iar|dear|lr|cr|xer|ctr|mc|addr|address|mask|status|syndrome)[=:]\s*[A-Za-z0-9_.:-]+\b", re.IGNORECASE),
        re.compile(r"\b(?=[0-9A-Fa-f]{4,}\b)(?=[0-9A-Fa-f]*\d)(?=[0-9A-Fa-f]*[A-Fa-f])[0-9A-Fa-f]+\b"),
        re.compile(r"\b[0-9a-f]{2,}x\b", re.IGNORECASE),
        re.compile(r"\b[A-Za-z_][A-Za-z0-9_.-]*\.(?:core|sock|socket)(?:\.\d+)?\b", re.IGNORECASE),
    ]

    def normalize(self, content: str) -> str:
        template = content.strip()
        for pattern in self._v2_patterns:
            template = pattern.sub("<*>", template)
        for pattern in self._patterns:
            template = pattern.sub("<*>", template)
        template = re.sub(r"\s+", " ", template)
        template = re.sub(r"(?:<\*>\s*){3,}", "<*> ", template).strip()
        template = re.sub(r"(?:<\*>[:=,-]\s*){2,}<\*>", "<*>", template)
        return template or "<EMPTY>"


class Drain3TemplateExtractor(RegexTemplateExtractor):
    """Thin optional Drain3 wrapper with the same public API."""

    def __init__(self) -> None:
        super().__init__()
        from drain3 import TemplateMiner
        from drain3.template_miner_config import TemplateMinerConfig

        config = TemplateMinerConfig()
        config.profiling_enabled = False
        self._miner = TemplateMiner(config=config)

    def add(self, content: str) -> tuple[str, str]:
        result = self._miner.add_log_message(content)
        template = result.get("template_mined") or self.normalize(content)
        event_id = self.template_to_id.get(template)
        if event_id is None:
            event_id = f"E{len(self.template_to_id) + 1}"
            self.template_to_id[template] = event_id
            self.id_to_template[event_id] = template
        self.counts[event_id] += 1
        return event_id, template


def create_template_extractor(method: str = "regex") -> RegexTemplateExtractor:
    method = method.lower()
    if method == "regex":
        return RegexTemplateExtractor()
    if method == "regex_v2":
        return RegexV2TemplateExtractor()
    if method == "drain3":
        try:
            return Drain3TemplateExtractor()
        except Exception as exc:  # pragma: no cover - depends on optional package.
            LOGGER.warning("Drain3 is unavailable (%s); falling back to regex templates.", exc)
            return RegexTemplateExtractor()
    raise ValueError(f"Unsupported parser '{method}'. Use 'regex' or 'drain3'.")
