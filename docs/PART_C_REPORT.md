# Part C · final local handover

**Local implementation verified. Independent review and external approval pending.** This is the last authorized development stage. No additional phase is authorized.

## A–C. Baseline and recovery

Before changes the main checkout was one commit ahead at 0440a47fd46403b3cc02a32cb5382f425d849ede. No changes were staged. The original 57 modified and 32 untracked files are recorded in the private snapshots/partC-20261222-141701/state.json, including source and test work that was absent from HEAD. Both baseline suites passed, with 227 offline and 235 service-enabled tests.

The same directory contains sources.zip, manifest.json and history.json. All 181 archived entries and the ZIP itself matched their SHA-256 manifest. The ZIP excludes secrets, environment files other than public templates, databases, raw results, reports under evaluation/reports, notebooks and the credential-pattern fixture. The protected historical originals remain in place. Extract into a separate private directory for comparison. Merge selectively and preserve newer work.

## D–G. Audit, dashboard and documentation

The [repository audit](REPOSITORY_AUDIT.md) maps routes, dynamic selection, deployment, CLI entry points, scripts and tests. The [architecture](ARCHITECTURE.md) adds ten focused Mermaid diagrams. The [project history](PROJECT_EVOLUTION.md) distinguishes original-export evidence from the two available commits. The [README](../README.md) contains setup, attribution, comparison limits and operations links. Diagram source was reviewed against implementation and checked for balanced delimiters. Independent rendering review is still open.

Local SQLite history now opens read-only. Streamlit uses shared native views, retained totals, filtered page labels, activity and outcome charts, partial warnings, review details and optional diagnostics. The local calculator keeps hypothetical estimates separate from reported cost. Existing feedback and job scopes remain enforced. Authenticated mode requests a fresh scoped response on rerun and stops before local access. Revocation is reflected on the next request. No session-level live push was added.

The API exposes two additional per-call fields for recorded pricing tier and failure status, without forwarding provider errors or secrets. Historical missing usage remains unavailable. The benchmark view separates case and finding scores, identifies incomplete runs, retains exports and verifies derived data by recomputing compatible source records. Provider routing, prompting, review decisions, authorization, budgets and historical labels were unchanged.

## H–I. Measurements and command ledger

The [verification report](FINAL_VERIFICATION_REPORT.md) reconciles 39 saved predictions, two partial outcomes, one uncertain attempt, the 17-pair trade-off and the owner's synthetic infrastructure evidence. Historical dashboard totals are owner-reported. No live calls, writes, public deployments or new load/restore runs were made.

The following records the Part C checks. Commands use $p = '.\.venv-review\Scripts\python.exe' in PowerShell with TEST_POSTGRES and TEST_REDIS cleared before testing. The sandbox uses a separate pytest cache. The service runner supplies its own volatile URLs. File inspection and inline Python checks are grouped by operation.

|Command or operation|Exit and result|
|---|---|
|git status --short --branch -uall, git log -5 --oneline, git rev-parse HEAD, git diff --cached --stat, git ls-files --cached --others --exclude-standard|0, baseline and final inventories|
|Get-Content, Get-ChildItem, Select-String, rg source and configuration inspection|Completed. One Windows wildcard lookup reported an invalid path. Correction 1 used the directory with -g '*.py'. A no-match reference search returns 1.|
|Inline Python with pathlib, ast, hashlib, zipfile and subprocess|0, source inventory, synthetic-pattern classification, recovery archive, checksums and fixture counts|
|& $p -m pytest -q -o cache_dir=.pytest_cache --tb=short|0 before and after, 227 then 232 passed|
|& $p tests/run_services.py --durations=6|0 before and after, 235 then 240 passed|
|& $p -m ruff check --fix dashboard app/api/routes/operations.py tests/test_dashboard.py and targeted Black formatting|Initial session handles expired. Exact initial exit codes unavailable. Formatting persisted.|
|& $p -m pytest -q -o cache_dir=.pytest_cache --tb=short --disable-warnings tests/test_dashboard.py tests/test_access.py tests/test_benchmark.py tests/test_maturity.py tests/test_workflow.py|Initial handle unavailable, pytest cache indicated test_local_history failed. Correction 1 exited 0, 53 passed. Warnings remained enabled for full suites.|
|.\format.cmd --check and & $p -m black -W 1 --check deployment/verify.py|0, 107 plus one file|
|& $p -m ruff check app tests dashboard evaluation deployment/verify.py|B007 reported on the mocked response closure. Correction 1 exited 0.|
|& $p -m mypy app tests dashboard evaluation|0, 107 source files|
|& $p -m compileall -q app tests dashboard evaluation deployment|0|
|uv pip check --python $p|0, 160 compatible installed packages|
|& $p -m evaluation.benchmark.audit|0, 20 quality and 84 historical cases|
|Inline Python inspect_runs on the two original paired segments|0, exact match with the existing derived JSON|
|& $p deployment/verify.py|0, isolated build, configuration, health, shutdown, restart, SQL persistence and project teardown|
|docker compose --env-file deployment/production.env.example -f docker-compose.yml -f deployment/production.yml config --quiet|0 with generated password and public stand-in mount|
|& $p snapshots/partA/startup.py|0, local temporary Uvicorn and Streamlit smoke, unsigned webhook 401|
|Temporary candidate, same interpreter -m pytest -q --tb=short -p no:cacheprovider|0, 232 passed. Collection with --collect-only -q -p no:cacheprovider exited 0 and explained the extra warning.|
|git diff --check, git diff --cached --name-only, inline Python Markdown link, checklist, release inclusion and credential-pattern checks|0. Git advised future CRLF normalization on .env.example and .gitignore. No staged paths.|

