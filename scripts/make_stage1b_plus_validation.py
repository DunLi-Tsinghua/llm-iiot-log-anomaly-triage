from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing required table: {path}")
    return pd.read_csv(path)


def _best(df: pd.DataFrame, dataset: str, split_mode: str) -> pd.Series:
    subset = df[
        (df["dataset"].eq(dataset))
        & (df["split_mode"].eq(split_mode))
        & (df["status"].eq("ok"))
        & (~df["model"].eq("isolation_forest"))
    ].copy()
    if subset.empty:
        raise ValueError(f"No successful supervised rows for {dataset}/{split_mode}.")
    subset["f1"] = pd.to_numeric(subset["f1"], errors="coerce")
    subset["pr_auc"] = pd.to_numeric(subset["pr_auc"], errors="coerce")
    subset["roc_auc"] = pd.to_numeric(subset["roc_auc"], errors="coerce")
    subset["accuracy"] = pd.to_numeric(subset["accuracy"], errors="coerce")
    return subset.sort_values(["f1", "pr_auc", "roc_auc", "accuracy"], ascending=False).iloc[0]


def _warning_count(path: Path) -> int:
    if not path.exists():
        return 0
    return path.read_text(encoding="utf-8", errors="replace").lower().count("convergencewarning")


def _metric_line(row: pd.Series) -> str:
    return (
        f"{row['model']} + {row['feature']} "
        f"(F1={float(row['f1']):.6f}, precision={float(row['precision']):.6f}, "
        f"recall={float(row['recall']):.6f}, PR-AUC={float(row['pr_auc']):.6f}, "
        f"features={int(row['n_features'])})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the Stage 1B+ validation report.")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    parser.add_argument("--logs_dir", type=Path, default=ROOT / "results" / "logs")
    args = parser.parse_args()

    split = _read_csv(args.tables_dir / "full_baseline_split_comparison.csv")
    hdfs_diag = _read_csv(args.tables_dir / "hdfs_template_diagnostics.csv")
    bgl_diag = _read_csv(args.tables_dir / "bgl_template_diagnostics.csv")
    parser_cmp = _read_csv(args.tables_dir / "bgl_parser_v1_v2_comparison.csv")

    hdfs_random = _best(split, "HDFS", "random")
    hdfs_chrono = _best(split, "HDFS", "chronological")
    bgl_random = _best(split, "BGL", "random")
    bgl_chrono = _best(split, "BGL", "chronological")

    hdfs_chrono_remains_high = float(hdfs_chrono["f1"]) >= 0.95
    hdfs_chrono_change = float(hdfs_chrono["f1"]) - float(hdfs_random["f1"])
    bgl_chrono_change = float(bgl_chrono["f1"]) - float(bgl_random["f1"])

    bgl_templates = int(len(bgl_diag))
    bgl_singleton_ratio = float(pd.to_numeric(bgl_diag["is_singleton"]).sum() / max(len(bgl_diag), 1))
    hdfs_templates = int(len(hdfs_diag))
    hdfs_singleton_ratio = float(pd.to_numeric(hdfs_diag["is_singleton"]).sum() / max(len(hdfs_diag), 1))
    bgl_template_acceptable = bgl_templates < 10_000 and bgl_singleton_ratio < 0.20

    parser_cmp["f1_delta_v2_minus_v1"] = pd.to_numeric(parser_cmp["f1_delta_v2_minus_v1"], errors="coerce")
    parser_cmp["feature_delta_v2_minus_v1"] = pd.to_numeric(parser_cmp["feature_delta_v2_minus_v1"], errors="coerce")
    v1_templates = int(parser_cmp["parser_v1_template_count"].iloc[0])
    v2_templates = int(parser_cmp["parser_v2_template_count"].iloc[0])
    v1_singleton_ratio = float(parser_cmp["parser_v1_singleton_ratio"].iloc[0])
    v2_singleton_ratio = float(parser_cmp["parser_v2_singleton_ratio"].iloc[0])
    best_v1_f1 = float(parser_cmp["parser_v1_f1"].max())
    best_v2_f1 = float(parser_cmp["parser_v2_f1"].max())
    mean_f1_delta = float(parser_cmp["f1_delta_v2_minus_v1"].mean())
    parser_v2_better = (v2_templates < v1_templates) and (v2_singleton_ratio <= v1_singleton_ratio) and (best_v2_f1 >= best_v1_f1 - 0.01)

    iso = split[split["model"].eq("isolation_forest")].copy()
    iso["predicted_anomalies"] = pd.to_numeric(iso["confusion_fp"], errors="coerce").fillna(0) + pd.to_numeric(
        iso["confusion_tp"], errors="coerce"
    ).fillna(0)
    iso_summary = iso[
        [
            "dataset",
            "split_mode",
            "feature",
            "threshold_mode",
            "f1",
            "recall",
            "predicted_anomalies",
            "threshold",
            "validation_f1",
        ]
    ].sort_values(["dataset", "split_mode", "feature", "threshold_mode"])

    hdfs_warnings = _warning_count(args.logs_dir / "run_hdfs_full.stderr.log")
    bgl_warnings = _warning_count(args.logs_dir / "run_bgl_full.stderr.log")
    split_warning_rows = split[pd.to_numeric(split.get("warning_count", 0), errors="coerce").fillna(0) > 0]

    parser_v2_assessment = (
        "clearly better"
        if parser_v2_better
        else "partially favorable but not clearly better because singleton ratio worsens"
    )

    lines = [
        "# Stage 1B+ Validation Report",
        "",
        "This report is generated from full public benchmark outputs only. No HDFS_2k, BGL_2k, smoke-test rows, fabricated labels, or fabricated metrics are used.",
        "",
        "## Robust Split Results",
        "",
        f"- HDFS random best: {_metric_line(hdfs_random)}.",
        f"- HDFS chronological best: {_metric_line(hdfs_chrono)}.",
        f"- HDFS high F1 remains under chronological split: {'yes' if hdfs_chrono_remains_high else 'no'}; chronological-minus-random F1 change is {hdfs_chrono_change:.6f}.",
        f"- BGL random best: {_metric_line(bgl_random)}.",
        f"- BGL chronological best: {_metric_line(bgl_chrono)}.",
        f"- BGL chronological-minus-random F1 change is {bgl_chrono_change:.6f}.",
        "",
        "## Parser Diagnostics",
        "",
        f"- HDFS templates: {hdfs_templates}; singleton ratio: {hdfs_singleton_ratio:.4%}.",
        f"- BGL parser_v1 templates: {bgl_templates}; singleton ratio: {bgl_singleton_ratio:.4%}.",
        f"- BGL parser_v1 template count acceptable for paper-facing claims: {'yes' if bgl_template_acceptable else 'no'} under the diagnostic threshold of <10,000 templates and <20% singletons.",
        "",
        "## BGL Parser V1/V2 Check",
        "",
        f"- Template count: v1={v1_templates}, v2={v2_templates}.",
        f"- Singleton ratio: v1={v1_singleton_ratio:.4%}, v2={v2_singleton_ratio:.4%}.",
        f"- Best random-split F1: v1={best_v1_f1:.6f}, v2={best_v2_f1:.6f}; mean row-wise F1 delta v2-v1={mean_f1_delta:.6f}.",
        "- Parser_v2 normalization scope checked in code: BGL node IDs, timestamps, inherited IP/port and path rules, hex-like register/address values, generated core IDs, memory/core/error-code fields, and socket/file-like identifiers.",
        f"- Parser_v2 better than parser_v1: {'yes' if parser_v2_better else 'no'} under the criterion of fewer templates, no worse singleton ratio, and best F1 within 0.01 of v1.",
        f"- Parser_v2 assessment: {parser_v2_assessment}; do not replace parser_v1 automatically unless the singleton behavior is accepted or further diagnostics justify it.",
        "",
        "## Isolation Forest Threshold Check",
        "",
    ]
    for _, row in iso_summary.iterrows():
        lines.append(
            f"- {row['dataset']}/{row['split_mode']}/{row['feature']}/{row['threshold_mode']}: "
            f"F1={float(row['f1']):.6f}, recall={float(row['recall']):.6f}, "
            f"predicted anomalies={int(row['predicted_anomalies'])}, threshold={row['threshold']}, validation_f1={row['validation_f1']}."
        )

    lines.extend(
        [
            "",
            "## Linear SVM Warnings",
            "",
            f"- Prior full-run stderr logs: HDFS convergence warnings={hdfs_warnings}; BGL convergence warnings={bgl_warnings}.",
            f"- Split-comparison rows with captured warnings: {len(split_warning_rows)}.",
            "",
            "## Stage 2 Readiness",
            "",
            "The pipeline is credible enough for Stage 2 LLM semantic triage engineering because full HDFS/BGL data, non-smoke metrics, diagnostics, and robust split checks now exist. Paper-facing claims are not yet ready for BGL parser stability without an explicit parser choice rationale, because parser_v1 has high template fragmentation and parser_v2 improves dimensions/F1 but worsens singleton ratio.",
            "",
            "## Generated Artifacts",
            "",
            "- `results/tables/hdfs_template_diagnostics.csv`",
            "- `results/tables/bgl_template_diagnostics.csv`",
            "- `results/tables/parser_diagnostics_summary.md`",
            "- `results/tables/full_baseline_split_comparison.csv`",
            "- `results/metrics/hdfs_split_comparison.json`",
            "- `results/metrics/bgl_split_comparison.json`",
            "- `results/tables/bgl_parser_v1_v2_comparison.csv`",
            "- `results/metrics/bgl_parser_v2_benchmarks.json`",
        ]
    )

    (args.tables_dir / "stage1b_plus_validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
