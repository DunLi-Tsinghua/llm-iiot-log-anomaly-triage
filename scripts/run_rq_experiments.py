from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from src.data.loghub import TEMPLATE_SEP  # noqa: E402
from src.features.representations import get_feature_spec  # noqa: E402
from src.models.baselines import (  # noqa: E402
    _build_model,
    _chronological_split_indices,
    _predict_labels,
    _random_split_indices,
    _scores_for_model,
)
from src.utils.io import ensure_dir  # noqa: E402


EXPERIMENT_TYPE = "full_public_benchmark_result"
MOCK_RESULT_TYPE = "mock_debug_not_paper_result"


def load_config(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def read_full_windows(dataset: str) -> pd.DataFrame:
    path = ROOT / "data" / "processed" / dataset / "windows.csv"
    if any(token in str(path).lower() for token in ["2k", "sample", "smoke"]):
        raise ValueError(f"Refusing non-full windows path: {path}")
    windows = pd.read_csv(path)
    if "experiment_type" in windows.columns:
        bad = windows["experiment_type"].astype(str).str.contains("2k|sample|smoke", case=False, regex=True, na=False)
        if bad.any():
            raise ValueError(f"{path} contains smoke/sample rows.")
    return windows


def split_indices(y: np.ndarray, split_mode: str, seed: int, test_size: float) -> tuple[np.ndarray, np.ndarray]:
    if split_mode == "chronological":
        return _chronological_split_indices(y, test_size)
    if split_mode == "random":
        return _random_split_indices(y, test_size, seed)
    raise ValueError(f"Unsupported split mode: {split_mode}")


def fit_predict(
    dataset: str,
    split_mode: str,
    feature: str,
    model_name: str,
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, Any]:
    windows = read_full_windows(dataset).copy()
    windows["label"] = windows["label"].astype(int)
    y = windows["label"].to_numpy()
    seed = int(config.get("random_seed", 42))
    test_size = float(config.get("test_size", 0.3))
    train_idx, test_idx = split_indices(y, split_mode, seed, test_size)

    spec = get_feature_spec(feature, config)
    vectorizer = spec.vectorizer_factory()
    x_train = vectorizer.fit_transform(windows.iloc[train_idx][spec.source_column].fillna(""))
    x_test = vectorizer.transform(windows.iloc[test_idx][spec.source_column].fillna(""))
    model = _build_model(model_name, config, seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        if model_name == "isolation_forest":
            normal = y[train_idx] == 0
            model.fit(x_train[normal] if normal.any() else x_train)
        else:
            model.fit(x_train, y[train_idx])

    y_pred = _predict_labels(model_name, model, x_test)
    scores = _scores_for_model(model_name, model, x_test)
    if scores is None:
        scores = y_pred.astype(float)
    if model_name in {"logistic_regression", "random_forest"}:
        threshold = 0.5
        confidence = np.abs(scores - 0.5)
    elif model_name == "linear_svm":
        threshold = 0.0
        confidence = np.abs(scores)
    else:
        threshold = 0.0
        confidence = np.abs(scores)

    train = windows.iloc[train_idx].copy()
    train["row_index"] = train_idx
    test = windows.iloc[test_idx].copy()
    test["row_index"] = test_idx
    test["edge_score"] = scores
    test["edge_prediction"] = y_pred.astype(int)
    test["score_threshold"] = threshold
    test["uncertainty_margin"] = confidence
    test["score_percentile"] = pd.Series(scores).rank(pct=True).to_numpy()
    test["uncertainty_percentile"] = pd.Series(confidence).rank(pct=True).to_numpy()
    test["edge_model"] = model_name
    test["edge_feature"] = feature
    test["split_mode"] = split_mode
    test["dataset"] = dataset
    return train, test, vectorizer


def metric_row(y_true: pd.Series | np.ndarray, y_pred: pd.Series | np.ndarray) -> dict[str, Any]:
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        average="binary",
        zero_division=0,
    )
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
    }


def event_ids(text: Any) -> list[str]:
    if not isinstance(text, str) or not text:
        return []
    return text.split()