The first focused process and initial type-check session could not be polled after the session boundary. No inferred exit status is presented as observed. Corrections and the remaining upstream warnings are recorded in [blockers](BLOCKERS.md) and the verification report.

## J–M. File record and proposed cleanup

Created five documents under docs/ named REPOSITORY_AUDIT.md, RELEASE_CHECKLIST.md, PROJECT_EVOLUTION.md, FINAL_VERIFICATION_REPORT.md and PART_C_REPORT.md. Local recovery files and the temporary candidate remain outside release contents.

Modified README.md, AGENTS.md, .gitignore, .github/workflows/ci.yml, requirements-dev.txt, app/api/routes/operations.py, dashboard/dashboard_app.py, dashboard/operations.py, dashboard/benchmarks.py, tests/test_dashboard.py, docs/ARCHITECTURE.md and docs/BLOCKERS.md. The existing pandas version is now an explicit dashboard development dependency. CI checks the deployment verifier. No package upgrade was performed.

No deletions proposed for immediate execution. Review the legacy metrics router and duplicate chart pairs separately. Preserve the teaching fixture with synthetic credential patterns pending owner review. Inspect existing notebook outputs, historical exported results, diagnostics and deployment settings privately before redistribution. No credential values are reproduced here.

## N–P. Limits and reconciliation

All 1,975 pre-change historical file hashes matched. The Q18 improved marker remains intact. The copied candidate ran all offline tests from its own directory without Git, private settings, local databases, access credentials or evaluation/artifacts. This checks source inclusion with the installed environment. It is not a fresh dependency installation. Five documentation files were finalized after that test and synchronized separately.

The original 137 items retain 35/35, 30/30, 34/34 and 23/38. Parts A and B retain 50 and 60 local items, with seven and twelve manual items open. Part C has seven verified local checks, one independent manual review and one external approval gate. No blocked local items. None of the existing external gates changed.

|Item|Status|Evidence and limitation|
|---|---|---|
|C1|VERIFIED|Audit and recovery manifest. Private originals remain outside release.|
|C2|VERIFIED|Release inventory and temporary tree. Owner review of historical material remains required.|
|C3|VERIFIED|tests/test_dashboard.py, test_maturity.py and access tests. Browser acceptance is C8.|
|C4|VERIFIED|README links, setup and offline workflow. No fictional images.|
|C5|VERIFIED|Architecture and evolution source checks. Visual rendering is C8.|
|C6|VERIFIED|Independent source reconciliation in FINAL_VERIFICATION_REPORT.md. Historical review totals remain owner-reported.|
|C7|VERIFIED|Command ledger and isolated candidate. Hosted checks remain external.|
|C8|IMPLEMENTED — MANUAL VERIFICATION REQUIRED|Independent browser, diagrams and screenshot checklist.|
|C9|DEFERRED — EXTERNAL VERIFICATION|Owner approval, independent evidence and live or hosted gates. No release actions authorized.|

## Q–T. Handover

Use the [release inventory and walkthrough](RELEASE_CHECKLIST.md) to review 58 modified tracked paths and 37 untracked paths in narrow batches. Run the isolated dashboard command, inspect empty, partial, scoped and benchmark states, and capture genuine sanitized screenshots only after review. Verify the rendered diagrams in a Markdown preview. Compare the intended paths with the inventory and inspect staged content only after separate authorization. Require independent acceptance before a release decision. Do not replay historical inference or publish reviews to close a checklist.
