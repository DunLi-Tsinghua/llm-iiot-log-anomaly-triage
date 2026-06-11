# Limitations

Real LLM outputs are not available in the current artifacts, so no claim is made about LLM diagnostic quality, real latency, cost, or downstream operational benefit. The mock triage run is useful only as an engineering sanity check for schema, masking, grounding, and prompt compression.

BGL parser stability remains a key limitation. The regex parser produces a large number of templates and many singleton templates, and chronological BGL performance is substantially lower than random-split performance. These issues should be addressed before making strong paper-facing claims about generalization. Raw third-party datasets should not be re-hosted without license review; public release should provide code, scripts, configs, citation notes, and reproducible processing instructions.
