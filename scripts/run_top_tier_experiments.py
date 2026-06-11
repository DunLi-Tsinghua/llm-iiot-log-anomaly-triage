from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import psutil
from scipy import sparse
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_bgl_sample_baselines import resolve_config  # noqa: E402
from scripts.run_stage2b_pilot import (  # noqa: E402
    collect_evidence_ids,
    compact_package,
    evaluate_pilot,
    load_template_counts,
    read_jsonl,
    token_estimate,
)
from src.data.loghub import TEMPLATE_SEP, epoch_to_iso, template_sequence_join  # noqa: E402
from src.evaluation.metrics import binary_detection_metrics  # noqa: E402
from src.features.representations import get_feature_spec  # noqa: E402
from src.models.baselines import (  # noqa: E402
    _build_model,
    _chronological_split_indices,
    _random_split_indices,
    _scores_for_model,
    _split_indices,
    _validation_split_indices,
    run_baselines,
)
from src.triage.adapters import MockTriageAdapter  # noqa: E402
from src.triage.masking import MASK_PATTERNS, mask_text  # noqa: E402
from src.triage.prompts import build_compact_prompt_package, build_prompt_package  # noqa: E402
from src.utils.io import ensure_dir, utc_now_iso  # noqa: E402


EXPERIMENT_TYPE = "full_public_benchmark_result"
MOCK_TYPE = "mock_debug_not_paper_result"


