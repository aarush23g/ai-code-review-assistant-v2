# Inline contract and partial reviews

## Experiment 3

The local preview for aarush23g/ai-review-demo PR 1, head `ab3e1c6d68309954aa6d26755dcedfcc4fb3519b`, records NIM model `nvidia/nemotron-3.5-lightning-30b-a3b` under quality-2.2 with thinking disabled. Both requests ended with stop and parsed JSON. The validated summary used 2,181 tokens in 3,622.652 ms and ignored two unnamed extra properties. Inline used 1,921 tokens in 1,954.279 ms. The reported total was 4,102 tokens with one failed request and zero configured prototype expenditure.

Each of two candidate objects had two schema violations. Each first error was missing explanation. The old schema_issue helper reported only the first location per object while retaining the count. The other two violations, original property names, discarded summary text and exact raw output cannot be recovered from the inspected records. There is no evidence that any specific alias was returned. The controlled four-error fixture deliberately omits confidence as the second field. It is synthetic.

The service raised invalid_fields after rejecting both candidates. The webhook used one exception handler for both stages and replaced the already validated summary with a failed result and null review. This accounts for the missing summary. The changes below preserve a future summary under those conditions. No historical review was regenerated.

## Request and contract audit

Settings selects the prompt version. The service adds patch rows, RIGHT coordinates and scoped context to the user message. LLMReviewer renders the selected contract before context fitting. The configured adapter serializes chat completions with JSON object mode and explicit thinking control. The mocked HTTP transport test captured both 2.2 and 2.3 and checked the version-specific cache boundary. No external model was contacted.

Version 2.2 expanded a local schema with a nested $defs entry and a $ref to InlineReviewFinding. Its required array included all nine fields. Six were mandatory in the underlying Pydantic model. Category and suggested_improvement were checked separately. Omitted evidence could use the mapped source in legacy mode. The extra indirection and lack of a concrete example are plausible sources of confusion. Neither establishes why this model omitted explanation.

Version 2.3 is opt-in to preserve existing integrations. It keeps the 2.2 summary contract and uses ContractFinding for both the inline example and validation. The inline system message lists the exact keys and includes a validated synthetic example. There is no nested schema in the new inline payload. The only root property is a required findings array with at most 1,024 entries. An empty array means a successful review with no supported findings. All nine fields are required per item in 2.3. No nulls or additional properties are permitted. Text fields have a maximum of 32,768 characters where applicable.

| Canonical field | JSON type | 2.2 Pydantic | 2.3 | Example | Actual validation |
|---|---|---|---|---|---|
| category | string | optional | required | correctness | Configured subset of correctness, maintainability, performance, duplication, testing, readability, error_handling, conventions |
| evidence | string | optional | required | ?    return total / count? | Nonblank, exact added row after outer whitespace trimming, no relocation |
| suggested_improvement | string | optional | required | Handle zero count before division. | Nonblank, at least two words, rejects generic fix it and do better |
| severity | string | required | required | high | low, medium or high, then repository threshold |
| title | string | required | required | Zero denominator | Nonblank |
| explanation | string | required | required | An empty input gives count zero and division raises an error. | Nonblank, cause and impact requested |
| filename | string | required | required | stats.py | Must match the selected file |
| line | integer | required | required | 12 | Positive RIGHT file number in both patch and current chunk |
| confidence | number | required | required | 0.92 | Numeric 0 through 1 inclusive, then repository threshold |

```json
{"findings":[{"category":"correctness","evidence":"    return total / count","suggested_improvement":"Handle zero count before division.","severity":"high","title":"Zero denominator","explanation":"An empty input gives count zero and division raises an error.","filename":"stats.py","line":12,"confidence":0.92}]}
```

No alias translation was justified. The compact validator rejects description, suggestion, suggested_fix, file, path, line_number, code and priority, including conflicts. Numeric strings do not satisfy confidence. It never fills in evidence, a location, an explanation or a confidence score. The provider extracts the first message. The decoder retains the existing single-document normalization and strict parsing. The service verifies scope and evidence, then applies thresholds, deduplication and the comment limit before formatting RIGHT-side previews.

## Diagnostics and result states

Read result.ai.requests[].validation.rejected_items. Each returned error has a zero-based candidate_index, stage, category, schema-only field_path, expected_type, actual_type, per-candidate error_count, total_error_count and diagnostics_truncated. Missing properties have type missing. Unknown names become a question mark. The first 32 individual errors are retained per request. The aggregate count covers all reported errors even when the list is capped. Schema-invalid items do not enter semantic or source checks. Existing summary extra-field counts, request error codes and evidence diagnostics remain available. No candidate values, arbitrary property names or prompts are added to telemetry.

| Situation | Result | Publication and scoring |
|---|---|---|
| Valid summary and complete inline processing, including a valid empty array | completed | Existing authorization and scoring rules |
| Valid summary with inline timeout, provider failure, malformed JSON or invalid batch | partial | Local warning, no GitHub writes, no scoring |
| Compact mixed batch or invalid source anchor | partial | Only independently verified findings retained locally |
| Summary unavailable after generation failure | failed | No inline generation, no score |
| No reviewable scope | skipped | Existing skip behavior |

