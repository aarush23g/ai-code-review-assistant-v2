# First NVIDIA GitHub review investigation

## Evidence and limits

The local preview for aarush23g/ai-review-demo PR #1, head `247b436612c4bd9f84ae89a3bc63b7e2a148780f`, was inspected read-only. File `review_previews/40df0c31c2a205f0915c711f.json` had SHA-256 `ce5a9c0f1e8efef80a41b9b1d1d8621b15700e02d647b6bea35bd8825d4a9c0e`. One matching local SQLite ai_runs row contained identical telemetry. No payload, candidate text or source excerpts are reproduced here.

The dry run completed under quality-2.0. The NIM summary and inline requests both finished with stop, thinking disabled and zero reported reasoning tokens. The two calls used 2,684 input and 807 completion tokens, totaling 3,491. There were no failed calls. The summary listed two issues and four suggested tests. The preview contained zero inline comments.

**Verdict for candidates 1, 2 and 3 individually: indeterminate.** All three codes were evidence_mismatch. The inline request recorded no schema rejections. Under the inspected implementation each reached an added RIGHT line in the selected chunk and failed the nonblank source or supplied evidence comparison. A request outside the allowed coordinates would have produced outside_changed_lines. Confidence, severity and duplicate checks occur later. Neither the preview nor persisted telemetry retained these rejected candidates, their coordinates, or the original diff. We cannot recover the exact differences or confirm any one rejection was legitimate. Indentation alone is unlikely because both strings were already trimmed. A wrong number that still pointed at another addition, a diff marker, a blank target, changed spacing within a line, or inaccurate quoting could explain the result. The fixtures below are independent examples.

## Trace and corrections

1. The GitHub client fetches PR metadata and patches. The file filter excludes truncated, malformed and out-of-scope files. Hunk headers establish RIGHT file coordinates. Context advances both sides, removal only the old side and addition only the new side. Blank additions consume a number. Chunking slices the original row map before prompting, without resetting coordinates.
2. An end-of-file marker with a trailing carriage return previously failed exact recognition and could invalidate an entire CRLF patch. The mapper now strips the transport carriage return. The evidence index removes the single diff marker and terminal carriage return, preserving source indentation and operators. This filter defect does not establish the cause of this PR's three rejections.
3. The reviewer fits the selected prompt to the route and calls the adapter. Structured schema failures remain in each request's rejected list or error code. The service checks file and chunk membership, nonblank target, evidence, thresholds, duplicate similarity at the same location and the comment limit. Legacy omitted evidence still uses the exact mapped line. Supplied text must match after trimming outer whitespace. No fuzzy acceptance, fence removal, operator replacement or relocation occurs.
4. The original ai.rejections list remains. The preview and database also carry ai.rejection_details for service-stage rejections. Each entry has opaque review-scoped chunk and candidate identifiers, category, stage, requested_line, resolved_line, target_added, target_blank, in_chunk, evidence_match and matching_locations. Counts cover nonblank added rows in the file. A unique match elsewhere is a diagnostic hint only. Multiple alternatives leave the resolution unset unless the requested coordinate itself matches. These diagnostics contain no candidate text, paths, prompts or payloads. Accepted comments still include source evidence, so keep previews private.
5. The service builds comments from accepted findings. With publishing off the webhook writes a preview and persists aggregate telemetry. Benchmark JSON and cases.csv also expose service diagnostics. No migration or extra model call was introduced.

## Business consistency

The owner-supplied rules support both summary defects. Losing equality at the discount threshold makes the previously eligible customer pay more at 1000. The reduction explanation reversed that effect. Expected shipping charges are 50 at 499, 0 at 500 and 0 at 501. The test suggesting a fee at 501 was incorrect. The review also mixed Rs. and dollar notation.

The earlier rubric requested edge cases without explicitly checking direction and neighboring outcomes. Default quality-2.1 asks for old versus new branch tracing, below/equal/above outcomes, agreement between tests and findings, original units and exact added-row evidence. No domain thresholds are embedded. Summary request consistency_warnings flag mixed currency markers and markers absent from the fitted input. The mixed marker check fired on the saved summary. These checks are advisory and cover common numeric currency prefixes. The original prompt was unavailable to assess absence from input. Neither the checks nor the fixtures prove business correctness. Set AI_PROMPT_VERSION=quality-2.0 or pass --prompt-version quality-2.0 to the benchmark to reproduce prior instructions. Version participates in cache identity, metadata and benchmark fingerprints.

## Pricing diagnosis and operator correction

