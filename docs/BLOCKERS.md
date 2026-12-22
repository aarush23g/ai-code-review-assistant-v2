# Retry ledger

16 December 2026. Preserve counts across sessions.

- Missing .git and system pip are environment prerequisites. No Git initialization or global installs. Used a source snapshot and uv.
- Sandbox denied uv. Retry 1 with scoped escalation worked. Unsupported --retries option corrected once using UV_HTTP_RETRIES. The drive-root interpreter caused uv to place launchers in D:/Scripts and left .venv without an interpreter. Retry 1 moved only the twelve newly timestamped files to .venv/misplaced and used managed 3.11.18 in .venv-review. Original python --version restored. Use the explicit project interpreter.
- External publication, live inference and Docker runtime were not attempted. No credentials required for local checks.

- No original tests. Added five pre-change regression cases. Missing optional imports resolved on first correction by installing the missing packages and defining the existing middleware's context variable.
- Original mypy diagnostics resolved by the first application corrections. New Field defaults and list inference diagnostics were separate. First follow-up fixed settings but an edit expected an import Ruff had combined. The second correction used the actual import and explicit list types. Mypy passed on 51 files. Ruff fixture import collision resolved once by moving the fixture to conftest.py. No unresolved retry counters.
- Compose parsing succeeded with warnings. The Docker user configuration was inaccessible. No runtime validation required for the offline path.

Windows test follow-up, 16 December 2026. Reproduced 17 setup errors under the desktop account. WinError 5 affected the shared pytest temp root and old cache. Correction 1 isolated each Windows temp root and moved the desktop cache. Removed a duplicated cache setting once after a config parsing error. All tests then ran, but cleanup returned WinError 32 on test.db. Correction 1 explicitly closed SQLite handles after metrics operations. Desktop python -m pytest -q exited 0 with 33 passed and one upstream warning. No ACL changes or removal of existing caches. No open blocker.

## P2-01 | BLOCKED | 16 December 2026

Black 24.8.0 stalled in the Windows sandbox. Initial python -m black app tests, retry 1 with -W 1 to avoid parallel work, and retry 2 with direct black.format_str on the source files all stalled before formatting. The processes were stopped manually. The last process exited 15 after termination, without an exception message. Retry count 2/2, no automatic retry permitted.

The direct process showed over 1.8 million other I/O operations and zero writes while Black's grammar modules were loaded. Black initializes its grammar with a per-user cache. The likely cause is the Windows temporary-file permission loop in that cache. This is a diagnosis from process and source inspection, not a captured stack trace. No external permissions or caches were changed.

From the project root in desktop PowerShell, use a fresh project-local cache and run the formatter outside the sandbox.

~~~powershell
$env:BLACK_CACHE_DIR = Join-Path $PWD '.venv\black-cache-p2'
New-Item -ItemType Directory -Force -Path (Join-Path $env:BLACK_CACHE_DIR '24.8.0') | Out-Null
.\.venv-review\Scripts\python.exe -m black -W 1 app tests
~~~

Report the result or explicitly authorize a further attempt with this cache. Preserve the retry history. See docs/PHASE_2_REPORT.md for scope and pending checks.

## P2-01 | RESOLVED | Authorized second cycle

The prior cycle above remains recorded at 2/2 retries. The new cycle succeeded on the initial attempt with zero corrective retries. Python 3.11.18, Black 24.8.0, no prior BLACK_CACHE_DIR, no lingering Black processes. All 54 Python targets were readable (134786 bytes total, largest 22794 bytes). Black uses the user cache for grammar initialization. The default directory existed and os.access reported writable, yet an exclusive file creation probe raised PermissionError. Python's Windows tempfile code retries that combination up to 2147483647 times. This confirms a cache write restriction and explains the observed stall. No stack trace exists from the prior processes to prove the precise stalled instruction.

Explicitly setting BLACK_CACHE_DIR to .venv-review\black-cache and verifying an actual write fixed the issue without global changes. With a 120-second limit, black --verbose -W 1 app tests took 1.22 s and black --check -W 1 app tests took 1.14 s. Neither changed any of the 54 Python files. Git no-index and byte comparison against the pre-format copy found no source changes. Use .\format.cmd --check on Windows. The cache is under the already ignored environment.

## Phase 2 follow-up checks

The retrieval test initially found a redundant import-only support block. Correction 1 removed the duplicate from ranking because file context already includes imports. The original assertion passed. Mypy reported a string date in a price fixture. Correction 1 used a date value. An editing script quoting mistake stopped before writing evaluation changes. Correction 1 rewrote the edit using simpler strings. All checks passed. The root Ruff traversal emitted an access warning, and checking the four Python source directories explicitly passed without warnings. No outstanding blockers or exhausted new retry cycles.

## Phase 3

Docker initially stopped. Started Desktop once and verified engine 29.10.1. Stage B initial Ruff line layout corrected by formatting once. Stage D cross-process read returned None under a three-second startup window. Retry 1 separated visibility (120 seconds) from expiry (one second with immediate read), passed both. Redis response type and cache union mypy diagnostics corrected once. No outstanding retries.

