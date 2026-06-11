from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.triage.adapters import OpenAICompatibleAdapter  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402

RESULT_TYPE = "real_llm_pilot_result"
REQUIRED_TOP_LEVEL = {
    "anomaly_type",
    "root_cause_hypothesis",
    "security_relevance",
    "recommended_response",
    "confidence",
    "evidence_line_ids",
    "uncertainty_note",
}
GROUNDED_REQUIRED_FIELDS = ["anomaly_type", "root_cause_hypothesis", "recommended_response"]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]], allow_overwrite: bool = False) -> None:
    if path.exists() and path.stat().st_size > 0 and not allow_overwrite:
        raise FileExistsError(
            f"Refusing to overwrite existing real LLM output file: {path}. "
            "Pass --allow_overwrite only for an intentional rerun."
        )
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def token_estimate(text: str) -> int:
    return max(1, int(len(text) / 4))


def endpoint_configured() -> tuple[bool, str, str, str]:
    key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("LLM_MODEL") or os.environ.get("OPENAI_MODEL") or ""
    endpoint = (
        os.environ.get("LLM_BASE_URL")
        or os.environ.get("LLM_API_ENDPOINT")
        or os.environ.get("LLM_API_BASE")
        or os.environ.get("OPENAI_BASE_URL")
        or "https://api.openai.com/v1/chat/completions"
    )
    return bool(key and model), model, endpoint, "configured" if key and model else "missing_credentials"


def redact_url(url: str) -> str:
    redacted = re.sub(r"//([^/@:]+):([^/@]+)@", r"//<USER>:<REDACTED>@", url)
    redacted = re.sub(r"([?&](?:api[_-]?key|key|token)=)[^&]+", r"\1<REDACTED>", redacted, flags=re.IGNORECASE)
    return redacted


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


def schema_fields_ok(parsed: Any) -> bool:
    if not isinstance(parsed, dict) or not REQUIRED_TOP_LEVEL.issubset(parsed.keys()):
        return False
    for field in GROUNDED_REQUIRED_FIELDS:
        value = parsed.get(field)
        if not isinstance(value, dict):
            return False
        if "value" not in value or "evidence_line_ids" not in value:
            return False
        if not isinstance(value["evidence_line_ids"], list):
            return False
    return isinstance(parsed.get("evidence_line_ids"), list)


def grounded_field_ok(parsed: dict[str, Any], field: str, supported: set[str]) -> bool:
    value = parsed.get(field)
    if not isinstance(value, dict):
        return False
    ids = {str(x) for x in value.get("evidence_line_ids", []) if str(x)}
    return bool(ids) and ids.issubset(supported)


def price_per_token(var_1k: str, var_1m: str) -> float | None:
    if os.environ.get(var_1k):
        return float(os.environ[var_1k]) / 1_000.0
    if os.environ.get(var_1m):
        return float(os.environ[var_1m]) / 1_000_000.0
    return None


def estimate_cost(prompt_tokens: int, output_tokens: int) -> float | None:
    input_price = price_per_token("LLM_INPUT_COST_PER_1K_TOKENS", "LLM_INPUT_COST_PER_1M_TOKENS")
    output_price = price_per_token("LLM_OUTPUT_COST_PER_1K_TOKENS", "LLM_OUTPUT_COST_PER_1M_TOKENS")
    if input_price is None or output_price is None:
        return None
    return prompt_tokens * input_price + output_tokens * output_price


