from __future__ import annotations

import json
from typing import Any


OUTPUT_SCHEMA: dict[str, Any] = {
    "anomaly_type": "short string category inferred only from provided evidence",
    "root_cause_hypothesis": "brief hypothesis grounded in evidence",
    "security_relevance": "none | low | medium | high with short rationale",
    "recommended_response": "operator-facing next action",
    "confidence": "number between 0 and 1",
    "evidence_line_ids": ["list of evidence_line_id values from the prompt only"],
    "uncertainty_note": "what remains uncertain or why the evidence is insufficient",
}


OUTPUT_SCHEMA_COMPACT: dict[str, Any] = {
    "anomaly_type": {
        "value": "short string category inferred only from provided evidence",
        "evidence_line_ids": ["evidence lines supporting this field"],
    },
    "root_cause_hypothesis": {
        "value": "brief hypothesis grounded in evidence",
        "evidence_line_ids": ["evidence lines supporting this field"],
    },
    "security_relevance": {
        "value": "none | low | medium | high with short rationale",
        "evidence_line_ids": ["evidence lines supporting this field, or empty if none"],
    },
    "recommended_response": {
        "value": "operator-facing next action",
        "evidence_line_ids": ["evidence lines supporting this field"],
    },
    "confidence": "number between 0 and 1",
    "evidence_line_ids": ["all cited evidence_line_id values from the prompt only"],
    "uncertainty_note": "what remains uncertain or why evidence is insufficient",
}


SYSTEM_PROMPT = (
    "You are a log triage assistant. Use only the provided masked evidence lines and metadata. "
    "Do not infer unseen logs, hosts, users, files, or causes. Return one valid JSON object only."
)

COMPACT_SYSTEM_PROMPT = (
    "You are a log triage assistant. Use only the masked evidence. Return one compact valid JSON object. "
    "Every anomaly_type, root_cause_hypothesis, and recommended_response field must cite evidence_line_ids."
)


def build_user_payload(masked_package: dict[str, Any]) -> dict[str, Any]:
    return {
        "task": "Classify and summarize the suspicious log window after an edge anomaly detector flagged or missed it.",
        "result_type": masked_package["result_type"],
        "dataset": masked_package["dataset"],
        "window_id": masked_package["window_id"],
        "selection_reason": masked_package["selection_reason"],
        "edge_detector": {
            "model": masked_package["edge_model"],
            "feature": masked_package["edge_feature"],
            "prediction": masked_package["edge_prediction"],
            "anomaly_score": masked_package["edge_score"],
            "score_threshold": masked_package["score_threshold"],
            "true_label_for_research_audit": masked_package["label"],
        },
        "top_event_templates": masked_package["top_event_templates"],
        "log_levels": masked_package["log_levels"],
        "components": masked_package["components"],
        "masked_evidence_lines": masked_package["evidence_lines"],
        "required_json_schema": OUTPUT_SCHEMA,
        "rules": [
            "Use only evidence_line_ids that appear in masked_evidence_lines.",
            "If evidence is insufficient, say so in uncertainty_note.",
            "Do not claim improved anomaly detection performance.",
            "Do not include unmasked identifiers.",
        ],
    }


def build_prompt_package(masked_package: dict[str, Any], prompt_version: str) -> dict[str, Any]:
    payload = build_user_payload(masked_package)
    return {
        "triage_id": masked_package["triage_id"],
        "prompt_version": prompt_version,
        "system_prompt": SYSTEM_PROMPT,
        "user_payload": payload,
        "prompt_text": SYSTEM_PROMPT + "\n\n" + json.dumps(payload, ensure_ascii=False, indent=2),
    }


def build_compact_user_payload(masked_package: dict[str, Any]) -> dict[str, Any]:
    return {
        "task": "Triage one suspicious log window selected by an edge detector.",
        "result_type": masked_package["result_type"],
        "dataset": masked_package["dataset"],
        "window_id": masked_package["window_id"],
        "selection_reason": masked_package["selection_reason"],
        "edge_detector": {
            "model": masked_package["edge_model"],
            "feature": masked_package["edge_feature"],
            "prediction": masked_package["edge_prediction"],
            "anomaly_score": masked_package["edge_score"],
            "score_threshold": masked_package["score_threshold"],
        },
        "edge_model_top_features": masked_package.get("edge_model_top_features", []),
        "top_event_templates": masked_package["top_event_templates"],
        "log_levels": masked_package["log_levels"],
        "components": masked_package["components"],
        "masked_evidence_lines": masked_package["evidence_lines"],
        "required_json_schema": OUTPUT_SCHEMA_COMPACT,
        "rules": [
            "Use only provided evidence_line_ids.",
            "Cite evidence_line_ids inside anomaly_type, root_cause_hypothesis, and recommended_response.",
            "If unsure, lower confidence and explain in uncertainty_note.",
            "Do not claim anomaly-detection F1 improvement.",
        ],
    }


def build_compact_prompt_package(masked_package: dict[str, Any], prompt_version: str) -> dict[str, Any]:
    payload = build_compact_user_payload(masked_package)
    return {
        "triage_id": masked_package["triage_id"],
        "prompt_version": prompt_version,
        "system_prompt": COMPACT_SYSTEM_PROMPT,
        "user_payload": payload,
        "prompt_text": COMPACT_SYSTEM_PROMPT + "\n\n" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    }


def write_output_schema(path) -> None:
    path.write_text(json.dumps(OUTPUT_SCHEMA, indent=2), encoding="utf-8")
