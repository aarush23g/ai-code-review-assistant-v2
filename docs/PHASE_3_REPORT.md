# Phase 3 verification | 16 December 2026

**Complete locally, 34/34.** Phase 4 remains pending and requires a new instruction.

## Scope

The [baseline](PRE_PHASE_3_BASELINE.md) records the initial 64 tests, backend audit and recovery snapshot. See [deployment](DEPLOYMENT.md), [architecture](ARCHITECTURE.md), [decisions](DECISIONS.md) and [retry history](BLOCKERS.md). The supplemental request ended before the referenced original prompt. Its explicit requirements and all 34 Phase 3 checklist items defined scope.

## Evidence

| Check | Result |
| --- | --- |
| Persistence | test_transfer imported disposable Phase 2 SQLite records to SQLite and PostgreSQL 16. Checked all four counts, source bytes, keys, feedback, usage and subsequent insert IDs. test_rollback rejected an orphan and verified no target runs persisted. |
| Jobs | test_worker checked duplicate delivery and scoped lookup with both engines. test_lease checked stale completion, retry delay and terminal failure. test_worker_recovery exercised signed webhook, failed GitHub read, reopened queue, summary, inline evidence, preview and metrics with mock GitHub and model calls. |
| Parallel execution | test_concurrent_claims used six threads per engine. Eighteen submissions representing six jobs produced six unique claims from twelve attempts. In the final run this test took 1.19 s on PostgreSQL and 0.66 s on SQLite. These are test durations, with no inference, and do not estimate production throughput. |
| Cache | test_shared_cache used Redis 8, two reviewer instances and a separate Python process. Verified expiration, bypass, repository scope, invalidation and zero additional calls, reported tokens or price on a hit. Existing routing and prompt boundary tests passed. |
| Access | test_permissions checked token expiry, disabled shared access, repository scoping, history, feedback actor and role, analytics and job status. test_production_services used actual PostgreSQL and Redis with test credentials, checked readiness, protected metrics, revocation before work and a 429 response. |
| Operations | test_operations checked request ID propagation, unavailable database, worker heartbeat, liveness and opt-in terminal-job cleanup. test_logging checked structured output without interpolating private text. test_dashboard exercised real Streamlit with fixture transport and SQLite-derived empty and populated responses. |
| Containers | Built the non-root app, worker and dashboard locally with Docker Desktop using 82 Linux wheels mounted during installation. Compose project p3verifyf8ef754f started five services with random credentials and loopback ports. API, worker heartbeat, readiness, metrics denial, Streamlit health and container AppTest passed. Worker exited 0 after stop. Stack taken down without deleting its volume. Network-based pip installation was too slow. |
| CI | Parsed the nine-step workflow locally. Checked dependency, quality, service test and image build commands locally. No GitHub-hosted run or external deployment. |

## Gate

The desktop regression selection passed all 64 original tests in 6.93 seconds. It excluded only the new worker recovery test in test_workflow.py. Every original test module retains its pre-phase content. The full desktop offline suite passed 75 tests in 25.42 seconds. Five additional cases run with the service harness. All 34 checklist entries were reviewed. Git no-index compared the export with the verified snapshot. No files were removed, no likely credential patterns appeared in additions, and the stored evaluation, asset and notebook checksums matched. No Git metadata, commits or pushes.


Python 3.11.18, Black 24.8.0 via format.cmd --check. Black, mypy and compileall passed on the four source directories with 79 Python files. Ruff passed. uv pip check verified 160 installed packages. python tests/run_services.py --durations=6 passed 80 tests with two upstream warnings in 40.11 s. Starlette references the old AnyIO BlockingPortal alias. Streamlit uses Altair's deprecated themes API. Neither warning was suppressed in this gate. No unverified dependency changes to remove them.

A real Uvicorn server on ephemeral loopback returned 200 for /, /health and /openapi.json and 401 for an unsigned webhook, then shut down cleanly. Local dashboard AppTest had zero exceptions. The evaluator loaded 59 and 25 records. Reprocessing the historical May run classified all 84 as failures and none as predictions. No paid inference, publication, real GitHub installation, training or Phase 4 work.

## Limits

The local service tests validate infrastructure with controlled data. Live providers, publishing, hosted CI, TLS termination, backups on operator data and production scale remain unverified. At-least-once recovery can repeat work after a crash. The worker reviews current PR state. Job history and review executions are separate. Dashboard model totals reflect the most recent page. Feedback retention redacts free text and actors while retaining aggregates. Access grants are operator provisioned. Protect the local snapshot and ignore generated wheels, probes and test caches.

## File inventory

Created files

- app/api/access.py
- app/api/routes/operations.py
- app/storage/database.py
- app/storage/jobs.py
- app/storage/maintenance.py
- app/storage/migrate.py
- app/worker.py
- dashboard/__init__.py
- dashboard/operations.py
- deployment/wheels/README.md
- docs/DEPLOYMENT.md
- docs/PRE_PHASE_3_BASELINE.md
- tests/run_services.py
- tests/test_access.py
- tests/test_concurrency.py
- tests/test_dashboard.py
- tests/test_jobs.py
- tests/test_operations.py
- tests/test_shared.py
- tests/test_storage.py
- docs/PHASE_3_REPORT.md

Modified files

- .dockerignore
- .github/workflows/ci.yml
- .gitignore
- AGENTS.md
- app/api/middleware/request_id.py
- app/api/routes/feedback.py
- app/api/routes/webhook.py
- app/core/config.py
- app/core/logging.py
- app/main.py
- app/review/llm_reviewer.py
- app/services/review_service.py
- app/storage/metrics_store.py
- app/storage/redis_client.py
- dashboard/dashboard_app.py
- docker-compose.yml
- Dockerfile
- docs/ARCHITECTURE.md
- docs/BLOCKERS.md
- docs/DECISIONS.md
- README.md
- requirements.txt
- tests/conftest.py
- tests/test_workflow.py

