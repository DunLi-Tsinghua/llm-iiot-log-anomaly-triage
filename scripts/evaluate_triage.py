from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FIELDS = {
    "anomaly_type",
    "root_cause_hypothesis",
    "security_relevance",
    "recommended_response",
    "confidence",
    "evidence_line_ids",
    "uncertainty_note",
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def token_estimate(text: str) -> int:
    return max(1, int(len(text) / 4))


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Stage 2 triage outputs.")
    parser.add_argument("--triage_dir", type=Path, default=ROOT / "results" / "triage")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    args = parser.parse_args()

    masked = {row["triage_id"]: row for row in read_jsonl(args.triage_dir / "evidence_packages_masked.jsonl")}
    prompts = {row["triage_id"]: row for row in read_jsonl(args.triage_dir / "prompt_packages.jsonl")}
    outputs = read_jsonl(args.triage_dir / "triage_outputs.jsonl")

    detail_rows = []
    for out in outputs:
        triage_id = out["triage_id"]
        parsed = out.get("parsed_output")
        is_json = isinstance(parsed, dict)
        required_ok = is_json and REQUIRED_FIELDS.issubset(parsed.keys())
        package = masked.get(triage_id, {})
        prompt = prompts.get(triage_id, {})
        supported_ids = {line["evidence_line_id"] for line in package.get("evidence_lines", [])}
        output_ids = set(parsed.get("evidence_line_ids", [])) if is_json and isinstance(parsed.get("evidence_line_ids"), list) else set()
        unsupported = sorted(output_ids.difference(supported_ids))
        evidence_coverage = len(output_ids.intersection(supported_ids)) / max(len(supported_ids), 1)
        mask_total = sum(int(v) for v in package.get("mask_counts_total", {}).values())
        evidence_lines = int(package.get("evidence_line_count", 0))
        prompt_text = prompt.get("prompt_text", "")
        detail_rows.append(
            {
                "triage_id": triage_id,
                "dataset": package.get("dataset"),
                "selection_reason": package.get("selection_reason"),
                "result_type": out.get("result_type"),
                "adapter": out.get("adapter"),
                "json_parse_ok": bool(is_json),
                "schema_fields_ok": bool(required_ok),
                "evidence_coverage_rate": evidence_coverage,
                "hallucination_flag": bool(unsupported),
                "unsupported_evidence_ids": " ".join(unsupported),
                "mask_replacement_count": mask_total,
                "evidence_line_count": evidence_lines,
                "masking_rate_per_evidence_line": mask_total / max(evidence_lines, 1),
                "prompt_token_estimate": token_estimate(prompt_text),
                "output_token_estimate": token_estimate(out.get("raw_output", "")),
                "latency_seconds": float(out.get("latency_seconds", 0.0)),
            }
        )

    detail = pd.DataFrame(detail_rows)
    if detail.empty:
        raise ValueError("No triage outputs available for evaluation.")

    summary = pd.DataFrame(
        [
            {
                "result_type": "mock_debug_not_paper_result"
                if detail["result_type"].eq("mock_debug_not_paper_result").all()
                else "mixed_or_api_result",
                "num_windows": int(len(detail)),
                "json_parse_rate": float(detail["json_parse_ok"].mean()),
                "schema_field_rate": float(detail["schema_fields_ok"].mean()),
                "evidence_coverage_rate": float(detail["evidence_coverage_rate"].mean()),
                "privacy_masking_rate_per_evidence_line": float(detail["masking_rate_per_evidence_line"].mean()),
                "hallucination_flag_rate": float(detail["hallucination_flag"].mean()),
                "avg_prompt_token_estimate": float(detail["prompt_token_estimate"].mean()),
                "avg_output_token_estimate": float(detail["output_token_estimate"].mean()),
                "avg_tokens_per_window_estimate": float((detail["prompt_token_estimate"] + detail["output_token_estimate"]).mean()),
                "avg_latency_seconds_per_window": float(detail["latency_seconds"].mean()),
            }
        ]
    )

    args.tables_dir.mkdir(parents=True, exist_ok=True)
    summary.to_csv(args.tables_dir / "triage_evaluation.csv", index=False)
    detail.to_csv(args.tables_dir / "triage_evaluation_detail.csv", index=False)

    by_reason = detail.groupby(["dataset", "selection_reason"]).size().reset_index(name="count")
    mock_only = detail["result_type"].eq("mock_debug_not_paper_result").all()
    lines = [
        "# Stage 2 Triage Summary",
        "",
        f"Result type: {'mock_debug_not_paper_result' if mock_only else 'api_or_mixed_result'}",
        f"Selected/evaluated windows: {len(detail)}",
        "",
        "## Selection Counts",
        "",
    ]
    for _, row in by_reason.iterrows():
        lines.append(f"- {row['dataset']} / {row['selection_reason']}: {int(row['count'])}")
    row = summary.iloc[0]
    lines.extend(
        [
            "",
            "## Evaluation",
            "",
            f"- JSON parse rate: {row['json_parse_rate']:.4f}",
            f"- Schema field rate: {row['schema_field_rate']:.4f}",
            f"- Evidence coverage rate: {row['evidence_coverage_rate']:.4f}",
            f"- Privacy masking rate per evidence line: {row['privacy_masking_rate_per_evidence_line']:.4f}",
            f"- Hallucination flag rate: {row['hallucination_flag_rate']:.4f}",
            f"- Average tokens per window estimate: {row['avg_tokens_per_window_estimate']:.2f}",
            f"- Average latency per window: {row['avg_latency_seconds_per_window']:.6f} seconds",
            "",
            "Mock mode was used unless an API adapter was explicitly configured. Mock results are deterministic engineering outputs, not paper results.",
        ]
    )
    (args.tables_dir / "stage2_triage_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved evaluation table to {args.tables_dir / 'triage_evaluation.csv'}")


if __name__ == "__main__":
    main()
