# NVIDIA structured output investigation

## Historical evidence

Both local previews concern aarush23g/ai-review-demo PR #1. Each had one corresponding ai_runs row. SQLite was opened with mode=ro. Its decoded telemetry equaled the preview before and after maintenance. Both files remained ignored by Git. SHA-256 values below remained identical.

| Review | Head | Preview file stem | SHA-256 |
|---|---|---|---|
| Completed | 247b436612c4bd9f84ae89a3bc63b7e2a148780f | 40df0c31c2a205f0915c711f | ce5a9c0f1e8efef80a41b9b1d1d8621b15700e02d647b6bea35bd8825d4a9c0e |
| Failed | a5b44e818de102cd7b2edaee9b566fd69a449bd5 | a61d78e7f597fed0c0456bc2 | 6e3dbc14439f857d3267fbc7bd5dd223868cc98b286dd20ce3fe8632fa8e9141 |

The quality-2.0 review completed two NIM calls totaling 3,491 tokens under zero commercial rates. Three inline evidence mismatches are analyzed [separately](LIVE_REVIEW_DIAGNOSTICS.md). The quality-2.1 review used nvidia/nemotron-3.5-lightning-30b-a3b with thinking disabled. Its sole summary request ended with stop after 5,030.859 ms. It used 1,519 input and 550 completion tokens, 2,069 total including zero reported reasoning tokens. The configured nvidia_build_free cost was USD 0. One failed request, null review, no inline call.

**The exact historical defect cannot be reconstructed.** No failed response body was found in the available project previews, database telemetry or local diagnostics. The cache stores validated results only. Finish reason stop indicates no reported output-limit termination. It cannot prove JSON or schema validity. The previous app/ai/validation.py parse function caught JSON ValueError, Pydantic ValidationError (a ValueError), TypeError and RecursionError together and emitted invalid_json_or_schema. Non-object roots, empty output and most semantic errors already had other codes. Invalid escaping, an unexpected wrapper, missing fields or a type mismatch are hypotheses. No original response has been synthesized.

## Changes and validation path

