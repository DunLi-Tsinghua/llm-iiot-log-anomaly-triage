from __future__ import annotations

import argparse
import csv
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.loghub import (  # noqa: E402
    bgl_missing_message,
    epoch_to_iso,
    event_sequence_join,
    find_bgl_log,
    parse_bgl_line,
    parse_bgl_line_v2,
    sequence_from_event_ids,
)
from src.parsing.template_extractor import create_template_extractor  # noqa: E402
from src.utils.io import ensure_dir, update_dataset_summary, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "full_public_benchmark_result"


def prepare_bgl(
    raw_dir: Path,
    out_dir: Path,
    parser: str = "regex",
    window_seconds: int = 300,
    max_lines: int | None = None,
    summary_root: Path = ROOT,
) -> None:
    log_path = find_bgl_log(raw_dir)
    if log_path is None:
        raise FileNotFoundError(bgl_missing_message(raw_dir))

    ensure_dir(out_dir)
    parsed_path = out_dir / "parsed_events.csv"
    templates_path = out_dir / "templates.csv"
    windows_path = out_dir / "windows.csv"
    extractor = create_template_extractor(parser)
    parse_line = parse_bgl_line_v2 if parser == "regex_v2" else parse_bgl_line

    windows: dict[int, dict] = {}
    total_lines = 0
    parsed_lines = 0
    malformed_lines = 0
    no_timestamp_lines = 0
    origin_ts: int | None = None

    LOGGER.info("Reading BGL logs from %s", log_path)
    with log_path.open("r", encoding="utf-8", errors="replace") as log_handle, parsed_path.open(
        "w", newline="", encoding="utf-8"
    ) as parsed_handle:
        fieldnames = [
            "experiment_type",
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
        writer = csv.DictWriter(parsed_handle, fieldnames=fieldnames, escapechar="\\", quoting=csv.QUOTE_ALL)
        writer.writeheader()

        for line_id, line in enumerate(log_handle, start=1):
            if max_lines is not None and line_id > max_lines:
                break
            total_lines += 1
            parsed = parse_line(line)
            if parsed["raw_label"] is None:
                malformed_lines += 1
            else:
                parsed_lines += 1

            content = str(parsed["content"] or "")
            event_id, template = extractor.add(content)
            timestamp_epoch = parsed["timestamp_epoch"]
            timestamp_iso = epoch_to_iso(timestamp_epoch if isinstance(timestamp_epoch, int) else None)
            writer.writerow(
                {
                    "experiment_type": EXPERIMENT_TYPE,
                    **parsed,
                    "line_id": line_id,
                    "timestamp": timestamp_iso,
                    "event_id": event_id,
                    "event_template": template,
                }
            )

            if not isinstance(timestamp_epoch, int) or parsed["label"] is None:
                no_timestamp_lines += 1
                continue

            if origin_ts is None:
                origin_ts = timestamp_epoch
            window_index = (timestamp_epoch - origin_ts) // window_seconds
            window = windows.setdefault(
                window_index,
                {
                    "label": 0,
                    "event_ids": [],
                    "start_epoch": origin_ts + window_index * window_seconds,
                    "end_epoch": origin_ts + (window_index + 1) * window_seconds - 1,
                    "first_timestamp_epoch": timestamp_epoch,
                    "last_timestamp_epoch": timestamp_epoch,
                    "anomaly_events": 0,
                },
            )
            label = int(parsed["label"])
            window["label"] = max(window["label"], label)
            window["event_ids"].append(event_id)
            window["first_timestamp_epoch"] = min(window["first_timestamp_epoch"], timestamp_epoch)
            window["last_timestamp_epoch"] = max(window["last_timestamp_epoch"], timestamp_epoch)
            window["anomaly_events"] += label

            if line_id % 1_000_000 == 0:
                LOGGER.info("Processed %s BGL lines.", f"{line_id:,}")

    extractor.to_frame().to_csv(templates_path, index=False, escapechar="\\", quoting=csv.QUOTE_ALL)

    window_count = 0
    anomaly_windows = 0
    anomaly_events = 0
    with windows_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [
            "experiment_type",
            "window_id",
            "label",
            "num_events",
            "num_anomaly_events",
            "start_time",
            "end_time",
            "first_event_time",
            "last_event_time",
            "event_id_sequence",
            "template_sequence",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, escapechar="\\", quoting=csv.QUOTE_ALL)
        writer.writeheader()
        for window_index in sorted(windows):
            window = windows[window_index]
            event_ids = window["event_ids"]
            if not event_ids:
                continue
            label = int(window["label"])
            window_count += 1
            anomaly_windows += label
            anomaly_events += int(window["anomaly_events"])
            writer.writerow(
                {
                    "experiment_type": EXPERIMENT_TYPE,
                    "window_id": f"bgl_{window_index:08d}",
                    "label": label,
                    "num_events": len(event_ids),
                    "num_anomaly_events": int(window["anomaly_events"]),
                    "start_time": epoch_to_iso(window["start_epoch"]),
                    "end_time": epoch_to_iso(window["end_epoch"]),
                    "first_event_time": epoch_to_iso(window["first_timestamp_epoch"]),
                    "last_event_time": epoch_to_iso(window["last_timestamp_epoch"]),
                    "event_id_sequence": event_sequence_join(event_ids),
                    "template_sequence": sequence_from_event_ids(event_ids, extractor.id_to_template),
                }
            )

    if window_count == 0:
        raise ValueError("No BGL windows were produced. Check the BGL.log format and timestamps.")

    summary_path = update_dataset_summary(
        summary_root,
        {
            "experiment_type": EXPERIMENT_TYPE,
            "dataset": "BGL",
            "raw_log_file": str(log_path),
            "label_file": "first_column",
            "window_type": f"time_{window_seconds}s",
            "n_log_lines": total_lines,
            "n_parsed_lines": parsed_lines,
            "n_malformed_lines": malformed_lines,
            "n_lines_without_timestamp": no_timestamp_lines,
            "n_windows": window_count,
            "n_normal_windows": window_count - anomaly_windows,
            "n_anomaly_windows": anomaly_windows,
            "n_anomaly_events": anomaly_events,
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
    parser = argparse.ArgumentParser(description="Prepare LogHub BGL for baseline anomaly detection.")
    parser.add_argument("--raw_dir", type=Path, default=ROOT / "data" / "raw" / "BGL")
    parser.add_argument("--out_dir", type=Path, default=ROOT / "data" / "processed" / "BGL")
    parser.add_argument("--parser", choices=["regex", "regex_v2", "drain3"], default="regex")
    parser.add_argument("--window_seconds", type=int, default=300)
    parser.add_argument("--max_lines", type=int, default=None, help="Optional development-only line limit.")
    parser.add_argument("--summary_root", type=Path, default=ROOT)
    args = parser.parse_args()
    configure_logging()
    try:
        prepare_bgl(args.raw_dir, args.out_dir, args.parser, args.window_seconds, args.max_lines, args.summary_root)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