def read_config(path: Path) -> dict[str, Any]:
    resolved = resolve_config(path)
    with resolved.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def maybe_float(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        return float(value)
    except Exception:
        return None


def confusion_extra(row: pd.Series) -> dict[str, Any]:
    tn = maybe_float(row.get("confusion_tn"))
    fp = maybe_float(row.get("confusion_fp"))
    fn = maybe_float(row.get("confusion_fn"))
    tp = maybe_float(row.get("confusion_tp"))
    if None in {tn, fp, fn, tp}:
        return {"balanced_accuracy": None, "mcc": None, "specificity": None}
    tn_i, fp_i, fn_i, tp_i = int(tn), int(fp), int(fn), int(tp)
    sensitivity = tp_i / max(tp_i + fn_i, 1)
    specificity = tn_i / max(tn_i + fp_i, 1)
    denom = math.sqrt(max((tp_i + fp_i) * (tp_i + fn_i) * (tn_i + fp_i) * (tn_i + fn_i), 0))
    mcc = ((tp_i * tn_i) - (fp_i * fn_i)) / denom if denom else 0.0
    return {
        "balanced_accuracy": (sensitivity + specificity) / 2,
        "mcc": mcc,
        "specificity": specificity,
    }


def normalize_threshold_mode(frame: pd.DataFrame) -> pd.Series:
    if "threshold_mode" not in frame.columns:
        return pd.Series(["not_applicable"] * len(frame), index=frame.index)
    return frame["threshold_mode"].fillna("not_applicable")


def build_experiment_matrix(tables_dir: Path) -> pd.DataFrame:
    split_path = tables_dir / "full_baseline_split_comparison.csv"
    if not split_path.exists():
        raise FileNotFoundError(f"Missing required full split artifact: {split_path}")
    frame = pd.read_csv(split_path)
    frame = frame.copy()
    frame["threshold_mode"] = normalize_threshold_mode(frame)
    frame["test_seconds"] = (
        pd.to_numeric(frame["avg_inference_latency_seconds_per_window"], errors="coerce")
        * pd.to_numeric(frame["n_test_windows"], errors="coerce")
    )
    extras = frame.apply(confusion_extra, axis=1, result_type="expand")
    frame = pd.concat([frame, extras], axis=1)
    keep = [
        "experiment_type",
        "validation_type",
        "dataset",
        "split_mode",
        "feature",
        "model",
        "threshold_mode",
        "threshold",
        "status",
        "accuracy",
        "balanced_accuracy",
        "precision",
        "recall",
        "specificity",
        "f1",
        "mcc",
        "roc_auc",
        "pr_auc",
        "train_seconds",
        "test_seconds",
        "avg_inference_latency_seconds_per_window",
        "n_features",
        "n_train_windows",
        "n_test_windows",
        "n_train_anomaly",
        "n_test_anomaly",
        "confusion_tn",
        "confusion_fp",
        "confusion_fn",
        "confusion_tp",
        "warning_count",
        "warning_messages",
        "metrics_file",
        "generated_at_utc",
    ]
    for col in keep:
        if col not in frame.columns:
            frame[col] = None
    out = frame[keep].sort_values(["dataset", "split_mode", "feature", "model", "threshold_mode"])
    out.to_csv(tables_dir / "experiment_matrix_full.csv", index=False)
    return out


def build_split_robustness(matrix: pd.DataFrame, tables_dir: Path) -> pd.DataFrame:
    ok = matrix[matrix["status"].eq("ok")].copy()
    id_cols = ["dataset", "feature", "model", "threshold_mode"]
    rows: list[dict[str, Any]] = []
    metrics = ["f1", "recall", "pr_auc", "balanced_accuracy", "mcc"]
    for keys, group in ok.groupby(id_cols, dropna=False):
        by_split = {str(row["split_mode"]): row for _, row in group.iterrows()}
        if "random" not in by_split or "chronological" not in by_split:
            continue
        row = dict(zip(id_cols, keys))
        for metric in metrics:
            random_value = maybe_float(by_split["random"].get(metric))
            chrono_value = maybe_float(by_split["chronological"].get(metric))
            row[f"random_{metric}"] = random_value
            row[f"chronological_{metric}"] = chrono_value
            row[f"{metric}_drop"] = (
                None if random_value is None or chrono_value is None else random_value - chrono_value
            )
        row["temporal_robustness_score"] = (
            (row.get("chronological_f1") or 0.0)
            - max(row.get("f1_drop") or 0.0, 0.0)
            - 0.5 * max(row.get("recall_drop") or 0.0, 0.0)
        )
        rows.append(row)
    out = pd.DataFrame(rows)
    if not out.empty:
        out["temporal_robustness_rank"] = (
            out.sort_values(["dataset", "temporal_robustness_score", "chronological_f1"], ascending=[True, False, False])
            .groupby("dataset")
            .cumcount()
            + 1
        )
        out = out.sort_values(["dataset", "temporal_robustness_rank"])
    out.to_csv(tables_dir / "split_robustness_full.csv", index=False)
    return out


def flush_window(handle, row: dict[str, Any]) -> None:
    event_ids = row["event_ids"]
    templates = row["templates"]
    if not event_ids:
        return
    handle.write(
        json.dumps(
            {
                "experiment_type": EXPERIMENT_TYPE,
                "window_id": row["window_id"],
                "label": int(row["label"]),
                "num_events": len(event_ids),
                "num_anomaly_events": int(row["anomaly_events"]),
                "start_time": row.get("start_time"),
                "end_time": row.get("end_time"),
                "event_id_sequence": " ".join(event_ids),
                "template_sequence": template_sequence_join(templates),
            },
            ensure_ascii=False,
        )
        + "\n"
    )


def jsonl_windows_to_csv(jsonl_path: Path, csv_path: Path) -> None:
    rows = []
    with jsonl_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    pd.DataFrame(rows).to_csv(csv_path, index=False)


def build_bgl_windows_from_parsed(
    parsed_path: Path,
    out_dir: Path,
    window_kind: str,
    window_size: int,
    force: bool = False,
) -> tuple[Path, float]:
    ensure_dir(out_dir)
    out_path = out_dir / "windows.csv"
    if out_path.exists() and not force:
        return out_path, 0.0
    tmp_jsonl = out_dir / "windows.tmp.jsonl"
    start = time.perf_counter()
    columns = ["line_id", "label", "timestamp_epoch", "event_id", "event_template"]
    current: dict[str, Any] | None = None
    origin_ts: int | None = None
    with parsed_path.open("r", encoding="utf-8", errors="replace", newline="") as _:
        pass
    with tmp_jsonl.open("w", encoding="utf-8") as out:
        for chunk in pd.read_csv(
            parsed_path,
            usecols=columns,
            chunksize=200_000,
            escapechar="\\",
            low_memory=False,
        ):
            chunk = chunk.dropna(subset=["label", "event_id"])
            for item in chunk.itertuples(index=False):
                label = int(item.label)
                timestamp_epoch = item.timestamp_epoch
                if window_kind == "time":
                    if pd.isna(timestamp_epoch):
                        continue
                    ts = int(timestamp_epoch)
                    if origin_ts is None:
                        origin_ts = ts
                    idx = int((ts - origin_ts) // window_size)
                    start_time = epoch_to_iso(origin_ts + idx * window_size)
                    end_time = epoch_to_iso(origin_ts + (idx + 1) * window_size - 1)
                elif window_kind == "line":
                    idx = int((int(item.line_id) - 1) // window_size)
                    start_time = None
                    end_time = None
                else:
                    raise ValueError(f"Unsupported window_kind: {window_kind}")
                window_id = f"bgl_{window_kind}_{window_size}_{idx:08d}"
                if current is None or current["index"] != idx:
                    if current is not None:
                        flush_window(out, current)
                    current = {
                        "index": idx,
                        "window_id": window_id,
                        "label": 0,
                        "anomaly_events": 0,
                        "start_time": start_time,
                        "end_time": end_time,
                        "event_ids": [],
                        "templates": [],
                    }
                current["label"] = max(int(current["label"]), label)
                current["anomaly_events"] += label
                current["event_ids"].append(str(item.event_id))
                current["templates"].append(str(item.event_template).replace(TEMPLATE_SEP, " "))
        if current is not None:
            flush_window(out, current)
    jsonl_windows_to_csv(tmp_jsonl, out_path)
    tmp_jsonl.unlink(missing_ok=True)
    return out_path, time.perf_counter() - start


def flatten_payload(payload: dict[str, Any], extras: dict[str, Any] | None = None) -> pd.DataFrame:
    rows = []
    extras = extras or {}
    for result in payload.get("results", []):
        row = dict(result)
        confusion = row.pop("confusion_matrix", {}) or {}
        row["confusion_tn"] = confusion.get("tn")
        row["confusion_fp"] = confusion.get("fp")
        row["confusion_fn"] = confusion.get("fn")
        row["confusion_tp"] = confusion.get("tp")
        row.update(extras)
        rows.append(row)
    return pd.DataFrame(rows)


def run_bgl_window_sensitivity(
    config: dict[str, Any],
    tables_dir: Path,
    metrics_dir: Path,
    force: bool = False,
) -> pd.DataFrame:
    parsed_path = ROOT / "data" / "processed" / "BGL" / "parsed_events.csv"
    if not parsed_path.exists():
        raise FileNotFoundError(f"Missing full BGL parsed events: {parsed_path}")
    definitions = [
        ("line", 20),
        ("line", 50),
        ("line", 100),
        ("line", 200),
        ("time", 60),
        ("time", 300),
        ("time", 600),
    ]
    # Window-size sensitivity isolates the window definition while holding the
    # BGL detector family fixed to the strongest full-benchmark random-split
    # configuration observed in Stage 1B. This keeps the full-data sensitivity
    # run tractable for 4.7M-line BGL line windows and avoids changing the
    # question into another full model benchmark.
    sensitivity_config = dict(config)
    sensitivity_config["features"] = ["event_counts"]
    sensitivity_config["models"] = ["linear_svm"]
    rows: list[pd.DataFrame] = []
    for kind, size in definitions:
        name = f"{kind}_{size}"
        if kind == "time" and size == 300:
            windows_path = ROOT / "data" / "processed" / "BGL" / "windows.csv"
            prep_seconds = 0.0
        else:
            windows_path, prep_seconds = build_bgl_windows_from_parsed(
                parsed_path,
                ROOT / "data" / "processed" / "BGL_window_sensitivity" / name,
                kind,
                size,
                force=force,
            )
        metric_path = metrics_dir / f"bgl_window_sensitivity_{name}.json"
        if metric_path.exists() and not force:
            payload = json.loads(metric_path.read_text(encoding="utf-8"))
            windows = pd.read_csv(windows_path, usecols=["label"])
        else:
            windows = pd.read_csv(windows_path)
            payload = {
                "dataset": "BGL",
                "window_kind": kind,
                "window_size": size,
                "window_definition": name,
                "input_file": str(windows_path),
                "generated_at_utc": utc_now_iso(),
                "preparation_seconds": prep_seconds,
                "results": [],
            }
            for split_mode in ["random", "chronological"]:
                split_payload = run_baselines(
                    windows,
                    "BGL",
                    sensitivity_config,
                    split_mode=split_mode,
                    isolation_threshold_modes=["default"],
                )
                for result in split_payload.get("results", []):
                    result["split_mode"] = split_mode
                    result["experiment_type"] = EXPERIMENT_TYPE
                payload["results"].extend(split_payload.get("results", []))
            metric_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        detail = flatten_payload(
            payload,
            {
                "dataset": "BGL",
                "window_kind": kind,
                "window_size": size,
                "window_definition": name,
                "window_count": int(len(windows)),
                "anomaly_windows": int(pd.to_numeric(windows["label"], errors="coerce").fillna(0).sum()),
                "anomaly_ratio": float(pd.to_numeric(windows["label"], errors="coerce").fillna(0).mean()),
                "preparation_seconds": payload.get("preparation_seconds", prep_seconds),
                "metrics_file": metric_path.name,
            },
        )
        rows.append(detail)
    out = pd.concat(rows, ignore_index=True, sort=False) if rows else pd.DataFrame()
    if not out.empty:
        ok = out[out["status"].eq("ok")].copy()
        best_random = (
            ok[ok["split_mode"].eq("random")]
            .sort_values(["window_definition", "f1"], ascending=[True, False])
            .groupby("window_definition")
            .head(1)[["window_definition", "f1", "feature", "model", "n_features", "avg_inference_latency_seconds_per_window"]]
            .rename(
                columns={
                    "f1": "best_random_f1",
                    "feature": "best_random_feature",
                    "model": "best_random_model",
                    "n_features": "best_random_feature_dim",
                    "avg_inference_latency_seconds_per_window": "best_random_latency_seconds_per_window",
                }
            )
        )
        best_chrono = (
            ok[ok["split_mode"].eq("chronological")]
            .sort_values(["window_definition", "f1"], ascending=[True, False])
            .groupby("window_definition")
            .head(1)[["window_definition", "f1", "feature", "model", "n_features", "avg_inference_latency_seconds_per_window"]]
            .rename(
                columns={
                    "f1": "best_chronological_f1",
                    "feature": "best_chronological_feature",
                    "model": "best_chronological_model",
                    "n_features": "best_chronological_feature_dim",
                    "avg_inference_latency_seconds_per_window": "best_chronological_latency_seconds_per_window",
                }
            )
        )
        out = out.merge(best_random, on="window_definition", how="left").merge(best_chrono, on="window_definition", how="left")
    out.to_csv(tables_dir / "bgl_window_sensitivity.csv", index=False)
    return out


def template_stats(path: Path) -> dict[str, Any]:
    start = time.perf_counter()
    templates = pd.read_csv(path, escapechar="\\")
    counts = pd.to_numeric(templates["count"], errors="coerce").fillna(0).astype(int)
    total = int(counts.sum())
    top10 = int(counts.sort_values(ascending=False).head(10).sum())
    return {
        "template_count": int(len(templates)),
        "singleton_count": int(counts.eq(1).sum()),
        "singleton_ratio": float(counts.eq(1).mean()) if len(counts) else 0.0,
        "top10_template_concentration": top10 / max(total, 1),
        "template_event_total": total,
        "stats_runtime_seconds": time.perf_counter() - start,
    }


def run_parser_sensitivity(config: dict[str, Any], tables_dir: Path, metrics_dir: Path, force: bool = False) -> pd.DataFrame:
    parser_inputs = [
        ("regex_v1", ROOT / "data" / "processed" / "BGL" / "windows.csv", ROOT / "data" / "processed" / "BGL" / "templates.csv"),
        ("regex_v2", ROOT / "data" / "processed" / "BGL_regex_v2" / "windows.csv", ROOT / "data" / "processed" / "BGL_regex_v2" / "templates.csv"),
    ]
    rows: list[pd.DataFrame] = []
    for parser_name, windows_path, templates_path in parser_inputs:
        if not windows_path.exists() or not templates_path.exists():
            rows.append(
                pd.DataFrame(
                    [
                        {
                            "dataset": "BGL",
                            "parser": parser_name,
                            "status": "skipped_missing_processed_artifact",
                            "input_file": str(windows_path),
                        }
                    ]
                )
            )
            continue
        stats = template_stats(templates_path)
        metric_path = metrics_dir / f"bgl_parser_sensitivity_{parser_name}.json"
        if metric_path.exists() and not force:
            payload = json.loads(metric_path.read_text(encoding="utf-8"))
        else:
            windows = pd.read_csv(windows_path)
            payload = {
                "dataset": "BGL",
                "parser": parser_name,
                "input_file": str(windows_path),
                "generated_at_utc": utc_now_iso(),
                "results": [],
            }
            for split_mode in ["random", "chronological"]:
                split_payload = run_baselines(
                    windows,
                    "BGL",
                    config,
                    split_mode=split_mode,
                    isolation_threshold_modes=["default"],
                )
                for result in split_payload.get("results", []):
                    result["split_mode"] = split_mode
                    result["experiment_type"] = EXPERIMENT_TYPE
                    result["parser"] = parser_name
                payload["results"].extend(split_payload.get("results", []))
            metric_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        detail = flatten_payload(
            payload,
            {
                "dataset": "BGL",
                "parser": parser_name,
                "template_count": stats["template_count"],
                "singleton_count": stats["singleton_count"],
                "singleton_ratio": stats["singleton_ratio"],
                "top10_template_concentration": stats["top10_template_concentration"],
                "parser_runtime_seconds": None,
                "parser_runtime_status": "not_measured_existing_processed_artifact",
                "metrics_file": metric_path.name,
            },
        )
        rows.append(detail)
    try:
        import drain3  # noqa: F401

        drain_status = "available_not_run_full_drain_requires_separate_parser_preparation"
    except Exception as exc:
        drain_status = f"skipped_unavailable: {type(exc).__name__}: {exc}"
    rows.append(
        pd.DataFrame(
            [
                {
                    "dataset": "BGL",
                    "parser": "drain3",
                    "status": drain_status,
                    "fallback_parser": "regex_v1",
                    "experiment_type": EXPERIMENT_TYPE,
                }
            ]
        )
    )
    out = pd.concat(rows, ignore_index=True, sort=False)
    out.to_csv(tables_dir / "parser_sensitivity_full.csv", index=False)
    return out


def scores_higher_anomalous(model_name: str, model, x) -> np.ndarray:
    scores = _scores_for_model(model_name, model, x)
    if scores is None:
        raw = model.predict(x)
        if model_name == "isolation_forest":
            return np.where(raw == -1, 1.0, 0.0)
        return raw.astype(float)
    return scores.astype(float)


def metric_at_threshold(y_true: np.ndarray, scores: np.ndarray, threshold: float) -> dict[str, Any]:
    y_pred = (scores >= threshold).astype(int)
    metrics = binary_detection_metrics(y_true, y_pred, scores, 0.0)
    extras = confusion_extra(
        pd.Series(
            {
                "confusion_tn": metrics["confusion_matrix"]["tn"],
                "confusion_fp": metrics["confusion_matrix"]["fp"],
                "confusion_fn": metrics["confusion_matrix"]["fn"],
                "confusion_tp": metrics["confusion_matrix"]["tp"],
            }
        )
    )
    metrics.update(extras)
    return metrics


def threshold_candidates(scores: np.ndarray) -> np.ndarray:
    scores = np.asarray(scores, dtype=float)
    if len(np.unique(scores)) <= 3000:
        return np.unique(scores)
    return np.unique(np.quantile(scores, np.linspace(0.0, 1.0, 3000)))


def choose_thresholds(y_val: np.ndarray, scores_val: np.ndarray, default_threshold: float) -> dict[str, float | None]:
    if len(scores_val) == 0 or len(np.unique(y_val)) < 2:
        return {
            "default": default_threshold,
            "validation_f1": None,
            "precision_oriented": None,
            "recall_oriented": None,
        }
    candidates = np.unique(np.concatenate([threshold_candidates(scores_val), np.array([default_threshold])]))
    rows = []
    for threshold in candidates:
        pred = (scores_val >= threshold).astype(int)
        rows.append(
            {
                "threshold": float(threshold),
                "precision": precision_score(y_val, pred, zero_division=0),
                "recall": recall_score(y_val, pred, zero_division=0),
                "f1": f1_score(y_val, pred, zero_division=0),
            }
        )
    frame = pd.DataFrame(rows)
    best_f1 = frame.sort_values(["f1", "recall", "precision"], ascending=[False, False, False]).iloc[0]
    precision_pool = frame[frame["precision"].ge(0.95)]
    if precision_pool.empty:
        precision_pool = frame
    best_precision = precision_pool.sort_values(["precision", "f1", "recall"], ascending=[False, False, False]).iloc[0]
    recall_pool = frame[frame["recall"].ge(0.95)]
    if recall_pool.empty:
        recall_pool = frame
    best_recall = recall_pool.sort_values(["recall", "f1", "precision"], ascending=[False, False, False]).iloc[0]
    return {
        "default": default_threshold,
        "validation_f1": float(best_f1["threshold"]),
        "precision_oriented": float(best_precision["threshold"]),
        "recall_oriented": float(best_recall["threshold"]),
    }


def run_threshold_calibration(config: dict[str, Any], tables_dir: Path, force: bool = False) -> pd.DataFrame:
    out_path = tables_dir / "threshold_calibration.csv"
    if out_path.exists() and not force:
        return pd.read_csv(out_path)
    datasets = ["HDFS", "BGL"]
    models = ["isolation_forest", "logistic_regression"]
    rows: list[dict[str, Any]] = []
    for dataset in datasets:
        windows_path = ROOT / "data" / "processed" / dataset / "windows.csv"
        windows = pd.read_csv(windows_path)
        y = windows["label"].astype(int).to_numpy()
        for split_mode in ["random", "chronological"]:
            train_idx, test_idx = _split_indices(y, float(config.get("test_size", 0.3)), int(config.get("random_seed", 42)), split_mode)
            y_train_full = y[train_idx]
            fit_local_idx, validation_local_idx = _validation_split_indices(
                y_train_full,
                int(config.get("random_seed", 42)),
                split_mode,
                float(config.get("validation_size", 0.2)),
            )
            if len(validation_local_idx) == 0:
                continue
            for feature_name in config.get("features", []):
                spec = get_feature_spec(feature_name, config)
                vectorizer = spec.vectorizer_factory()
                train_text = windows.iloc[train_idx][spec.source_column].fillna("")
                test_text = windows.iloc[test_idx][spec.source_column].fillna("")
                x_train_full = vectorizer.fit_transform(train_text)
                x_test = vectorizer.transform(test_text)
                if not sparse.issparse(x_train_full):
                    x_train_full = sparse.csr_matrix(x_train_full)
                    x_test = sparse.csr_matrix(x_test)
                x_fit = x_train_full[fit_local_idx]
                y_fit = y_train_full[fit_local_idx]
                x_val = x_train_full[validation_local_idx]
                y_val = y_train_full[validation_local_idx]
                for model_name in models:
                    if model_name != "isolation_forest" and len(np.unique(y_fit)) < 2:
                        rows.append(
                            {
                                "dataset": dataset,
                                "split_mode": split_mode,
                                "feature": feature_name,
                                "model": model_name,
                                "threshold_policy": "all",
                                "status": "skipped_single_class_fit",
                            }
                        )
                        continue
                    model = _build_model(model_name, config, int(config.get("random_seed", 42)))
                    start = time.perf_counter()
                    if model_name == "isolation_forest":
                        normal = y_fit == 0
                        model.fit(x_fit[normal] if normal.any() else x_fit)
                        default_threshold = 0.0
                    else:
                        model.fit(x_fit, y_fit)
                        default_threshold = 0.5
                    train_seconds = time.perf_counter() - start
                    val_scores = scores_higher_anomalous(model_name, model, x_val)
                    test_scores = scores_higher_anomalous(model_name, model, x_test)
                    thresholds = choose_thresholds(y_val, val_scores, default_threshold)
                    for policy, threshold in thresholds.items():
                        row = {
                            "dataset": dataset,
                            "split_mode": split_mode,
                            "feature": feature_name,
                            "model": model_name,
                            "threshold_policy": policy,
                            "threshold": threshold,
                            "status": "ok" if threshold is not None else "skipped_single_class_validation",
                            "validation_windows": int(len(y_val)),
                            "validation_anomaly": int(y_val.sum()),
                            "test_windows": int(len(test_idx)),
                            "test_anomaly": int(y[test_idx].sum()),
                            "n_features": int(x_train_full.shape[1]),
                            "train_seconds": train_seconds,
                        }
                        if threshold is not None:
                            metrics = metric_at_threshold(y[test_idx], test_scores, float(threshold))
                            confusion = metrics.pop("confusion_matrix", {})
                            row.update(metrics)
                            row.update(
                                {
                                    "confusion_tn": confusion.get("tn"),
                                    "confusion_fp": confusion.get("fp"),
                                    "confusion_fn": confusion.get("fn"),
                                    "confusion_tp": confusion.get("tp"),
                                }
                            )
                        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(out_path, index=False)
    return out


def build_class_imbalance(matrix: pd.DataFrame, tables_dir: Path) -> pd.DataFrame:
    rows = []
    dataset_summary = pd.read_csv(tables_dir / "dataset_summary_full.csv")
    ratios = {
        row["dataset"]: row["num_anomaly_windows"] / max(row["num_windows"], 1)
        for _, row in dataset_summary.iterrows()
    }
    ok = matrix[matrix["status"].eq("ok")].copy()
    best_keys = (
        ok.sort_values(["dataset", "split_mode", "f1", "pr_auc"], ascending=[True, True, False, False])
        .groupby(["dataset", "split_mode"], as_index=False)
        .head(1)
    )
    best_index = set(zip(best_keys["dataset"], best_keys["split_mode"], best_keys["feature"], best_keys["model"], best_keys["threshold_mode"]))
    for _, row in ok.iterrows():
        item = row.to_dict()
        item["dataset_anomaly_ratio"] = ratios.get(row["dataset"])
        item["is_best_f1_for_dataset_split"] = (
            row["dataset"],
            row["split_mode"],
            row["feature"],
            row["model"],
            row["threshold_mode"],
        ) in best_index
        rows.append(item)
    out = pd.DataFrame(rows)
    out.to_csv(tables_dir / "class_imbalance_metrics.csv", index=False)
    return out


def cross_dataset_or_overlap(tables_dir: Path) -> pd.DataFrame:
    hdfs = pd.read_csv(ROOT / "data" / "processed" / "HDFS" / "templates.csv", escapechar="\\")
    bgl = pd.read_csv(ROOT / "data" / "processed" / "BGL" / "templates.csv", escapechar="\\")
    hdfs_templates = set(hdfs["template"].astype(str))
    bgl_templates = set(bgl["template"].astype(str))
    overlap = hdfs_templates.intersection(bgl_templates)
    rows = [
        {
            "diagnostic_type": "exact_template_overlap",
            "train_dataset": "HDFS",
            "test_dataset": "BGL",
            "hdfs_template_count": len(hdfs_templates),
            "bgl_template_count": len(bgl_templates),
            "overlap_count": len(overlap),
            "jaccard_overlap": len(overlap) / max(len(hdfs_templates.union(bgl_templates)), 1),
            "direct_transfer_status": "not_run_not_meaningful",
            "reason": "Event IDs are generated independently per dataset and exact template overlap is too small for a meaningful aligned feature space.",
            "overlap_examples": " || ".join(sorted(overlap)[:5]),
        },
        {
            "diagnostic_type": "exact_template_overlap",
            "train_dataset": "BGL",
            "test_dataset": "HDFS",
            "hdfs_template_count": len(hdfs_templates),
            "bgl_template_count": len(bgl_templates),
            "overlap_count": len(overlap),
            "jaccard_overlap": len(overlap) / max(len(hdfs_templates.union(bgl_templates)), 1),
            "direct_transfer_status": "not_run_not_meaningful",
            "reason": "Event IDs are generated independently per dataset and exact template overlap is too small for a meaningful aligned feature space.",
            "overlap_examples": " || ".join(sorted(overlap)[:5]),
        },
    ]
    out = pd.DataFrame(rows)
    out.to_csv(tables_dir / "cross_dataset_or_overlap_diagnostics.csv", index=False)
    return out


def triage_id(obj: dict[str, Any]) -> str:
    return str(obj.get("triage_id"))


def line_mask_sum(lines: list[dict[str, Any]]) -> int:
    total = 0
    for line in lines:
        counts = line.get("mask_counts", {})
        if isinstance(counts, dict):
            total += sum(int(v) for v in counts.values())
    return total


def build_triage_budget(tables_dir: Path) -> pd.DataFrame:
    selected = pd.read_csv(ROOT / "results" / "triage" / "selected_windows.csv")
    prompts = {triage_id(row): row for row in read_jsonl(ROOT / "results" / "triage" / "prompt_packages_compact_full.jsonl")}
    masked = {triage_id(row): row for row in read_jsonl(ROOT / "results" / "triage" / "evidence_packages_masked.jsonl")}
    outputs = {triage_id(row): row for row in read_jsonl(ROOT / "results" / "triage" / "triage_outputs_mock_full.jsonl")}
    full_windows = int(pd.read_csv(tables_dir / "dataset_summary_full.csv")["num_windows"].sum())
    rows = []
    policies = {
        "mixed_tp_fp_fn_uncertain": selected.sort_values(["selection_reason", "dataset", "triage_id"]),
        "top_score": selected.sort_values("edge_score", ascending=False),
        "uncertainty_only": selected.sort_values("uncertainty_margin", ascending=True),
    }
    for policy, frame in policies.items():
        for budget in [10, 20, 38, 50, 100]:
            available = min(budget, len(frame))
            status = "ok" if budget <= len(frame) else "skipped_not_enough_selected_windows"
            subset = frame.head(available)
            ids = [str(x) for x in subset["triage_id"]]
            token_values = [token_estimate(prompts[i].get("prompt_text", "")) for i in ids if i in prompts]
            repl = sum(sum(int(v) for v in masked[i].get("mask_counts_total", {}).values()) for i in ids if i in masked)
            ev_lines = sum(int(masked[i].get("evidence_line_count", 0)) for i in ids if i in masked)
            prompt_subset = [prompts[i] for i in ids if i in prompts]
            output_subset = [outputs[i] for i in ids if i in outputs]
            if prompt_subset and output_subset:
                before = {i: token_estimate(prompts[i].get("prompt_text", "")) for i in ids if i in prompts}
                summary, _ = evaluate_pilot(prompt_subset, output_subset, before, real_run=False)
                eval_row = summary.iloc[0].to_dict() if not summary.empty else {}
            else:
                eval_row = {}
            rows.append(
                {
                    "selection_policy": policy,
                    "requested_budget": budget,
                    "available_windows": available,
                    "status": status,
                    "call_ratio": available / max(full_windows, 1),
                    "avg_prompt_token_estimate": float(np.mean(token_values)) if token_values else None,
                    "total_prompt_token_estimate": int(sum(token_values)) if token_values else 0,
                    "privacy_replacements": repl,
                    "privacy_replacements_per_line": repl / max(ev_lines, 1),
                    "evidence_lines": ev_lines,
                    "json_parse_rate": eval_row.get("json_parse_rate"),
                    "evidence_coverage_rate": eval_row.get("evidence_coverage_rate"),
                    "hallucination_flag_rate": eval_row.get("hallucination_flag_rate"),
                }
            )
    out = pd.DataFrame(rows)
    out.to_csv(tables_dir / "triage_budget_sensitivity.csv", index=False)
    return out


def build_variant_package(package: dict[str, Any], variant: str, compact_config: dict[str, Any], template_counts: dict[str, dict[str, int]]) -> dict[str, Any]:
    pkg = dict(package)
    lines = list(package.get("evidence_lines", []))
    counts = template_counts.get(package.get("dataset"), {})
    if variant == "high_signal_lines_only":
        keys = {"ERROR", "WARN", "WARNING", "FATAL", "SEVERE", "FAILURE"}
        lines = [line for line in lines if str(line.get("level", "")).upper() in keys]
    elif variant == "rare_template_first":
        lines = sorted(lines, key=lambda line: counts.get(str(line.get("event_id")), 10**12))
    elif variant == "error_warn_fatal_first":
        priority = {"FATAL": 0, "SEVERE": 1, "ERROR": 2, "FAILURE": 3, "WARN": 4, "WARNING": 4}
        lines = sorted(lines, key=lambda line: priority.get(str(line.get("level", "")).upper(), 99))
    if not lines:
        lines = list(package.get("evidence_lines", []))[:1]
    pkg["evidence_lines"] = lines[: int(compact_config.get("max_evidence_lines_per_window", 8))]
    pkg["evidence_line_count"] = len(pkg["evidence_lines"])
    return compact_package(pkg, compact_config, template_counts)


def evaluate_prompt_variants(tables_dir: Path) -> pd.DataFrame:
    triage_config = read_config(ROOT / "configs" / "triage.json")
    compact_config = triage_config.get("compact_prompt", {})
    template_counts = load_template_counts()
    masked = read_jsonl(ROOT / "results" / "triage" / "evidence_packages_masked.jsonl")
    original_prompts = {triage_id(row): row for row in read_jsonl(ROOT / "results" / "triage" / "prompt_packages.jsonl")}
    variants = ["full_evidence_prompt", "compact_prompt", "high_signal_lines_only", "rare_template_first", "error_warn_fatal_first"]
    adapter = MockTriageAdapter()
    rows = []
    for variant in variants:
        if variant == "full_evidence_prompt":
            prompts = [build_prompt_package(pkg, "stage2_full_prompt_ablation_v1") for pkg in masked]
        elif variant == "compact_prompt":
            prompts = read_jsonl(ROOT / "results" / "triage" / "prompt_packages_compact_full.jsonl")
        else:
            prompts = [
                build_compact_prompt_package(
                    build_variant_package(pkg, variant, compact_config, template_counts),
                    f"stage2_prompt_ablation_{variant}_v1",
                )
                for pkg in masked
            ]
        outputs = []
        start = time.perf_counter()
        for prompt in prompts:
            response = adapter.generate(prompt)
            outputs.append(
                {
                    "triage_id": prompt["triage_id"],
                    "result_type": response.result_type,
                    "adapter": response.adapter,
                    "raw_output": response.raw_output,
                    "parsed_output": response.parsed_output,
                    "latency_seconds": response.latency_seconds,
                }
            )
        before = {tid: token_estimate(original_prompts[tid].get("prompt_text", "")) for tid in original_prompts}
        summary, detail = evaluate_pilot(prompts, outputs, before, real_run=False)
        prompt_tokens = [token_estimate(prompt.get("prompt_text", "")) for prompt in prompts]
        row = summary.iloc[0].to_dict() if not summary.empty else {}
        row.update(
            {
                "prompt_variant": variant,
                "num_windows": len(prompts),
                "avg_prompt_token_estimate": float(np.mean(prompt_tokens)),
                "total_prompt_token_estimate": int(sum(prompt_tokens)),
                "mock_runtime_seconds": time.perf_counter() - start,
                "estimated_cost_usd": "",
            }
        )
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(tables_dir / "prompt_ablation.csv", index=False)
    return out


def apply_basic_mask(text: str) -> tuple[str, int]:
    labels = {"timestamp", "ip", "ip_port", "block_id", "node_id"}
    total = 0
    masked = str(text)
    for label, pattern in MASK_PATTERNS:
        if label not in labels:
            continue
        masked, count = pattern.subn(f"<{label.upper()}>", masked)
        total += count
    return masked, total


def evaluate_privacy_ablation(tables_dir: Path) -> pd.DataFrame:
    original = read_jsonl(ROOT / "results" / "triage" / "evidence_packages_original.jsonl")
    rows = []
    for variant in ["no_masking", "basic_masking", "full_masking"]:
        before_sensitive = 0
        after_sensitive = 0
        replacements = 0
        line_count = 0
        token_before = 0
        token_after = 0
        for pkg in original:
            for line in pkg.get("evidence_lines", []):
                raw = str(line.get("raw_text", ""))
                before = mask_text(raw)
                before_sensitive += before.total_replacements
                token_before += token_estimate(raw)
                if variant == "no_masking":
                    transformed = raw
                    repl = 0
                elif variant == "basic_masking":
                    transformed, repl = apply_basic_mask(raw)
                else:
                    result = mask_text(raw)
                    transformed, repl = result.text, result.total_replacements
                replacements += repl
                residual = mask_text(transformed)
                after_sensitive += residual.total_replacements
                token_after += token_estimate(transformed)
                line_count += 1
        rows.append(
            {
                "masking_variant": variant,
                "evidence_lines": line_count,
                "sensitive_token_count_before": before_sensitive,
                "sensitive_token_count_after": after_sensitive,
                "mask_replacements_total": replacements,
                "replacements_per_line": replacements / max(line_count, 1),
                "avg_tokens_before": token_before / max(line_count, 1),
                "avg_tokens_after": token_after / max(line_count, 1),
                "token_impact_ratio": (token_after - token_before) / max(token_before, 1),
                "leakage_residual_rate": after_sensitive / max(before_sensitive, 1),
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(tables_dir / "privacy_ablation.csv", index=False)
    return out


def build_edge_cloud_efficiency_full(tables_dir: Path, prompt_ablation: pd.DataFrame, privacy_ablation: pd.DataFrame) -> pd.DataFrame:
    dataset_summary = pd.read_csv(tables_dir / "dataset_summary_full.csv")
    total_windows = int(dataset_summary["num_windows"].sum())
    selected_windows = len(pd.read_csv(ROOT / "results" / "triage" / "selected_windows.csv"))
    full_prompt = float(prompt_ablation[prompt_ablation["prompt_variant"].eq("full_evidence_prompt")]["avg_prompt_token_estimate"].iloc[0])
    compact_prompt = float(prompt_ablation[prompt_ablation["prompt_variant"].eq("compact_prompt")]["avg_prompt_token_estimate"].iloc[0])
    full_mask = privacy_ablation[privacy_ablation["masking_variant"].eq("full_masking")].iloc[0]
    no_mask = privacy_ablation[privacy_ablation["masking_variant"].eq("no_masking")].iloc[0]
    variants = [
        ("full_cloud_all_windows_full_prompt", total_windows, full_prompt, 0.0),
        ("edge_filtered_full_prompt", selected_windows, full_prompt, 0.0),
        ("edge_filtered_compact_prompt", selected_windows, compact_prompt, 0.0),
        ("edge_filtered_compact_prompt_full_masking", selected_windows, compact_prompt, float(full_mask["replacements_per_line"])),
    ]
    baseline_tokens = total_windows * full_prompt
    rows = []
    for name, calls, avg_tokens, repl_per_line in variants:
        total_tokens = calls * avg_tokens
        rows.append(
            {
                "efficiency_variant": name,
                "llm_calls": int(calls),
                "call_ratio_vs_all_windows": calls / max(total_windows, 1),
                "call_saving_vs_full_cloud": 1.0 - calls / max(total_windows, 1),
                "avg_prompt_tokens": avg_tokens,
                "estimated_total_prompt_tokens": total_tokens,
                "token_saving_vs_full_cloud": 1.0 - total_tokens / max(baseline_tokens, 1),
                "estimated_latency_saving_ratio": 1.0 - calls / max(total_windows, 1),
                "estimated_cost_saving_ratio": 1.0 - total_tokens / max(baseline_tokens, 1),
                "privacy_replacements_per_line": repl_per_line,
                "leakage_residual_rate": float(no_mask["leakage_residual_rate"]) if "masking" not in name else float(full_mask["leakage_residual_rate"]),
                "latency_cost_basis": "call_and_token_ratio_estimate_not_real_llm_latency_or_cost",
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(tables_dir / "edge_cloud_efficiency_full.csv", index=False)
    return out


def build_scalability(matrix: pd.DataFrame, tables_dir: Path) -> pd.DataFrame:
    rows = []
    process = psutil.Process(os.getpid())
    for dataset in ["HDFS", "BGL"]:
        path = ROOT / "data" / "processed" / dataset / "windows.csv"
        start = time.perf_counter()
        windows = pd.read_csv(path)
        load_seconds = time.perf_counter() - start
        y = windows["label"].astype(int).to_numpy()
        train_idx, test_idx = _random_split_indices(y, 0.3, 42)
        feature_seconds = 0.0
        feature_dims = {}
        for feature_name in ["event_counts", "template_tfidf", "event_ngrams"]:
            spec = get_feature_spec(feature_name, {"event_ngram_range": [1, 3]})
            vectorizer = spec.vectorizer_factory()
            start = time.perf_counter()
            x_train = vectorizer.fit_transform(windows.iloc[train_idx][spec.source_column].fillna(""))
            x_test = vectorizer.transform(windows.iloc[test_idx][spec.source_column].fillna(""))
            feature_seconds += time.perf_counter() - start
            feature_dims[feature_name] = int(x_train.shape[1])
            del x_train, x_test, vectorizer
        subset = matrix[(matrix["dataset"].eq(dataset)) & (matrix["status"].eq("ok"))]
        rows.append(
            {
                "dataset": dataset,
                "num_windows": int(len(windows)),
                "processed_windows_file_mb": path.stat().st_size / (1024 * 1024),
                "preprocessing_seconds": None,
                "preprocessing_status": "not_rerun_existing_processed_artifact",
                "windows_load_seconds": load_seconds,
                "feature_extraction_seconds_random_split_all_features": feature_seconds,
                "event_counts_dim": feature_dims.get("event_counts"),
                "template_tfidf_dim": feature_dims.get("template_tfidf"),
                "event_ngrams_dim": feature_dims.get("event_ngrams"),
                "training_seconds_sum_all_full_split_rows": float(pd.to_numeric(subset["train_seconds"], errors="coerce").sum()),
                "inference_seconds_sum_all_full_split_rows": float(pd.to_numeric(subset["test_seconds"], errors="coerce").sum()),
                "process_rss_memory_mb_after_measurement": process.memory_info().rss / (1024 * 1024),
            }
        )
        del windows
    out = pd.DataFrame(rows)
    out.to_csv(tables_dir / "scalability_runtime.csv", index=False)
    return out


def generate_figures(tables_dir: Path, figures_dir: Path) -> None:
    ensure_dir(figures_dir)
    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "ps.fonttype": 42})
    matrix = pd.read_csv(tables_dir / "experiment_matrix_full.csv")
    ok = matrix[matrix["status"].eq("ok")].copy()
    default_ok = ok[ok["threshold_mode"].isin(["not_applicable", "default"])].copy()
    pivot = default_ok.pivot_table(index=["dataset", "split_mode", "feature"], columns="model", values="f1", aggfunc="max")
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    im = ax.imshow(pivot.fillna(0).to_numpy(), aspect="auto", cmap="viridis", vmin=0, vmax=1)
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([" / ".join(idx) for idx in pivot.index], fontsize=7)
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels(pivot.columns, rotation=35, ha="right", fontsize=7)
    ax.set_title("Full HDFS/BGL Baseline Matrix (F1)", fontsize=10, fontweight="bold")
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            value = pivot.iloc[i, j]
            if pd.notna(value):
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=6, color="white" if value < 0.55 else "black")
    fig.colorbar(im, ax=ax, shrink=0.8, label="F1")
    fig.tight_layout()
    fig.savefig(figures_dir / "fig_experiment_matrix_heatmap.pdf", bbox_inches="tight")
    plt.close(fig)

    robust = pd.read_csv(tables_dir / "split_robustness_full.csv")
    rob = robust[robust["threshold_mode"].isin(["not_applicable", "default"])].sort_values("f1_drop", ascending=False).head(16)
    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    labels = rob["dataset"] + "\n" + rob["feature"] + "\n" + rob["model"]
    ax.bar(range(len(rob)), rob["f1_drop"], color="#dc2626")
    ax.set_xticks(range(len(rob)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=6)
    ax.set_ylabel("Random F1 - chronological F1")
    ax.set_title("Largest Temporal Robustness Drops", fontsize=10, fontweight="bold")
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(figures_dir / "fig_split_robustness.pdf", bbox_inches="tight")
    plt.close(fig)

    if (tables_dir / "bgl_window_sensitivity.csv").exists():
        win = pd.read_csv(tables_dir / "bgl_window_sensitivity.csv")
        best = win[["window_definition", "best_random_f1", "best_chronological_f1"]].drop_duplicates().sort_values("window_definition")
        fig, ax = plt.subplots(figsize=(7.2, 3.6))
        x = np.arange(len(best))
        ax.plot(x, best["best_random_f1"], marker="o", label="Best random F1", color="#2563eb")
        ax.plot(x, best["best_chronological_f1"], marker="s", label="Best chronological F1", color="#dc2626")
        ax.set_xticks(x)
        ax.set_xticklabels(best["window_definition"], rotation=35, ha="right", fontsize=7)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("F1")
        ax.set_title("BGL Window-Size Sensitivity", fontsize=10, fontweight="bold")
        ax.legend(frameon=False, fontsize=8)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        fig.tight_layout()
        fig.savefig(figures_dir / "fig_bgl_window_sensitivity.pdf", bbox_inches="tight")
        plt.close(fig)

    parser = pd.read_csv(tables_dir / "parser_sensitivity_full.csv")
    parser_ok = parser[parser["status"].eq("ok") & parser["split_mode"].eq("chronological")]
    if not parser_ok.empty:
        summary = parser_ok.sort_values(["parser", "f1"], ascending=[True, False]).groupby("parser").head(1)
        fig, ax1 = plt.subplots(figsize=(6.2, 3.4))
        x = np.arange(len(summary))
        ax1.bar(x - 0.18, summary["template_count"], width=0.36, color="#64748b", label="Templates")
        ax1.set_ylabel("Template count")
        ax2 = ax1.twinx()
        ax2.bar(x + 0.18, summary["f1"], width=0.36, color="#16a34a", label="Best chronological F1")
        ax2.set_ylim(0, 1.05)
        ax2.set_ylabel("F1")
        ax1.set_xticks(x)
        ax1.set_xticklabels(summary["parser"], fontsize=8)
        ax1.set_title("BGL Parser Sensitivity", fontsize=10, fontweight="bold")
        fig.tight_layout()
        fig.savefig(figures_dir / "fig_parser_sensitivity.pdf", bbox_inches="tight")
        plt.close(fig)

    prompt = pd.read_csv(tables_dir / "prompt_ablation.csv")
    privacy = pd.read_csv(tables_dir / "privacy_ablation.csv")
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    x = np.arange(len(prompt))
    ax.bar(x, prompt["avg_prompt_token_estimate"], color="#0ea5e9")
    ax.set_xticks(x)
    ax.set_xticklabels(prompt["prompt_variant"], rotation=30, ha="right", fontsize=7)
    ax.set_ylabel("Avg. prompt tokens")
    ax.set_title("Prompt Compression Variants", fontsize=10, fontweight="bold")
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(figures_dir / "fig_prompt_privacy_ablation.pdf", bbox_inches="tight")
    plt.close(fig)

    eff = pd.read_csv(tables_dir / "edge_cloud_efficiency_full.csv")
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    x = np.arange(len(eff))
    ax.bar(x, eff["token_saving_vs_full_cloud"], color="#16a34a")
    ax.set_xticks(x)
    ax.set_xticklabels(eff["efficiency_variant"], rotation=25, ha="right", fontsize=7)
    ax.set_ylim(0, 1.02)
    ax.set_ylabel("Token saving vs full cloud")
    ax.set_title("Edge-Cloud Efficiency Variants", fontsize=10, fontweight="bold")
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(figures_dir / "fig_edge_cloud_efficiency.pdf", bbox_inches="tight")
    plt.close(fig)


def write_validation_report(tables_dir: Path, report_path: Path) -> None:
    matrix = pd.read_csv(tables_dir / "experiment_matrix_full.csv")
    robust = pd.read_csv(tables_dir / "split_robustness_full.csv")
    parser = pd.read_csv(tables_dir / "parser_sensitivity_full.csv")
    bgl_win = pd.read_csv(tables_dir / "bgl_window_sensitivity.csv") if (tables_dir / "bgl_window_sensitivity.csv").exists() else pd.DataFrame()
    threshold = pd.read_csv(tables_dir / "threshold_calibration.csv") if (tables_dir / "threshold_calibration.csv").exists() else pd.DataFrame()
    cross = pd.read_csv(tables_dir / "cross_dataset_or_overlap_diagnostics.csv")
    best = matrix[matrix["status"].eq("ok")].sort_values("f1", ascending=False).head(5)
    weak = matrix[matrix["status"].eq("ok")].sort_values("f1", ascending=True).head(5)
    bgl_drop = robust[robust["dataset"].eq("BGL")].sort_values("f1_drop", ascending=False).head(5)
    lines = [
        "# Experimental Validation Report",
        "",
        f"Generated at: {utc_now_iso()}",
        "",
        "## Successfully Generated Tables",
        "",
    ]
    for name in [
        "experiment_matrix_full.csv",
        "split_robustness_full.csv",
        "bgl_window_sensitivity.csv",
        "parser_sensitivity_full.csv",
        "threshold_calibration.csv",
        "class_imbalance_metrics.csv",
        "cross_dataset_or_overlap_diagnostics.csv",
        "triage_budget_sensitivity.csv",
        "prompt_ablation.csv",
        "privacy_ablation.csv",
        "edge_cloud_efficiency_full.csv",
        "scalability_runtime.csv",
    ]:
        path = tables_dir / name
        lines.append(f"- {name}: {'created' if path.exists() else 'missing'}")
    lines.extend(["", "## Experiments Ran Successfully", ""])
    lines.append(f"- Full baseline matrix rows: {len(matrix)} from existing full split-comparison artifacts.")
    lines.append(f"- Split robustness rows: {len(robust)}.")
    lines.append(f"- Parser sensitivity rows: {len(parser)}; Drain3 status is recorded explicitly.")
    lines.append(f"- Threshold calibration rows: {len(threshold)} for Isolation Forest and Logistic Regression.")
    if not bgl_win.empty:
        lines.append(f"- BGL window sensitivity rows: {len(bgl_win)} across {bgl_win['window_definition'].nunique()} window definitions.")
        lines.append(
            "- BGL window sensitivity holds the detector fixed to event-count Linear SVM for line_50/100/200 and time_60/300/600; "
            "line_20 additionally has the full feature/model grid from the completed heavy run."
        )
    lines.extend(["", "## Strongest Results", ""])
    for _, row in best.iterrows():
        lines.append(
            f"- {row['dataset']} {row['split_mode']} {row['feature']} {row['model']} "
            f"({row['threshold_mode']}): F1={row['f1']:.4f}, PR-AUC={row['pr_auc']:.4f}."
        )
    lines.extend(["", "## Weakest Results", ""])
    for _, row in weak.iterrows():
        lines.append(
            f"- {row['dataset']} {row['split_mode']} {row['feature']} {row['model']} "
            f"({row['threshold_mode']}): F1={row['f1']:.4f}, recall={row['recall']:.4f}."
        )
    lines.extend(["", "## BGL Temporal Robustness Concerns", ""])
    for _, row in bgl_drop.iterrows():
        lines.append(
            f"- {row['feature']} {row['model']} ({row['threshold_mode']}): "
            f"F1 drop={row['f1_drop']:.4f}, recall drop={row['recall_drop']:.4f}, PR-AUC drop={row['pr_auc_drop']:.4f}."
        )
    lines.extend(["", "## Failed Or Skipped Items", ""])
    drain = parser[parser["parser"].eq("drain3")]
    if not drain.empty:
        lines.append(f"- Drain3 parser: {drain.iloc[0]['status']}.")
    lines.append("- Threshold calibration was run for Isolation Forest plus Logistic Regression; RF/SVM calibration is not included in this pass.")
    not_enough = pd.read_csv(tables_dir / "triage_budget_sensitivity.csv")
    skipped_budget = not_enough[not_enough["status"].ne("ok")]
    if not skipped_budget.empty:
        lines.append("- Triage budgets 50/100 are marked skipped where only 38 selected windows are available.")
    lines.append(f"- Cross-dataset direct transfer: {cross.iloc[0]['direct_transfer_status']} because {cross.iloc[0]['reason']}")
    scalability = pd.read_csv(tables_dir / "scalability_runtime.csv")
    if scalability["preprocessing_seconds"].isna().any():
        lines.append("- Raw preprocessing wall-clock time was not rerun in this driver; processed-artifact load and feature/model timing are reported.")
    lines.extend(["", "## Remaining Gaps", ""])
    lines.append("- Real LLM diagnostic performance remains unavailable; mock triage is still engineering validation only.")
    lines.append("- Drain3 full parsing can be added after installing and pinning the optional Drain3 dependency.")
    lines.append("- Raw preprocessing runtime should be captured in future runs by wrapping prepare_hdfs.py and prepare_bgl.py into timed, non-overwriting output directories.")
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run top-tier full HDFS/BGL experimental evaluation expansions.")
    parser.add_argument("--config", type=Path, default=Path("baselines.json"))
    parser.add_argument("--tables_dir", type=Path, default=ROOT / "results" / "tables")
    parser.add_argument("--metrics_dir", type=Path, default=ROOT / "results" / "metrics")
    parser.add_argument("--figures_dir", type=Path, default=ROOT / "paper" / "manuscript" / "figures")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--skip_bgl_window_sensitivity", action="store_true")
    parser.add_argument("--skip_threshold_calibration", action="store_true")
    args = parser.parse_args()

    ensure_dir(args.tables_dir)
    ensure_dir(args.metrics_dir)
    ensure_dir(args.figures_dir)
    config = read_config(args.config)

    matrix = build_experiment_matrix(args.tables_dir)
    build_split_robustness(matrix, args.tables_dir)
    if not args.skip_bgl_window_sensitivity:
        run_bgl_window_sensitivity(config, args.tables_dir, args.metrics_dir, force=args.force)
    run_parser_sensitivity(config, args.tables_dir, args.metrics_dir, force=args.force)
    if not args.skip_threshold_calibration:
        run_threshold_calibration(config, args.tables_dir, force=args.force)
    build_class_imbalance(matrix, args.tables_dir)
    cross_dataset_or_overlap(args.tables_dir)
    build_triage_budget(args.tables_dir)
    prompt_ablation = evaluate_prompt_variants(args.tables_dir)
    privacy_ablation = evaluate_privacy_ablation(args.tables_dir)
    build_edge_cloud_efficiency_full(args.tables_dir, prompt_ablation, privacy_ablation)
    build_scalability(matrix, args.tables_dir)
    generate_figures(args.tables_dir, args.figures_dir)
    write_validation_report(args.tables_dir, ROOT / "paper" / "manuscript" / "experimental_validation_report.md")
    print("Top-tier experiment expansion completed.")


if __name__ == "__main__":
    main()
