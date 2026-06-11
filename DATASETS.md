# Dataset and Artifact Release Notes

This repository publishes experiment code, configuration files, result tables, generated figures, and manuscript sources. It does not re-host the full third-party raw datasets.

## HDFS

- Source: LogHub / Zenodo HDFS_v1
- LogHub page: <https://github.com/logpai/loghub/tree/master/HDFS>
- Zenodo archive: <https://zenodo.org/records/8196385/files/HDFS_v1.zip?download=1>
- Expected local files:

```text
data/raw/HDFS/HDFS.log
data/raw/HDFS/anomaly_label.csv
```

HDFS is evaluated at block/session level. The script aligns block IDs extracted from `HDFS.log` with labels in `anomaly_label.csv`.

## BGL

- Source: LogHub / Zenodo BGL
- LogHub page: <https://github.com/logpai/loghub/tree/master/BGL>
- Zenodo archive: <https://zenodo.org/records/8196385/files/BGL.zip?download=1>
- Expected local file:

```text
data/raw/BGL/BGL.log
```

BGL labels are parsed from the first raw-log column: `-` denotes normal/non-alert, and any other tag denotes an alert/anomaly. The manuscript uses 300-second windows for the main BGL benchmark and RQ analyses.

## ToN-IoT

- Source page: <https://research.unsw.edu.au/projects/toniot-datasets>
- Expected local pattern, if available:

```text
data/raw/ToN_IoT/**/*.csv
```

ToN-IoT is not used in the reported manuscript results because real processed or Train/Test CSV files were not available in the experiment artifacts. The repository includes an import script only for future verified local files.

## Files Tracked in GitHub

Tracked:

- `src/`, `scripts/`, and `configs/`
- `results/metrics/*full*.json` and other saved full-benchmark JSON metrics
- `results/tables/` full/RQ CSV result artifacts
- `results/triage/` selected windows, masked evidence packages, prompt packages, schema, and mock dry-run outputs
- `paper/manuscript/main.tex`, `references.bib`, LaTeX tables, figures, and `main.pdf`

Ignored:

- `data/raw/**`
- `data/processed/**`
- HDFS_2k/BGL_2k smoke-test data and sample-only metrics
- empty or placeholder real-LLM output files
- LaTeX auxiliary build products

## Reproducibility Boundary

The GitHub repository is sufficient to inspect the code, rerun the pipeline after downloading official raw datasets, and audit the saved full/RQ result tables used in the manuscript. It is not a standalone redistribution of LogHub/Zenodo or ToN-IoT raw datasets.