def templates(text: Any) -> list[str]:
    if not isinstance(text, str) or not text:
        return []
    return [item for item in text.split(TEMPLATE_SEP) if item]


def add_template_novelty(train: pd.DataFrame, test: pd.DataFrame) -> pd.DataFrame:
    seen_ids = set()
    for text in train["event_id_sequence"].fillna(""):
        seen_ids.update(event_ids(text))
    out = test.copy()
    unseen_unique_counts: list[int] = []
    unique_counts: list[int] = []
    unseen_occurrence_counts: list[int] = []
    occurrence_counts: list[int] = []
    for text in out["event_id_sequence"].fillna(""):
        ids = event_ids(text)
        unique_ids = set(ids)
        unseen_unique = {item for item in unique_ids if item not in seen_ids}
        unseen_unique_counts.append(len(unseen_unique))
        unique_counts.append(len(unique_ids))
        unseen_occurrence_counts.append(sum(1 for item in ids if item not in seen_ids))
        occurrence_counts.append(len(ids))
    out["unseen_template_unique_count"] = unseen_unique_counts
    out["template_unique_count"] = unique_counts
    out["unseen_template_occurrence_count"] = unseen_occurrence_counts
    out["template_occurrence_count"] = occurrence_counts
    out["has_unseen_template"] = out["unseen_template_unique_count"].gt(0)
    out["unseen_template_ratio"] = out["unseen_template_unique_count"] / out["template_unique_count"].replace(0, np.nan)
    out["unseen_template_occurrence_ratio"] = out["unseen_template_occurrence_count"] / out["template_occurrence_count"].replace(0, np.nan)
    return out


def rq1_temporal_drift(train: pd.DataFrame, test: pd.DataFrame, out_csv: Path, fig_path: Path, n_segments: int) -> pd.DataFrame:
    test = add_template_novelty(train, test)
    indices = np.array_split(np.arange(len(test)), n_segments)
    rows = []
    for idx, segment_idx in enumerate(indices, start=1):
        frame = test.iloc[segment_idx].copy()
        metrics = metric_row(frame["label"], frame["edge_prediction"])
        rows.append(
            {
                "rq": "RQ1",
                "dataset": "BGL",
                "split_mode": "chronological",
                "model": str(frame["edge_model"].iloc[0]),
                "feature": str(frame["edge_feature"].iloc[0]),
                "segment_id": idx,
                "segment_start_time": frame["start_time"].iloc[0],
                "segment_end_time": frame["end_time"].iloc[-1],
                "n_windows": int(len(frame)),
                "anomaly_windows": int(frame["label"].sum()),
                "anomaly_ratio": float(frame["label"].mean()),
                "template_novelty_rate": float(frame["has_unseen_template"].mean()),
                "unseen_unique_template_ratio": float(frame["unseen_template_unique_count"].sum() / max(frame["template_unique_count"].sum(), 1)),
                "unseen_template_occurrence_ratio": float(frame["unseen_template_occurrence_count"].sum() / max(frame["template_occurrence_count"].sum(), 1)),
                "avg_score": float(frame["edge_score"].mean()),
                **metrics,
            }
        )
    drift = pd.DataFrame(rows)
    drift.to_csv(out_csv, index=False)

    fig, ax1 = plt.subplots(figsize=(6.8, 3.3))
    x = drift["segment_id"]
    ax1.plot(x, drift["f1"], marker="o", label="F1", color="#1f4e79")
    ax1.plot(x, drift["recall"], marker="s", label="Recall", color="#1f7a5c")
    ax1.set_xlabel("Chronological test segment")
    ax1.set_ylabel("Detection metric")
    ax1.set_ylim(0, 1.05)
    ax2 = ax1.twinx()
    ax2.plot(x, drift["anomaly_ratio"], marker="^", label="Anomaly ratio", color="#9a5a00")
    ax2.plot(x, drift["template_novelty_rate"], marker="D", label="Novelty rate", color="#9d2a2a")
    ax2.set_ylabel("Rate")
    ax2.set_ylim(0, 1.05)
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(handles1 + handles2, labels1 + labels2, loc="lower left", fontsize=7)
    ax1.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return drift