Stage G dashboard AppTest exposed removal of the app package from sys.modules, causing 11 workflow setup errors. Removed the obsolete module eviction on correction 1. All 73 tests passed.

Stage H mypy resolved duplicate module discovery by adding dashboard/__init__.py on correction 1. New cost and Redis typing diagnostics addressed by explicit narrowing and separate pipeline calls.

Redis typing passed on correction 1. The dashboard optional sum at line 92 remained after narrowing costs because it concerned tokens. Correction 2 narrows token values and explicitly converts known counts to int.

Dashboard token correction 2 passed mypy on 77 files. Stage H Docker build 6vgidtojuch91jqhbpvsue750 failed with pip ReadTimeoutError from files.pythonhosted.org. Retry 1 uses a locked BuildKit download cache and 180-second read timeout.

Docker download retry 1 stopped after more than 11 minutes with just four wheels downloaded (1.8 kB/s for pydantic). Local smoke script also hit cp1252 while printing cancellation output. Retry 2 uses UTF-8 and a host-prepared, ignored wheel directory mounted only at build time with PIP_NO_INDEX=1. Host download succeeded for 82 wheels.

Docker retry 2 passed. Local wheels resolved the network timeout. All images built and p3verifyf8ef754f passed smoke including worker exit 0. No open blocker.

## Phase 4

Mypy flagged three optional filename and line uses in scoring.py. Correction 1 reads required normalized fields directly. Live providers and voluntary developer sessions need separate authorization. No attempts consumed for those prerequisites.

Scoring correction 1 passed mypy. Initial Edge capture showed temporary loading placeholders. Correction 1 waits for chart visibility before capture.

Edge correction 1 passed with visible charts. Docker Compose ran using the documented offline wheels on its first Phase 4 attempt. Worker exit 0.

Pending evidence, no unresolved engineering retry. No configured provider, authorized budget, independent annotation sign-off or consented developer sessions. See FINAL_PROJECT_REPORT.md for required approvals. Live execution, hosted CI and publication remain unverified.

## Post-Phase 4 maintenance | NIM compatibility

The first implementation mypy check flagged `app/ai/metrics.py` at sum(counts) with arg-type because checking list membership did not narrow optional elements. Correction 1 validates each reported count before addition and preserves unknown totals. Import ordering was normalized by Ruff. A PowerShell search using a literal wildcard path was corrected once with the ripgrep file glob option.

Live checks remain outside authorization. No inference attempts or retries by Codex. The owner's manual experiment is separate from engineering retries and Phase 4 validation.

Correction 1 passed mypy across 89 files. Both full suites passed. No unresolved local engineering error.

## Maintenance | NVIDIA Build zero-budget evaluation

The initial focused suite had one new fixture mismatch in tests/test_build_budget.py. The existing serialized price includes effective=null. Correction 1 checks the full price including that field. All 41 focused tests passed. No genuine inference attempted. Account entitlement and remaining quota are external prerequisites for any future live use.

Mypy inferred a shared collection type for heterogeneous report values and rejected append on limitations. Correction 1 declares the report dictionary consistently with the export signature.

Correction 1 passed mypy across 90 files. All 19 new cases passed again. No outstanding local blocker.

## Maintenance | Live review diagnostics

The baseline passed. The first focused run had two failures from one test fixture assumption. The second hunk was larger than the configured first-hunk chunk limit, so the expected pair of rows split in both LF and CRLF cases. Correction 1 lengthened the first hunk heading with a standard section label so both intended rows fit. The original coordinate assertions passed in both cases, 38 focused tests passed. No further retry required. The historical rejected quotes are unavailable. Further live verification is reserved for the owner.

## Maintenance | NVIDIA structured output

The original live summary response is unavailable. The local baseline passed. The first new focused run exposed two test issues. Windows could not set PYTEST_CURRENT_TEST for two oversized parameter names (32767-character environment value limit). Correction 1 assigned short IDs while retaining both complete payloads. The NaN fixture expected a JSON character offset even though parse_constant provides none. Correction 1 distinguishes invalid_constant and asserts failed parsing while retaining position checks for JSONDecodeError. The focused rerun passed 52 cases. No recovery calls or live retries.

Mypy inferred the common metaclass for conditional Pydantic model references in validation.py and prompt_builder.py. Correction 1 selects the field dictionaries and generated schemas directly so their types are explicit.

Correction 1 passed mypy on 94 files. A final read-only verification helper initially had an indentation error before execution. Correction 1 moved the assertions inside the per-preview loop. Startup, health, readiness, checksums and SQLite comparisons passed. No open local engineering failure.

## Maintenance | Experiment 3 inline contract

