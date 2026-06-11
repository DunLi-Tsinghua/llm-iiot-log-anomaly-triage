# Experimental Setup

All full benchmark metrics are generated from real public HDFS and BGL LogHub/Zenodo files and are tagged `full_public_benchmark_result`. The Stage 1 baselines include Logistic Regression, Random Forest, Linear SVM, and Isolation Forest over event-count, template TF-IDF, and event n-gram features. Random and chronological split validation is reported separately.

Stage 2D uses the saved edge-detector outputs to select 38 suspicious windows: true positives, false positives, false negatives, and high-score uncertain cases. The compact prompt pipeline is evaluated in mock mode only. It reports JSON parse rate, evidence coverage, grounding checks, privacy replacement rate, token estimates, and edge-cloud call/token/latency savings. No real LLM evaluation is reported.
