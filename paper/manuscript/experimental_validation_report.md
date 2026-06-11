# Experimental Validation Report

Generated at: 2026-06-10T06:06:43+00:00

## Successfully Generated Tables

- experiment_matrix_full.csv: created
- split_robustness_full.csv: created
- bgl_window_sensitivity.csv: created
- parser_sensitivity_full.csv: created
- threshold_calibration.csv: created
- class_imbalance_metrics.csv: created
- cross_dataset_or_overlap_diagnostics.csv: created
- triage_budget_sensitivity.csv: created
- prompt_ablation.csv: created
- privacy_ablation.csv: created
- edge_cloud_efficiency_full.csv: created
- scalability_runtime.csv: created

## Experiments Ran Successfully

- Full baseline matrix rows: 60 from existing full split-comparison artifacts.
- Split robustness rows: 30.
- Parser sensitivity rows: 49; Drain3 status is recorded explicitly.
- Threshold calibration rows: 96 for Isolation Forest and Logistic Regression.
- BGL window sensitivity rows: 36 across 7 window definitions.
- BGL window sensitivity holds the detector fixed to event-count Linear SVM for line_50/100/200 and time_60/300/600; line_20 additionally has the full feature/model grid from the completed heavy run.

## Strongest Results

- HDFS chronological template_tfidf random_forest (not_applicable): F1=0.9996, PR-AUC=1.0000.
- HDFS chronological event_counts random_forest (not_applicable): F1=0.9991, PR-AUC=1.0000.
- HDFS chronological template_tfidf logistic_regression (not_applicable): F1=0.9985, PR-AUC=0.9998.
- HDFS chronological event_counts linear_svm (not_applicable): F1=0.9985, PR-AUC=0.9940.
- HDFS random template_tfidf random_forest (not_applicable): F1=0.9985, PR-AUC=1.0000.

## Weakest Results

- BGL chronological event_counts isolation_forest (default): F1=0.0000, recall=0.0000.
- BGL chronological event_ngrams isolation_forest (default): F1=0.0000, recall=0.0000.
- BGL random template_tfidf isolation_forest (default): F1=0.0000, recall=0.0000.
- BGL random event_ngrams isolation_forest (default): F1=0.0000, recall=0.0000.
- BGL chronological template_tfidf isolation_forest (default): F1=0.0000, recall=0.0000.

## BGL Temporal Robustness Concerns

- event_ngrams logistic_regression (not_applicable): F1 drop=0.3571, recall drop=0.3796, PR-AUC drop=0.4367.
- event_ngrams linear_svm (not_applicable): F1 drop=0.3247, recall drop=0.4601, PR-AUC drop=0.3723.
- event_counts linear_svm (not_applicable): F1 drop=0.3007, recall drop=0.4361, PR-AUC drop=0.3236.
- event_counts random_forest (not_applicable): F1 drop=0.2808, recall drop=0.3818, PR-AUC drop=0.3043.
- template_tfidf random_forest (not_applicable): F1 drop=0.2772, recall drop=0.3894, PR-AUC drop=0.3142.

## Failed Or Skipped Items

- Drain3 parser: skipped_unavailable: ModuleNotFoundError: No module named 'drain3'.
- Threshold calibration was run for Isolation Forest plus Logistic Regression; RF/SVM calibration is not included in this pass.
- Triage budgets 50/100 are marked skipped where only 38 selected windows are available.
- Cross-dataset direct transfer: not_run_not_meaningful because Event IDs are generated independently per dataset and exact template overlap is too small for a meaningful aligned feature space.
- Raw preprocessing wall-clock time was not rerun in this driver; processed-artifact load and feature/model timing are reported.

## Remaining Gaps

- Real LLM diagnostic performance remains unavailable; mock triage is still engineering validation only.
- Drain3 full parsing can be added after installing and pinning the optional Drain3 dependency.
- Raw preprocessing runtime should be captured in future runs by wrapping prepare_hdfs.py and prepare_bgl.py into timed, non-overwriting output directories.