1. The reviewer selects the configured version. Both old prompts used the same descriptive shape, including quoted placeholders for numeric confidence and line. Version 2.1 added boundary, terminology and evidence instructions. No direct contradictory JSON instruction was found. The extra detail could have encouraged tests expressed as objects, but neither that nor causation by the version change is established.
2. The default quality-2.2 retains those consistency instructions and replaces output_schema with a compact Pydantic-derived schema at request rendering. The same version flows through cache keys, event metadata and benchmark plans. Existing version pins continue to select their original instructions. The rendered schema is included in the input budget and can reduce available context. Templates, review inputs and raw validation errors are excluded from the new diagnostics.
3. The configured route selects the adapter. NIM uses chat completions with response_format.type=json_object on both calls and the configured chat template option. The installed SDK was exercised against a mocked HTTP transport. [NVIDIA NIM structured generation](https://docs.nvidia.com/nim/large-language-models/1.15.0/structured-generation.html) describes schema constraints generally. The [hosted model reference](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/apireference) did not establish support for a strict JSON Schema parameter on this deployment. No new SDK parameter, provider probe or recovery request was introduced.
4. Chat extracts the first choice message content, finish reason and reported counts. The reviewer records usage and cost before validation, and duration even on failure. Empty choices, length termination, incomplete output, non-string content and blank messages are classified before decoding. The decoder permits surrounding JSON whitespace, one leading BOM and one entire bare or JSON-labelled fenced document. It never searches prose for a JSON substring, closes brackets, merges objects or supplies missing properties. It rejects duplicate keys and nonstandard numeric constants.
5. Strict summary validation requires nonblank summary text, top_issues, risky_files and suggested_tests. The last two are arrays of strings. Each issue requires title, explanation, severity and numeric confidence. Filename may be omitted or null. Other nulls and type coercion fail. Severity must be low, medium or high. Confidence is inclusive from zero to one. Referenced files must be in scope. Previously unbounded provider strings and arrays now have generous safety ceilings of 32,768 characters and 1,024 entries per list. Oversize values are rejected without clipping. Compatible extra properties are counted, ignored and excluded from the validated model. Unknown keys and values are never copied to diagnostics.
6. A successful summary permits inline generation. The findings array may be empty. Individual findings pass strict typing, positive line, category, confidence, severity, scope and actionable suggestion checks. The new prompt requests exact evidence. Existing legacy omission behavior is preserved. Actual line, chunk and evidence validation remains in the service with its separate rejection_details. Mixed batches retain valid items with explicit rejection metadata. A nonempty batch entirely rejected by structured validation now fails instead of appearing to be a clean prediction.
7. The webhook marks failed_stage, findings_available=false and inline_skipped_reason=summary_failed when appropriate. Stable public reasons remain available to existing clients. Preview and SQL telemetry share the same JSON. Benchmark scoring selects successful predictions only. Invalid outputs remain failed rows, and their reported usage and cost remain measurable. The intentional raw ablation still skips inline semantics but shares strict document decoding.

## Reading diagnostics

Inspect result.ai.requests for provider, model, prompt_version, kind, finish_reason, usage, cost, duration_ms and error. The nested validation object includes response_chars, normalization and json_parsed. When a validation fails it adds stage, category, a schema-only field_path and error_count. Pydantic failures include the first sanitized path and total violations. Semantic checks stop at the first violation per item. Decoder positions are zero-based offsets within normalized text with one-based line and column where available. Duplicate-key and constant hooks supply no position. No raw Pydantic input, private reasoning or response snippet is recorded.

| Stage | Representative outcomes |
|---|---|
| Provider | provider_connection, provider_authentication, timeout, unsupported_response_format, provider_bad_request, provider_failure |
| Completion | empty_choices, empty_response, incomplete_response, output_token_limit, unsupported_response_format |
| JSON | malformed_json, truncated_json, trailing_content, duplicate_key, invalid_constant |
| Schema | unexpected_root_type, missing_required_field, invalid_field_type, field_length_exceeded, item_limit_exceeded, schema_validation_failed |
| Semantic | invalid_enum_value, invalid_confidence_range, empty_summary, empty_description, unknown_file, invalid_line, not_actionable |
| Service evidence | outside_changed_lines, evidence_mismatch and match classifications in rejection_details |

The compatibility reason invalid_json_or_schema now originates in app/ai/structured.py decode_object for syntax failures and app/ai/validation.py parse for strict summary schema errors. The diagnostic category distinguishes them. Truncation describes a parser symptom, not a claim about the provider. Provider errors before any response have no measurable content or finish reason. There is no automated correction attempt. A second inference could exceed approved request, token, quota, time or cost limits. Existing bounded route fallback policy is unchanged.

## Next genuine check, reserved for the owner

The effective configuration already selects a free Build route but explicitly pins quality-2.1. Diagnostics apply to that version too. To test the revised instructions after approving the transmission and confirming free account eligibility, use a new PowerShell session in the project root. The following overrides affect only this session and its child processes. Leave keys, repository permissions and webhook settings intact.

```powershell
$p = ".\.venv-review\Scripts\python.exe"
$env:AI_PROMPT_VERSION = "quality-2.2"
$env:PUBLISH_REVIEWS = "false"
$env:AI_FALLBACK = "false"
$env:AI_CACHE_ENTRIES = "0"
$env:REVIEW_OUTPUT_DIR = "review_previews"
& $p -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use the existing local tunnel port if different. Restart any durable worker with the same overrides. In another terminal check /health and /ready. Confirm the intended NIM route, thinking disabled, authorized repository and free prototype declaration. The GitHub event path does not use the benchmark CLI budget gate. It can consume quota. Do not replay either historical head. Trigger one fresh synchronize event with a new head SHA or open a new controlled PR. Same-head previews share a filename and could overwrite historical evidence. After the 202 acknowledgment inspect only the new preview locally. Verify version, normalization, reported usage, pricing, summary outcome and inline status. On failure inspect the sanitized fields above before considering another request. On success manually verify issue accuracy, boundaries and evidence. No live success or model improvement is claimed.

## Local verification and file inventory

| Check | Baseline | Updated |
|---|---|---|
| Offline pytest | 122 passed | 154 passed |
| Disposable PostgreSQL and Redis | 128 passed | 160 passed |
| Black via format.cmd and mypy | 92 files passed | 94 files passed |
| Ruff and dependency validation | Passed, 160 compatible packages | Passed, 160 compatible packages |
| Isolated Uvicorn startup and shutdown, root, health, readiness, OpenAPI | Passed | Passed |

The full suites each reported 16 warnings. The focused run covering test_structured_output, test_ai_integration and test_nim passed 52 cases. The existing offline webhook, evidence, provider, benchmark, pricing, cache and regression suites ran in the full gate. Test doubles exercise serialization and accounting only. The synthetic failed-summary fixture confirmed a single call, no inline request, null review, retained cost and tokens, identical persisted diagnostics and no fixture input in logs or telemetry. The two historical files and telemetry remained local. The retry record is in BLOCKERS.md.

Created app/ai/structured.py, tests/test_structured_output.py and this report. Updated app/ai/providers.py, app/ai/validation.py, app/api/routes/webhook.py, app/core/config.py, app/review/llm_reviewer.py, app/review/prompt_builder.py, app/schemas/review.py, evaluation/benchmark/__main__.py, evaluation/benchmark/pipeline.py, tests/test_ai_integration.py, tests/test_nim.py, docs/PROMPT_MANAGEMENT.md, docs/DECISIONS.md, docs/BLOCKERS.md and AGENTS.md. Earlier maintenance changes and unrelated local edits were preserved.
