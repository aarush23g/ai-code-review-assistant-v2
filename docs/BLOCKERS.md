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
