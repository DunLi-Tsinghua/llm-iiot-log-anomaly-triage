# LLM-Assisted Semantic Triage for Privacy-Aware Edge-Cloud Industrial IoT Log Anomaly Detection

This repository contains the experiment code, configuration files, paper-ready tables/figures, and reproducibility notes for:

> LLM-Assisted Semantic Triage for Privacy-Aware Edge-Cloud Industrial IoT Log Anomaly Detection

GitHub repository URL: <https://github.com/DunLi-Tsinghua/llm-iiot-log-anomaly-triage>

## What Is Included

- Edge-side log parsing, feature construction, and lightweight anomaly-detection baselines.
- Full HDFS/BGL benchmark scripts and saved CSV/JSON result artifacts.
- RQ-driven analysis scripts for temporal drift, error difficulty, template novelty, triage budgets, and privacy/prompt trade-offs.
- Deterministic mock triage package generation for engineering validation.
- RQ6 real-LLM semantic triage scaffold: masked compact cases, JSON-only prompt template, runner, evaluator, annotation sheet, and pending summary.
- Paper manuscript source, generated LaTeX tables, and generated figures.

## What Is Not Included

- Raw LogHub/Zenodo HDFS and BGL files are not re-hosted in this repository.
- ToN-IoT files are not included because real ToN-IoT processed files were unavailable for the manuscript.
- Real LLM diagnostic outputs are not bundled unless `scripts/run_llm_triage.py` is run with a configured OpenAI-compatible endpoint or local Ollama model.
- HDFS_2k and BGL_2k smoke-test outputs are not used as manuscript evidence.

## Repository Layout

```text
configs/                  Dataset, baseline, and triage configuration files
data/raw/                 README placeholders for externally downloaded datasets
data/processed/           Regenerated local outputs; ignored by Git
experiments/              Run logs and experiment manifests
paper/manuscript/         LaTeX manuscript, figures, tables, and release notes
prompts/                  JSON-only semantic triage prompt templates
results/metrics/          Saved full-benchmark JSON metrics
results/tables/           Saved CSV/Markdown result tables
results/triage/           Mock/package-level triage artifacts
scripts/                  Reproducible command-line entry points
src/                      Reusable parsing, feature, model, evaluation, and triage code
```

## Setup

Use Python 3.10+.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Drain3 is optional. The released experiments use the deterministic regex/template pipeline unless a script explicitly says otherwise.

## Dataset Preparation

The manuscript uses full public HDFS and BGL data from LogHub/Zenodo. Download them from the official source and place files locally as follows:

```text
data/raw/HDFS/HDFS.log
data/raw/HDFS/anomaly_label.csv
data/raw/BGL/BGL.log
```

Optional helpers:

```bash
python scripts/download_full_loghub.py --dataset HDFS
python scripts/download_full_loghub.py --dataset BGL
python scripts/verify_full_data.py
```

See [DATASETS.md](DATASETS.md) for source URLs, citation notes, expected paths, and the no-rehosting policy.

## Reproduce Full HDFS/BGL Benchmarks

```bash
python scripts/prepare_hdfs.py --raw_dir data/raw/HDFS --out_dir data/processed/HDFS
python scripts/prepare_bgl.py --raw_dir data/raw/BGL --out_dir data/processed/BGL

python scripts/run_full_benchmarks.py --dataset HDFS --config baselines.json
python scripts/run_full_benchmarks.py --dataset BGL --config baselines.json
python scripts/run_split_comparison.py --dataset HDFS --config baselines.json
python scripts/run_split_comparison.py --dataset BGL --config baselines.json

python scripts/make_full_tables.py
python scripts/make_full_dataset_summary.py
python scripts/make_stage1b_plus_validation.py
python scripts/audit_results.py
```

Key saved outputs:

```text
results/metrics/hdfs_full_benchmarks.json
results/metrics/bgl_full_benchmarks.json
results/tables/experiment_matrix_full.csv
results/tables/split_robustness_full.csv
results/tables/parser_sensitivity_full.csv
results/tables/class_imbalance_metrics.csv
```

## Reproduce RQ-Driven Analyses

```bash
python scripts/run_rq_experiments.py
```

Key RQ outputs:

```text
results/tables/bgl_temporal_drift_analysis.csv
results/tables/error_case_stratification.csv
results/tables/template_novelty_effect.csv
results/tables/triage_policy_budget_analysis.csv
results/tables/privacy_compression_tradeoff.csv
```

Generated manuscript figures are stored under:

```text
paper/manuscript/figures/
```

## Triage Package Validation

The triage stage is an engineering validation of evidence packaging, privacy masking, prompt compression, and schema checking. It is not a real LLM-quality evaluation.

```bash
python scripts/select_triage_windows.py --baseline_config baselines.json --triage_config triage.json
python scripts/build_triage_packages.py --triage_config triage.json
python scripts/run_stage2d_full_triage.py --mode mock
python scripts/validate_real_llm_pilot.py --prompts results/triage/prompt_packages_compact_full.jsonl --expected_count 38
```

Result-type tags are intentionally explicit:

- `full_public_benchmark_result`: real full HDFS/BGL benchmark result.
- `mock_debug_not_paper_result`: deterministic mock/package artifact only.
- `real_llm_pilot_result`: reserved for future real LLM outputs; not available in this manuscript.

## RQ6 Real LLM Semantic Triage Scaffold

The manuscript now includes an RQ6 protocol for real LLM semantic triage, but the checked-in run is pending because no model endpoint is configured by default. The prepared files are:

```text
prompts/triage_prompt_template.txt
results/llm_triage_cases.jsonl
results/llm_triage_outputs.jsonl
results/llm_triage_annotations.csv
results/llm_triage_summary.csv
scripts/run_llm_triage.py
scripts/evaluate_llm_triage.py
```

Prepare the 38-case masked compact evaluation set without calling a model:

```bash
python scripts/run_llm_triage.py --prepare_only
python scripts/evaluate_llm_triage.py
```

Run with an OpenAI-compatible endpoint:

```bash
set OPENAI_API_KEY=your_key
set OPENAI_MODEL=your_model
python scripts/run_llm_triage.py --provider openai --allow_overwrite
python scripts/evaluate_llm_triage.py
```

Run with a local Ollama model:

```bash
set OLLAMA_MODEL=your_local_model
python scripts/run_llm_triage.py --provider ollama --allow_overwrite
python scripts/evaluate_llm_triage.py
```

The evaluator automatically checks JSON validity, citation-ID validity, uncertainty language, and output leakage. Grounding correctness, unsupported claims, and triage usefulness are left in `results/llm_triage_annotations.csv` for human/expert annotation.

## Compile the Manuscript

From `paper/manuscript/`:

```bash
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

The current manuscript references generated PDF figures in `paper/manuscript/figures/` and LaTeX tables in `paper/manuscript/tables/`.

## Citation and License Notes

Please cite the original datasets when using HDFS/BGL:

- Wei Xu et al., SOSP 2009, for HDFS.
- Adam J. Oliner and Jon Stearley, DSN 2007, for BGL.
- Jieming Zhu et al., ISSRE 2023, for LogHub.

This repository does not grant redistribution rights for third-party datasets. Download raw datasets from their official sources and follow their licenses/citation requirements.
