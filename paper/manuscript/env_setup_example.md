# Environment Setup Example

Do not put API keys in config files, command history shared with others, or manuscript artifacts. Use environment variables only.

## PowerShell

```powershell
$env:OPENAI_API_KEY="replace_with_real_key"
$env:OPENAI_MODEL="replace_with_model_name"
$env:OPENAI_BASE_URL="https://api.openai.com/v1"
```

Equivalent generic names:

```powershell
$env:LLM_API_KEY="replace_with_real_key"
$env:LLM_MODEL="replace_with_model_name"
$env:LLM_BASE_URL="https://api.openai.com/v1"
```

Optional cost-estimation variables:

```powershell
$env:LLM_INPUT_COST_PER_1M_TOKENS="replace_with_input_price"
$env:LLM_OUTPUT_COST_PER_1M_TOKENS="replace_with_output_price"
```

## Prompt Validation Without API Calls

```bash
python scripts/validate_real_llm_pilot.py --prompts results/triage/prompt_packages_compact.jsonl --expected_count 10
python scripts/validate_real_llm_pilot.py --prompts results/triage/prompt_packages_compact_full.jsonl --expected_count 38
```

## Real Runs

```bash
python scripts/run_stage2c_real_pilot.py
python scripts/run_stage2d_full_triage.py --mode real --real_only
```

The scripts report only whether credentials are configured, the model name, and the base URL. They do not print the API key.
