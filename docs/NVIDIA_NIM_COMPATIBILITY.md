# NVIDIA NIM compatibility

This maintenance correction applies to explicitly configured routes. The default behavior stays unchanged. No new phase or additional live validation was authorized.

## Owner's manual observations

Both requests used `nim`, `nvidia/nemotron-3.5-lightning-30b-a3b`, `https://integrate.api.nvidia.com/v1`, temperature 0.1 and an output cap of 1,500 tokens.

| Observation | Initial request | Retry with thinking disabled |
|---|---|---|
| Input / completion / total tokens | 169 / 1,500 / 1,669 | 169 / 99 / 268 |
| Reasoning tokens | Unknown | 0 |
| Latency | 12.8 s | 1.11 s |
| Finish reason | Uncaptured | stop |
| Content | Empty, partial, failed JSON validation | 369 characters, valid JSON |

The owner reported that the retry identified the business logic issue and suggested the correct improvement. Reasoning may have exhausted the first output allowance before visible JSON was produced. The exact cause is uncertain because the initial finish reason was unavailable. These two observations have no independent reproduction here and cannot establish general quality, speed or cost.

## Local configuration

Keep credentials in private settings. Merge the route into the existing JSON array, preserving any required routes and their order. Restart API and worker processes after changing cached settings. The example in `.env.example` leaves routing inactive by default.

```dotenv
NIM_API_KEY=replace_me
NIM_BASE_URL=https://integrate.api.nvidia.com/v1
AI_ROUTES=[{"provider":"nim","model":"nvidia/nemotron-3.5-lightning-30b-a3b","context":32768,"min_bytes":0,"enable_thinking":false}]
```

Verify the deployed model supports this template parameter. Omission or null sends no extra body. True explicitly requests thinking. False uses the owner's corrective SDK argument.

```python
extra_body={"chat_template_kwargs": {"enable_thinking": False}}
```

Route rejects unrelated providers with explicit settings, unknown keys and coerced booleans. The reviewer carries the selected option alongside the fitted prompt. The NIM adapter constructs only this nested argument. The SDK merges it into the JSON body. Authentication, JSON mode, timeout and bounded fallback are unchanged. No provider capability probing or automatic retry with different parameters occurs.

## Completion and accounting

| Signal | Result |
|---|---|
| No choices | `empty_choices` |
| length or max_tokens, even with empty output | `output_token_limit` |
| Other partial generation | `incomplete_response` |
| Blank completed message | `empty_response` |
| Malformed JSON in normal review | `invalid_json_or_schema` |
| Valid `{"findings":[]}` | Successful clean prediction |
| Chat SDK HTTP 400, including rejected options | `provider_bad_request` |

Events retain reported usage and price on validation failures. Estimated tokens remain separate. The adapter extracts numeric reasoning counts from completion details, ignoring private reasoning fields. Reported zero survives aggregation. Missing details stay unknown. Completion charges already include those tokens. Old metrics need no migration. Only successful validated responses without rejected fields are eligible for caching. Local and shared cache identities include explicit thinking settings, repository scope and cache epoch.

## Coordinates

The manual line 4 versus function-relative line 3 discrepancy cannot be resolved without a file coordinate system. The production prompt separates instructions from the diff and gives one-based RIGHT file coordinates in `changed_lines`. The mapper counts blank source rows and excludes deleted lines from RIGHT numbering. The service intersects file and chunk coordinates and checks supplied evidence at the given line. The regression keeps identical statements on lines 3 and 6, rejects a blank, a mismatched statement and an out-of-range line, and never relocates a finding.

## Account-confirmed NVIDIA Build prototype

Use this configuration only after verifying the account has free prototype access for this model, with no chargeable overage or automatic paid upgrade. The source string is a required account-holder declaration. The runner cannot inspect the account agreement, key type, remaining quota or an invoice. Never copy the declaration to a paid account. A genuine request can consume prototype quota.

```dotenv
NIM_BASE_URL=https://integrate.api.nvidia.com/v1
AI_ROUTES=[{"provider":"nim","model":"nvidia/nemotron-3.5-lightning-30b-a3b","context":32768,"min_bytes":0,"enable_thinking":false,"price":{"tier":"nvidia_build_free","currency":"USD","input_per_million":0,"output_per_million":0,"source":"NVIDIA Build prototype - account holder confirmed"}}]
```

Keep NIM_API_KEY private. Use a single matching route. Both rates must be numeric zero and the exact tier, source, model, provider, endpoint and USD currency must match. Redirects are disabled on the NIM client when a free route is configured. The benchmark validates the endpoint when planning and before inference. Unmarked zero rates remain commercial. Missing pricing never qualifies.

Preview a synthetic case with no transmission.

```powershell
$p = ".\.venv-review\Scripts\python.exe"
$runId = "nim-free-" + (Get-Date -Format yyyyMMddHHmmss)
$smoke = @("--mode","live","--provider","nim","--model","nvidia/nemotron-3.5-lightning-30b-a3b","--dataset","smoke","--limit","1","--max-cost","0","--run-id",$runId)
& $p -m evaluation.benchmark @smoke --dry-run
```

