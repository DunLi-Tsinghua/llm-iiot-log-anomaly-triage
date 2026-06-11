from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.loghub import TEMPLATE_SEP  # noqa: E402
from src.parsing.template_parser import parse_log_line  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "smoke_test_only_not_final_paper_result"


def _bgl_label_from_line(line: str) -> tuple[str, int]:
    first = line.strip().split(maxsplit=1)[0] if line.strip() else ""
    return first, 0 if first == "-" else 1


def _write_windows(df: pd.DataFrame, window_size: int, out_path: Path) -> None:
    ensure_dir(out_path.parent)
    rows: list[dict] = []
    for start in range(0, len(df), window_size):
        chunk = df.iloc[start : start + window_size]
        if chunk.empty:
            continue
        event_ids = chunk["event_id"].astype(str).tolist()
        templates = chunk["normalized_template"].astype(str).tolist()
        label = int(chunk["label"].max())
        rows.append(
            {
                "experiment_type": EXPERIMENT_TYPE,
                "window_id": f"bgl_2k_w{window_size}_{len(rows):05d}",
                "window_size": window_size,
                "start_line_id": int(chunk["line_id"].iloc[0]),
                "end_line_id": int(chunk["line_id"].iloc[-1]),
                "num_events": int(len(chunk)),
                "num_anomaly_lines": int(chunk["label"].sum()),
                "num_normal_lines": int((chunk["label"] == 0).sum()),
                "label": label,
                "event_id_sequence": " ".join(event_ids),
                "template_sequence": TEMPLATE_SEP.join(template.replace(TEMPLATE_SEP, " ") for template in templates),
            }
        )
    pd.DataFrame(rows).to_csv(out_path, index=False)
    LOGGER.info("Saved BGL sample windows w%s to %s", window_size, out_path)


def prepare_bgl_sample(input_path: Path, out_dir: Path, summary_path: Path) -> None:
    if not input_path.exists():
        raise FileNotFoundError(
            f"Missing BGL sample file: {input_path}. Run python scripts/download_samples.py first."
        )
    ensure_dir(out_dir)
    parsed_path = out_dir / "bgl_2k_parsed.csv"
    rows: list[dict] = []
    with input_path.open("r", encoding="utf-8", errors="replace") as handle:
        for line_id, line in enumerate(tqdm(handle, desc="Parsing BGL_2k", unit="line"), start=1):
            raw_label, label = _bgl_label_from_line(line)
            parsed = parse_log_line(line)
            rows.append(
                {
                    "experiment_type": EXPERIMENT_TYPE,
                    "line_id": line_id,
                    "raw_label": raw_label,
                    "label": label,
                    "timestamp": parsed["timestamp"],
                    "log_level": parsed["log_level"],
                    "message": parsed["message"],
                    "normalized_template": parsed["normalized_template"],
                    "event_id": parsed["event_id"],
                    "original_line": parsed["original_line"],
                }
            )

    df = pd.DataFrame(rows)
    df.to_csv(parsed_path, index=False)
    _write_windows(df, 20, out_dir / "bgl_2k_windows_w20.csv")
    _write_windows(df, 50, out_dir / "bgl_2k_windows_w50.csv")

    ensure_dir(summary_path.parent)
    summary = pd.DataFrame(
        [
            {
                "experiment_type": EXPERIMENT_TYPE,
                "dataset": "BGL_2k",
                "file_name": str(input_path),
                "num_lines": len(df),
                "num_templates": int(df["normalized_template"].nunique()) if not df.empty else 0,
                "num_event_ids": int(df["event_id"].nunique()) if not df.empty else 0,
                "num_anomaly_lines": int(df["label"].sum()) if not df.empty else 0,
                "num_normal_lines": int((df["label"] == 0).sum()) if not df.empty else 0,
                "generated_at_utc": utc_now_iso(),
                "usage_note": "preliminary baseline smoke test only",
            }
        ]
    )
    summary.to_csv(summary_path, index=False)
    LOGGER.info("Saved BGL sample parsed data to %s", parsed_path)
    LOGGER.info("Saved BGL sample parse summary to %s", summary_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare LogHub BGL_2k for sample smoke-test baselines.")
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "raw" / "BGL" / "BGL_2k.log")
    parser.add_argument("--out_dir", type=Path, default=ROOT / "data" / "processed" / "BGL")
    parser.add_argument(
        "--summary",
        type=Path,
        default=ROOT / "results" / "tables" / "bgl_2k_sample_parse_summary.csv",
    )
    args = parser.parse_args()
    configure_logging()
    try:
        prepare_bgl_sample(args.input, args.out_dir, args.summary)
    except Exception as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

