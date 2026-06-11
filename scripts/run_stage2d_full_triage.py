from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_stage2b_pilot import (  # noqa: E402
    compact_package,
    evaluate_pilot,
    has_real_adapter_config,
    load_template_counts,
    read_jsonl,
    run_adapter,
    token_estimate,
    write_jsonl,
)
from src.triage.adapters import MockTriageAdapter, OpenAICompatibleAdapter  # noqa: E402
from src.triage.prompts import build_compact_prompt_package  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402


def read_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_real_jsonl(path: Path, rows: list[dict[str, Any]], allow_overwrite: bool = False) -> None:
    if path.exists() and path.stat().st_size > 0 and not allow_overwrite:
        raise FileExistsError(
            f"Refusing to overwrite existing real LLM output file: {path}. "
            "Pass --allow_overwrite_real only for an intentional rerun."
        )
    write_jsonl(path, rows)


def price_per_token(var_1k: str, var_1m: str) -> float | None:
    if os.environ.get(var_1k):
        return float(os.environ[var_1k]) / 1_000.0
    if os.environ.get(var_1m):
        return float(os.environ[var_1m]) / 1_000_000.0
    return None


def estimate_cost(tokens: float, output_tokens: float = 0.0) -> float | str:
    input_price = price_per_token("LLM_INPUT_COST_PER_1K_TOKENS", "LLM_INPUT_COST_PER_1M_TOKENS")
    output_price = price_per_token("LLM_OUTPUT_COST_PER_1K_TOKENS", "LLM_OUTPUT_COST_PER_1M_TOKENS")
    if input_price is None or output_price is None:
        return ""
    return float(tokens * input_price + output_tokens * output_price)


def build_full_compact_prompts(triage_dir: Path, config: dict[str, Any]) -> tuple[list[dict[str, Any]], pd.DataFrame]:
    selected = pd.read_csv(triage_dir / "selected_windows.csv")
    masked_packages = {row["triage_id"]: row for row in read_jsonl(triage_dir / "evidence_packages_masked.jsonl")}
    original_prompts = {row["triage_id"]: row for row in read_jsonl(triage_dir / "prompt_packages.jsonl")}
    template_counts = load_template_counts()
    compact_config = config.get("compact_prompt", {})
    prompt_version = str(compact_config.get("prompt_version", "stage2b_compact_triage_v1"))

    prompts: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    selected = selected.sort_values("triage_id")
    for _, selection in selected.iterrows():
        triage_id = str(selection["triage_id"])
        compact = compact_package(masked_packages[triage_id], compact_config, template_counts)
        prompt = build_compact_prompt_package(compact, prompt_version)
        prompts.append(prompt)
        before_tokens = token_estimate(original_prompts[triage_id].get("prompt_text", ""))
        after_tokens = token_estimate(prompt.get("prompt_text", ""))
        rows.append(
            {
                "triage_id": triage_id,
                "dataset": selection["dataset"],
                "selection_reason": selection["selection_reason"],
                "before_prompt_token_estimate": before_tokens,
                "compact_prompt_token_estimate": after_tokens,
                "prompt_token_reduction": before_tokens - after_tokens,
                "prompt_token_reduction_pct": (before_tokens - after_tokens) / max(before_tokens, 1),
                "original_evidence_lines": int(masked_packages[triage_id].get("evidence_line_count", 0)),
                "compact_evidence_lines": len(prompt["user_payload"].get("masked_evidence_lines", [])),
            }
        )
    return prompts, pd.DataFrame(rows)


def summarize_selection(selected: pd.DataFrame) -> pd.DataFrame:
    rows = (
        selected.groupby(["dataset", "selection_reason", "edge_model", "edge_feature"])
        .size()
        .reset_index(name="selected_windows")
    )
    rows["result_type"] = "stage2d_full_compact_mock_triage"
    return rows[
        [
            "result_type",
            "dataset",
            "selection_reason",
            "edge_model",
            "edge_feature",
            "selected_windows",
        ]
    ]


