# Phase 3 operations guide

Use Python 3.11. From PowerShell at the project root with the existing .venv-review environment, install only missing dependencies and verify them.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
uv pip install --python $p -r requirements-dev.txt
uv pip check --python $p
& $p -m uvicorn app.main:app --host 127.0.0.1 --no-access-log
# Separate terminal
.\.venv-review\Scripts\python.exe -m streamlit run dashboard/dashboard_app.py --server.address 127.0.0.1
~~~

Default development uses SQLite, BackgroundTasks, optional in-process cache and local dashboard. Keep this mode private. For local queue testing set DURABLE_QUEUE=true in both processes and run python -m app.worker separately. Production forces PostgreSQL and a separate worker. Never point tests at a working database.

## Database cutover and recovery

Stop ingestion and writers. Preserve the original database including any WAL files. Use sqlite3 backup into a new restricted directory, for example with a fresh destination.

~~~powershell
& $p -c "import sqlite3,pathlib,sys; src=pathlib.Path(sys.argv[1]).resolve(); dst=pathlib.Path(sys.argv[2]); dst.touch(exist_ok=False); old=sqlite3.connect(src.as_uri()+'?mode=ro',uri=True); copy=sqlite3.connect(dst); old.backup(copy); print(copy.execute('PRAGMA integrity_check').fetchall()); copy.close(); old.close()" data/review_metrics.sqlite3 backup/phase2-copy.db
~~~

Require an ok result. Set DATABASE_URL through the environment to a new empty PostgreSQL database. For a SQLite rehearsal leave DATABASE_URL unset and set REVIEW_METRICS_DB_PATH to another new file in development. Run python -m app.storage.migrate --from-sqlite backup/phase2-copy.db once. The importer reads the four Phase 2 tables from a frozen backup, verifies counts, every value and links, and advances PostgreSQL sequences. It rejects a populated destination. Use python -m app.storage.migrate without arguments for normal version upgrades. Migrations are forward only, transactional and serialized. Schema setup may remain after a failed import. Never use the importer to move live Phase 3 jobs.

Compare all four printed counts to the backup. Check a known review and feedback on the new system before opening traffic. Keep writers off until approved. To roll back before writes, restore the previous code and configuration pointing to the untouched original. After new writes, freeze both systems and reconcile new rows and job IDs before switching. Use restricted, encrypted backups and test pg_dump and restore to a separate database before future upgrades. Do not drop volumes during recovery.

## Private Compose deployment

Supply POSTGRES_PASSWORD as a persistent random hex value in the host environment using a secret manager. Keep it outside the app .env file. Run docker compose config --quiet, docker compose build and docker compose up -d --wait. For migration start postgres and redis first and import before enabling API traffic. Use docker compose down to stop without removing volumes. The stack binds API_PORT (8000) and DASHBOARD_PORT (8501) on loopback. Only API and worker load the optional app .env. Use a read-only key mount at GITHUB_PRIVATE_KEY_PATH for the worker. Configure GITHUB_APP_ID, GITHUB_WEBHOOK_SECRET, ALLOWED_REPOSITORIES and approved provider settings separately. Leave PUBLISH_REVIEWS false unless explicitly authorized. Keep any preview directory disabled in production. The worker consumes real deliveries and configured providers can charge.

Compose is a single-host reference. Use private networks, a TLS proxy with trusted client IP forwarding, request size limits and no authorization or query logging. Keep Redis private, use rediss and PostgreSQL certificate verification across hosts. Separate production database ownership and restricted runtime access according to deployment policy. Allow schema creation and migrations for the current automatic startup path. No high availability or external deployment is implied.

## Access and measurement

Provision a unique random token per user with at least 32 random bytes. Deliver it privately. Store only its lowercase SHA-256 hex digest. ACCESS_GRANTS is a JSON list of objects with user, digest, repositories (array of owner/name), expires (Unix seconds) and feedback (boolean write permission). Rotate by replacing grants and restarting processes. Production and configured grants disable the development X-Feedback-Token path. Never put tokens in URLs. Supply Authorization with Bearer and the token for GET /repos/{owner}/{name}/reviews (optional before run ID, newest 100), GET /repos/{owner}/{name}/jobs/{key}, GET /metrics and existing feedback routes. The dashboard uses DASHBOARD_API_URL and masked per-session input. No shared Streamlit data cache for protected views.

GET /health checks liveness. GET /ready checks storage, worker heartbeat in durable mode and configured Redis. Provider keys and GitHub are outside readiness. Metrics count responses in this API process. Production uses Redis for fixed-window client IP limits (REQUESTS_PER_MINUTE, default 120). Local limiting defaults off. Jobs include X-Job-ID in acceptance responses, correlate X-Request-ID to JSON logs and retain only routing fields and a SHA-256 of the signed body. Identical bodies coalesce until retention removes the record. Workers fetch current PR state. Delivery is at least once. Crashes between external effects and completion can repeat work. Monitor failed jobs and investigate before resubmitting a changed delivery. JOB_ATTEMPTS defaults to three including initial work. JOB_TIMEOUT defaults to 300 seconds. Set shutdown grace above the timeout. RETENTION_DAYS defaults to zero (off). Hourly cleanup removes expired terminal job records and clears aged feedback text and actor, preserving categories, counts and telemetry.

SHARED_CACHE=true selects Redis when AI_CACHE_ENTRIES is positive. Capacity in shared mode is Redis memory, with per-entry AI_CACHE_SECONDS expiry. Change AI_CACHE_EPOCH on all workers to invalidate. Cache bypass and outage both allow real calls. Hits exclude inference cost and tokens. Redis outage also makes production readiness and rate-limited endpoints unavailable. Review cached content may contain sensitive text. Protect the instance and restrict access.


### Build with a local package cache

For offline pip installation on Linux amd64, put a trusted Python 3.11 Linux wheel set for requirements.txt and streamlit==1.38.0 (including all transitive dependencies) in deployment/wheels. Run docker compose build --build-arg PIP_NO_INDEX=1. The base image must still be available. Docker mounts this folder for installation only. The normal connected build can use the index. Keep the README in the directory even on hosts with no wheels.


## Reproduce verification

Use python -m pytest -q for the offline suite. Run python tests/run_services.py with a local Docker engine for the complete suite. The runner provisions loopback-only PostgreSQL and Redis containers with volatile data, runs pytest and stops those containers. Reserve TEST_POSTGRES and TEST_REDIS for this runner. They must never point to existing services. CI runs these tests on Ubuntu after installing requirements-dev.txt and verifies the Compose build. Production verification is separate.

After docker compose up -d --wait, check /health and /ready on the loopback API, verify unauthenticated /metrics returns 401 and check /_stcore/health on the dashboard. Use docker compose stop worker and inspect docker compose ps -a for exit 0. Restart the worker before directing traffic to the stack. Use the offline recovery test to exercise signed events with controlled integrations.

## Evaluation isolation

Run the [benchmark CLI](BENCHMARK_RESULTS.md) in a dedicated development process. The frozen repository never requires installation credentials. The temporary SQLite harness must stay separate from production. The benchmark explorer is local-only. Keep raw results private and inspect exports before sharing. Deployment does not authorize model calls or review publication.
