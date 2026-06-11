from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PROMPT_VERSION = "rq6_real_llm_triage_v1"
REQUIRED_FIELDS = {
    "anomaly_type",
    "root_cause_hypothesis",
    "security_relevance",
    "recommended_response",
    "confidence",
    "cited_evidence_line_ids",
    "uncertainty_notes",
    "requires_human_review",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]], allow_overwrite: bool = True) -> None:
    if path.exists() and path.stat().st_size > 0 and not allow_overwrite:
        raise FileExistsError(f"Refusing to overwrite {path}. Pass --allow_overwrite for an intentional rerun.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_selected(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return {row["triage_id"]: row for row in csv.DictReader(handle)}


def token_estimate(text: str) -> int:
    return max(1, int(len(text) / 4))


def detector_outcome(label: Any, pred: Any) -> str:
    try:
        y = int(float(label))
        p = int(float(pred))
    except (TypeError, ValueError):
        return "unknown"
    if y == 1 and p == 1:
        return "TP"
    if y == 0 and p == 1:
        return "FP"
    if y == 1 and p == 0:
        return "FN"
    if y == 0 and p == 0:
        return "TN"
    return "unknown"


def assign_confidence_strata(rows: list[dict[str, Any]]) -> None:
    margins = []
    for row in rows:
        try:
            margins.append(float(row.get("uncertainty_margin", "")))
        except (TypeError, ValueError):
            margins.append(None)
    valid = sorted(v for v in margins if v is not None)
    if not valid:
        for row in rows:
            row["confidence_stratum"] = ""
        return
    q1 = valid[max(0, int(len(valid) * 0.33) - 1)]
    q2 = valid[max(0, int(len(valid) * 0.67) - 1)]
    for row, margin in zip(rows, margins):
        if margin is None:
            row["confidence_stratum"] = ""
        elif margin <= q1:
            row["confidence_stratum"] = "hard"
        elif margin <= q2:
            row["confidence_stratum"] = "medium"
        else:
            row["confidence_stratum"] = "easy"


def package_payload(package: dict[str, Any], selected: dict[str, str], case_id: str) -> dict[str, Any]:
    evidence = [
        {
            "evidence_line_id": line.get("evidence_line_id", ""),
            "level": line.get("level", ""),
            "component": line.get("component", ""),
            "event_id": line.get("event_id", ""),
            "masked_text": line.get("masked_text", ""),
        }
        for line in package.get("evidence_lines", [])
    ]
    label = package.get("label", selected.get("label", ""))
    pred = package.get("edge_prediction", selected.get("edge_prediction", ""))
    return {
        "case_id": case_id,
        "evidence_package_id": package.get("triage_id", ""),
        "dataset": package.get("dataset", selected.get("dataset", "")),
        "split": "saved_full_benchmark_selection",
        "detector_outcome": detector_outcome(label, pred),
        "selection_policy": package.get("selection_reason", selected.get("selection_reason", "")),
        "has_unseen_template": "",
        "true_label": label,
        "edge_prediction": pred,
        "edge_score": package.get("edge_score", selected.get("edge_score", "")),
        "uncertainty_margin": selected.get("uncertainty_margin", ""),
        "top_event_templates": [
            {"event_id": item.get("event_id", ""), "template": item.get("template", ""), "count": item.get("count", "")}
            for item in package.get("top_event_templates", [])[:5]
        ],
        "log_levels": package.get("log_levels", []),
        "components": package.get("components", []),
        "masked_evidence_lines": evidence,
        "required_output_fields": sorted(REQUIRED_FIELDS),
    }


def build_cases(masked_packages: list[dict[str, Any]], selected_rows: dict[str, dict[str, str]], template: str, max_cases: int) -> list[dict[str, Any]]:
    payloads = []
    for package in masked_packages:
        triage_id = str(package.get("triage_id", ""))
        payloads.append(package_payload(package, selected_rows.get(triage_id, {}), ""))

    # Prioritize BGL and balanced detector outcomes, then keep the existing evidence-package order.
    outcome_priority = {"TP": 0, "FP": 1, "FN": 2, "TN": 3, "unknown": 4}
    payloads.sort(key=lambda r: (0 if r.get("dataset") == "BGL" else 1, outcome_priority.get(r.get("detector_outcome"), 4), r.get("evidence_package_id", "")))
    chosen = payloads[:max_cases]
    assign_confidence_strata(chosen)
    cases = []
    for index, payload in enumerate(chosen, start=1):
        case_id = f"RQ6_{index:03d}"
        payload["case_id"] = case_id
        case_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        prompt_text = template.replace("{case_json}", case_json)
        cases.append(
            {
                "case_id": case_id,
                "dataset": payload["dataset"],
                "split": payload["split"],
                "detector_outcome": payload["detector_outcome"],
                "selection_policy": payload["selection_policy"],
                "has_unseen_template": payload["has_unseen_template"],
                "confidence_stratum": payload["confidence_stratum"],
                "true_label": payload["true_label"],
                "edge_prediction": payload["edge_prediction"],
                "prompt_template_version": PROMPT_VERSION,
                "evidence_package_id": payload["evidence_package_id"],
                "input_token_estimate": token_estimate(prompt_text),
                "system_prompt": "Return JSON only. Use only the masked evidence package.",
                "user_prompt": prompt_text,
                "case_payload": payload,
            }
        )
    return cases


def parse_json_content(content: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(content)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        try:
            parsed = json.loads(fenced.group(1))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    start = content.find("{")
    end = content.rfind("}")
    if 0 <= start < end:
        try:
            parsed = json.loads(content[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def openai_endpoint(base_url: str) -> str:
    endpoint = base_url.rstrip("/")
    if endpoint.endswith("/chat/completions"):
        return endpoint
    return endpoint + "/chat/completions"


def call_openai(case: dict[str, Any], model: str, temperature: float, max_tokens: int) -> tuple[str, dict[str, Any] | None, dict[str, int], str]:
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY or LLM_API_KEY is required for provider=openai.")
    endpoint = openai_endpoint(os.environ.get("OPENAI_BASE_URL") or os.environ.get("LLM_BASE_URL") or "https://api.openai.com/v1")
    body = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": case["system_prompt"]},
            {"role": "user", "content": case["user_prompt"]},
        ],
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        payload = json.loads(response.read().decode("utf-8"))
    content = payload["choices"][0]["message"]["content"]
    usage = payload.get("usage", {})
    token_usage = {
        "input_tokens": int(usage.get("prompt_tokens", 0) or 0),
        "output_tokens": int(usage.get("completion_tokens", 0) or 0),
    }
    return content, parse_json_content(content), token_usage, payload["choices"][0].get("finish_reason", "")


def call_ollama(case: dict[str, Any], model: str, temperature: float, max_tokens: int) -> tuple[str, dict[str, Any] | None, dict[str, int], str]:
    endpoint = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/api/chat")
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": case["system_prompt"]},
            {"role": "user", "content": case["user_prompt"]},
        ],
        "stream": False,
        "format": "json",
        "options": {"temperature": temperature, "num_predict": max_tokens},
    }
    request = urllib.request.Request(endpoint, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=300) as response:
        payload = json.loads(response.read().decode("utf-8"))
    content = payload.get("message", {}).get("content", "")
    token_usage = {
        "input_tokens": int(payload.get("prompt_eval_count", 0) or 0),
        "output_tokens": int(payload.get("eval_count", 0) or 0),
    }
    return content, parse_json_content(content), token_usage, "stop" if payload.get("done") else ""


def ollama_has_model(model: str) -> bool:
    if not model:
        return False
    try:
        proc = subprocess.run(["ollama", "list"], check=False, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False
    return model in proc.stdout


def resolve_run(provider: str, model: str) -> tuple[str, str, str]:
    if provider == "openai":
        return provider, model or os.environ.get("OPENAI_MODEL") or os.environ.get("LLM_MODEL") or "", "configured" if (os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY")) and (model or os.environ.get("OPENAI_MODEL") or os.environ.get("LLM_MODEL")) else "missing_credentials"
    if provider == "ollama":
        selected_model = model or os.environ.get("OLLAMA_MODEL") or ""
        return provider, selected_model, "configured" if ollama_has_model(selected_model) else "missing_local_model"
    if (os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY")) and (model or os.environ.get("OPENAI_MODEL") or os.environ.get("LLM_MODEL")):
        return "openai", model or os.environ.get("OPENAI_MODEL") or os.environ.get("LLM_MODEL") or "", "configured"
    selected_model = model or os.environ.get("OLLAMA_MODEL") or ""
    if ollama_has_model(selected_model):
        return "ollama", selected_model, "configured"
    return "none", "", "missing_model_or_credentials"


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare and optionally run RQ6 real LLM semantic triage cases.")
    parser.add_argument("--masked_packages", type=Path, default=ROOT / "results" / "triage" / "evidence_packages_masked.jsonl")
    parser.add_argument("--selected_windows", type=Path, default=ROOT / "results" / "triage" / "selected_windows.csv")
    parser.add_argument("--prompt_template", type=Path, default=ROOT / "prompts" / "triage_prompt_template.txt")
    parser.add_argument("--cases_out", type=Path, default=ROOT / "results" / "llm_triage_cases.jsonl")
    parser.add_argument("--outputs_out", type=Path, default=ROOT / "results" / "llm_triage_outputs.jsonl")
    parser.add_argument("--provider", choices=["auto", "openai", "ollama", "none"], default="auto")
    parser.add_argument("--model", default="")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max_tokens", type=int, default=700)
    parser.add_argument("--max_cases", type=int, default=40)
    parser.add_argument("--prepare_only", action="store_true")
    parser.add_argument("--allow_overwrite", action="store_true")
    args = parser.parse_args()

    template = args.prompt_template.read_text(encoding="utf-8")
    masked_packages = read_jsonl(args.masked_packages)
    selected_rows = read_selected(args.selected_windows)
    cases = build_cases(masked_packages, selected_rows, template, args.max_cases)
    write_jsonl(args.cases_out, cases, allow_overwrite=True)

    provider, model, run_status = resolve_run(args.provider, args.model)
    if args.prepare_only or provider == "none" or run_status != "configured":
        write_jsonl(args.outputs_out, [], allow_overwrite=True)
        print(f"Prepared {len(cases)} RQ6 cases; real LLM run skipped ({run_status}).")
        return

    if args.outputs_out.exists() and args.outputs_out.stat().st_size > 0 and not args.allow_overwrite:
        raise FileExistsError(f"Refusing to overwrite existing outputs: {args.outputs_out}.")

    outputs: list[dict[str, Any]] = []
    for case in cases:
        start = time.perf_counter()
        error = ""
        raw_output = ""
        parsed_output = None
        token_usage = {"input_tokens": 0, "output_tokens": 0}
        finish_reason = ""
        try:
            if provider == "openai":
                raw_output, parsed_output, token_usage, finish_reason = call_openai(case, model, args.temperature, args.max_tokens)
            elif provider == "ollama":
                raw_output, parsed_output, token_usage, finish_reason = call_ollama(case, model, args.temperature, args.max_tokens)
        except Exception as exc:
            error = str(exc)
        outputs.append(
            {
                "case_id": case["case_id"],
                "evidence_package_id": case["evidence_package_id"],
                "provider": provider,
                "model_name": model,
                "evaluation_date_utc": utc_now_iso(),
                "temperature": args.temperature,
                "max_tokens": args.max_tokens,
                "prompt_template_version": PROMPT_VERSION,
                "input_token_estimate": case["input_token_estimate"],
                "input_tokens_reported": token_usage["input_tokens"],
                "output_token_estimate": token_estimate(raw_output) if raw_output else 0,
                "output_tokens_reported": token_usage["output_tokens"],
                "finish_reason": finish_reason,
                "latency_seconds": time.perf_counter() - start,
                "raw_output": raw_output,
                "parsed_output": parsed_output,
                "error": error,
            }
        )
    write_jsonl(args.outputs_out, outputs, allow_overwrite=True)
    print(f"Wrote {len(outputs)} real LLM output rows to {args.outputs_out}.")


if __name__ == "__main__":
    main()