def add_difficulty(test: pd.DataFrame) -> pd.DataFrame:
    out = test.copy()
    q1 = out["uncertainty_margin"].quantile(1 / 3)
    q2 = out["uncertainty_margin"].quantile(2 / 3)
    out["difficulty"] = np.where(
        out["uncertainty_margin"] <= q1,
        "hard",
        np.where(out["uncertainty_margin"] <= q2, "medium", "easy"),
    )
    out["case_type"] = np.select(
        [
            out["label"].eq(1) & out["edge_prediction"].eq(1),
            out["label"].eq(0) & out["edge_prediction"].eq(1),
            out["label"].eq(1) & out["edge_prediction"].eq(0),
        ],
        ["TP", "FP", "FN"],
        default="TN",
    )
    return out


def bgl_window_event_summary(target_windows: pd.DataFrame) -> dict[str, list[str]]:
    parsed_path = ROOT / "data" / "processed" / "BGL" / "parsed_events.csv"
    parsed = pd.read_csv(
        parsed_path,
        usecols=["timestamp_epoch", "component", "level", "event_template"],
        dtype={"component": "string", "level": "string", "event_template": "string"},
    )
    ts = pd.to_numeric(parsed["timestamp_epoch"], errors="coerce")
    out: dict[str, list[str]] = {}
    intervals = []
    for _, row in target_windows.iterrows():
        start = pd.to_datetime(row["start_time"], utc=True).timestamp()
        end = pd.to_datetime(row["end_time"], utc=True).timestamp()
        intervals.append((str(row["window_id"]), int(start), int(end)))
    for window_id, start, end in intervals:
        frame = parsed[(ts >= start) & (ts <= end)]
        out[f"{window_id}:component"] = frame["component"].dropna().astype(str).tolist()
        out[f"{window_id}:level"] = frame["level"].dropna().astype(str).tolist()
        out[f"{window_id}:template"] = frame["event_template"].dropna().astype(str).tolist()
    return out


def rq2_error_stratification(test: pd.DataFrame, out_csv: Path, fig_path: Path) -> pd.DataFrame:
    data = add_difficulty(test)
    rows: list[dict[str, Any]] = []
    for difficulty, frame in data.groupby("difficulty"):
        metrics = metric_row(frame["label"], frame["edge_prediction"])
        counts = frame["case_type"].value_counts()
        rows.append(
            {
                "rq": "RQ2",
                "record_type": "difficulty_summary",
                "difficulty": difficulty,
                "case_type": "ALL",
                "rank": np.nan,
                "feature_type": "",
                "feature_value": "",
                "count": int(len(frame)),
                "n_windows": int(len(frame)),
                "avg_uncertainty_margin": float(frame["uncertainty_margin"].mean()),
                "tp": int(counts.get("TP", 0)),
                "fp": int(counts.get("FP", 0)),
                "fn": int(counts.get("FN", 0)),
                "tn": int(counts.get("TN", 0)),
                **metrics,
            }
        )

    error_windows = data[data["case_type"].isin(["FP", "FN"])].copy()
    event_summary = bgl_window_event_summary(error_windows)
    for case_type, frame in error_windows.groupby("case_type"):
        template_counter: Counter[str] = Counter()
        component_counter: Counter[str] = Counter()
        level_counter: Counter[str] = Counter()
        for _, row in frame.iterrows():
            window_id = str(row["window_id"])
            template_counter.update(event_summary.get(f"{window_id}:template", []))
            component_counter.update(event_summary.get(f"{window_id}:component", []))
            level_counter.update(event_summary.get(f"{window_id}:level", []))
        for feature_type, counter in [
            ("template", template_counter),
            ("component", component_counter),
            ("log_level", level_counter),
        ]:
            for rank, (value, count) in enumerate(counter.most_common(8), start=1):
                rows.append(
                    {
                        "rq": "RQ2",
                        "record_type": "error_top_feature",
                        "difficulty": "ALL",
                        "case_type": case_type,
                        "rank": rank,
                        "feature_type": feature_type,
                        "feature_value": value,
                        "count": int(count),
                        "n_windows": int(len(frame)),
                        "avg_uncertainty_margin": np.nan,
                        "tp": np.nan,
                        "fp": np.nan,
                        "fn": np.nan,
                        "tn": np.nan,
                        "precision": np.nan,
                        "recall": np.nan,
                        "f1": np.nan,
                    }
                )
    result = pd.DataFrame(rows)
    result.to_csv(out_csv, index=False)

    summary = result[result["record_type"].eq("difficulty_summary")].copy()
    summary["difficulty"] = pd.Categorical(summary["difficulty"], ["hard", "medium", "easy"])
    summary = summary.sort_values("difficulty")
    fig, ax = plt.subplots(figsize=(6.6, 3.2))
    bottom = np.zeros(len(summary))
    colors = {"TP": "#1f7a5c", "FP": "#9a5a00", "FN": "#9d2a2a", "TN": "#c7d0dc"}
    for case in ["TP", "FP", "FN", "TN"]:
        values = summary[case.lower()].astype(float).to_numpy()
        ax.bar(summary["difficulty"].astype(str), values, bottom=bottom, label=case, color=colors[case])
        bottom += values
    ax.set_ylabel("BGL chronological test windows")
    ax.set_xlabel("Confidence stratum")
    ax.legend(ncol=4, fontsize=7, loc="upper center")
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return result


