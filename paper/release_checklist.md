# Open-Release Checklist

## Include

- [x] Code under `src/` and `scripts/`
- [x] Configuration files under `configs/`
- [x] README commands for data preparation, baselines, triage mock runs, and optional real LLM runs
- [x] Generated paper tables under `paper/tables/`
- [x] Generated paper figures under `paper/figures/`
- [x] Draft paper sections under `paper/draft_sections/`
- [x] Citation and license notes in README/config documentation
- [x] Raw data download and placement instructions

## Review Before Public Release

- [ ] Confirm LogHub/Zenodo HDFS and BGL citation and license requirements
- [ ] Confirm whether processed data can be redistributed, or publish scripts only
- [ ] Do not re-host raw HDFS/BGL/ToN-IoT files without license review
- [ ] Mark `mock_debug_not_paper_result` outputs as engineering dry-run artifacts
- [ ] Do not report `real_llm_pilot_result` until real API/local-model outputs exist
- [ ] Re-run `python scripts/audit_results.py` before any release archive

## Raw Data Instructions

Place public full LogHub files manually if downloader access fails:

- `data/raw/HDFS/HDFS.log`
- `data/raw/HDFS/anomaly_label.csv`
- `data/raw/BGL/BGL.log`

For ToN-IoT, use only official/public processed or Train_Test CSV files from UNSW ToN-IoT and place them under `data/raw/ToN_IoT/`.
