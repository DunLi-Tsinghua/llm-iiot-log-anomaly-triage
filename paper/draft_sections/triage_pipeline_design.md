# Triage Pipeline Design

The Stage 2D triage pipeline selects edge-suspicious windows, extracts original local evidence, creates masked evidence packages, and builds compact prompts. Masking covers timestamps, IP/port values, block IDs, BGL node IDs, paths, hex-like addresses, and numeric identifiers. The compact prompts reduce the average prompt estimate from 4506.34 to 1261.03 tokens per selected window.

The mock triage sanity run over 38 windows has JSON parse rate 1.0000, evidence coverage rate 0.4342, grounded required field rate 1.0000, and hallucination flag rate 0.0000. The privacy replacement rate is 7.2476 replacements per evidence line. The estimated edge-filtered LLM call ratio is 0.00006445, corresponding to an estimated total token saving of 99.9940% relative to sending every full benchmark window. These are engineering estimates based on mock outputs, not real LLM quality results.
