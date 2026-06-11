from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AdapterResponse:
    adapter: str
    result_type: str
    raw_output: str
    parsed_output: dict[str, Any] | None
    latency_seconds: float


def _json_output(
    anomaly_type: str,
    root_cause_hypothesis: str,
    security_relevance: str,
    recommended_response: str,
    confidence: float,
    evidence_line_ids: list[str],
    uncertainty_note: str,
) -> dict[str, Any]:
    return {
        "anomaly_type": anomaly_type,
        "root_cause_hypothesis": root_cause_hypothesis,
        "security_relevance": security_relevance,
        "recommended_response": recommended_response,
        "confidence": confidence,
        "evidence_line_ids": evidence_line_ids,
        "uncertainty_note": uncertainty_note,
    }


class MockTriageAdapter:
    name = "mock"
    result_type = "mock_debug_not_paper_result"

    def generate(self, prompt_package: dict[str, Any]) -> AdapterResponse:
        start = time.perf_counter()
        payload = prompt_package["user_payload"]
        evidence = payload.get("masked_evidence_lines", [])
        evidence_text = " ".join(str(line.get("masked_text", "")) for line in evidence).lower()
        templates = " ".join(str(item.get("template", "")) for item in payload.get("top_event_templates", [])).lower()
        combined = f"{evidence_text} {templates}"
        evidence_ids = [str(line["evidence_line_id"]) for line in evidence[:3]]

        if "socket" in combined or "broken pipe" in combined or "timeout" in combined:
            anomaly_type = "communication_or_io_error"
            hypothesis = "Evidence contains socket, timeout, or broken-pipe signals in the selected window."
            response = "Inspect the affected service path, network channel, and retry/error counters around the cited lines."
        elif "core" in combined or "fatal" in combined or "machine check" in combined:
            anomaly_type = "system_fault_or_core_event"
            hypothesis = "Evidence contains core-generation, fatal, or machine-check style signals."
            response = "Correlate with node health, kernel/RAS messages, and adjacent hardware fault reports."
        elif "alignment" in combined or "tlb" in combined or "interrupt" in combined:
            anomaly_type = "processor_or_memory_exception"
            hypothesis = "Evidence contains processor, memory, TLB, or alignment exception patterns."
            response = "Check whether exception volume is isolated to a component or recurring across adjacent windows."
        elif "block" in combined or "datanode" in combined:
            anomaly_type = "hdfs_block_lifecycle_event"
            hypothesis = "Evidence centers on HDFS block transfer, replication, or storage lifecycle messages."
            response = "Review HDFS block/session context and compare with neighboring sessions before escalation."
        else:
            anomaly_type = "pattern_requires_human_review"
            hypothesis = "The masked evidence does not match a stronger mock triage rule."
            response = "Have an operator review the cited evidence and surrounding window context."

        compact_schema = isinstance(payload.get("required_json_schema", {}).get("anomaly_type"), dict)
        if compact_schema:
            output = {
                "anomaly_type": {"value": anomaly_type, "evidence_line_ids": evidence_ids[:2]},
                "root_cause_hypothesis": {"value": hypothesis, "evidence_line_ids": evidence_ids[:2]},
                "security_relevance": {
                    "value": "low: mock adapter found operational evidence only, not a verified security incident.",
                    "evidence_line_ids": evidence_ids[:1],
                },
                "recommended_response": {"value": response, "evidence_line_ids": evidence_ids[:2]},
                "confidence": 0.35,
                "evidence_line_ids": evidence_ids,
                "uncertainty_note": "Mock deterministic dry-run output; not a real LLM result and not suitable for paper claims.",
            }
        else:
            output = _json_output(
                anomaly_type=anomaly_type,
                root_cause_hypothesis=hypothesis,
                security_relevance="low: mock adapter found operational evidence only, not a verified security incident.",
                recommended_response=response,
                confidence=0.35,
                evidence_line_ids=evidence_ids,
                uncertainty_note="Mock deterministic dry-run output; not a real LLM result and not suitable for paper claims.",
            )
        latency = time.perf_counter() - start
        return AdapterResponse(
            adapter=self.name,
            result_type=self.result_type,
            raw_output=json.dumps(output, ensure_ascii=False),
            parsed_output=output,
            latency_seconds=latency,
        )


class OpenAICompatibleAdapter:
    name = "api"
    result_type = "real_llm_pilot_result"

    def __init__(self) -> None:
        self.api_key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
        self.model = os.environ.get("LLM_MODEL") or os.environ.get("OPENAI_MODEL")
        self.base_url = self._resolve_endpoint()
        if not self.api_key or not self.model:
            raise RuntimeError(
                "API adapter requires LLM_API_KEY or OPENAI_API_KEY and LLM_MODEL or OPENAI_MODEL. "
                "Use --adapter mock for reproducible dry runs without paid API keys."
            )

    @staticmethod
    def _resolve_endpoint() -> str:
        endpoint = (
            os.environ.get("LLM_BASE_URL")
            or os.environ.get("LLM_API_ENDPOINT")
            or os.environ.get("LLM_API_BASE")
            or os.environ.get("OPENAI_BASE_URL")
            or "https://api.openai.com/v1/chat/completions"
        ).rstrip("/")
        if endpoint.endswith("/chat/completions"):
            return endpoint
        return endpoint + "/chat/completions"

    @staticmethod
    def _parse_json_content(content: str) -> dict[str, Any] | None:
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

    def generate(self, prompt_package: dict[str, Any]) -> AdapterResponse:
        start = time.perf_counter()
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": prompt_package["system_prompt"]},
                {"role": "user", "content": json.dumps(prompt_package["user_payload"], ensure_ascii=False)},
            ],
        }
        request = urllib.request.Request(
            self.base_url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
        parsed = self._parse_json_content(content)
        latency = time.perf_counter() - start
        return AdapterResponse(
            adapter=self.name,
            result_type=self.result_type,
            raw_output=content,
            parsed_output=parsed,
            latency_seconds=latency,
        )


def resolve_adapter(mode: str):
    mode = mode.lower()
    if mode == "mock":
        return MockTriageAdapter()
    if mode == "api":
        return OpenAICompatibleAdapter()
    if mode == "auto":
        if (os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")) and (
            os.environ.get("LLM_MODEL") or os.environ.get("OPENAI_MODEL")
        ):
            return OpenAICompatibleAdapter()
        return MockTriageAdapter()
    raise ValueError("Unsupported adapter mode. Use mock, api, or auto.")