def summarize_compression(compression_detail: pd.DataFrame) -> pd.DataFrame:
    groups = []
    for keys, frame in compression_detail.groupby(["dataset", "selection_reason"], dropna=False):
        dataset, reason = keys
        groups.append(
            {
                "dataset": dataset,
                "selection_reason": reason,
                "num_windows": int(len(frame)),
                "avg_prompt_tokens_before": float(frame["before_prompt_token_estimate"].mean()),
                "avg_prompt_tokens_after": float(frame["compact_prompt_token_estimate"].mean()),
                "avg_token_reduction_pct": float(frame["prompt_token_reduction_pct"].mean()),
                "avg_original_evidence_lines": float(frame["original_evidence_lines"].mean()),
                "avg_compact_evidence_lines": float(frame["compact_evidence_lines"].mean()),
            }
        )
    overall = {
        "dataset": "ALL",
        "selection_reason": "ALL",
        "num_windows": int(len(compression_detail)),
        "avg_prompt_tokens_before": float(compression_detail["before_prompt_token_estimate"].mean()),
        "avg_prompt_tokens_after": float(compression_detail["compact_prompt_token_estimate"].mean()),
        "avg_token_reduction_pct": float(compression_detail["prompt_token_reduction_pct"].mean()),
        "avg_original_evidence_lines": float(compression_detail["original_evidence_lines"].mean()),
        "avg_compact_evidence_lines": float(compression_detail["compact_evidence_lines"].mean()),
    }
    return pd.DataFrame([overall] + groups)