The baseline app started, but the first loopback probe failed during Windows SSL initialization because the helper cleared the process environment too broadly. Correction 1 restricts isolation to caching test settings, then restores the Windows environment. Health, readiness, root and OpenAPI returned 200. A tool helper was initially unavailable while the baseline ran, so it was initialized independently. One edit helper used an escaped newline instead of the actual comment-body boundary. Correction 1 used the inspected source anchor and continued only the remaining edits.

The first focused fixtures detected four fields unexpectedly defaulting to empty strings when combining a reused annotated string alias with a subclass field constraint. Correction 1 explicitly requires these strings with direct Field constraints. All nine fields are now verified required. The oversized fixture count was corrected from ten assumed fields to the actual model field count per candidate. The later-chunk fixture had no source for its second file, so file selection correctly skipped it. Correction 1 supplied a matching fixture source and patch. All 40 focused tests passed after these corrections.

## Part A verification

Sandbox Docker probe denied access to docker_engine. Use the approved host runner for disposable loopback services (correction 1).
Docker correction 1 passed 207 tests. Two additional pytest cache permission warnings came from using the sandbox override under the desktop account. Use pytest.ini for that account on final verification. Sandbox uv.exe execution denied. Correction 1 uses the host for the read-only dependency check.
Dependency check correction 1 passed on 160 packages.
Initial benchmark lint found I001, unused imports, E721 and UP038. Correction 1 sorts imports, removes unused imports and uses strict identity comparisons and union syntax.
Benchmark lint correction 1 passed. Windows process pool could not resolve worker_case in package __main__ (BrokenProcessPool). Correction 1 moves its entry point into the importable pipeline module. Mypy inferred object for the conditional context manager. Correction 1 uses ExitStack. The original 55 focused tests passed.
Process pool correction 1 passed two paired cases on Windows. ExitStack passed mypy across 102 files. New dashboard and test code initially had E701 one-line blocks, expanded by format.cmd for correction 1. AppTest indexed the case or run selector instead of Configuration (improved is not in list). Correction 1 selects widgets by label including the failed metric.
Selector and formatting corrections passed. Twelve new tests passed with two upstream warnings. No open local blocker at focused verification.
Full runs had one common failure in test_benchmark_dashboard (211 offline and 218 service passed). The incomplete partA-probe notice displaced the selected mock warning. Correction 1 places the global incomplete-run inventory in a sidebar info panel. Retain the interrupted plan and all original assertions.
Dashboard correction 1 verified by the original test and new sidebar assertion. Final suites passed 212 offline and 219 service-enabled, each with 16 upstream warnings. No open Part A implementation blocker. Live data, authorization, independent review and visual inspection remain external.

## Part B

First uv dependency check command wrapper used an uninitialized prefix. Correction 1 invokes installed uv directly.
Correction 1 passed, 160 compatible packages. Docker image inspection found no tagged python:3.11-slim. BuildKit has local cache, use the existing wheel mount.
A post-edit test lookup used the wrong module (IndexError). Use repository symbol search for correction 1. Preserve legacy headless synchronous publication updates while fencing SHA-bound and durable events.
Test lookup correction 1 found test_ai_integration. Metrics edit stopped at an incomplete import anchor. Correction 1 matches the existing middleware class import and applies remaining edits.
Middleware import corrected and 52 focused tests passed. The sandbox glob found no results in the restricted desktop rehearsal directory (StopIteration). Correction 1 reads only the generated non-sensitive JSON using the desktop identity.
Desktop JSON read passed. Focused run 34 passed with one new SHA test failure. The mock transport required literal head even when a 40-character head was supplied. Correction 1 verifies the exact current fixture head while preserving the old default and base checks.
Mypy initially inferred overly narrow dictionaries in worker and rehearsal, and nullable feedback. Correction 1 explicitly types mixed records and checks feedback presence before indexing.

SHA and typing correction 1 passed (41 focused, 107 typed). Synthetic full suite discovery hit PermissionError in private desktop snapshots/rehearsal-56b6221948d743a1805c76c3a34b3263. Correction 1 excludes snapshots from pytest discovery, retaining all test sources and restrictive backup permissions.

Discovery correction 1 passed. Both the benchmark-override and default offline runs passed 227 tests, with 235 including services. Production override validation passed on the host without the sandbox Docker configuration warning. No remaining local Part B blocker. External checks remain open.

## Part C

The original focused and typing command handles expired on session continuation. The pytest cache identifies test_local_history. Inspection found that the new synthetic fixture passed AI telemetry without the required findings list. Correction 1 supplies the intended empty list. The first reference search used a Windows path wildcard rejected by rg. Correction 1 uses a directory and a Python glob filter.
Correction 1 passed with 53 focused tests. Directory search confirmed no direct references for the legacy metrics route. Black and mypy passed. Ruff B007 misidentified the loop variable consumed by the mocked HTTP closure. Correction 1 explicitly assigns the simulated response code in the loop.
Ruff correction 1 passed, plus 232 offline and 240 service tests. The independent temporary tree passed 232 tests with an extra cache_dir warning caused by intentionally disabling cacheprovider. Collection reproduced the warning. No unresolved local Part C blocker.