def rq3_template_novelty(train: pd.DataFrame, test: pd.DataFrame, out_csv: Path, fig_path: Path) -> pd.DataFrame:
    data = add_template_novelty(train, test)
    rows = []
    for group_name, frame in data.groupby(data["has_unseen_template"].map({False: "seen_only", True: "contains_unseen"})):
        metrics = metric_row(frame["label"], frame["edge_prediction"])
        rows.append(
            {
                "rq": "RQ3",
                "dataset": "BGL",
                "split_mode": "chronological",
                "template_group": group_name,
                "n_windows": int(len(frame)),
                "anomaly_windows": int(frame["label"].sum()),
                "anomaly_ratio": float(frame["label"].mean()) if len(frame) else 0.0,
                "avg_unseen_unique_templates": float(frame["unseen_template_unique_count"].mean()) if len(frame) else 0.0,
                "avg_unseen_template_ratio": float(frame["unseen_template_ratio"].fillna(0).mean()) if len(frame) else 0.0,
                **metrics,
            }
        )
    result = pd.DataFrame(rows).sort_values("template_group")
    result.to_csv(out_csv, index=False)

    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.0))
    x = np.arange(len(result))
    labels = result["template_group"].str.replace("_", " ").tolist()
    width = 0.35
    axes[0].bar(x - width / 2, result["f1"], width, label="F1", color="#1f4e79")
    axes[0].bar(x + width / 2, result["recall"], width, label="Recall", color="#1f7a5c")
    axes[0].set_xticks(x, labels, rotation=12, ha="right")
    axes[0].set_ylim(0, 1.05)
    axes[0].set_ylabel("Metric")
    axes[0].legend(fontsize=7)
    axes[0].grid(True, axis="y", alpha=0.25)
    axes[1].bar(x - width / 2, result["fp"], width, label="FP", color="#9a5a00")
    axes[1].bar(x + width / 2, result["fn"], width, label="FN", color="#9d2a2a")
    axes[1].set_xticks(x, labels, rotation=12, ha="right")
    axes[1].set_ylabel("Error count")
    axes[1].legend(fontsize=7)
    axes[1].grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return result


def best_random_rows() -> pd.DataFrame:
    matrix = pd.read_csv(ROOT / "results" / "tables" / "experiment_matrix_full.csv")
    rows = matrix[
        matrix["experiment_type"].eq(EXPERIMENT_TYPE)
        & matrix["split_mode"].eq("random")
        & matrix["status"].eq("ok")
        & ~matrix["model"].eq("isolation_forest")
    ].copy()
    rows = rows.sort_values(["dataset", "f1", "pr_auc", "mcc"], ascending=[True, False, False, False])
    return rows.groupby("dataset", as_index=False).head(1)


