# Historical evaluation diagnostics

## Evidence

The archived run run_20260504_121707.json identifies deepseek-ai/deepseek-v4-flash. It has 59 positive-label and 25 negative-label cases. All 84 summary records and all 84 inline records contain errors. No provider token counts are recorded.

| Stage | Identical error in all 84 records | Current keyword |
|---|---|---|
| Summary | build_pr_summary_review_prompt() got an unexpected keyword argument 'review_chunks' | pr_context |
| Inline | build_inline_findings_prompt() got an unexpected keyword argument 'chunk' | review_chunk |

The errors are Python argument-binding failures during prompt construction, before these calls could request inference or parse a response. The prior evaluator revision is unavailable in this source export. The saved errors establish a caller and builder signature mismatch. They do not establish why versions diverged, whether credentials were valid, whether the model was available or whether the provider API would have accepted a request.

The present runner already uses the correct names. The old metrics calculator treated both errors as empty predictions, giving 59 false negatives and 25 true negatives. Those counts are invalid. The corrected calculation reports 84 failed, zero scored, zero classified and unavailable quality scores. A recorded token sum of zero means no usage was captured. It is not a price or performance measurement.

## Reproduction without inference

From the root in PowerShell run the following in the project environment.

```powershell
.\.venv-review\Scripts\python.exe -m pytest -q tests/test_ai_integration.py -k "historical or evaluation or eval_failed or legacy_display"
```

test_historical_failures checks every historical error and reproduces both incompatible calls with harmless empty values. test_evaluation drives the real evaluator and prompt builders with one arithmetic fixture and mocked completions. It checks the temporary JSON export, structured finding, usage, completion state and exclusion of a failed case. test_eval_failed_response_retains_usage verifies that invalid responses with provider usage remain failures while retaining reported counts. test_legacy_display checks that the stored metrics are reinterpreted in memory. No historical files are rewritten.

## Corrections and limits

The evaluator records per-stage and case status, safe failure codes, provider, model, prompt version and concurrent elapsed time. Model overrides use a settings copy. Both stages must succeed to score a case. Metrics preserve total dataset size and separate failed and scored counts. Token totals include available usage from failed requests. Cost is unavailable without explicit rates and counts. Dashboard and chart readers check legacy metrics against sibling run records and exclude wholly failed runs.

Live evaluation needs explicit authorization, a configured model route and appropriate credentials or an approved local server. Never run bulk inference to reproduce this failure. The original labels, simulated artifacts, sampling, detection rule, independent validation, comparison methodology and measured model quality remain Phase 4 work.