def evaluate_outputs(
    prompts: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    model: str,
    endpoint: str,
    run_status: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    prompt_by_id = {prompt["triage_id"]: prompt for prompt in prompts}
    safe_endpoint = redact_url(endpoint)
    detail_rows: list[dict[str, Any]] = []
    for output in outputs:
        triage_id = output["triage_id"]
        prompt = prompt_by_id.get(triage_id, {})
        payload = prompt.get("user_payload", {})
        supported = {line["evidence_line_id"] for line in payload.get("masked_evidence_lines", [])}
        parsed = output.get("parsed_output")
        json_ok = isinstance(parsed, dict)
        schema_ok = schema_fields_ok(parsed)
        cited = collect_evidence_ids(parsed) if json_ok else set()
        unsupported = cited.difference(supported)
        grounded_rate = (
            sum(grounded_field_ok(parsed, field, supported) for field in GROUNDED_REQUIRED_FIELDS)
            / len(GROUNDED_REQUIRED_FIELDS)
            if json_ok
            else 0.0
        )
        prompt_tokens = token_estimate(prompt.get("prompt_text", ""))
        output_tokens = token_estimate(output.get("raw_output", ""))
        cost = estimate_cost(prompt_tokens, output_tokens)
        detail_rows.append(
            {
                "triage_id": triage_id,
                "dataset": payload.get("dataset"),
                "selection_reason": payload.get("selection_reason"),
                "result_type": output.get("result_type", RESULT_TYPE),
                "adapter": output.get("adapter", "api"),
                "model_name": model,
                "run_status": output.get("run_status", run_status),
                "json_parse_ok": json_ok,
                "schema_fields_ok": schema_ok,
                "evidence_coverage_rate": len(cited.intersection(supported)) / max(len(supported), 1),
                "grounded_required_field_rate": grounded_rate,
                "hallucination_flag": bool(unsupported),
                "unsupported_evidence_ids": " ".join(sorted(unsupported)),
                "prompt_token_estimate": prompt_tokens,
                "output_token_estimate": output_tokens,
                "total_token_estimate": prompt_tokens + output_tokens,
                "latency_seconds": float(output.get("latency_seconds", 0.0)),
                "estimated_cost_usd": "" if cost is None else cost,
                "error": output.get("error", ""),
            }
        )
    detail = pd.DataFrame(detail_rows)
    if detail.empty:
        summary = pd.DataFrame(
            [
                {
                    "result_type": RESULT_TYPE,
                    "adapter": "api",
                    "model_name": model,
                    "endpoint": safe_endpoint,
                    "run_status": run_status,
                    "num_prompt_windows": len(prompts),
                    "num_output_windows": 0,
                    "json_parse_rate": "",
                    "schema_field_rate": "",
                    "evidence_coverage_rate": "",
                    "grounded_required_field_rate": "",
                    "hallucination_flag_rate": "",
                    "avg_prompt_token_estimate": float(sum(token_estimate(p.get("prompt_text", "")) for p in prompts) / max(len(prompts), 1)),
                    "avg_output_token_estimate": "",
                    "avg_total_token_estimate": "",
                    "avg_latency_seconds_per_window": "",
                    "estimated_cost_usd": "",
                    "failure_cases": "skipped_missing_credentials",
                }
            ]
        )
        return summary, detail

    failure_cases = int((~detail["json_parse_ok"] | ~detail["schema_fields_ok"] | detail["hallucination_flag"] | detail["error"].astype(str).ne("")).sum())
    cost_values = pd.to_numeric(detail["estimated_cost_usd"], errors="coerce")
    summary = pd.DataFrame(
        [
            {
                "result_type": RESULT_TYPE,
                "adapter": "api",
                "model_name": model,
                "endpoint": safe_endpoint,
                "run_status": run_status,
                "num_prompt_windows": len(prompts),
                "num_output_windows": int(len(detail)),
                "json_parse_rate": float(detail["json_parse_ok"].mean()),
                "schema_field_rate": float(detail["schema_fields_ok"].mean()),
                "evidence_coverage_rate": float(detail["evidence_coverage_rate"].mean()),
                "grounded_required_field_rate": float(detail["grounded_required_field_rate"].mean()),
                "hallucination_flag_rate": float(detail["hallucination_flag"].mean()),
                "avg_prompt_token_estimate": float(detail["prompt_token_estimate"].mean()),
                "avg_output_token_estimate": float(detail["output_token_estimate"].mean()),
                "avg_total_token_estimate": float(detail["total_token_estimate"].mean()),
                "avg_latency_seconds_per_window": float(detail["latency_seconds"].mean()),
                "estimated_cost_usd": "" if cost_values.isna().all() else float(cost_values.sum()),
                "failure_cases": failure_cases,
            }
        ]
    )
    return summary, detail


def write_summary_markdown(
    path: Path,
    summary: pd.DataFrame,
    detail: pd.DataFrame,
) -> None:
    row = summary.iloc[0]
    lines = [
        "# Stage 2C Real LLM Pilot Summary",
        "",
        f"Generated at: {utc_now_iso()}",
        f"Run status: {row['run_status']}",
        f"Model name: {row['model_name'] if row['model_name'] else 'not_configured'}",
        f"Prompt windows: {row['num_prompt_windows']}",
        f"Output windows: {row['num_output_windows']}",
        "",
        "## Evaluation",
        "",
    ]
    metric_names = [
        "json_parse_rate",
        "schema_field_rate",
        "evidence_coverage_rate",
        "grounded_required_field_rate",
        "hallucination_flag_rate",
        "avg_prompt_token_estimate",
        "avg_output_token_estimate",
        "avg_total_token_estimate",
        "avg_latency_seconds_per_window",
        "estimated_cost_usd",
    ]
    for name in metric_names:
        value = row[name]
        if value == "" or (isinstance(value, float) and math.isnan(value)):
            rendered = "not_available"
        elif isinstance(value, float):
            rendered = f"{value:.6f}"
        else:
            rendered = str(value)
        lines.append(f"- {name}: {rendered}")
    lines.extend(["", "## Failure Cases", ""])
    if detail.empty:
        lines.append("- Real run skipped because API key/model credentials were missing.")
    else:
        failures = detail[
            (~detail["json_parse_ok"])
            | (~detail["schema_fields_ok"])
            | (detail["hallucination_flag"])
            | detail["error"].astype(str).ne("")
        ]
        if failures.empty:
            lines.append("- None detected.")
        else:
            for _, failure in failures.iterrows():
                lines.append(
                    f"- {failure['triage_id']}: json={failure['json_parse_ok']}, "
                    f"schema={failure['schema_fields_ok']}, hallucination={failure['hallucination_flag']}, "
                    f"error={failure['error']}"
                )
    lines.append("")
    lines.append("No anomaly-detection F1 claims or paper claims are made from this pilot.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 2C real LLM pilot over existing compact prompts.")
    parser.add_argument("--prompts", type=Path, default=ROOT / "results" / "triage" / "prompt_packages_compact.jsonl")
    parser.add_argument("--triage_dir", type=Path, default=ROOT / "results" / "triage")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    parser.add_argument("--allow_overwrite", action="store_true", help="Allow intentional overwrite of existing real LLM output JSONL.")
    args = parser.parse_args()

    prompts = read_jsonl(args.prompts)
    if len(prompts) != 10:
        raise ValueError(f"Stage 2C expects the existing 10 compact prompt windows; found {len(prompts)} in {args.prompts}.")

    configured, model, endpoint, credential_status = endpoint_configured()
    ensure_dir(args.triage_dir)
    ensure_dir(args.tables_dir)
    output_path = args.triage_dir / "triage_outputs_real_pilot.jsonl"

    outputs: list[dict[str, Any]] = []
    run_status = "skipped_missing_credentials"
    if configured:
        if output_path.exists() and output_path.stat().st_size > 0 and not args.allow_overwrite:
            raise FileExistsError(
                f"Refusing to overwrite existing real LLM output file before making API calls: {output_path}. "
                "Pass --allow_overwrite only for an intentional rerun."
            )
        run_status = "completed"
        adapter = OpenAICompatibleAdapter()
        for prompt in prompts:
            start = time.perf_counter()
            try:
                response = adapter.generate(prompt)
                outputs.append(
                    {
                        "triage_id": prompt["triage_id"],
                        "result_type": RESULT_TYPE,
                        "adapter": "api",
                        "model_name": model,
                        "raw_output": response.raw_output,
                        "parsed_output": response.parsed_output,
                        "latency_seconds": response.latency_seconds,
                        "run_status": "ok",
                        "error": "",
                        "generated_at_utc": utc_now_iso(),
                    }
                )
            except Exception as exc:
                outputs.append(
                    {
                        "triage_id": prompt["triage_id"],
                        "result_type": RESULT_TYPE,
                        "adapter": "api",
                        "model_name": model,
                        "raw_output": "",
                        "parsed_output": None,
                        "latency_seconds": time.perf_counter() - start,
                        "run_status": "failed",
                        "error": str(exc),
                        "generated_at_utc": utc_now_iso(),
                    }
                )
        if any(row.get("run_status") == "failed" for row in outputs):
            run_status = "completed_with_failures"

    if configured:
        write_jsonl(output_path, outputs, allow_overwrite=args.allow_overwrite)
    summary, detail = evaluate_outputs(prompts, outputs, model, endpoint, run_status)
    summary.to_csv(args.tables_dir / "triage_real_pilot_evaluation.csv", index=False)
    detail.to_csv(args.tables_dir / "triage_real_pilot_evaluation_detail.csv", index=False)
    write_summary_markdown(args.tables_dir / "stage2c_real_pilot_summary.md", summary, detail)
    print(
        f"Stage 2C real pilot {run_status}; credential_status={credential_status}; "
        f"prompts={len(prompts)} outputs={len(outputs)} model={model or 'not_configured'}"
    )


if __name__ == "__main__":
    main()
