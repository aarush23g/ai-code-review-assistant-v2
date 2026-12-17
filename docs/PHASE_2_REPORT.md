# Phase 2 verification | 16 December 2026

**Complete locally, 30/30.** The original 33 tests and 31 new tests pass. Live provider and GitHub behavior remains unverified. No Phase 3 work was started. See [retry history](BLOCKERS.md) for the original stop and subsequent authorized resolution.

## AI audit

The previous reviewer directly called OpenAI-compatible chat completions twice through separate methods. The service built a summary and per-chunk prompts with same-file hints, then normalized outputs and attached patch evidence. Summary token counts omitted inline work. No route selection, output reservation, feedback or response cache was active.

The failed historical run contains 84 summary and 84 inline prompt argument errors. No cases were scoreable. The original calculator incorrectly classified those failures. [Evaluation diagnostics](EVALUATION_BASELINE_DIAGNOSTICS.md) documents reproduction, corrected status handling and artifact preservation. No real-world quality, latency, token or cost benchmark was generated.

## Implementation and verification

| Area | Implementation | Evidence |
|---|---|---|
| Provider contracts | app/ai/providers.py, config.py and the original LLMReviewer entry points | test_contract for four adapters, test_unconfigured_does_not_call, test_invalid_provider_metadata, original test_dry_run |
| Routing and failure | Configured eligibility, cost, latency, context preference, manual model and bounded fallback | test_routing, test_route_window_and_manual_fallback, test_timeout_and_fallback, test_failed_review |
| Prompts and context | Versioned templates, head-revision lexical candidates, declaration blocks, ranked support and input budgeting | test_retrieval, test_ignored_and_bounded_retrieval, test_budget, test_full_review_feedback, test_cache_usage |
| Quality | Strict structured parsing, source mapping, rejection reasons, similarity and confidence filtering | test_malformed, test_validation, test_summary_scope, test_full_review_feedback, test_line_zero_is_rejected |
| Feedback | FastAPI GET and POST with an opt-in token, persisted finding references and six categories | test_full_review_feedback reads the same history from a newly opened store |
| Accounting and cache | SQLite request records, reported counts, separate estimates, price metadata, process-local TTL and capacity | test_cache_usage, test_unknown_usage, test_pipeline_cache, test_prompt_cache_boundaries and test_failed_review |
| Evaluator | Safe error codes, stage and case status, valid-only scoring, legacy display check and optional pricing | test_evaluation, test_historical_failures, test_legacy_display, test_eval_failed_response_retains_usage, test_priced_evaluation |

The signed local workflow exercised real FastAPI, service orchestration, prompt building, structured validation, preview writing and SQLite with mocked GitHub and provider requests. A fixture reported 15 tokens per call. The test verified a 30-token aggregate and a calculation using fixture prices. The repeated cache fixture issued zero additional model requests. These numbers validate arithmetic and control flow only.

## Gate

PowerShell commands use the project interpreter. No packages were reinstalled or added.

```powershell
$p = '.\.venv-review\Scripts\python.exe'
& $p -m pytest -q
& $p -m pytest -q tests/test_diff.py tests/test_regression.py tests/test_workflow.py tests/test_github.py
& $p -m pytest -q tests/test_ai.py tests/test_ai_integration.py
& $p -m compileall -q app tests evaluation dashboard
& $p -m ruff check app tests dashboard evaluation
& $p -m mypy app tests dashboard evaluation --no-pretty
.\format.cmd --check
uv pip check --python .venv-review\Scripts\python.exe
& $p -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- The exact desktop pytest command returned 64 passed, 0 failed, 0 skipped, exit 0. The sandbox run with the separate cache also passed. Split runs passed 33 existing and 31 Phase 2 cases. One Starlette/AnyIO deprecation warning remains.
- Black 24.8.0 passed on 56 app/test files and six evaluation/dashboard files. The helper passed on all 62. Ruff passed explicitly on all source directories. A broader root scan reported an access warning while traversing the workspace. Mypy passed on 62 files. Compilation passed. uv verified 158 compatible installed packages.
- Uvicorn started on an ephemeral loopback port, returned 200 for /, /health and /openapi.json, returned 401 for unsigned POST /webhooks/github and stopped cleanly. Streamlit AppTest returned zero exceptions.
- Git status remains unavailable because the export lacks .git. Git no-index compared the pre-Phase 2 snapshot to the current source. No deletions, no likely credential patterns in additions and byte-identical evaluation datasets and results. No commit, push, external review, training or deployment.

## Changed files

19 new files include app/ai/{__init__,budget,cache,config,metrics,providers,retrieval,validation}.py, app/api/routes/feedback.py, tests/{test_ai,test_ai_integration}.py, format.cmd and docs/{AI_ARCHITECTURE,AI_COST_TRACKING,CONTEXT_RETRIEVAL,EVALUATION_BASELINE_DIAGNOSTICS,LLM_PROVIDER_GUIDE,PHASE_2_REPORT,PROMPT_MANAGEMENT}.md.

18 modified files include AGENTS.md, README.md, app/{main,api/routes/webhook,core/config,review/llm_reviewer,review/prompt_builder,schemas/review,services/review_service,storage/metrics_store}.py, dashboard/dashboard_app.py, evaluation/{evaluate,metrics,visualize}.py, tests/conftest.py and docs/{ARCHITECTURE,BLOCKERS,DECISIONS}.md.

## Limitations and handover

Configure only approved [provider routes](LLM_PROVIDER_GUIDE.md) for real source. Pinned-revision retrieval is lexical, token bounds are heuristic, confidence is uncalibrated, and line evidence does not establish semantic accuracy. The local feedback token is shared. No durable job infrastructure, distributed cache or external live validation is implied. Dry run prevents GitHub publication but real configured providers may charge for inference. Phase 3 requires a separate user instruction.
