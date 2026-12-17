# Pre-Phase 3 baseline | 16 December 2026

Windows, .venv-review Python 3.11.18. Before source changes, python -m pytest -q -o cache_dir=.pytest_cache passed all 64 cases including test_dry_run and test_full_review_feedback with mock GitHub/model calls, real preview and SQLite feedback readback. format.cmd --check and mypy passed 62 files. Ruff passed app tests dashboard evaluation. uv pip check --python .venv-review/Scripts/python.exe found 158 compatible packages before driver installation.

Uvicorn on ephemeral loopback served /, /health and /openapi.json with 200, rejected an unsigned webhook with 401 and shut down. Streamlit AppTest had zero exceptions. Evaluator loaded 59 + 25 dataset rows. Recomputing the historical May run gave no scoreable cases. No paid requests. Starlette 0.38.6 testclient.py line 40 references the deprecated AnyIO 4.16.0 BlockingPortal alias. FastAPI 0.115.0 requires Starlette below 0.39. Leave the warning visible pending a tested compatible dependency set.

## Backend audit

FastAPI dispatches volatile BackgroundTasks. ReviewService fetches GitHub context and uses app/ai routing, budget, retrieval, validation and telemetry via LLMReviewer. Cache is in process. ReviewMetricsStore writes four SQLite tables. Shared feedback token and direct Streamlit database access suit trusted local use. No durable queue, authenticated operations API or production schema management. Preserve one review path.

## Recovery

git status reports no repository. README suggests https://github.com/aarush23g/AI-Code-Review-Assistant-Github.git but no origin is verified. Confirm ownership and clone separately, create a branch from the intended upstream revision and compare against the export with git diff --no-index. Apply only reviewed changes there. Never replace history.

.venv/p3before contains 95 source, template, test, notebook and documentation files verified byte for byte. Keep that ignored local directory safe. Copy into a fresh directory to recover, recreate dependencies separately and keep private configuration outside source. .venv/p3hash.json records checksums for evaluation, assets and notebooks including excluded generated results. No project database present. Stop writers and use SQLite backup into a new restricted path before migration. Keep the original and verify integrity and counts on a separate copy before cutover.
