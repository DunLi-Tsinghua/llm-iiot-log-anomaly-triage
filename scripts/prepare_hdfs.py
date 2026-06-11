from __future__ import annotations

import argparse
import csv
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.loghub import (  # noqa: E402
    event_sequence_join,
    extract_hdfs_block_ids,
    find_hdfs_labels,
    find_hdfs_log,
    hdfs_missing_message,
    load_hdfs_labels,
    parse_hdfs_line,
    sequence_from_event_ids,
)
from src.parsing.template_extractor import create_template_extractor  # noqa: E402
from src.utils.io import ensure_dir, update_dataset_summary, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "full_public_benchmark_result"


def prepare_hdfs(
    raw_dir: Path,
    out_dir: Path,
    parser: str = "regex",
    max_lines: int | None = None,
    summary_root: Path = ROOT,
) -> None:
    log_path = find_hdfs_log(raw_dir)
    label_path = find_hdfs_labels(raw_dir)
    if log_path is None or label_path is None:
        raise FileNotFoundError(hdfs_missing_message(raw_dir))

    ensure_dir(out_dir)
    parsed_path = out_dir / "parsed_events.csv"
    templates_path = out_dir / "templates.csv"
    windows_path = out_dir / "windows.csv"
    labels = load_hdfs_labels(label_path)
    extractor = create_template_extractor(parser)

    sessions: dict[str, dict] = {}
    total_lines = 0
    parsed_lines = 0
    malformed_lines = 0
    lines_without_block = 0
    unlabeled_block_refs = 0

    LOGGER.info("Reading HDFS logs from %s", log_path)
    with log_path.open("r", encoding="utf-8", errors="replace") as log_handle, parsed_path.open(
        "w", newline="", encoding="utf-8"
    ) as parsed_handle:
        fieldnames = [
            "experiment_type",
            "line_id",
            "date",
            "time",
            "timestamp",
            "pid",
            "level",
            "component",
            "content",
            "block_ids",
            "label",
            "event_id",
            "event_template",
        ]
        writer = csv.DictWriter(parsed_handle, fieldnames=fieldnames)
        writer.writeheader()

        for line_id, line in enumerate(log_handle, start=1):
            if max_lines is not None and line_id > max_lines:
                break
            total_lines += 1
            parsed = parse_hdfs_line(line.rstrip("\n"))
            if parsed["date"] is None:
                malformed_lines += 1
            else:
                parsed_lines += 1

            content = str(parsed["content"] or "")
            event_id, template = extractor.add(content)
            block_ids = extract_hdfs_block_ids(line)
            if not block_ids:
                lines_without_block += 1

            known_labels = [labels[block_id] for block_id in block_ids if block_id in labels]
            line_label = max(known_labels) if known_labels else ""
            writer.writerow(
                {
                    "experiment_type": EXPERIMENT_TYPE,
                    **parsed,
                    "line_id": line_id,
                    "block_ids": " ".join(block_ids),
                    "label": line_label,
                    "event_id": event_id,
                    "event_template": template,
                }
            )

            for block_id in block_ids:
                if block_id not in labels:
                    unlabeled_block_refs += 1
                    continue
                session = sessions.setdefault(
                    block_id,
                    {
                        "label": labels[block_id],
                        "event_ids": [],
                        "start_time": parsed["timestamp"],
                        "end_time": parsed["timestamp"],
                    },
                )
                session["event_ids"].append(event_id)
                if session["start_time"] is None and parsed["timestamp"] is not None:
                    session["start_time"] = parsed["timestamp"]
                if parsed["timestamp"] is not None:
                    session["end_time"] = parsed["timestamp"]

            if line_id % 1_000_000 == 0:
                LOGGER.info("Processed %s HDFS lines.", f"{line_id:,}")

    extractor.to_frame().to_csv(templates_path, index=False)

    window_count = 0
    anomaly_windows = 0
    with windows_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [
            "experiment_type",
            "window_id",
            "block_id",
            "label",
            "num_events",
            "start_time",
            "end_time",
            "event_id_sequence",
            "template_sequence",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for block_id, session in sorted(
            sessions.items(), key=lambda item: (item[1]["start_time"] or "", item[0])
        ):
            event_ids = session["event_ids"]
            if not event_ids:
                continue
            label = int(session["label"])
            anomaly_windows += label
            window_count += 1
            writer.writerow(
                {
                    "experiment_type": EXPERIMENT_TYPE,
                    "window_id": block_id,
                    "block_id": block_id,
                    "label": label,
                    "num_events": len(event_ids),
                    "start_time": session["start_time"],
                    "end_time": session["end_time"],
                    "event_id_sequence": event_sequence_join(event_ids),
                    "template_sequence": sequence_from_event_ids(event_ids, extractor.id_to_template),
                }
            )

    if window_count == 0:
        raise ValueError("No labeled HDFS sessions were produced. Check that HDFS.log matches anomaly_label.csv.")

    summary_path = update_dataset_summary(
        summary_root,
        {
            "experiment_type": EXPERIMENT_TYPE,
            "dataset": "HDFS",
            "raw_log_file": str(log_path),
            "label_file": str(label_path),
            "window_type": "block_session",
            "n_log_lines": total_lines,
            "n_parsed_lines": parsed_lines,
            "n_malformed_lines": malformed_lines,
            "n_lines_without_block": lines_without_block,
            "n_unlabeled_block_refs": unlabeled_block_refs,
            "n_windows": window_count,
            "n_normal_windows": window_count - anomaly_windows,
            "n_anomaly_windows": anomaly_windows,
            "n_templates": len(extractor.id_to_template),
            "parser": parser,
            "generated_at_utc": utc_now_iso(),
        },
    )
    LOGGER.info("Saved parsed events to %s", parsed_path)
    LOGGER.info("Saved templates to %s", templates_path)
    LOGGER.info("Saved windows to %s", windows_path)
    LOGGER.info("Updated dataset summary at %s", summary_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare LogHub HDFS_v1 for baseline anomaly detection.")
    parser.add_argument("--raw_dir", type=Path, default=ROOT / "data" / "raw" / "HDFS")
    parser.add_argument("--out_dir", type=Path, default=ROOT / "data" / "processed" / "HDFS")
    parser.add_argument("--parser", choices=["regex", "regex_v2", "drain3"], default="regex")
    parser.add_argument("--max_lines", type=int, default=None, help="Optional development-only line limit.")
    parser.add_argument("--summary_root", type=Path, default=ROOT)
    args = parser.parse_args()
    configure_logging()
    try:
        prepare_hdfs(args.raw_dir, args.out_dir, args.parser, args.max_lines, args.summary_root)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
