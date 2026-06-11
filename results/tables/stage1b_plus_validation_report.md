# Stage 1B+ Validation Report

This report is generated from full public benchmark outputs only. No HDFS_2k, BGL_2k, smoke-test rows, fabricated labels, or fabricated metrics are used.

## Robust Split Results

- HDFS random best: random_forest + template_tfidf (F1=0.998516, precision=0.997628, recall=0.999406, PR-AUC=0.999951, features=54).
- HDFS chronological best: random_forest + template_tfidf (F1=0.999597, precision=1.000000, recall=0.999194, PR-AUC=0.999988, features=52).
- HDFS high F1 remains under chronological split: yes; chronological-minus-random F1 change is 0.001080.
- BGL random best: linear_svm + event_counts (F1=0.949593, precision=0.976589, recall=0.924051, PR-AUC=0.947767, features=27839).
- BGL chronological best: logistic_regression + template_tfidf (F1=0.656331, precision=0.927007, recall=0.508000, PR-AUC=0.607328, features=29420).
- BGL chronological-minus-random F1 change is -0.293263.

## Parser Diagnostics

- HDFS templates: 54; singleton ratio: 1.8519%.
- BGL parser_v1 templates: 37173; singleton ratio: 52.1561%.
- BGL parser_v1 template count acceptable for paper-facing claims: no under the diagnostic threshold of <10,000 templates and <20% singletons.

## BGL Parser V1/V2 Check

- Template count: v1=37173, v2=16492.
- Singleton ratio: v1=52.1561%, v2=76.4492%.
- Best random-split F1: v1=0.949593, v2=0.952692; mean row-wise F1 delta v2-v1=0.002082.
- Parser_v2 normalization scope checked in code: BGL node IDs, timestamps, inherited IP/port and path rules, hex-like register/address values, generated core IDs, memory/core/error-code fields, and socket/file-like identifiers.
- Parser_v2 better than parser_v1: no under the criterion of fewer templates, no worse singleton ratio, and best F1 within 0.01 of v1.
- Parser_v2 assessment: partially favorable but not clearly better because singleton ratio worsens; do not replace parser_v1 automatically unless the singleton behavior is accepted or further diagnostics justify it.

## Isolation Forest Threshold Check

- BGL/chronological/event_counts/calibrated: F1=0.369295, recall=0.356000, predicted anomalies=232, threshold=-0.2000576093791691, validation_f1=0.2079002079002079.
- BGL/chronological/event_counts/default: F1=0.000000, recall=0.000000, predicted anomalies=0, threshold=0.0, validation_f1=nan.
- BGL/chronological/event_ngrams/calibrated: F1=0.116959, recall=0.080000, predicted anomalies=92, threshold=-0.1887544777049076, validation_f1=0.2101910828025477.
- BGL/chronological/event_ngrams/default: F1=0.000000, recall=0.000000, predicted anomalies=0, threshold=0.0, validation_f1=nan.
- BGL/chronological/template_tfidf/calibrated: F1=0.233129, recall=0.152000, predicted anomalies=76, threshold=-0.191767616228703, validation_f1=0.1550387596899224.
- BGL/chronological/template_tfidf/default: F1=0.000000, recall=0.000000, predicted anomalies=0, threshold=0.0, validation_f1=nan.
- BGL/random/event_counts/calibrated: F1=0.174740, recall=0.319620, predicted anomalies=840, threshold=-0.199550627675925, validation_f1=0.2068965517241379.
- BGL/random/event_counts/default: F1=0.000000, recall=0.000000, predicted anomalies=0, threshold=0.0, validation_f1=nan.
- BGL/random/event_ngrams/calibrated: F1=0.127154, recall=0.338608, predicted anomalies=1367, threshold=-0.2051514083156237, validation_f1=0.1428571428571428.
- BGL/random/event_ngrams/default: F1=0.000000, recall=0.000000, predicted anomalies=0, threshold=0.0, validation_f1=nan.
- BGL/random/template_tfidf/calibrated: F1=0.135448, recall=1.000000, predicted anomalies=4350, threshold=-0.2061706385110171, validation_f1=0.135048231511254.
- BGL/random/template_tfidf/default: F1=0.000000, recall=0.000000, predicted anomalies=0, threshold=0.0, validation_f1=nan.
- HDFS/chronological/event_counts/calibrated: F1=0.090409, recall=0.933656, predicted anomalies=73172, threshold=-0.132175111485592, validation_f1=0.1035180534900163.
- HDFS/chronological/event_counts/default: F1=0.057627, recall=0.575611, predicted anomalies=70652, threshold=0.0, validation_f1=nan.
- HDFS/chronological/event_ngrams/calibrated: F1=0.343166, recall=0.374966, predicted anomalies=4413, threshold=-0.0484265020531203, validation_f1=0.2748898678414097.
- HDFS/chronological/event_ngrams/default: F1=0.003327, recall=0.002149, predicted anomalies=1086, threshold=0.0, validation_f1=nan.
- HDFS/chronological/template_tfidf/calibrated: F1=0.736732, recall=0.663712, predicted anomalies=2985, threshold=0.1264959425872202, validation_f1=0.663489037178265.
- HDFS/chronological/template_tfidf/default: F1=0.096523, recall=1.000000, predicted anomalies=73419, threshold=0.0, validation_f1=nan.
- HDFS/random/event_counts/calibrated: F1=0.101354, recall=0.118590, predicted anomalies=6769, threshold=0.1005508355348879, validation_f1=0.1133321107647166.
- HDFS/random/event_counts/default: F1=0.063018, recall=0.226688, predicted anomalies=31288, threshold=0.0, validation_f1=nan.
- HDFS/random/event_ngrams/calibrated: F1=0.201465, recall=0.500891, predicted anomalies=20065, threshold=-0.0418242983236558, validation_f1=0.2079062957540263.
- HDFS/random/event_ngrams/default: F1=0.031979, recall=0.028509, predicted anomalies=3955, threshold=0.0, validation_f1=nan.
- HDFS/random/template_tfidf/calibrated: F1=0.525978, recall=0.617304, predicted anomalies=6805, threshold=0.125998998459109, validation_f1=0.5425706472196901.
- HDFS/random/template_tfidf/default: F1=0.172081, recall=1.000000, predicted anomalies=53654, threshold=0.0, validation_f1=nan.

## Linear SVM Warnings

- Prior full-run stderr logs: HDFS convergence warnings=2; BGL convergence warnings=3.
- Split-comparison rows with captured warnings: 10.

## Stage 2 Readiness

The pipeline is credible enough for Stage 2 LLM semantic triage engineering because full HDFS/BGL data, non-smoke metrics, diagnostics, and robust split checks now exist. Paper-facing claims are not yet ready for BGL parser stability without an explicit parser choice rationale, because parser_v1 has high template fragmentation and parser_v2 improves dimensions/F1 but worsens singleton ratio.

## Generated Artifacts

- `results/tables/hdfs_template_diagnostics.csv`
- `results/tables/bgl_template_diagnostics.csv`
- `results/tables/parser_diagnostics_summary.md`
- `results/tables/full_baseline_split_comparison.csv`
- `results/metrics/hdfs_split_comparison.json`
- `results/metrics/bgl_split_comparison.json`
- `results/tables/bgl_parser_v1_v2_comparison.csv`
- `results/metrics/bgl_parser_v2_benchmarks.json`
