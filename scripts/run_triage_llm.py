from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from src.triage.adapters import resolve_adapter  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402


def load_config(path: Path) -> dict:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 2 triage adapter on masked prompt packages.")
    parser.add_argument("--triage_config", type=Path, default=Path("triage.json"))
    parser.add_argument("--adapter", choices=["mock", "api", "auto"], default=None)
    parser.add_argument("--prompts", type=Path, default=ROOT / "results" / "triage" / "prompt_packages.jsonl")
    parser.add_argument("--out_dir", type=Path, default=ROOT / "results" / "triage")
    args = parser.parse_args()

    config = load_config(args.triage_config)
    adapter_mode = args.adapter or str(config.get("adapter", "mock"))
    adapter = resolve_adapter(adapter_mode)
    ensure_dir(args.out_dir)
    out_path = args.out_dir / "triage_outputs.jsonl"
    rows = []
    with out_path.open("w", encoding="utf-8") as handle:
        for prompt_package in iter_jsonl(args.prompts):
            response = adapter.generate(prompt_package)
            row = {
                "triage_id": prompt_package["triage_id"],
                "result_type": response.result_type,
                "adapter": response.adapter,
                "prompt_version": prompt_package.get("prompt_version"),
                "raw_output": response.raw_output,
                "parsed_output": response.parsed_output,
                "latency_seconds": response.latency_seconds,
                "generated_at_utc": utc_now_iso(),
            }
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
    print(f"Saved {len(rows)} triage outputs to {out_path} with adapter={adapter.name}")


if __name__ == "__main__":
    main()
