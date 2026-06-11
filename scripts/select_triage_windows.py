from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from src.features.representations import get_feature_spec  # noqa: E402
from src.models.baselines import _build_model, _random_split_indices  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402

EXPERIMENT_TYPE = "full_public_benchmark_result"
TRIAGE_STAGE = "stage2_llm_semantic_triage"


def load_json(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def best_edge_rows(full_results_path: Path) -> pd.DataFrame:
    results = pd.read_csv(full_results_path)
    supervised = results[
        results["experiment_type"].eq(EXPERIMENT_TYPE)
        & results["status"].eq("ok")
        & ~results["model"].eq("isolation_forest")
    ].copy()
    if supervised.empty:
        raise ValueError(f"No successful full supervised baselines found in {full_results_path}.")
    for col in ["f1", "pr_auc", "roc_auc", "accuracy"]:
        supervised[col] = pd.to_numeric(supervised[col], errors="coerce")
    return (
        supervised.sort_values(["dataset", "f1", "pr_auc", "roc_auc", "accuracy"], ascending=[True, False, False, False, False])
        .groupby("dataset", as_index=False)
        .head(1)
    )


def scores_for_model(model_name: str, model, x_test) -> tuple[np.ndarray, float]:
    if model_name in {"logistic_regression", "random_forest"} and hasattr(model, "predict_proba"):
        return model.predict_proba(x_test)[:, 1], 0.5
    if model_name == "linear_svm" and hasattr(model, "decision_function"):
        return model.decision_function(x_test), 0.0
    raw = model.predict(x_test)
    return raw.astype(float), 0.5


def select_rows(predictions: pd.DataFrame, per_category: dict[str, int]) -> pd.DataFrame:
    selected: list[pd.DataFrame] = []
    category_specs = [
        ("true_positive", predictions[(predictions["label"].eq(1)) & (predictions["edge_prediction"].eq(1))], ["uncertainty_margin"], [True]),
        ("false_positive", predictions[(predictions["label"].eq(0)) & (predictions["edge_prediction"].eq(1))], ["edge_score"], [False]),
        ("false_negative", predictions[(predictions["label"].eq(1)) & (predictions["edge_prediction"].eq(0))], ["edge_score"], [False]),
        (
            "high_score_uncertain",
            predictions[predictions["score_percentile"].ge(0.5)],
            ["uncertainty_margin", "score_percentile"],
            [True, False],
        ),
    ]
    already_selected: set[str] = set()
    for category, frame, sort_cols, ascending in category_specs:
        limit = int(per_category.get(category, 0))
        if limit <= 0 or frame.empty:
            continue
        frame = frame[~frame["window_id"].isin(already_selected)].copy()
        if frame.empty:
            continue
        chosen = frame.sort_values(sort_cols, ascending=ascending).head(limit).copy()
        chosen["selection_reason"] = category
        already_selected.update(chosen["window_id"].astype(str).tolist())
        selected.append(chosen)
    if not selected:
        return pd.DataFrame()
    return pd.concat(selected, ignore_index=True)


def reproduce_predictions(
    dataset: str,
    edge_row: pd.Series,
    baseline_config: dict[str, Any],
) -> pd.DataFrame:
    windows_path = ROOT / "data" / "processed" / dataset / "windows.csv"
    if not windows_path.exists():
        raise FileNotFoundError(f"Missing full processed windows: {windows_path}")
    windows = pd.read_csv(windows_path)
    if any(token in str(windows_path).lower() for token in ["smoke", "2k", "sample"]):
        raise ValueError(f"{windows_path} appears to contain smoke/sample identifiers; refusing triage selection.")
    if "experiment_type" in windows.columns:
        bad = windows["experiment_type"].astype(str).str.contains("smoke|2k|sample", case=False, regex=True, na=False)
        if bad.any():
            raise ValueError(f"{windows_path} contains smoke/sample rows; refusing triage selection.")
    y = windows["label"].astype(int).to_numpy()
    seed = int(baseline_config.get("random_seed", 42))
    test_size = float(baseline_config.get("test_size", 0.3))
    train_idx, test_idx = _random_split_indices(y, test_size, seed)

    feature_name = str(edge_row["feature"])
    model_name = str(edge_row["model"])
    spec = get_feature_spec(feature_name, baseline_config)
    vectorizer = spec.vectorizer_factory()
    x_train = vectorizer.fit_transform(windows.iloc[train_idx][spec.source_column].fillna(""))
    x_test = vectorizer.transform(windows.iloc[test_idx][spec.source_column].fillna(""))
    model = _build_model(model_name, baseline_config, seed)
    model.fit(x_train, y[train_idx])
    scores, threshold = scores_for_model(model_name, model, x_test)
    predictions = model.predict(x_test).astype(int)

    test_windows = windows.iloc[test_idx].copy()
    test_windows["row_index"] = test_idx
    test_windows["edge_score"] = scores
    test_windows["edge_prediction"] = predictions
    test_windows["score_threshold"] = threshold
    test_windows["uncertainty_margin"] = np.abs(scores - threshold)
    test_windows["score_percentile"] = pd.Series(scores).rank(pct=True).to_numpy()
    test_windows["edge_model"] = model_name
    test_windows["edge_feature"] = feature_name
    test_windows["edge_metrics_f1"] = float(edge_row["f1"])
    test_windows["edge_metrics_pr_auc"] = float(edge_row["pr_auc"])
    test_windows["edge_metrics_roc_auc"] = float(edge_row["roc_auc"])
    return test_windows


def main() -> None:
    parser = argparse.ArgumentParser(description="Select suspicious windows for Stage 2 semantic triage.")
    parser.add_argument("--baseline_config", type=Path, default=Path("baselines.json"))
    parser.add_argument("--triage_config", type=Path, default=Path("triage.json"))
    parser.add_argument("--full_results", type=Path, default=ROOT / "results" / "tables" / "full_benchmark_results.csv")
    parser.add_argument("--out_dir", type=Path, default=ROOT / "results" / "triage")
    args = parser.parse_args()

    baseline_config = load_json(args.baseline_config)
    triage_config = load_json(args.triage_config)
    edge_rows = best_edge_rows(args.full_results)
    selected_frames: list[pd.DataFrame] = []
    for _, edge_row in edge_rows.sort_values("dataset").iterrows():
        dataset = str(edge_row["dataset"])
        predictions = reproduce_predictions(dataset, edge_row, baseline_config)
        selected = select_rows(predictions, triage_config.get("selection_per_category", {}))
        selected["dataset"] = dataset
        selected["triage_stage"] = TRIAGE_STAGE
        selected["experiment_type"] = EXPERIMENT_TYPE
        selected_frames.append(selected)

    if not selected_frames:
        raise ValueError("No windows selected for triage.")
    selected_all = pd.concat(selected_frames, ignore_index=True)
    selected_all.insert(0, "triage_id", [f"T{i + 1:05d}" for i in range(len(selected_all))])
    selected_all["generated_at_utc"] = utc_now_iso()
    keep_cols = [
        "triage_id",
        "triage_stage",
        "experiment_type",
        "dataset",
        "window_id",
        "label",
        "edge_prediction",
        "selection_reason",
        "edge_score",
        "score_threshold",
        "score_percentile",
        "uncertainty_margin",
        "edge_model",
        "edge_feature",
        "edge_metrics_f1",
        "edge_metrics_pr_auc",
        "edge_metrics_roc_auc",
        "row_index",
        "num_events",
        "start_time",
        "end_time",
        "generated_at_utc",
    ]
    optional_cols = [col for col in ["block_id", "first_event_time", "last_event_time", "num_anomaly_events"] if col in selected_all.columns]
    keep_cols = keep_cols[:5] + optional_cols + keep_cols[5:]
    ensure_dir(args.out_dir)
    out_path = args.out_dir / "selected_windows.csv"
    selected_all[keep_cols].to_csv(out_path, index=False)
    print(f"Saved {len(selected_all)} selected windows to {out_path}")


if __name__ == "__main__":
    main()
