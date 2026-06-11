from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from src.triage.masking import combine_counts, mask_text  # noqa: E402
from src.triage.prompts import build_prompt_package, write_output_schema  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402


def load_config(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def iso_to_epoch(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True, errors="coerce").astype("int64") // 1_000_000_000


def sample_evidence(rows: list[dict[str, Any]], max_lines: int) -> list[dict[str, Any]]:
    if len(rows) <= max_lines:
        return rows
    head_count = max_lines // 2
    tail_count = max_lines - head_count
    return rows[:head_count] + rows[-tail_count:]


def event_summary(lines: list[dict[str, Any]], max_top_templates: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    template_counts: Counter[str] = Counter()
    level_counts: Counter[str] = Counter()
    component_counts: Counter[str] = Counter()
    template_id: dict[str, str] = {}
    for line in lines:
        template = str(line.get("event_template", "") or "<MISSING>")
        event_id = str(line.get("event_id", "") or "")
        template_counts[template] += 1
        template_id.setdefault(template, event_id)
        level_counts[str(line.get("level", "") or "<MISSING>")] += 1
        component_counts[str(line.get("component", "") or "<MISSING>")] += 1
    top_templates = [
        {"event_id": template_id.get(template, ""), "template": template, "count": count}
        for template, count in template_counts.most_common(max_top_templates)
    ]
    log_levels = [{"level": key, "count": count} for key, count in level_counts.most_common()]
    components = [{"component": key, "count": count} for key, count in component_counts.most_common()]
    return top_templates, log_levels, components


def package_line(dataset: str, row: dict[str, Any]) -> dict[str, Any]:
    if dataset == "HDFS":
        raw_text = (
            f"{row.get('date', '')} {row.get('time', '')} {row.get('pid', '')} "
            f"{row.get('level', '')} {row.get('component', '')}: {row.get('content', '')}"
        ).strip()
    else:
        raw_text = (
            f"{row.get('raw_label', '')} {row.get('timestamp_epoch', '')} {row.get('date', '')} "
            f"{row.get('node', '')} {row.get('time', '')} {row.get('node_repeat', '')} "
            f"{row.get('type', '')} {row.get('component', '')} {row.get('level', '')} {row.get('content', '')}"
        ).strip()
    return {
        "evidence_line_id": "",
        "raw_line_id": int(float(row["line_id"])),
        "timestamp": row.get("timestamp"),
        "level": row.get("level"),
        "component": row.get("component"),
        "event_id": row.get("event_id"),
        "event_template": row.get("event_template"),
        "raw_text": raw_text,
    }


def mask_line(line: dict[str, Any]) -> dict[str, Any]:
    masked = mask_text(line.get("raw_text", ""))
    out = dict(line)
    out.pop("raw_text", None)
    out.pop("raw_line_id", None)
    timestamp_mask = mask_text(out.get("timestamp", ""))
    out["timestamp"] = timestamp_mask.text
    out["masked_text"] = masked.text
    out["mask_counts"] = combine_counts([masked.counts, timestamp_mask.counts])
    return out


def base_package(selection: pd.Series, result_type: str) -> dict[str, Any]:
    return {
        "triage_id": selection["triage_id"],
        "result_type": result_type,
        "dataset": selection["dataset"],
        "window_id": selection["window_id"],
        "selection_reason": selection["selection_reason"],
        "label": int(selection["label"]),
        "edge_prediction": int(selection["edge_prediction"]),
        "edge_score": float(selection["edge_score"]),
        "score_threshold": float(selection["score_threshold"]),
        "score_percentile": float(selection["score_percentile"]),
        "edge_model": selection["edge_model"],
        "edge_feature": selection["edge_feature"],
        "start_time": selection.get("start_time"),
        "end_time": selection.get("end_time"),
        "generated_at_utc": utc_now_iso(),
    }


def masked_metadata(package: dict[str, Any]) -> tuple[dict[str, Any], dict[str, int]]:
    masked = dict(package)
    counts = []
    for key in ["window_id", "start_time", "end_time"]:
        result = mask_text(masked.get(key, ""))
        masked[key] = result.text
        counts.append(result.counts)
    return masked, combine_counts(counts)


def load_hdfs_evidence(selected: pd.DataFrame, max_lines: int, chunksize: int) -> dict[str, list[dict[str, Any]]]:
    hdfs = selected[selected["dataset"].eq("HDFS")].copy()
    by_triage: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if hdfs.empty:
        return by_triage
    block_to_triage = {str(row["block_id"]): str(row["triage_id"]) for _, row in hdfs.iterrows()}
    parsed_path = ROOT / "data" / "processed" / "HDFS" / "parsed_events.csv"
    usecols = ["line_id", "timestamp", "date", "time", "pid", "level", "component", "content", "block_ids", "event_id", "event_template"]
    for chunk in pd.read_csv(parsed_path, usecols=usecols, dtype=str, chunksize=chunksize, keep_default_na=False):
        for block_id, triage_id in block_to_triage.items():
            if len(by_triage[triage_id]) >= max_lines:
                continue
            matches = chunk[chunk["block_ids"].str.contains(block_id, regex=False, na=False)]
            if matches.empty:
                continue
            for row in matches.head(max_lines - len(by_triage[triage_id])).to_dict("records"):
                by_triage[triage_id].append(package_line("HDFS", row))
        if all(len(by_triage[tid]) >= max_lines for tid in block_to_triage.values()):
            break
    return by_triage


def load_bgl_evidence(selected: pd.DataFrame, max_lines: int, chunksize: int) -> dict[str, list[dict[str, Any]]]:
    bgl = selected[selected["dataset"].eq("BGL")].copy()
    by_triage: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if bgl.empty:
        return by_triage
    bgl["start_epoch"] = iso_to_epoch(bgl["start_time"])
    bgl["end_epoch"] = iso_to_epoch(bgl["end_time"])
    intervals = [
        (str(row["triage_id"]), int(row["start_epoch"]), int(row["end_epoch"]))
        for _, row in bgl.iterrows()
        if pd.notna(row["start_epoch"]) and pd.notna(row["end_epoch"])
    ]
    parsed_path = ROOT / "data" / "processed" / "BGL" / "parsed_events.csv"
    usecols = [
        "line_id",
        "raw_label",
        "label",
        "timestamp_epoch",
        "timestamp",
        "date",
        "node",
        "time",
        "node_repeat",
        "type",
        "component",
        "level",
        "content",
        "event_id",
        "event_template",
    ]
    for chunk in pd.read_csv(
        parsed_path,
        usecols=usecols,
        dtype=str,
        chunksize=chunksize,
        escapechar="\\",
        keep_default_na=False,
    ):
        ts = pd.to_numeric(chunk["timestamp_epoch"], errors="coerce")
        for triage_id, start_epoch, end_epoch in intervals:
            if len(by_triage[triage_id]) >= max_lines:
                continue
            matches = chunk[(ts >= start_epoch) & (ts <= end_epoch)]
            if matches.empty:
                continue
            for row in matches.head(max_lines - len(by_triage[triage_id])).to_dict("records"):
                by_triage[triage_id].append(package_line("BGL", row))
        if all(len(by_triage[tid]) >= max_lines for tid, _, _ in intervals):
            break
    return by_triage


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build original, masked, and prompt packages for Stage 2 triage.")
    parser.add_argument("--triage_config", type=Path, default=Path("triage.json"))
    parser.add_argument("--selected_windows", type=Path, default=ROOT / "results" / "triage" / "selected_windows.csv")
    parser.add_argument("--out_dir", type=Path, default=ROOT / "results" / "triage")
    parser.add_argument("--chunksize", type=int, default=200_000)
    args = parser.parse_args()

    config = load_config(args.triage_config)
    selected = pd.read_csv(args.selected_windows)
    max_lines = int(config.get("max_evidence_lines_per_window", 25))
    max_top_templates = int(config.get("max_top_templates", 10))
    result_type = str(config.get("result_type", "mock_debug_not_paper_result"))
    prompt_version = str(config.get("prompt_version", "stage2_triage_v1"))

    evidence_by_triage = {}
    evidence_by_triage.update(load_hdfs_evidence(selected, max_lines, args.chunksize))
    evidence_by_triage.update(load_bgl_evidence(selected, max_lines, args.chunksize))

    original_packages: list[dict[str, Any]] = []
    masked_packages: list[dict[str, Any]] = []
    prompt_packages: list[dict[str, Any]] = []
    for _, selection in selected.iterrows():
        triage_id = str(selection["triage_id"])
        lines = sample_evidence(evidence_by_triage.get(triage_id, []), max_lines)
        for index, line in enumerate(lines, start=1):
            line["evidence_line_id"] = f"E{index:02d}"
        top_templates, log_levels, components = event_summary(lines, max_top_templates)
        original = {
            **base_package(selection, result_type),
            "top_event_templates": top_templates,
            "log_levels": log_levels,
            "components": components,
            "evidence_lines": lines,
            "evidence_line_count": len(lines),
        }
        masked_lines = [mask_line(line) for line in lines]
        masked_template_items = []
        for item in top_templates:
            masked_template = mask_text(item["template"])
            masked_template_items.append({**item, "template": masked_template.text, "mask_counts": masked_template.counts})
        masked_base, metadata_mask_counts = masked_metadata(base_package(selection, result_type))
        masked = {
            **masked_base,
            "top_event_templates": masked_template_items,
            "log_levels": log_levels,
            "components": components,
            "evidence_lines": masked_lines,
            "evidence_line_count": len(masked_lines),
            "mask_counts_total": combine_counts(
                [metadata_mask_counts]
                + [line["mask_counts"] for line in masked_lines]
                + [item["mask_counts"] for item in masked_template_items]
            ),
        }
        original_packages.append(original)
        masked_packages.append(masked)
        prompt_packages.append(build_prompt_package(masked, prompt_version))

    ensure_dir(args.out_dir)
    write_jsonl(args.out_dir / "evidence_packages_original.jsonl", original_packages)
    write_jsonl(args.out_dir / "evidence_packages_masked.jsonl", masked_packages)
    write_jsonl(args.out_dir / "prompt_packages.jsonl", prompt_packages)
    write_output_schema(args.out_dir / "llm_output_schema.json")
    print(f"Saved {len(masked_packages)} triage evidence packages to {args.out_dir}")


if __name__ == "__main__":
    main()
