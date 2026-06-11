# Compile Notes

## Compile Status

Status: success.

Compiler used:

```text
D:\latex\texlive\2023\bin\windows\latexmk.EXE
```

Command:

```bash
python "C:\Users\lidun\.codex\plugins\cache\openai-bundled\latex\0.2.2\scripts\compile_latex.py" "C:\Users\lidun\Desktop\玛丽居里 -- 2026\llm-iiot-log-anomaly-triage\paper\manuscript\main.tex" --json
```

Generated PDF:

```text
paper/manuscript/main.pdf
```

## Manuscript Structure

The visible manuscript is organized as:

1. Introduction
2. Related Work
3. Proposed Framework
4. Experimental Evaluation
5. Conclusion

Internal planning markers are not present in the visible LaTeX manuscript. Unresolved drafting notes are kept outside the public artifact release.

## Figures

New vector figures under `paper/manuscript/figures/`:

- `fig1_framework.pdf`
- `fig1_framework.svg`
- `fig2_experimental_pipeline.pdf`
- `fig2_experimental_pipeline.svg`

Additional paper figures under `paper/figures/`:

- `fig_bgl_temporal_drop.pdf`
- `fig_prompt_ablation.pdf`

Existing manuscript figures still used:

- `figure_3_full_baseline_f1_heatmap.pdf`
- `figure_5_bgl_parser_v1_v2.pdf`
- `figure_7_privacy_masking.pdf`
- `figure_8_edge_cloud_call_ratio.pdf`

## Tables

Paper-ready LaTeX tables under `paper/tables/`:

- `table_full_baseline_matrix.tex`
- `table_split_robustness.tex`
- `table_parser_sensitivity.tex`
- `table_ablation_features_models.tex`
- `table_triage_budget.tex`
- `table_prompt_privacy_ablation.tex`
- `table_edge_cloud_efficiency.tex`

Each generated table includes a source comment pointing to the CSV/JSONL artifact used to derive its values. All visible tables in `main.tex` are LaTeX tabulars or `\input{...}` LaTeX table files, not screenshots.

## Compile Warnings

No fatal LaTeX errors were reported. The log contains non-blocking layout warnings:

- `Underfull \hbox` warnings from narrow IEEE two-column line breaking.
- One small nonfatal overfull `\hbox` warning in `table_ablation_features_models.tex`.
- `Unused global option(s): [lettersize]`, inherited from the Hyper-IIoT template.

No undefined citations were detected.

## Experiment Inclusion Notes

- Full baseline comparison now includes precision, recall, F1, ROC-AUC, PR-AUC, and inference latency for all HDFS/BGL feature/model rows.
- Random versus chronological robustness matrix now includes per-row F1 drop.
- Parser v1/v2 comparison was added from existing full BGL parser-check artifacts.
- Triage budget sensitivity was added for 10, 20, and 38 selected windows.
- Prompt/privacy ablation and edge-cloud efficiency tables/figures were added from existing Stage 2D mock packaging artifacts.
- Prompt compression, privacy masking, and edge-cloud efficiency remain mock dry-run engineering results only.
- BGL window-size sensitivity was not included because no existing full public HDFS/BGL result artifact supports it; 2k smoke-test artifacts were intentionally excluded.

## Remaining Critical Gaps

- Real LLM pilot outputs remain unavailable; no real LLM diagnostic performance, latency, cost, or operator-benefit claims are made.
- Verified privacy-aware log masking citations are still needed.
- Verified edge-cloud or IIoT anomaly detection citations are still needed.
- Funding, conflict-of-interest, author contribution, AI-use, and license/release decisions remain in `internal_todo_notes.md`.
