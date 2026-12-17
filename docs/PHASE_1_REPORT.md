# Phase 1 verification | 16 December 2026

**Complete for local verification.** All 35 items have evidence in AGENTS.md. No Phase 2 work is authorized. No external comments, paid model calls, deployment, commits or pushes occurred.

## Comparison with the original

The original FastAPI app started but shipped without tests, referenced three absent GitHub methods and had 16 mypy errors. The API still returns 200 for /, /health and /openapi.json and 401 for an unsigned webhook. The original regression suite written before application edits passed all five cases both before and after. The original evaluator and dashboard still load. The snapshot comparison confirmed byte-identical evaluation files, notebooks and assets. Historical results are not measurements from this work.

## Implementation and evidence

| Area | Verified behavior |
|---|---|
| GitHub | test_events, test_authorization, test_missing_installation and test_comment_api cover signed events, authorization, pagination and target-side comment requests. test_dry_run exercises the client with HTTPX transport fixtures, a mocked app JWT and injected chat completions. It checks base and head refs, preview output and SQLite counts. |
| Scope | test_patch, test_skip, test_omitted_whole_hunk and test_empty_scope cover replacements, multiple hunks, renamed paths, ignored files, generated and binary inputs, limits and unavailable or incomplete changes. |
| Context | test_context and test_related_helper check four language examples, imports, declarations, nearby source, conventions and a later helper. Text heuristics can miss nested or multiline constructs. |
| Findings | test_schema, test_quality_output, test_line_zero_is_rejected and test_dry_run check structured categories, prompts, supporting lines, severity, confidence, suggestions and rejection of invalid coordinates. These verify instructions and transport of mocked findings. Real model accuracy remains unmeasured. |
| Publication | test_explicit_publish_mock checks summary creation, subsequent update and repeat inline suppression. test_failure checks safe background failure logging. The publication path ran entirely against fixtures. |
| Preservation | test_routes and test_original_review_and_evaluation exercise API behavior, normalized outputs, a mocked evaluation and real offline metrics computation. |

## Gate

Run from the root with the interpreter in .venv-review/Scripts. The README includes launch instructions.

- `python -m pytest -q` produced 33 passed, 0 failed, 0 skipped. One upstream Starlette/AnyIO deprecation warning.
- `python -m compileall -q app dashboard evaluation tests`, `python -m ruff check .`, `python -m black --check .` and `python -m mypy app dashboard evaluation tests --no-pretty` passed. Black checked 51 Python files and skipped notebooks because its optional Jupyter formatting support was absent. Mypy checked 51 source files.
- `uv pip check --python .venv-review/Scripts/python.exe` found 158 compatible packages. Added aiosqlite 0.20.0 for the existing optional metrics module, seaborn 0.13.2 for evaluation plotting and types-PyYAML 6.0.12.20240917 for development. Optional imports passed. No new route or middleware registration.
- Uvicorn served the application on an ephemeral loopback port and shut down cleanly. The local TestClient and Streamlit probes repeated the baseline HTTP results and reported zero dashboard exceptions. The stored 84-row run was recalculated offline. No benchmark generation.
- `git diff --no-index` compared the 74-file snapshot to the current source export. A review of changed files and a pattern scan of additions found no likely credentials. This directory has no Git history. Docker Compose configuration parsed with warnings during baseline. No container build or runtime test.

## Files

Created AGENTS.md, docs/{PROJECT_AUDIT,ARCHITECTURE,BASELINE_REPORT,BLOCKERS,DECISIONS,PHASE_1_REPORT}.md, app/review/{context,preview}.py and tests/{conftest,test_regression,test_diff,test_github,test_workflow}.py.

Modified .dockerignore, .gitignore, README.md, requirements.txt, requirements-dev.txt, dashboard/dashboard_app.py and these modules under app.

- api/routes/webhook.py, core/{config,logging,security}.py and github/client.py
- review/{chunker,diff_parser,line_mapper,llm_reviewer,post_processor,prompt_builder,repo_config,rules}.py
- schemas/{github,repo_config,review,webhook}.py, services/review_service.py and storage/{metrics_store,repository}.py

Local environment and probe files live under ignored .venv-review and .venv. See BLOCKERS.md for setup and retries.

## Operational limits

Without credentials, use the offline tests. Real events require a signed GitHub App installation, read access to PRs and contents and an authorized OpenAI-compatible provider. Dry run prevents GitHub comment writes. Real model requests can incur costs. Local JSON is opt-in and may contain source lines. Publishing requires explicit authorization, a matching repository and write access. Duplicate checks are scoped to a head revision and can race across concurrent tasks. Processing remains in-process and can stop on restart. Files with no usable added lines or unavailable head content are skipped. Metrics retain the original summary-only usage accounting. No claims of live reliability or model quality are made.

Windows verification follow-up. Updated tests/conftest.py, pytest.ini, .gitignore and .dockerignore for isolated test storage. Updated app/storage/metrics_store.py to close SQLite connections after use. Desktop account verification with python -m pytest -q passed all 33 tests and exited 0 including cleanup. One Starlette deprecation warning remains.
