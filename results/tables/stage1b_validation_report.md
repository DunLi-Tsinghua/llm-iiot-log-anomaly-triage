# Stage 1B Full Benchmark Validation Report

Generated from saved Stage 1B result artifacts only: `results/tables/full_benchmark_results.csv`, `results/tables/dataset_summary_full.csv`, `results/metrics/*full*.json`, and generated run logs for warning checks.

## Best Overall Results

- HDFS: random_forest on template_tfidf with F1=0.998516, precision=0.997628, recall=0.999406, PR-AUC=0.999951, ROC-AUC=0.999999, confusion matrix tn=167456, fp=12, fn=3, tp=5048.
- BGL: linear_svm on event_counts with F1=0.949593, precision=0.976589, recall=0.924051, PR-AUC=0.947767, ROC-AUC=0.981115, confusion matrix tn=4027, fp=7, fn=24, tp=292.

## Best Results by Dataset and Feature

- BGL/event_counts: linear_svm with F1=0.949593, PR-AUC=0.947767, ROC-AUC=0.981115.
- BGL/event_ngrams: linear_svm with F1=0.944984, PR-AUC=0.949174, ROC-AUC=0.975387.
- BGL/template_tfidf: random_forest with F1=0.927731, PR-AUC=0.967645, ROC-AUC=0.986202.
- HDFS/event_counts: random_forest with F1=0.998516, PR-AUC=0.999946, ROC-AUC=0.999998.
- HDFS/event_ngrams: random_forest with F1=0.997128, PR-AUC=0.999788, ROC-AUC=0.999994.
- HDFS/template_tfidf: random_forest with F1=0.998516, PR-AUC=0.999951, ROC-AUC=0.999999.

## Validation Checks

- BGL class imbalance: 1052 anomaly windows/sessions of 14500 (7.2552%).
- HDFS class imbalance: 16838 anomaly windows/sessions of 575061 (2.9280%).
- Accuracy should not be used alone because both datasets are imbalanced; F1, recall, and PR-AUC are more informative in the saved table.
- HDFS Linear SVM convergence warnings: 2 ConvergenceWarning entries in the generated stderr log.
- BGL Linear SVM convergence warnings: 3 ConvergenceWarning entries in the generated stderr log.
- Isolation Forest threshold behavior: BGL/event_counts: F1=0.000000, recall=0.000000, predicted anomalies=0 of 4350 (TP=0, FP=0); BGL/event_ngrams: F1=0.000000, recall=0.000000, predicted anomalies=0 of 4350 (TP=0, FP=0); BGL/template_tfidf: F1=0.000000, recall=0.000000, predicted anomalies=0 of 4350 (TP=0, FP=0); HDFS/event_counts: F1=0.063018, recall=0.226688, predicted anomalies=31288 of 172519 (TP=1145, FP=30143); HDFS/event_ngrams: F1=0.031979, recall=0.028509, predicted anomalies=3955 of 172519 (TP=144, FP=3811); HDFS/template_tfidf: F1=0.172081, recall=1.000000, predicted anomalies=53654 of 172519 (TP=5051, FP=48603).
- BGL parser/template count is high: dataset_summary_full reports 36874 templates and 36874 event IDs; preparation summary reports 37173 templates.
- HDFS parser/template count is compact: 54 templates and 54 event IDs.
- Smoke-test exclusion: full table rows=24, all full tags=True, rows containing smoke/2k text=0; JSON files audited=2, JSON smoke/2k flags=[False, False].
- Split metadata in JSON: random_seed=42 and test_size=0.3 for both full metric files; exact split stratification is not serialized in the metric JSON.
- BGL: train=10150 windows with 736 anomalies; test=4350 windows with 316 anomalies
- HDFS: train=402542 windows with 11787 anomalies; test=172519 windows with 5051 anomalies

## Stage 2 Readiness

Recommendation: the full HDFS/BGL baseline pipeline is usable for Stage 2 engineering, but parser/template diagnostics should be completed before paper-facing Stage 2 claims. The main blockers are BGL template explosion, Linear SVM convergence warnings, and Isolation Forest's uncalibrated threshold behavior.

## Generated Tables

- `results/tables/best_full_baselines.csv`
- `results/tables/table_dataset_summary_for_paper.csv`
- `results/tables/table_full_baselines_for_paper.csv`
