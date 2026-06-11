from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from src.models.baselines import run_baselines  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402
from src.utils.logging import configure_logging  # noqa: E402

LOGGER = logging.getLogger(__name__)
EXPERIMENT_TYPE = "full_public_benchmark_result"
VALIDATION_TYPE = "stage1b_plus_bgl_parser_v2_check"


def load_config(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def template_stats(path: Path) -> dict[str, Any]:
    templates = pd.read_csv(path, escapechar="\\")
    templates["count"] = pd.to_numeric(templates["count"], errors="coerce").fillna(0).astype(int)
    template_count = int(len(templates))
    singleton_count = int(templates["count"].eq(1).sum())
    return {
        "template_count": template_count,
        "singleton_count": singleton_count,
        "singleton_ratio": singleton_count / max(template_count, 1),
    }


def flatten_v2(payload: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for result in payload.get("results", []):
        row = dict(result)
        confusion = row.pop("confusion_matrix", {}) or {}
        row["confusion_tn"] = confusion.get("tn")
        row["confusion_fp"] = confusion.get("fp")
        row["confusion_fn"] = confusion.get("fn")
        row["confusion_tp"] = confusion.get("tp")
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare BGL regex parser v1 and v2 without replacing v1 results.")
    parser.add_argument("--config", type=Path, default=Path("baselines.json"))
    parser.add_argument("--v2_dir", type=Path, default=ROOT / "data" / "processed" / "BGL_regex_v2")
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    args = parser.parse_args()

    configure_logging()
    windows_path = args.v2_dir / "windows.csv"
    templates_path = args.v2_dir / "templates.csv"
    if not windows_path.exists() or not templates_path.exists():
        raise FileNotFoundError(
            "Missing BGL parser_v2 processed files. Run: "
            "python scripts/prepare_bgl.py --raw_dir data/raw/BGL "
            "--out_dir data/processed/BGL_regex_v2 --parser regex_v2 "
            "--summary_root results/parser_v2_workspace"
        )

    config = load_config(args.config)
    windows = pd.read_csv(windows_path)
    if "experiment_type" in windows.columns:
        bad = windows["experiment_type"].astype(str).str.contains("smoke|2k|sample", case=False, regex=True, na=False)
        if bad.any():
            raise ValueError(f"{windows_path} contains smoke/sample rows; refusing parser v2 check.")

    payload = run_baselines(
        windows,
        "BGL",
        config,
        split_mode="random",
        isolation_threshold_modes=["default"],
    )
    payload["dataset"] = "BGL"
    payload["parser_version"] = "regex_v2"
    payload["experiment_type"] = EXPERIMENT_TYPE
    payload["validation_type"] = VALIDATION_TYPE
    payload["input_file"] = str(windows_path)
    payload["generated_at_utc"] = utc_now_iso()
    for result in payload.get("results", []):
        result["parser_version"] = "regex_v2"
        result["experiment_type"] = EXPERIMENT_TYPE
        result["validation_type"] = VALIDATION_TYPE

    ensure_dir(args.metrics_dir)
    metrics_path = args.metrics_dir / "bgl_parser_v2_benchmarks.json"
    with metrics_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    LOGGER.info("Saved parser v2 metrics to %s", metrics_path)

    v1_results_path = args.tables_dir / "full_benchmark_results.csv"
    if not v1_results_path.exists():
        raise FileNotFoundError(f"Missing v1 full benchmark table: {v1_results_path}")
    v1 = pd.read_csv(v1_results_path)
    v1 = v1[(v1["dataset"].eq("BGL")) & (v1["status"].eq("ok"))].copy()
    v1["parser_version"] = "regex_v1"
    v1["threshold_mode"] = v1.get("threshold_mode", "default")

    v2 = flatten_v2(payload)
    v2 = v2[v2["status"].eq("ok")].copy()
    v2["metrics_file"] = metrics_path.name
    v2["parser_version"] = "regex_v2"

    v1_stats = template_stats(ROOT / "data" / "processed" / "BGL" / "templates.csv")
    v2_stats = template_stats(templates_path)

    rows: list[dict[str, Any]] = []
    for _, v2_row in v2.iterrows():
        match = v1[(v1["feature"].eq(v2_row["feature"])) & (v1["model"].eq(v2_row["model"]))]
        if match.empty:
            continue
        v1_row = match.iloc[0]
        rows.append(
            {
                "dataset": "BGL",
                "split_mode": "random",
                "feature": v2_row["feature"],
                "model": v2_row["model"],
                "parser_v1_template_count": v1_stats["template_count"],
                "parser_v2_template_count": v2_stats["template_count"],
                "parser_v1_singleton_ratio": v1_stats["singleton_ratio"],
                "parser_v2_singleton_ratio": v2_stats["singleton_ratio"],
                "parser_v1_f1": v1_row["f1"],
                "parser_v2_f1": v2_row["f1"],
                "f1_delta_v2_minus_v1": float(v2_row["f1"]) - float(v1_row["f1"]),
                "parser_v1_n_features": v1_row["n_features"],
                "parser_v2_n_features": v2_row["n_features"],
                "feature_delta_v2_minus_v1": int(v2_row["n_features"]) - int(v1_row["n_features"]),
                "parser_v1_pr_auc": v1_row["pr_auc"],
                "parser_v2_pr_auc": v2_row["pr_auc"],
                "parser_v1_roc_auc": v1_row["roc_auc"],
                "parser_v2_roc_auc": v2_row["roc_auc"],
                "experiment_type": EXPERIMENT_TYPE,
                "validation_type": VALIDATION_TYPE,
            }
        )

    ensure_dir(args.tables_dir)
    comparison = pd.DataFrame(rows)
    comparison.to_csv(args.tables_dir / "bgl_parser_v1_v2_comparison.csv", index=False)
    LOGGER.info("Saved parser comparison table to %s", args.tables_dir / "bgl_parser_v1_v2_comparison.csv")


if __name__ == "__main__":
    main()