Check for `nvidia_build_free`, zero cost ceiling, two requests maximum, thinking disabled and no fallback. Only after separate manual approval of genuine inference, use the same shell and arguments.

```powershell
& $p -m evaluation.benchmark @smoke --authorize-inference
```

JSON, Markdown and CSV distinguish the pricing basis. A reported zero expenditure reflects declared account rates. It supplies no commercial price estimate. If usage is missing, recorded cost remains unknown.

## Future authorized commercial smoke test

Supply a private NIM key and add a `price` object to the matching route with verified numeric `input_per_million`, `output_per_million` and `currency` set to `USD`. The example above deliberately omits rates. A missing price blocks live execution. Use one matching route. Preview from the project root.

```powershell
$p = ".\.venv-review\Scripts\python.exe"
$runId = "nim-smoke-" + (Get-Date -Format yyyyMMddHHmmss)
$smoke = @("--mode","live","--dataset","smoke","--limit","1","--provider","nim","--model","nvidia/nemotron-3.5-lightning-30b-a3b","--run-id",$runId)
& $p -m evaluation.benchmark @smoke --dry-run
```

Confirm the endpoint privately, the model, false setting, synthetic case, request ceiling and cost ceiling. The checked plan selected Q03, with at most two requests through the application reviewer using summary temperature 0.2 and inline temperature 0.1. Each reserves 1,500 output tokens. Only after explicit approval of transmission and a sufficient positive USD cap, run in the same shell.

```powershell
$approvedUsd = Read-Host "Enter the approved maximum cost in USD"
& $p -m evaluation.benchmark @smoke --authorize-inference --max-cost $approvedUsd
```

Inspect `evaluation/artifacts/<run-id>/report.json` for the plan, row status, finish reasons, reported counts, cost and evidence. Reconcile uncertain attempts before resuming. The smoke test does not publish reviews. It cannot close Phase 4 paired measurement, independent labeling, acceptance or final validation requirements.

## Verification and file record

Local compatibility verification passed. No external inference, GitHub publication or private environment edits. The owner observations above remain the only live evidence.

| Check | Baseline | Final |
|---|---|---|
| Desktop pytest | 87 passed | 97 passed |
| Docker PostgreSQL and Redis service suite | 92 passed | 103 passed |
| Black and mypy | 88 files passed | 89 files passed |
| Ruff and uv pip check | Passed, 160 compatible packages | Passed, 160 compatible packages |

Both full suites reported 16 warnings each. The targeted NIM suite passed 10 offline cases and adds one Redis variant under services. The focused provider, integration and benchmark run passed 53 tests. The full suite includes the existing offline PR dry run, historical evaluations and provider contracts. Uvicorn started on loopback with isolated settings, served root, health and OpenAPI with HTTP 200, rejected an unsigned webhook with 401 and shut down cleanly.

- `test_thinking_cache` checks all three SDK argument states, repeated reads, repository isolation and epoch invalidation on local storage and Redis.
- `test_failed_generation` and `test_unknown_and_bad_request` verify failure classification, no failed generation reuse, usage, prices and historical compatibility.
- `test_nim_benchmark` exercises dry planning, isolated settings, a fully mocked SDK run, exported metrics, fingerprint, unchanged resume, changed-setting rejection and authorization and cost gates.
- `test_nim_coordinates` runs the offline webhook pipeline with the installed SDK and a mocked HTTP transport. Both serialized requests carry the setting. No live model quality is measured.

Created `tests/test_nim.py` and this guide. Updated `app/ai/{config,metrics,providers,validation}.py`, `app/review/llm_reviewer.py`, `evaluation/benchmark/{__main__,pipeline,scoring}.py`, `evaluation/evaluate.py`, `tests/test_ai.py`, `.env.example`, `AGENTS.md` and `docs/{AI_ARCHITECTURE,BLOCKERS,DECISIONS,EVALUATION_METHODOLOGY,LLM_PROVIDER_GUIDE}.md`.

## Zero-budget maintenance verification

Against the prior 97 offline and 103 service-enabled tests, the updated suites passed 116 and 122 respectively, with 16 warnings each. The focused benchmark and NIM suite passed 41 cases, including 19 new tests in tests/test_build_budget.py. Black and mypy passed on 90 files, Ruff passed and uv reported 160 compatible packages. Isolated Uvicorn startup, health, OpenAPI and unsigned webhook rejection passed. The PowerShell dry run confirmed a zero ceiling, two requests maximum, thinking disabled and fallback off. Genuine inference remains unverified and was never attempted during maintenance.

Modified app/ai/config.py, app/ai/providers.py, app/core/config.py, evaluation/benchmark/__main__.py, evaluation/benchmark/report.py, .env.example, AGENTS.md, this guide, EVALUATION_METHODOLOGY.md, DECISIONS.md and BLOCKERS.md. Added tests/test_build_budget.py.