Legacy prompts retain their established out-of-scope coordinate filters. A fully rejected evidence-mismatch batch is partial. Ordinary severity, confidence, deduplication and comment-limit filters are policy decisions. The new contract treats any invalid anchor as incomplete. A failed chunk ends generation without a new attempt. Earlier verified chunks still pass normal final selection. Provider error counts distinguish failed calls from successful calls with filtered items. Reported tokens, latency and prices remain attached to each request. Missing usage remains unknown.

Partial reviews bypass both publishing methods, even with repository approval. Webhook cache writes are staged and discarded on incomplete reviews. The preview contains the retained summary, warning and safe comments when REVIEW_OUTPUT_DIR is configured. No source-bearing summary is added to SQL, logs or dashboards. Without a preview directory there is no durable copy of the summary text. Review history exposes status, reason and a warning through the existing authorization check. Webhook acknowledgment remains HTTP 202. SQLite and PostgreSQL use existing text statuses and JSON telemetry, requiring no migration. The worker treats partial as terminal and retention recognizes it. Existing failed-job policies are unchanged.

The operations dashboard warns on partial rows. Benchmark reports count partial separately from success, failure and skips. Only complete successful predictions enter quality scoring. Partial resource usage remains counted. Legacy snippet rows with a successful summary and failed inline attempt also receive partial and are excluded by the completed-only filter. Historical files are not rewritten.

## Owner-only verification

Current settings pin quality-2.2. Use a fresh PowerShell session in the repository root to try the compact contract after approving transmission and confirming prototype eligibility. Keep the existing model, credentials, endpoint, explicit free pricing and thinking disabled. No private file edit is needed.

```powershell
$p = ".\.venv-review\Scripts\python.exe"
$env:AI_PROMPT_VERSION = "quality-2.3"
$env:PUBLISH_REVIEWS = "false"
$env:AI_CACHE_ENTRIES = "0"
$env:AI_FALLBACK = "false"
$env:REVIEW_OUTPUT_DIR = "review_previews"
& $p -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use the existing tunnel port if different. Restart any durable worker with the same overrides. From another terminal check the two local endpoints.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Once authorized, trigger one synchronize event on a new demo PR head or open a new controlled PR. Replaying the same head can overwrite its preview. Confirm the new SHA and dry_run before inspection. Check the request version, thinking flag, price tier, token usage and validation details. For partial results check the preserved review, warning, failed_stage, failure_category, findings_available and publication_suppressed. Verify accepted evidence against the actual RIGHT diff. Stop and inspect any failure before another experiment. Webhook inference can consume quota and does not use the benchmark CLI authorization gate. These local tests cannot establish live accuracy.

## Verification and file record

| Local check | Before | After |
|---|---|---|
| Offline pytest | 154 passed | 179 passed |
| Disposable PostgreSQL and Redis | 160 passed | 186 passed |
| Black via format.cmd and mypy | 94 files passed | 95 files passed |
| Ruff and dependency compatibility | Passed, 160 packages | Passed, 160 packages |
| Uvicorn startup, root, health, readiness, OpenAPI, shutdown | Passed | Passed |

Each full run had 16 warnings. The final focused suite passed 41 cases with two warnings. It covered strict canonical output, complete and capped diagnostics, aliases, actual SDK serialization with a mocked transport, failed summary, valid empty review, mixed candidates, evidence, invalid JSON, timeouts, later chunk failure, terminal jobs, SQL storage, Streamlit display and score exclusion. The publication guard test injected a positive permission decision locally and verified neither publishing method was invoked. Existing GitHub and NIM tests used fixtures. No live inference, real publishing, changes to private settings or historical data occurred.

Each preview had one matching SQLite telemetry row via mode=ro, before and after. Verified SHA-256 values for the three local JSON previews follow.

| Preview stem | Unchanged SHA-256 |
|---|---|
| 40df0c31c2a205f0915c711f | ce5a9c0f1e8efef80a41b9b1d1d8621b15700e02d647b6bea35bd8825d4a9c0e |
| a61d78e7f597fed0c0456bc2 | 6e3dbc14439f857d3267fbc7bd5dd223868cc98b286dd20ce3fe8632fa8e9141 |
| cde99bf29fd29e3b4cb9728a | 646c09b369111c6593e77e7f4b9b1555e38a1efa87f0aa6ccb979cfbe661a961 |

Created tests/test_inline_contract.py and this report. Updated the following files for this maintenance task. Earlier uncommitted changes were preserved.

- app/ai/{structured,validation}.py, app/api/routes/{operations,webhook}.py, app/core/config.py, app/review/{llm_reviewer,prompt_builder}.py, app/schemas/review.py, app/services/review_service.py, app/storage/{maintenance,metrics_store}.py
- dashboard/{benchmarks,dashboard_app,operations}.py
- evaluation/benchmark/{__main__,pipeline,report,scoring}.py and evaluation/evaluate.py
- tests/{test_ai_integration,test_dashboard,test_jobs,test_storage}.py
- AGENTS.md and docs/{API_DOCUMENTATION,BLOCKERS,DECISIONS,EVALUATION_METHODOLOGY,PROMPT_MANAGEMENT}.md

No additional phase was opened. The owner retains control of the next live experiment.