def prediction_pool_for_rq4(config: dict[str, Any]) -> pd.DataFrame:
    frames = []
    for _, row in best_random_rows().iterrows():
        _, test, _ = fit_predict(str(row["dataset"]), "random", str(row["feature"]), str(row["model"]), config)
        test["case_type"] = np.select(
            [
                test["label"].eq(1) & test["edge_prediction"].eq(1),
                test["label"].eq(0) & test["edge_prediction"].eq(1),
                test["label"].eq(1) & test["edge_prediction"].eq(0),
            ],
            ["true_positive", "false_positive", "false_negative"],
            default="true_negative",
        )
        frames.append(test)
    return pd.concat(frames, ignore_index=True)


def take_unique(parts: list[pd.DataFrame], budget: int) -> pd.DataFrame:
    selected = []
    seen: set[str] = set()
    for part in parts:
        for _, row in part.iterrows():
            key = f"{row['dataset']}::{row['window_id']}"
            if key in seen:
                continue
            selected.append(row)
            seen.add(key)
            if len(selected) >= budget:
                return pd.DataFrame(selected)
    return pd.DataFrame(selected)


def select_policy(pool: pd.DataFrame, policy: str, budget: int) -> pd.DataFrame:
    if policy == "top_score":
        return pool.sort_values(["score_percentile", "uncertainty_margin"], ascending=[False, False]).head(budget).copy()
    if policy == "uncertainty_only":
        return pool.sort_values(["uncertainty_percentile", "score_percentile"], ascending=[True, False]).head(budget).copy()
    if policy == "fp_fn_balanced":
        fp = pool[pool["case_type"].eq("false_positive")].sort_values("uncertainty_margin", ascending=True)
        fn = pool[pool["case_type"].eq("false_negative")].sort_values("score_percentile", ascending=False)
        half = budget // 2
        return take_unique([fp.head(half), fn.head(budget - half), fp.iloc[half:], fn.iloc[budget - half :]], budget)
    if policy == "mixed_tp_fp_fn_uncertain":
        quota = max(1, budget // 4)
        tp = pool[pool["case_type"].eq("true_positive")].sort_values("uncertainty_margin", ascending=True)
        fp = pool[pool["case_type"].eq("false_positive")].sort_values("edge_score", ascending=False)
        fn = pool[pool["case_type"].eq("false_negative")].sort_values("edge_score", ascending=False)
        uncertain = pool.sort_values(["uncertainty_percentile", "score_percentile"], ascending=[True, False])
        return take_unique([tp.head(quota), fp.head(quota), fn.head(quota), uncertain], budget)
    raise ValueError(f"Unsupported policy: {policy}")


def rq4_triage_policy_budget(pool: pd.DataFrame, out_csv: Path, fig_path: Path) -> pd.DataFrame:
    budgets = [10, 20, 38, 50, 100]
    policies = ["full_cloud", "top_score", "uncertainty_only", "fp_fn_balanced", "mixed_tp_fp_fn_uncertain"]
    dataset_summary = pd.read_csv(ROOT / "results" / "tables" / "dataset_summary_full.csv")
    total_windows = int(dataset_summary["num_windows"].sum())
    total_anomalies = int(dataset_summary["num_anomaly_windows"].sum())
    candidate_anomalies = int(pool["label"].sum())

    prompt_ablation = pd.read_csv(ROOT / "results" / "tables" / "prompt_ablation.csv")
    compact_tokens = float(prompt_ablation[prompt_ablation["prompt_variant"].eq("compact_prompt")]["avg_prompt_token_estimate"].iloc[0])
    full_tokens = float(prompt_ablation[prompt_ablation["prompt_variant"].eq("full_evidence_prompt")]["avg_prompt_token_estimate"].iloc[0])
    privacy = pd.read_csv(ROOT / "results" / "tables" / "table_privacy_masking.csv")
    privacy_all = privacy[privacy["dataset"].eq("ALL") & privacy["selection_reason"].eq("ALL")].iloc[0]
    replacements_per_window = float(privacy_all["mask_replacements_total"]) / float(privacy_all["num_windows"])
    mock_detail = pd.read_csv(ROOT / "results" / "tables" / "table_mock_triage_sanity_detail.csv")
    coverage_by_reason = mock_detail.groupby("selection_reason")["evidence_coverage_rate"].mean().to_dict()
    overall_coverage = float(mock_detail["evidence_coverage_rate"].mean())

    rows = []
    for budget in budgets:
        for policy in policies:
            if policy == "full_cloud":
                selected_windows = total_windows
                selected_anomaly = total_anomalies
                selected = pd.DataFrame()
                avg_tokens = full_tokens
                evidence_coverage = overall_coverage
                basis = "full_prompt_token_estimate_from_mock_packages"
                candidate_coverage = 1.0
            else:
                selected = select_policy(pool, policy, budget)
                selected_windows = int(len(selected))
                selected_anomaly = int(selected["label"].sum())
                avg_tokens = compact_tokens
                if selected.empty:
                    evidence_coverage = 0.0
                else:
                    evidence_coverage = float(
                        np.mean([coverage_by_reason.get(reason, overall_coverage) for reason in selected["case_type"]])
                    )
                basis = "compact_prompt_and_mock_coverage_estimate_from_stage2d_artifacts"
                candidate_coverage = selected_anomaly / max(candidate_anomalies, 1)
            rows.append(
                {
                    "rq": "RQ4",
                    "policy": policy,
                    "requested_budget": budget,
                    "selected_windows": selected_windows,
                    "call_ratio": selected_windows / total_windows,
                    "avg_prompt_token_estimate": avg_tokens,
                    "total_prompt_token_estimate": selected_windows * avg_tokens,
                    "privacy_replacements_estimate": selected_windows * replacements_per_window,
                    "evidence_coverage_rate_estimate": evidence_coverage,
                    "selected_anomaly_windows": selected_anomaly,
                    "candidate_anomaly_coverage": candidate_coverage,
                    "full_anomaly_coverage": selected_anomaly / max(total_anomalies, 1),
                    "tp": int(selected["case_type"].eq("true_positive").sum()) if not selected.empty else np.nan,
                    "fp": int(selected["case_type"].eq("false_positive").sum()) if not selected.empty else np.nan,
                    "fn": int(selected["case_type"].eq("false_negative").sum()) if not selected.empty else np.nan,
                    "tn": int(selected["case_type"].eq("true_negative").sum()) if not selected.empty else np.nan,
                    "estimate_basis": basis,
                    "result_type": MOCK_RESULT_TYPE,
                }
            )
    result = pd.DataFrame(rows)
    result.to_csv(out_csv, index=False)

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2))
    plot = result[~result["policy"].eq("full_cloud")]
    for policy, frame in plot.groupby("policy"):
        axes[0].plot(frame["requested_budget"], frame["call_ratio"], marker="o", label=policy.replace("_", " "))
        axes[1].plot(frame["requested_budget"], frame["candidate_anomaly_coverage"], marker="o", label=policy.replace("_", " "))
    axes[0].set_yscale("log")
    axes[0].set_xlabel("Budget")
    axes[0].set_ylabel("Call ratio")
    axes[1].set_xlabel("Budget")
    axes[1].set_ylabel("Candidate anomaly coverage")
    axes[1].set_ylim(0, max(0.02, plot["candidate_anomaly_coverage"].max() * 1.15))
    for ax in axes:
        ax.grid(True, alpha=0.25)
    axes[1].legend(fontsize=6, loc="upper left")
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return result


