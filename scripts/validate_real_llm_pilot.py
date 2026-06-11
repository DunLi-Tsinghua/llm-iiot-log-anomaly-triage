from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_PROMPT_KEYS = {"triage_id", "prompt_version", "system_prompt", "user_payload", "prompt_text"}
REQUIRED_PAYLOAD_KEYS = {
    "dataset",
    "window_id",
    "selection_reason",
    "edge_detector",
    "top_event_templates",
    "masked_evidence_lines",
    "required_json_schema",
}
REQUIRED_SCHEMA_KEYS = {
    "anomaly_type",
    "root_cause_hypothesis",
    "security_relevance",
    "recommended_response",
    "confidence",
    "evidence_line_ids",
    "uncertainty_note",
}
RAW_SENSITIVE_PATTERNS = {
    "raw_ipv4": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "raw_hdfs_block": re.compile(r"\bblk_-?\d+\b", re.IGNORECASE),
    "raw_hex_address": re.compile(r"\b0x[0-9a-fA-F]{6,}\b"),
    "raw_unix_path": re.compile(r"(?<!<)/(?:[A-Za-z0-9._-]+/){1,}[A-Za-z0-9._-]+"),
    "raw_windows_path": re.compile(r"\b[A-Za-z]:\\(?:[^\\/:*?\"<>|\r\n]+\\)+[^\\/:*?\"<>|\r\n]*"),
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def token_estimate(text: str) -> int:
    return max(1, int(len(text) / 4))


def env_status() -> tuple[bool, str, str]:
    has_key = bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY"))
    model = os.environ.get("OPENAI_MODEL") or os.environ.get("LLM_MODEL") or ""
    base_url = (
        os.environ.get("OPENAI_BASE_URL")
        or os.environ.get("LLM_BASE_URL")
        or "https://api.openai.com/v1"
    )
    return bool(has_key and model), model, base_url


def redact_url(url: str) -> str:
    redacted = re.sub(r"//([^/@:]+):([^/@]+)@", r"//<USER>:<REDACTED>@", url)
    redacted = re.sub(r"([?&](?:api[_-]?key|key|token)=)[^&]+", r"\1<REDACTED>", redacted, flags=re.IGNORECASE)
    return redacted


def collect_prompt_issues(prompt: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    missing_prompt = sorted(REQUIRED_PROMPT_KEYS.difference(prompt.keys()))
    if missing_prompt:
        issues.append(f"missing_prompt_keys={missing_prompt}")
        return issues

    payload = prompt.get("user_payload")
    if not isinstance(payload, dict):
        return ["user_payload_not_object"]

    missing_payload = sorted(REQUIRED_PAYLOAD_KEYS.difference(payload.keys()))
    if missing_payload:
        issues.append(f"missing_payload_keys={missing_payload}")

    schema = payload.get("required_json_schema")
    if not isinstance(schema, dict):
        issues.append("required_json_schema_not_object")
    else:
        missing_schema = sorted(REQUIRED_SCHEMA_KEYS.difference(schema.keys()))
        if missing_schema:
            issues.append(f"missing_schema_keys={missing_schema}")

    evidence = payload.get("masked_evidence_lines")
    if not isinstance(evidence, list) or not evidence:
        issues.append("masked_evidence_lines_empty_or_not_list")
    else:
        evidence_ids: set[str] = set()
        for index, line in enumerate(evidence, start=1):
            if not isinstance(line, dict):
                issues.append(f"evidence_line_{index}_not_object")
                continue
            evidence_id = str(line.get("evidence_line_id", ""))
            if not evidence_id:
                issues.append(f"evidence_line_{index}_missing_id")
            if evidence_id in evidence_ids:
                issues.append(f"duplicate_evidence_line_id={evidence_id}")
            evidence_ids.add(evidence_id)
            if "masked_text" not in line:
                issues.append(f"evidence_line_{index}_missing_masked_text")
            if "raw_text" in line or "original_text" in line:
                issues.append(f"evidence_line_{index}_contains_raw_text_field")

    prompt_text = str(prompt.get("prompt_text", ""))
    for name, pattern in RAW_SENSITIVE_PATTERNS.items():
        if pattern.search(prompt_text):
            issues.append(f"possible_unmasked_sensitive_pattern={name}")

    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate real LLM prompt packages without calling an API.")
    parser.add_argument("--prompts", type=Path, required=True)
    parser.add_argument("--expected_count", type=int, default=None)
    parser.add_argument("--target_avg_tokens", type=float, default=1500.0)
    args = parser.parse_args()

    prompts = read_jsonl(args.prompts)
    configured, model, base_url = env_status()
    issues: list[str] = []
    if args.expected_count is not None and len(prompts) != args.expected_count:
        issues.append(f"expected_count={args.expected_count} actual_count={len(prompts)}")

    prompt_issues = []
    token_counts = []
    for prompt in prompts:
        token_counts.append(token_estimate(str(prompt.get("prompt_text", ""))))
        triage_id = str(prompt.get("triage_id", "missing_triage_id"))
        for issue in collect_prompt_issues(prompt):
            prompt_issues.append(f"{triage_id}: {issue}")

    issues.extend(prompt_issues)
    avg_tokens = sum(token_counts) / max(len(token_counts), 1)
    if avg_tokens > args.target_avg_tokens:
        issues.append(f"avg_prompt_tokens={avg_tokens:.2f} exceeds target={args.target_avg_tokens:.2f}")

    print(f"Prompt file: {args.prompts}")
    print(f"Prompt windows: {len(prompts)}")
    print(f"Average prompt token estimate: {avg_tokens:.2f}")
    print(f"API credentials configured: {configured}")
    print(f"Model: {model or 'not_configured'}")
    print(f"Base URL: {redact_url(base_url)}")
    print("API key: configured" if configured else "API key: not_configured")
    print(f"Validation issues: {len(issues)}")
    for issue in issues[:20]:
        print(f"- {issue}")
    if len(issues) > 20:
        print(f"- ... {len(issues) - 20} additional issues omitted")
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