def summarize_privacy(masked_packages: list[dict[str, Any]]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for package in masked_packages:
        counts = package.get("mask_counts_total", {})
        evidence_lines = int(package.get("evidence_line_count", 0))
        row = {
            "dataset": package["dataset"],
            "selection_reason": package["selection_reason"],
            "num_windows": 1,
            "evidence_lines": evidence_lines,
            "mask_replacements_total": int(sum(int(v) for v in counts.values())),
            "privacy_replacement_rate_per_evidence_line": int(sum(int(v) for v in counts.values())) / max(evidence_lines, 1),
        }
        for key, value in counts.items():
            row[f"mask_{key}"] = int(value)
        rows.append(row)
    detail = pd.DataFrame(rows).fillna(0)
    grouped = detail.groupby(["dataset", "selection_reason"], as_index=False).sum(numeric_only=True)
    overall = grouped.sum(numeric_only=True).to_dict()
    overall.update({"dataset": "ALL", "selection_reason": "ALL"})
    out = pd.concat([pd.DataFrame([overall]), grouped], ignore_index=True, sort=False).fillna(0)
    out["privacy_replacement_rate_per_evidence_line"] = out["mask_replacements_total"] / out["evidence_lines"].clip(lower=1)
    return out


def summarize_edge_cloud(
    selected: pd.DataFrame,
    compression_detail: pd.DataFrame,
    mock_detail: pd.DataFrame,
    privacy_table: pd.DataFrame,
    dataset_summary_path: Path,
) -> pd.DataFrame:
    summary = pd.read_csv(dataset_summary_path)
    prompt_stats = compression_detail.groupby("dataset")["compact_prompt_token_estimate"].mean().to_dict()
    output_stats = mock_detail.groupby("dataset")["output_token_estimate"].mean().to_dict() if not mock_detail.empty else {}
    latency_stats = mock_detail.groupby("dataset")["latency_seconds"].mean().to_dict() if not mock_detail.empty else {}
    privacy_dataset_rates: dict[str, float] = {}
    for dataset, frame in privacy_table[~privacy_table["dataset"].eq("ALL")].groupby("dataset"):
        replacements = float(frame["mask_replacements_total"].sum())
        evidence_lines = float(frame["evidence_lines"].sum())
        privacy_dataset_rates[str(dataset)] = replacements / max(evidence_lines, 1.0)
    rows: list[dict[str, Any]] = []
    for _, ds in summary.iterrows():
        dataset = ds["dataset"]
        total_windows = int(ds["num_windows"])
        selected_windows = int(selected[selected["dataset"].eq(dataset)].shape[0])
        avg_prompt_tokens = float(prompt_stats.get(dataset, 0.0))
        avg_output_tokens = float(output_stats.get(dataset, 0.0))
        avg_latency = float(latency_stats.get(dataset, 0.0))
        full_prompt_tokens = total_windows * avg_prompt_tokens
        edge_prompt_tokens = selected_windows * avg_prompt_tokens
        full_output_tokens = total_windows * avg_output_tokens
        edge_output_tokens = selected_windows * avg_output_tokens
        full_cost = estimate_cost(full_prompt_tokens, full_output_tokens)
        edge_cost = estimate_cost(edge_prompt_tokens, edge_output_tokens)
        call_ratio = selected_windows / max(total_windows, 1)
        rows.append(
            {
                "dataset": dataset,
                "full_dataset_windows": total_windows,
                "edge_selected_windows": selected_windows,
                "full_llm_call_ratio": 1.0,
                "edge_filtered_call_ratio": call_ratio,
                "llm_call_saving_ratio": 1.0 - call_ratio,
                "avg_compact_prompt_tokens": avg_prompt_tokens,
                "estimated_full_prompt_tokens": full_prompt_tokens,
                "estimated_edge_prompt_tokens": edge_prompt_tokens,
                "estimated_prompt_token_saving_ratio": 1.0 - (edge_prompt_tokens / max(full_prompt_tokens, 1)),
                "avg_mock_output_tokens": avg_output_tokens,
                "estimated_full_total_tokens": full_prompt_tokens + full_output_tokens,
                "estimated_edge_total_tokens": edge_prompt_tokens + edge_output_tokens,
                "estimated_total_token_saving_ratio": 1.0
                - ((edge_prompt_tokens + edge_output_tokens) / max(full_prompt_tokens + full_output_tokens, 1)),
                "avg_mock_latency_seconds": avg_latency,
                "estimated_full_mock_latency_seconds": total_windows * avg_latency,
                "estimated_edge_mock_latency_seconds": selected_windows * avg_latency,
                "estimated_latency_saving_ratio": 1.0 - call_ratio,
                "latency_basis": "mock_latency_and_call_count_ratio_not_real_llm_latency",
                "privacy_replacement_rate_per_evidence_line": float(privacy_dataset_rates.get(dataset, 0.0)),
                "estimated_full_cost_usd": full_cost,
                "estimated_edge_cost_usd": edge_cost,
            }
        )
    total = {
        "dataset": "ALL",
        "full_dataset_windows": int(summary["num_windows"].sum()),
        "edge_selected_windows": int(len(selected)),
    }
    total["full_llm_call_ratio"] = 1.0
    total["edge_filtered_call_ratio"] = total["edge_selected_windows"] / max(total["full_dataset_windows"], 1)
    total["llm_call_saving_ratio"] = 1.0 - total["edge_filtered_call_ratio"]
    numeric_rows = pd.DataFrame(rows)
    for col in [
        "estimated_full_prompt_tokens",
        "estimated_edge_prompt_tokens",
        "estimated_full_total_tokens",
        "estimated_edge_total_tokens",
        "estimated_full_mock_latency_seconds",
        "estimated_edge_mock_latency_seconds",
    ]:
        total[col] = float(numeric_rows[col].sum())
    total["avg_compact_prompt_tokens"] = float(compression_detail["compact_prompt_token_estimate"].mean())
    total["estimated_prompt_token_saving_ratio"] = 1.0 - (
        total["estimated_edge_prompt_tokens"] / max(total["estimated_full_prompt_tokens"], 1)
    )
    total["avg_mock_output_tokens"] = float(mock_detail["output_token_estimate"].mean()) if not mock_detail.empty else 0.0
    total["estimated_total_token_saving_ratio"] = 1.0 - (
        total["estimated_edge_total_tokens"] / max(total["estimated_full_total_tokens"], 1)
    )
    total["avg_mock_latency_seconds"] = float(mock_detail["latency_seconds"].mean()) if not mock_detail.empty else 0.0
    total["estimated_latency_saving_ratio"] = total["llm_call_saving_ratio"]
    total["latency_basis"] = "mock_latency_and_call_count_ratio_not_real_llm_latency"
    overall_privacy = privacy_table[privacy_table["dataset"].eq("ALL")].iloc[0]
    total["privacy_replacement_rate_per_evidence_line"] = float(overall_privacy["privacy_replacement_rate_per_evidence_line"])
    total["estimated_full_cost_usd"] = estimate_cost(total["estimated_full_prompt_tokens"], total["estimated_full_total_tokens"] - total["estimated_full_prompt_tokens"])
    total["estimated_edge_cost_usd"] = estimate_cost(total["estimated_edge_prompt_tokens"], total["estimated_edge_total_tokens"] - total["estimated_edge_prompt_tokens"])
    return pd.concat([pd.DataFrame([total]), pd.DataFrame(rows)], ignore_index=True, sort=False)


def write_summary(
    path: Path,
    selected: pd.DataFrame,
    compression: pd.DataFrame,
    mock_summary: pd.DataFrame,
    privacy: pd.DataFrame,
    efficiency: pd.DataFrame,
    real_status: str,
) -> None:
    overall_comp = compression[compression["dataset"].eq("ALL")].iloc[0]
    overall_privacy = privacy[privacy["dataset"].eq("ALL")].iloc[0]
    overall_eff = efficiency[efficiency["dataset"].eq("ALL")].iloc[0]
    mock = mock_summary[mock_summary["result_type"].eq("mock_debug_not_paper_result")].iloc[0]
    lines = [
        "# Stage 2D Full Compact Triage Summary",
        "",
        f"Generated at: {utc_now_iso()}",
        f"Selected windows: {len(selected)}",
        f"Real LLM status: {real_status}",
        "",
        "## Prompt Compression",
        "",
        f"- Average prompt tokens before: {overall_comp['avg_prompt_tokens_before']:.2f}",
        f"- Average compact prompt tokens after: {overall_comp['avg_prompt_tokens_after']:.2f}",
        f"- Average reduction: {overall_comp['avg_token_reduction_pct']:.4%}",
        "",
        "## Mock Triage Sanity",
        "",
        f"- JSON parse rate: {mock['json_parse_rate']:.4f}",
        f"- Evidence coverage rate: {mock['evidence_coverage_rate']:.4f}",
        f"- Grounded required field rate: {mock['grounded_required_field_rate']:.4f}",
        f"- Hallucination flag rate: {mock['hallucination_flag_rate']:.4f}",
        f"- Average total token estimate: {mock['avg_total_token_estimate_after_compression']:.2f}",
        f"- Average latency seconds/window: {mock['avg_latency_seconds_per_window']:.6f}",
        "",
        "## Privacy And Edge-Cloud Efficiency",
        "",
        f"- Privacy replacements per evidence line: {overall_privacy['privacy_replacement_rate_per_evidence_line']:.4f}",
        f"- Edge-filtered LLM call ratio: {overall_eff['edge_filtered_call_ratio']:.8f}",
        f"- Estimated total token saving ratio: {overall_eff['estimated_total_token_saving_ratio']:.4%}",
        f"- Estimated latency saving ratio: {overall_eff['estimated_latency_saving_ratio']:.4%}",
        "",
        "No real LLM outputs are fabricated, and no paper claims are made here.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_real_if_requested(
    mode: str,
    prompts: list[dict[str, Any]],
    triage_dir: Path,
    allow_overwrite_real: bool = False,
) -> str:
    real_path = triage_dir / "triage_outputs_real_full.jsonl"
    if mode not in {"real", "auto"}:
        return "not_requested"
    if not has_real_adapter_config():
        return "skipped_missing_credentials"
    if real_path.exists() and real_path.stat().st_size > 0 and not allow_overwrite_real:
        raise FileExistsError(
            f"Refusing to overwrite existing real LLM output file before making API calls: {real_path}. "
            "Pass --allow_overwrite_real only for an intentional rerun."
        )
    outputs = run_adapter(OpenAICompatibleAdapter(), prompts)
    write_real_jsonl(real_path, outputs, allow_overwrite=allow_overwrite_real)
    return "completed"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 2D full compact triage and generate paper-ready tables.")
    parser.add_argument("--mode", choices=["mock", "real", "auto"], default="mock")
    parser.add_argument("--triage_config", type=Path, default=ROOT / "configs" / "triage.json")
    parser.add_argument("--triage_dir", type=Path, default=ROOT / "results" / "triage")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    parser.add_argument("--real_only", action="store_true", help="Run only the real adapter against existing full compact prompts; do not rewrite mock outputs or tables.")
    parser.add_argument("--allow_overwrite_real", action="store_true", help="Allow intentional overwrite of existing real LLM output JSONL.")
    args = parser.parse_args()

    config = read_config(args.triage_config)
    ensure_dir(args.triage_dir)
    ensure_dir(args.tables_dir)

    if args.real_only:
        prompts_path = args.triage_dir / "prompt_packages_compact_full.jsonl"
        if prompts_path.exists():
            prompts = read_jsonl(prompts_path)
        else:
            prompts, _ = build_full_compact_prompts(args.triage_dir, config)
            write_jsonl(prompts_path, prompts)
        real_status = run_real_if_requested(
            "real",
            prompts,
            args.triage_dir,
            allow_overwrite_real=args.allow_overwrite_real,
        )
        print(f"Stage 2D real-only run: windows={len(prompts)} real_status={real_status}")
        return

    if args.mode == "real":
        raise ValueError("Use --real_only with --mode real so real API runs never overwrite mock outputs.")

    selected = pd.read_csv(args.triage_dir / "selected_windows.csv")
    masked_packages = read_jsonl(args.triage_dir / "evidence_packages_masked.jsonl")

    prompts, compression_detail = build_full_compact_prompts(args.triage_dir, config)
    write_jsonl(args.triage_dir / "prompt_packages_compact_full.jsonl", prompts)

    mock_outputs = run_adapter(MockTriageAdapter(), prompts)
    write_jsonl(args.triage_dir / "triage_outputs_mock_full.jsonl", mock_outputs)
    real_status = run_real_if_requested(
        args.mode,
        prompts,
        args.triage_dir,
        allow_overwrite_real=args.allow_overwrite_real,
    )

    before_tokens = dict(zip(compression_detail["triage_id"], compression_detail["before_prompt_token_estimate"]))
    mock_summary, mock_detail = evaluate_pilot(prompts, mock_outputs, before_tokens, real_run=False)
    selection_table = summarize_selection(selected)
    compression_table = summarize_compression(compression_detail)
    privacy_table = summarize_privacy(masked_packages)
    efficiency_table = summarize_edge_cloud(
        selected,
        compression_detail,
        mock_detail,
        privacy_table,
        args.tables_dir / "dataset_summary_full.csv",
    )

    selection_table.to_csv(args.tables_dir / "table_triage_selection.csv", index=False)
    compression_table.to_csv(args.tables_dir / "table_prompt_compression.csv", index=False)
    privacy_table.to_csv(args.tables_dir / "table_privacy_masking.csv", index=False)
    mock_summary.to_csv(args.tables_dir / "table_mock_triage_sanity.csv", index=False)
    mock_detail.to_csv(args.tables_dir / "table_mock_triage_sanity_detail.csv", index=False)
    efficiency_table.to_csv(args.tables_dir / "table_edge_cloud_efficiency.csv", index=False)
    compression_detail.to_csv(args.tables_dir / "table_prompt_compression_detail.csv", index=False)
    write_summary(
        args.tables_dir / "stage2d_summary.md",
        selected,
        compression_table,
        mock_summary,
        privacy_table,
        efficiency_table,
        real_status,
    )
    print(
        f"Stage 2D completed: windows={len(selected)} mock_outputs={len(mock_outputs)} "
        f"real_status={real_status}"
    )


if __name__ == "__main__":
    main()