def rq5_privacy_compression_tradeoff(out_csv: Path, fig_path: Path) -> pd.DataFrame:
    privacy = pd.read_csv(ROOT / "results" / "tables" / "privacy_ablation.csv")
    prompts = pd.read_csv(ROOT / "results" / "tables" / "prompt_ablation.csv")
    rows = []
    for _, row in privacy.iterrows():
        rows.append(
            {
                "rq": "RQ5",
                "axis": "masking",
                "masking_variant": row["masking_variant"],
                "prompt_variant": "not_rebuilt_for_masking_axis",
                "avg_token_count": float(row["avg_tokens_after"]),
                "token_unit": "evidence_line_tokens",
                "residual_leakage_rate": float(row["leakage_residual_rate"]),
                "evidence_coverage_rate": np.nan,
                "schema_success_rate": np.nan,
                "mock_mode": True,
                "result_type": MOCK_RESULT_TYPE,
                "basis": "privacy_ablation.csv",
            }
        )
    for _, row in prompts.iterrows():
        rows.append(
            {
                "rq": "RQ5",
                "axis": "prompt",
                "masking_variant": "full_masking",
                "prompt_variant": row["prompt_variant"],
                "avg_token_count": float(row["avg_prompt_token_estimate"]),
                "token_unit": "prompt_tokens",
                "residual_leakage_rate": 0.0,
                "evidence_coverage_rate": float(row["evidence_coverage_rate"]),
                "schema_success_rate": float(row["json_parse_rate"]),
                "mock_mode": True,
                "result_type": row["result_type"],
                "basis": "prompt_ablation.csv with full masking",
            }
        )
    result = pd.DataFrame(rows)
    result.to_csv(out_csv, index=False)

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0))
    mask_rows = result[result["axis"].eq("masking")]
    axes[0].bar(mask_rows["masking_variant"].str.replace("_", " "), mask_rows["residual_leakage_rate"], color="#9d2a2a")
    axes[0].set_ylabel("Residual leakage rate")
    axes[0].set_xlabel("Masking variant")
    axes[0].set_ylim(0, 1.05)
    prompt_rows = result[result["axis"].eq("prompt")]
    axes[1].scatter(prompt_rows["avg_token_count"], prompt_rows["evidence_coverage_rate"], color="#1f4e79")
    for _, row in prompt_rows.iterrows():
        axes[1].annotate(str(row["prompt_variant"]).replace("_", "\n"), (row["avg_token_count"], row["evidence_coverage_rate"]), fontsize=6)
    axes[1].set_xlabel("Avg. prompt tokens")
    axes[1].set_ylabel("Mock evidence coverage")
    axes[1].set_ylim(0, 1.05)
    for ax in axes:
        ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run research-question-driven full-artifact analyses.")
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "baselines.json")
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    parser.add_argument("--figures_dir", type=Path, default=ROOT / "paper" / "manuscript" / "figures")
    parser.add_argument("--segments", type=int, default=6)
    args = parser.parse_args()

    ensure_dir(args.tables_dir)
    ensure_dir(args.figures_dir)
    config = load_config(args.config)

    matrix = pd.read_csv(args.tables_dir / "experiment_matrix_full.csv")
    bgl_chrono = matrix[
        matrix["dataset"].eq("BGL")
        & matrix["split_mode"].eq("chronological")
        & matrix["status"].eq("ok")
        & ~matrix["model"].eq("isolation_forest")
    ].sort_values(["f1", "pr_auc", "mcc"], ascending=[False, False, False]).iloc[0]
    train, test, _ = fit_predict(
        "BGL",
        "chronological",
        str(bgl_chrono["feature"]),
        str(bgl_chrono["model"]),
        config,
    )
    rq1_temporal_drift(
        train,
        test,
        args.tables_dir / "bgl_temporal_drift_analysis.csv",
        args.figures_dir / "fig_bgl_temporal_drift.pdf",
        args.segments,
    )
    rq2_error_stratification(
        test,
        args.tables_dir / "error_case_stratification.csv",
        args.figures_dir / "fig_error_case_distribution.pdf",
    )
    rq3_template_novelty(
        train,
        test,
        args.tables_dir / "template_novelty_effect.csv",
        args.figures_dir / "fig_template_novelty_effect.pdf",
    )
    pool = prediction_pool_for_rq4(config)
    rq4_triage_policy_budget(
        pool,
        args.tables_dir / "triage_policy_budget_analysis.csv",
        args.figures_dir / "fig_triage_budget_policy.pdf",
    )
    rq5_privacy_compression_tradeoff(
        args.tables_dir / "privacy_compression_tradeoff.csv",
        args.figures_dir / "fig_privacy_compression_tradeoff.pdf",
    )
    print("Generated RQ analyses and figures.")


if __name__ == "__main__":
    main()
