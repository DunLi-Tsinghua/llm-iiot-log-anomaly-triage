# Method Overview

We implement a two-stage edge-cloud workflow for public industrial log anomaly analysis. Stage 1 is an edge-side detector that parses logs into templates, constructs HDFS block sessions or BGL time windows, and evaluates lightweight baselines. Stage 2 is a post-detection semantic triage layer: only suspicious windows selected by the edge detector are packaged, privacy-masked, compressed, and converted into structured diagnostic JSON.

The LLM triage layer is not used to train or score the anomaly detector. It is downstream of edge detection and is intended to support operator interpretation, evidence grounding, and response suggestions. In the current artifacts, Stage 2D triage is a deterministic mock run tagged `mock_debug_not_paper_result`; real LLM outputs tagged `real_llm_pilot_result` are currently unavailable.