The current private file and effective first matching NIM route both omit price.tier. Both rates are zero. Price defaults to commercial when the tier is omitted. The endpoint matches the approved endpoint. This legacy configuration explains the persisted label. Historical process settings cannot be reconstructed beyond the recorded metadata. No evidence of price loss in serialization was found.

Runtime selection considers route filters, model, availability, context and configured limits. The reviewer prices reported usage and attaches the selected price to each event. Preview and SQLite agree. The benchmark uses the first exact provider/model pair and reconstructs a restricted route. It requires genuine inference authorization and a sufficient budget. Zero commercial rates alone cannot qualify for the zero-budget exception. The webhook does not use the benchmark CLI authorization gate. Zero calculated expenditure cannot verify an invoice or remaining account quota.

Only after confirming free prototype access without billable overages, replace the matching route with this entry. Keep one matching route and preserve any other necessary settings and credentials. No private file was edited here.

```dotenv
NIM_BASE_URL=https://integrate.api.nvidia.com/v1
AI_ROUTES=[{"provider":"nim","model":"nvidia/nemotron-3.5-lightning-30b-a3b","context":32768,"min_bytes":0,"enable_thinking":false,"price":{"tier":"nvidia_build_free","currency":"USD","input_per_million":0,"output_per_million":0,"source":"NVIDIA Build prototype - account holder confirmed"}}]
AI_PROMPT_VERSION=quality-2.1
PUBLISH_REVIEWS=false
REVIEW_OUTPUT_DIR=review_previews
```

## Owner-only live verification

1. Confirm authorization for the repository, transmission and quota. Keep the existing GitHub App and webhook secrets unchanged. Ensure only the intended route is eligible, AI_FALLBACK=false and AI_CACHE_ENTRIES=0 for a fresh measurement. Keep publishing disabled. Use the existing private local development setup. Restart the receiving API and any configured worker after changing settings. Check that shell overrides do not shadow the file.
2. From the project root, for the local development API use the existing tunnel's port (8000 below). Run the health checks in another terminal.

```powershell
$p = ".\.venv-review\Scripts\python.exe"
& $p -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

3. **Use a fresh PR event and new head SHA.** Restarting the API will not reprocess an old review. With the existing tunnel forwarding to the API and the signed webhook targeting /webhooks/github, make a small controlled change on the demo PR branch to trigger synchronize, or open a new demo PR. Reopening or redelivering the same head risks overwriting the original because preview identity uses repository, PR number and head SHA. Durable processing can also coalesce identical deliveries. Avoid replaying the original event.
4. Check the 202 acknowledgment, then inspect only the new preview locally. Verify the new SHA, dry_run, result status, request versions, called flags, finish reasons, thinking, tier, usage and warnings. Compare every accepted line against the new RIGHT diff and inspect rejection_details for any rejection. Check all three shipping outcomes, discount direction and consistent terminology manually. Do not assume the same request count if the chunk count changes. Do not publish or upload previews.

## Local gate and file record

| Check | Before | After |
|---|---|---|
| Offline pytest | 116 passed | 122 passed |
| Disposable PostgreSQL and Redis suite | 122 passed | 128 passed |
| Black via format.cmd and mypy | 90 files passed | 92 files passed |
| Ruff and uv pip check | Passed, 160 compatible packages | Passed, 160 compatible packages |
| Loopback Uvicorn startup, root, health, ready, OpenAPI, shutdown | Passed | Passed |

No failing baseline checks. Both full suites reported 16 warnings at each gate. The focused run passed 38 tests after one fixture correction documented in BLOCKERS.md. test_hunks_and_evidence covers two functions, multiple hunks and chunks, identical statements, markers, whitespace, fabricated and ambiguous quotes and out-of-chunk requests. test_diagnostic_preview uses a mocked provider and GitHub fixture to exercise the signed webhook, one accepted inline comment, rejected candidates, deduplication and matching preview and SQL telemetry under both tiers. test_prompt_versions_and_boundaries verifies instructions and preservation of the example comparisons. It makes no model accuracy claim. The original SHA-256 was rechecked after verification. No external model calls, publication or Git operations changing history were performed.

Created app/review/evidence.py, tests/test_review_diagnostics.py and this report. Modified app/ai/validation.py, app/api/routes/webhook.py, app/core/config.py, app/review/{line_mapper,llm_reviewer,prompt_builder}.py, app/services/review_service.py, evaluation/benchmark/{__main__,pipeline,report}.py, tests/test_ai_integration.py, docs/{PROMPT_MANAGEMENT,DECISIONS,BLOCKERS}.md and AGENTS.md. Pre-existing zero-budget edits and ignore-file changes were retained. No historical evaluation artifact was edited. Phase 4 remains at 23/38.
