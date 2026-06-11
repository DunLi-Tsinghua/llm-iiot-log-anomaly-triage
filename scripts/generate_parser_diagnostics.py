from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402


def _processed_dir(dataset: str) -> Path:
    return ROOT / "data" / "processed" / dataset


def _table_path(name: str) -> Path:
    return ROOT / "results" / "tables" / name


def _read_templates(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing template table: {path}")
    templates = pd.read_csv(path, escapechar="\\")
    required = {"event_id", "template", "count"}
    missing = sorted(required.difference(templates.columns))
    if missing:
        raise ValueError(f"{path} is missing required columns: {missing}")
    templates["count"] = pd.to_numeric(templates["count"], errors="coerce").fillna(0).astype(int)
    return templates


def write_template_diagnostics(dataset: str, processed_dir: Path, out_path: Path) -> dict:
    templates = _read_templates(processed_dir / "templates.csv")
    total_events = int(templates["count"].sum())
    templates = templates.sort_values(["count", "event_id"], ascending=[False, True]).reset_index(drop=True)
    templates["rank_by_frequency"] = templates.index + 1
    templates["frequency_ratio"] = templates["count"] / max(total_events, 1)
    templates["is_singleton"] = templates["count"].eq(1)
    templates["is_rare_count_le_5"] = templates["count"].le(5)
    templates["rare_example_rank"] = ""
    rare_idx = templates[templates["is_rare_count_le_5"]].index[:50]
    templates.loc[rare_idx, "rare_example_rank"] = range(1, len(rare_idx) + 1)
    diagnostics = templates[
        [
            "rank_by_frequency",
            "event_id",
            "count",
            "frequency_ratio",
            "is_singleton",
            "is_rare_count_le_5",
            "rare_example_rank",
            "template",
        ]
    ].copy()
    diagnostics.insert(0, "dataset", dataset)
    diagnostics.to_csv(out_path, index=False, escapechar="\\", quoting=csv.QUOTE_MINIMAL)
    singleton_count = int(diagnostics["is_singleton"].sum())
    rare_count = int(diagnostics["is_rare_count_le_5"].sum())
    return {
        "dataset": dataset,
        "template_count": int(len(diagnostics)),
        "event_count": total_events,
        "singleton_count": singleton_count,
        "singleton_ratio": singleton_count / max(len(diagnostics), 1),
        "rare_count_le_5": rare_count,
        "rare_ratio_le_5": rare_count / max(len(diagnostics), 1),
        "top_templates": diagnostics.head(10).to_dict("records"),
        "rare_examples": diagnostics[diagnostics["is_rare_count_le_5"]].head(10).to_dict("records"),
    }


def stream_distributions(
    dataset: str,
    processed_dir: Path,
    out_prefix: str,
    chunksize: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    parsed_path = processed_dir / "parsed_events.csv"
    if not parsed_path.exists():
        raise FileNotFoundError(f"Missing parsed event table: {parsed_path}")

    level_counts: Counter[str] = Counter()
    component_counts: Counter[str] = Counter()
    malformed_examples: list[dict] = []
    malformed_count = 0

    usecols = ["line_id", "level", "component"]
    if dataset == "BGL":
        usecols.extend(["raw_label", "timestamp_epoch", "date", "node", "time", "content"])

    for chunk in pd.read_csv(
        parsed_path,
        usecols=usecols,
        dtype=str,
        chunksize=chunksize,
        escapechar="\\",
        keep_default_na=False,
    ):
        levels = chunk["level"].replace("", "<MISSING>").value_counts(dropna=False)
        components = chunk["component"].replace("", "<MISSING>").value_counts(dropna=False)
        level_counts.update({str(k): int(v) for k, v in levels.items()})
        component_counts.update({str(k): int(v) for k, v in components.items()})

        if dataset == "BGL":
            malformed = chunk[(chunk["raw_label"].eq("")) | (chunk["timestamp_epoch"].eq(""))]
            malformed_count += int(len(malformed))
            if len(malformed_examples) < 20 and not malformed.empty:
                remaining = 20 - len(malformed_examples)
                malformed_examples.extend(malformed.head(remaining).to_dict("records"))

    level_df = pd.DataFrame(
        [{"dataset": dataset, "level": key, "count": value} for key, value in level_counts.most_common()]
    )
    component_df = pd.DataFrame(
        [{"dataset": dataset, "component": key, "count": value} for key, value in component_counts.most_common()]
    )
    level_df["ratio"] = level_df["count"] / max(int(level_df["count"].sum()), 1)
    component_df["ratio"] = component_df["count"] / max(int(component_df["count"].sum()), 1)
    level_df.to_csv(_table_path(f"{out_prefix}_level_distribution.csv"), index=False)
    component_df.to_csv(_table_path(f"{out_prefix}_component_distribution.csv"), index=False)

    malformed_df = pd.DataFrame(malformed_examples)
    if dataset == "BGL":
        malformed_df.to_csv(_table_path("bgl_malformed_examples.csv"), index=False, escapechar="\\")
    return level_df, component_df, malformed_df.assign(malformed_count=malformed_count)


def _format_rows(rows: list[dict], key: str, limit: int = 5) -> list[str]:
    formatted = []
    for row in rows[:limit]:
        text = str(row[key]).replace("\n", " ")
        if len(text) > 180:
            text = text[:177] + "..."
        formatted.append(f"- `{row['event_id']}` count={row['count']}: {text}")
    return formatted


def write_summary(summary: dict[str, dict], distributions: dict[str, tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]]) -> None:
    lines = [
        "# Parser Diagnostics Summary",
        "",
        f"Generated at: {utc_now_iso()}",
        "",
        "All diagnostics are computed from full processed Stage 1B outputs under `data/processed/`; no smoke-test files are used.",
        "",
    ]
    for dataset in ["HDFS", "BGL"]:
        stats = summary[dataset]
        level_df, component_df, malformed_df = distributions[dataset]
        lines.extend(
            [
                f"## {dataset}",
                "",
                f"- Templates: {stats['template_count']}",
                f"- Template event assignments: {stats['event_count']}",
                f"- Singleton templates: {stats['singleton_count']} ({stats['singleton_ratio']:.4%})",
                f"- Rare templates with count <= 5: {stats['rare_count_le_5']} ({stats['rare_ratio_le_5']:.4%})",
                "",
                "Top templates by frequency:",
                *_format_rows(stats["top_templates"], "template"),
                "",
                "Rare template examples:",
                *_format_rows(stats["rare_examples"], "template"),
                "",
                "Top log levels:",
            ]
        )
        for _, row in level_df.head(10).iterrows():
            lines.append(f"- `{row['level']}`: {int(row['count'])} ({row['ratio']:.4%})")
        lines.extend(["", "Top components:"])
        for _, row in component_df.head(10).iterrows():
            lines.append(f"- `{row['component']}`: {int(row['count'])} ({row['ratio']:.4%})")
        if dataset == "BGL":
            malformed_count = int(malformed_df["malformed_count"].iloc[0]) if not malformed_df.empty else 0
            lines.extend(["", f"BGL malformed/parser-error rows: {malformed_count}", ""])
            if not malformed_df.empty:
                lines.append("BGL malformed examples:")
                for _, row in malformed_df.head(10).iterrows():
                    content = str(row.get("content", "")).replace("\n", " ")
                    if len(content) > 160:
                        content = content[:157] + "..."
                    lines.append(f"- line `{row.get('line_id', '')}`: {content}")
        lines.append("")

    _table_path("parser_diagnostics_summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate parser diagnostics from full processed datasets.")
    parser.add_argument("--chunksize", type=int, default=200_000)
    args = parser.parse_args()

    ensure_dir(ROOT / "results" / "tables")
    summary: dict[str, dict] = {}
    distributions: dict[str, tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]] = {}
    for dataset, prefix in [("HDFS", "hdfs"), ("BGL", "bgl")]:
        processed_dir = _processed_dir(dataset)
        summary[dataset] = write_template_diagnostics(
            dataset,
            processed_dir,
            _table_path(f"{prefix}_template_diagnostics.csv"),
        )
        distributions[dataset] = stream_distributions(dataset, processed_dir, prefix, args.chunksize)
    write_summary(summary, distributions)


if __name__ == "__main__":
    main()
