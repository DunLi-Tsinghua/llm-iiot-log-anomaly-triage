from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from src.triage.adapters import MockTriageAdapter, OpenAICompatibleAdapter  # noqa: E402
from src.triage.prompts import build_compact_prompt_package  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402


def read_json(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def token_estimate(text: str) -> int:
    return max(1, int(len(text) / 4))


def choose_pilot_ids(selected: pd.DataFrame, limits: dict[str, int]) -> list[str]:
    def sort_group(frame: pd.DataFrame, reason: str) -> pd.DataFrame:
        if reason == "high_score_uncertain":
            return frame.sort_values(["uncertainty_margin", "score_percentile"], ascending=[True, False])
        if reason in {"true_positive", "false_positive"}:
            return frame.sort_values("score_percentile", ascending=False)
        if reason == "false_negative":
            return frame.sort_values("uncertainty_margin", ascending=True)
        return frame.sort_values("triage_id")

    picked: list[str] = []
    for reason in ["true_positive", "false_positive", "false_negative", "high_score_uncertain"]:
        limit = int(limits.get(reason, 0))
        if limit <= 0:
            continue
        frame = selected[selected["selection_reason"].eq(reason)].copy()
        groups = {
            dataset: sort_group(group, reason).reset_index(drop=True)
            for dataset, group in frame.groupby("dataset")
        }
        offsets = defaultdict(int)
        reason_ids: list[str] = []
        while len(reason_ids) < limit:
            progressed = False
            for dataset in sorted(groups):
                offset = offsets[dataset]
                group = groups[dataset]
                if offset < len(group):
                    reason_ids.append(str(group.iloc[offset]["triage_id"]))
                    offsets[dataset] += 1
                    progressed = True
                    if len(reason_ids) >= limit:
                        break
            if not progressed:
                break
        picked.extend(reason_ids)
    return picked


def load_template_counts() -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for dataset, path in [
        ("HDFS", ROOT / "results" / "tables" / "hdfs_template_diagnostics.csv"),
        ("BGL", ROOT / "results" / "tables" / "bgl_template_diagnostics.csv"),
    ]:
        if not path.exists():
            counts[dataset] = {}
            continue
        df = pd.read_csv(path)
        counts[dataset] = {str(row["event_id"]): int(row["count"]) for _, row in df.iterrows()}
    return counts


def truncate(text: str, max_chars: int) -> str:
    text = str(text)
    if len(text) <= max_chars:
        return text
    return text[: max(0, max_chars - 3)].rstrip() + "..."


def compact_package(package: dict[str, Any], compact_config: dict[str, Any], template_counts: dict[str, dict[str, int]]) -> dict[str, Any]:
    max_lines = int(compact_config.get("max_evidence_lines_per_window", 8))
    max_templates = int(compact_config.get("max_top_templates", 5))
    max_chars = int(compact_config.get("max_chars_per_evidence_line", 220))
    rare_threshold = int(compact_config.get("rare_template_count_threshold", 5))
    high_signal_levels = {str(item).upper() for item in compact_config.get("high_signal_levels", [])}
    dataset_counts = template_counts.get(package["dataset"], {})

    edge_features = []
    for item in package.get("top_event_templates", [])[:max_templates]:
        edge_features.append(
            {
                "feature": package.get("edge_feature"),
                "event_id": item.get("event_id"),
                "template": truncate(item.get("template", ""), 160),
                "window_count": item.get("count", 0),
                "source": "window_top_template_for_edge_feature",
            }
        )

    scored_lines = []
    edge_event_ids = {str(item.get("event_id")) for item in edge_features}
    for index, line in enumerate(package.get("evidence_lines", [])):
        event_id = str(line.get("event_id", ""))
        template_count = dataset_counts.get(event_id)
        score = 0
        if str(line.get("level", "")).upper() in high_signal_levels:
            score += 100
        if template_count is not None and template_count <= rare_threshold:
            score += 50
        if event_id in edge_event_ids:
            score += 20
        scored_lines.append((score, index, line, template_count))
    if compact_config.get("include_high_signal_lines_first", True):
        scored_lines.sort(key=lambda item: (-item[0], item[1]))

    compact_lines = []
    for _, _, line, template_count in scored_lines[:max_lines]:
        compact_lines.append(
            {
                "evidence_line_id": line["evidence_line_id"],
                "level": line.get("level"),
                "component": line.get("component"),
                "event_id": line.get("event_id"),
                "template_count": template_count,
                "masked_text": truncate(line.get("masked_text", ""), max_chars),
            }
        )

    compact_templates = []
    for item in package.get("top_event_templates", [])[:max_templates]:
        compact_templates.append(
            {
                "event_id": item.get("event_id"),
                "template": truncate(item.get("template", ""), 160),
                "count": item.get("count", 0),
                "global_template_count": dataset_counts.get(str(item.get("event_id", ""))),
            }
        )

    return {
        "triage_id": package["triage_id"],
        "result_type": package["result_type"],
        "dataset": package["dataset"],
        "window_id": package["window_id"],
        "selection_reason": package["selection_reason"],
        "label": package["label"],
        "edge_prediction": package["edge_prediction"],
        "edge_score": package["edge_score"],
        "score_threshold": package["score_threshold"],
        "edge_model": package["edge_model"],
        "edge_feature": package["edge_feature"],
        "edge_model_top_features": edge_features,
        "top_event_templates": compact_templates,
        "log_levels": package.get("log_levels", [])[:5],
        "components": package.get("components", [])[:5],
        "evidence_lines": compact_lines,
        "evidence_line_count": len(compact_lines),
        "mask_counts_total": package.get("mask_counts_total", {}),
    }


def has_real_adapter_config() -> bool:
    return bool((os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")) and (os.environ.get("LLM_MODEL") or os.environ.get("OPENAI_MODEL")))


def run_adapter(adapter, prompt_packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for prompt_package in prompt_packages:
        response = adapter.generate(prompt_package)
        rows.append(
            {
                "triage_id": prompt_package["triage_id"],
                "result_type": response.result_type,
                "adapter": response.adapter,
                "prompt_version": prompt_package.get("prompt_version"),
                "raw_output": response.raw_output,
                "parsed_output": response.parsed_output,
                "latency_seconds": response.latency_seconds,
                "generated_at_utc": utc_now_iso(),
            }
        )
    return rows


def collect_evidence_ids(value: Any) -> set[str]:
    ids: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "evidence_line_ids" and isinstance(item, list):
                ids.update(str(x) for x in item)
            else:
                ids.update(collect_evidence_ids(item))
    elif isinstance(value, list):
        for item in value:
            ids.update(collect_evidence_ids(item))
    return ids


def grounded_field_ok(parsed: dict[str, Any], field: str, supported: set[str]) -> bool:
    value = parsed.get(field)
    if not isinstance(value, dict):
        return False
    ids = {str(x) for x in value.get("evidence_line_ids", []) if str(x)}
    return bool(ids) and ids.issubset(supported)


def evaluate_pilot(
    prompt_packages: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    before_token_by_id: dict[str, int],
    real_run: bool,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    prompt_by_id = {row["triage_id"]: row for row in prompt_packages}
    detail_rows = []
    for output in outputs:
        triage_id = output["triage_id"]
        prompt = prompt_by_id[triage_id]
        payload = prompt["user_payload"]
        supported = {line["evidence_line_id"] for line in payload.get("masked_evidence_lines", [])}
        parsed = output.get("parsed_output")
        json_ok = isinstance(parsed, dict)
        cited_ids = collect_evidence_ids(parsed) if json_ok else set()
        unsupported = cited_ids.difference(supported)
        grounding_fields = ["anomaly_type", "root_cause_hypothesis", "recommended_response"]
        grounded_rate = (
            sum(grounded_field_ok(parsed, field, supported) for field in grounding_fields) / len(grounding_fields)
            if json_ok
            else 0.0
        )
        prompt_tokens = token_estimate(prompt.get("prompt_text", ""))
        output_tokens = token_estimate(output.get("raw_output", ""))
        detail_rows.append(
            {
                "triage_id": triage_id,
                "dataset": payload.get("dataset"),
                "selection_reason": payload.get("selection_reason"),
                "result_type": output.get("result_type"),
                "adapter": output.get("adapter"),
                "json_parse_ok": json_ok,
                "evidence_coverage_rate": len(cited_ids.intersection(supported)) / max(len(supported), 1),
                "grounded_required_field_rate": grounded_rate,
                "hallucination_flag": bool(unsupported),
                "unsupported_evidence_ids": " ".join(sorted(unsupported)),
                "before_prompt_token_estimate": before_token_by_id.get(triage_id),
                "compact_prompt_token_estimate": prompt_tokens,
                "output_token_estimate": output_tokens,
                "avg_tokens_per_window_estimate": prompt_tokens + output_tokens,
                "latency_seconds": float(output.get("latency_seconds", 0.0)),
                "cost_usd": "",
            }
        )
    detail = pd.DataFrame(detail_rows)
    summaries = []
    for (result_type, adapter), frame in detail.groupby(["result_type", "adapter"]):
        summaries.append(
            {
                "result_type": result_type,
                "adapter": adapter,
                "real_llm_run": bool(real_run and result_type == "real_llm_pilot_result"),
                "num_windows": int(len(frame)),
                "avg_token_estimate_before_compression": float(frame["before_prompt_token_estimate"].mean()),
                "avg_prompt_token_estimate_after_compression": float(frame["compact_prompt_token_estimate"].mean()),
                "avg_total_token_estimate_after_compression": float(frame["avg_tokens_per_window_estimate"].mean()),
                "json_parse_rate": float(frame["json_parse_ok"].mean()),
                "evidence_coverage_rate": float(frame["evidence_coverage_rate"].mean()),
                "grounded_required_field_rate": float(frame["grounded_required_field_rate"].mean()),
                "hallucination_flag_rate": float(frame["hallucination_flag"].mean()),
                "avg_latency_seconds_per_window": float(frame["latency_seconds"].mean()),
                "cost_usd": "",
            }
        )
    return pd.DataFrame(summaries), detail


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 2B compact prompt pilot.")
    parser.add_argument("--triage_config", type=Path, default=Path("triage.json"))
    parser.add_argument("--triage_dir", type=Path, default=ROOT / "results" / "triage")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    args = parser.parse_args()

    config = read_json(args.triage_config)
    compact_config = config.get("compact_prompt", {})
    selected = pd.read_csv(args.triage_dir / "selected_windows.csv")
    pilot_ids = choose_pilot_ids(selected, compact_config.get("pilot_selection_per_category", {}))
    if len(pilot_ids) != 10:
        raise ValueError(f"Expected 10 pilot windows, selected {len(pilot_ids)}.")

    masked_packages = {row["triage_id"]: row for row in read_jsonl(args.triage_dir / "evidence_packages_masked.jsonl")}
    original_prompts = {row["triage_id"]: row for row in read_jsonl(args.triage_dir / "prompt_packages.jsonl")}
    template_counts = load_template_counts()
    prompt_version = str(compact_config.get("prompt_version", "stage2b_compact_triage_v1"))

    compact_prompts = [
        build_compact_prompt_package(compact_package(masked_packages[triage_id], compact_config, template_counts), prompt_version)
        for triage_id in pilot_ids
    ]
    ensure_dir(args.triage_dir)
    write_jsonl(args.triage_dir / "prompt_packages_compact.jsonl", compact_prompts)

    outputs = run_adapter(MockTriageAdapter(), compact_prompts)
    real_run = False
    real_status = "skipped_no_api_key_or_model"
    if has_real_adapter_config():
        real_run = True
        real_status = "attempted"
        outputs.extend(run_adapter(OpenAICompatibleAdapter(), compact_prompts))
    write_jsonl(args.triage_dir / "triage_outputs_pilot.jsonl", outputs)

    before_tokens = {triage_id: token_estimate(original_prompts[triage_id].get("prompt_text", "")) for triage_id in pilot_ids}
    summary, detail = evaluate_pilot(compact_prompts, outputs, before_tokens, real_run)
    ensure_dir(args.tables_dir)
    summary.to_csv(args.tables_dir / "triage_pilot_evaluation.csv", index=False)
    detail.to_csv(args.tables_dir / "triage_pilot_evaluation_detail.csv", index=False)

    selected_counts = selected[selected["triage_id"].isin(pilot_ids)].groupby("selection_reason").size().to_dict()
    target = float(compact_config.get("target_avg_token_estimate", 1500))
    mock_row = summary[summary["result_type"].eq("mock_debug_not_paper_result")].iloc[0]
    ready = bool(mock_row["avg_prompt_token_estimate_after_compression"] < target and mock_row["json_parse_rate"] == 1.0 and mock_row["hallucination_flag_rate"] == 0.0)
    lines = [
        "# Stage 2B Compact Prompt Pilot Summary",
        "",
        f"Generated at: {utc_now_iso()}",
        f"Pilot windows: {len(pilot_ids)}",
        f"Pilot selection counts: {selected_counts}",
        f"Real LLM run status: {real_status}",
        "",
        "## Compression",
        "",
        f"- Average prompt token estimate before compression: {mock_row['avg_token_estimate_before_compression']:.2f}",
        f"- Average prompt token estimate after compression: {mock_row['avg_prompt_token_estimate_after_compression']:.2f}",
        f"- Target average prompt token estimate: < {target:.0f}",
        "",
        "## Pilot Evaluation",
        "",
    ]
    for _, row in summary.iterrows():
        lines.extend(
            [
                f"- Result type: {row['result_type']} ({row['adapter']})",
                f"  JSON parse rate: {row['json_parse_rate']:.4f}",
                f"  Evidence coverage rate: {row['evidence_coverage_rate']:.4f}",
                f"  Grounded required field rate: {row['grounded_required_field_rate']:.4f}",
                f"  Hallucination flag rate: {row['hallucination_flag_rate']:.4f}",
                f"  Average latency: {row['avg_latency_seconds_per_window']:.6f} seconds/window",
                f"  Cost USD: {row['cost_usd'] if row['cost_usd'] else 'not_computed'}",
            ]
        )
    lines.extend(
        [
            "",
            "## Readiness",
            "",
            f"Compact prompts ready for full Stage 2 evaluation: {'yes' if ready else 'no'}",
            "No paper claims are made from this pilot.",
        ]
    )
    (args.tables_dir / "stage2b_pilot_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved compact pilot prompts, outputs, and evaluation. real_llm_run_status={real_status}")


if __name__ == "__main__":
    main()
