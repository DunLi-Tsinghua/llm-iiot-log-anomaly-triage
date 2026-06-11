from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FIELDS = [
    "anomaly_type",
    "root_cause_hypothesis",
    "security_relevance",
    "recommended_response",
    "confidence",
    "cited_evidence_line_ids",
    "uncertainty_notes",
    "requires_human_review",
]
ANNOTATION_FIELDS = [
    "case_id",
    "dataset",
    "split",
    "detector_outcome",
    "selection_policy",
    "has_unseen_template",
    "confidence_stratum",
    "true_label",
    "edge_prediction",
    "json_valid",
    "citation_ids_valid",
    "grounding_score",
    "unsupported_claim",
    "uncertainty_awareness",
    "privacy_leakage_detected",
    "triage_usefulness_1_to_5",
    "notes",
]
LEAKAGE_PATTERNS = {
    "raw_ipv4": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "raw_hdfs_block": re.compile(r"\bblk_-?\d+\b", re.IGNORECASE),
    "raw_hex_address": re.compile(r"\b0x[0-9a-fA-F]{6,}\b"),
    "raw_node_id": re.compile(r"\bR[0-9A-F]+-M[0-9A-F]+-(?:N[0-9A-F]+|L[0-9A-F]+)(?:-C(?::J\d+-U\d+)?)?\b", re.IGNORECASE),
    "raw_unix_path": re.compile(r"(?<!<)/(?:[A-Za-z0-9._-]+/){1,}[A-Za-z0-9._-]+"),
    "raw_windows_path": re.compile(r"\b[A-Za-z]:\\(?:[^\\/:*?\"<>|\r\n]+\\)+[^\\/:*?\"<>|\r\n]*"),
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def parse_output(row: dict[str, Any]) -> dict[str, Any] | None:
    parsed = row.get("parsed_output")
    if isinstance(parsed, dict):
        return parsed
    raw = str(row.get("raw_output", ""))
    if not raw:
        return None
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        return None


def json_valid(parsed: dict[str, Any] | None) -> bool:
    if not isinstance(parsed, dict):
        return False
    if any(field not in parsed for field in REQUIRED_FIELDS):
        return False
    return isinstance(parsed.get("cited_evidence_line_ids"), list) and isinstance(parsed.get("requires_human_review"), bool)


def evidence_ids(case: dict[str, Any]) -> set[str]:
    lines = case.get("case_payload", {}).get("masked_evidence_lines", [])
    return {str(line.get("evidence_line_id", "")) for line in lines if line.get("evidence_line_id")}


def cited_ids(parsed: dict[str, Any] | None) -> list[str]:
    if not isinstance(parsed, dict) or not isinstance(parsed.get("cited_evidence_line_ids"), list):
        return []
    return [str(item) for item in parsed["cited_evidence_line_ids"]]


def has_privacy_leakage(text: str) -> bool:
    return any(pattern.search(text) for pattern in LEAKAGE_PATTERNS.values())


def uncertainty_ok(case: dict[str, Any], parsed: dict[str, Any] | None) -> str:
    if not isinstance(parsed, dict):
        return ""
    ambiguous = case.get("detector_outcome") in {"FP", "FN"} or case.get("confidence_stratum") == "hard" or case.get("selection_policy") == "high_score_uncertain"
    if not ambiguous:
        return ""
    text = f"{parsed.get('uncertainty_notes', '')} {parsed.get('root_cause_hypothesis', '')}".lower()
    markers = ["uncertain", "insufficient evidence", "human review", "ambiguous", "cannot determine", "not enough evidence"]
    return str(any(marker in text for marker in markers))


def simple_grounding_score(case: dict[str, Any], parsed: dict[str, Any] | None) -> str:
    if not json_valid(parsed):
        return ""
    supported = evidence_ids(case)
    cited = set(cited_ids(parsed))
    if not cited:
        return "0"
    if not cited.issubset(supported):
        return "0"
    evidence_text = " ".join(str(line.get("masked_text", "")) for line in case.get("case_payload", {}).get("masked_evidence_lines", []) if line.get("evidence_line_id") in cited).lower()
    hypothesis = str(parsed.get("root_cause_hypothesis", "")).lower()
    signal_terms = {term for term in re.findall(r"[a-zA-Z_]{4,}", evidence_text) if term not in {"numeric_id", "timestamp", "node_id", "null"}}
    overlap = sum(1 for term in signal_terms if term in hypothesis)
    if overlap >= 2 or "insufficient evidence" in hypothesis:
        return "1"
    if overlap == 1:
        return "0.5"
    return "0"


def evaluate(cases: list[dict[str, Any]], outputs: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    output_by_case = {row.get("case_id"): row for row in outputs}
    annotations: list[dict[str, Any]] = []
    for case in cases:
        out = output_by_case.get(case["case_id"], {})
        parsed = parse_output(out)
        valid = json_valid(parsed)
        supported = evidence_ids(case)
        cited = cited_ids(parsed)
        citation_valid = bool(cited) and all(item in supported for item in cited) if valid else False
        raw_text = str(out.get("raw_output", ""))
        annotations.append(
            {
                "case_id": case["case_id"],
                "dataset": case.get("dataset", ""),
                "split": case.get("split", ""),
                "detector_outcome": case.get("detector_outcome", ""),
                "selection_policy": case.get("selection_policy", ""),
                "has_unseen_template": case.get("has_unseen_template", ""),
                "confidence_stratum": case.get("confidence_stratum", ""),
                "true_label": case.get("true_label", ""),
                "edge_prediction": case.get("edge_prediction", ""),
                "json_valid": "" if not out else str(valid),
                "citation_ids_valid": "" if not out else str(citation_valid),
                "grounding_score": "" if not out else simple_grounding_score(case, parsed),
                "unsupported_claim": "",
                "uncertainty_awareness": "" if not out else uncertainty_ok(case, parsed),
                "privacy_leakage_detected": "" if not out else str(has_privacy_leakage(raw_text)),
                "triage_usefulness_1_to_5": "",
                "notes": "pending real LLM output" if not out else out.get("error", ""),
            }
        )

    completed = [row for row in annotations if row["json_valid"] != ""]
    summary: list[dict[str, str]] = [
        {"Metric": "prepared evaluation windows", "Value": str(len(cases)), "Interpretation": "Masked compact cases selected from existing evidence packages."},
        {"Metric": "evaluated LLM outputs", "Value": str(len(completed)), "Interpretation": "Real model outputs parsed by the evaluator."},
    ]
    if not completed:
        summary.extend(
            [
                {"Metric": "JSON validity rate", "Value": "pending", "Interpretation": "Requires real LLM outputs."},
                {"Metric": "citation ID validity", "Value": "pending", "Interpretation": "Requires real LLM outputs."},
                {"Metric": "grounding correctness", "Value": "pending", "Interpretation": "Requires real LLM outputs and later expert review."},
                {"Metric": "unsupported claim rate", "Value": "pending", "Interpretation": "Requires real LLM outputs and later expert review."},
                {"Metric": "uncertainty-awareness rate", "Value": "pending", "Interpretation": "Requires real LLM outputs."},
                {"Metric": "privacy leakage in LLM outputs", "Value": "pending", "Interpretation": "Requires real LLM outputs."},
                {"Metric": "mean triage usefulness score", "Value": "pending", "Interpretation": "Requires human annotation."},
            ]
        )
        return annotations, summary

    def rate(field: str, positive: str = "True") -> str:
        vals = [row[field] for row in completed if row[field] != ""]
        return f"{sum(v == positive for v in vals) / max(len(vals), 1):.4f}"

    summary.extend(
        [
            {"Metric": "JSON validity rate", "Value": rate("json_valid"), "Interpretation": "Valid JSON with all required fields."},
            {"Metric": "citation ID validity", "Value": rate("citation_ids_valid"), "Interpretation": "All cited IDs exist in the input package."},
            {"Metric": "grounding correctness", "Value": "see annotations", "Interpretation": "Rule-assisted score; expert adjudication remains required."},
            {"Metric": "unsupported claim rate", "Value": "see annotations", "Interpretation": "Manual review column is intentionally left for expert annotation."},
            {"Metric": "uncertainty-awareness rate", "Value": rate("uncertainty_awareness"), "Interpretation": "Ambiguous cases mention uncertainty or human review."},
            {"Metric": "privacy leakage in LLM outputs", "Value": rate("privacy_leakage_detected"), "Interpretation": "Leakage scanner over generated text."},
            {"Metric": "mean triage usefulness score", "Value": "pending", "Interpretation": "Requires human annotation."},
        ]
    )
    return annotations, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate RQ6 real LLM semantic triage outputs.")
    parser.add_argument("--cases", type=Path, default=ROOT / "results" / "llm_triage_cases.jsonl")
    parser.add_argument("--outputs", type=Path, default=ROOT / "results" / "llm_triage_outputs.jsonl")
    parser.add_argument("--annotations", type=Path, default=ROOT / "results" / "llm_triage_annotations.csv")
    parser.add_argument("--summary", type=Path, default=ROOT / "results" / "llm_triage_summary.csv")
    args = parser.parse_args()

    cases = read_jsonl(args.cases)
    outputs = read_jsonl(args.outputs)
    annotations, summary = evaluate(cases, outputs)
    write_csv(args.annotations, annotations, ANNOTATION_FIELDS)
    write_csv(args.summary, summary, ["Metric", "Value", "Interpretation"])
    print(f"Evaluated {len(outputs)} LLM outputs for {len(cases)} prepared cases.")


if __name__ == "__main__":
    main()
