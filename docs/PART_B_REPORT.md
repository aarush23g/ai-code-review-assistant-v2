# Part B local production readiness

Phase 4 supplement only. Original counts remain 35/35, 30/30, 34/34 and 23/38. Part A retains 50 local checks and seven external items. The Part B evidence below covers the local work only. Hosted operation, independent confirmation and publication are outstanding. No provider requests, GitHub actions on the owner's behalf, private configuration changes, operational database access, pushes or deployments were authorized or performed.

## B01 through B05 and B59. Architecture and preservation

The existing FastAPI and GitHub App path already had HMAC, authorization, SQL jobs, scoped feedback, structured generation, evidence checks, optional caching, metrics and a private Streamlit interface. Existing tests covered these contracts. The [diagram](ARCHITECTURE.md) shows where SQL commits and external calls occur. Priority reflected the potential for unwanted writes, repeated inference and loss of auditability.

|Impact|Audit status and risk|Disposition|
|---|---|---|
|High|Incomplete production preflight and inherited test settings could select unintended routes or storage|Isolate test configuration, validate both services, add disabled ingress|
|High|Incomplete head binding, generic retries and a crash between remote writes and local commit|Persist SHA, reserve publication, fence leases and stop uncertain work|
|High|Missing tested SQL restore and incomplete outage evidence|Fresh archive and isolated restore, dependency interruption and queue drills|
|High|Incomplete interrupted benchmark evidence|Read-only inspection with compatible segment validation and uncertainty preserved|
|Medium|Incomplete log correlation, queue timing and fleet monitoring|Structured request and attempt fields, scoped telemetry, separate heartbeat task|
|Medium|Existing private Compose stack lacked worker probe and release mount template|Health checks, resource limits, controlled secret mounts and proxy template|
|External|Single host, single SQL server, Redis and edge proxy are failure domains|Host sizing, redundancy, off-site recovery, TLS and failover remain operator responsibilities|
|Out of scope|Multi-region orchestration and changing the model or benchmark methodology|The requested architecture is single-host and Part A behavior is frozen|

The checkout already had substantial uncommitted work. The private ignored snapshots/partB/original.zip preserves pre-change sources, history.json holds SHA-256 values for 1,974 historical files, and sitecustomize.py restricts verification sockets. The later pytest.ini discovery change is outside the initial ZIP. Its original matches HEAD and is preserved separately as pytest.ini.original. To recover, extract to a separate private directory, compare with current work and selectively merge. Never reset the checkout. All 1,974 protected files matched on comparison.

## B06 through B27. Reliability verification

|Checks|Expected and observed locally|Evidence|
|---|---|---|
|B06|Optional benchmark settings previously leaked through settings and environment reads. Clear these before imports, prevent dotenv loading, allow explicit fixture overrides and restrict test connections to loopback. Default, prompt override, numbered diff and combined cases passed.|test_isolation, original six cases, full combined run|
|B07-B09|Unsafe production settings fail startup. Development still works. Health-only services start with ingress, real work and publication disabled.|test_config_preflight, Uvicorn and Compose rehearsals|
|B10-B12|Installation token refresh, bounded HTTP and pagination, signed body size cap, event validation, allowlist and queued authorization recheck|test_installation_refresh, test_signed_limits, test_authorization, test_worker|
|B13-B18|Reject stale heads, bind artifacts to SHA, suppress partial writes, deduplicate deliveries and reserve each durable review. Stop after ambiguous mocked output.|test_queued_sha_and_publication, test_partial_preview, test_uncertain_after_mock_write, test_concurrent_claims|
|B19-B23|Persist before ack, serialize claims with PostgreSQL SKIP LOCKED or SQLite transaction, reject stale owners, recover pre-generation leases, quarantine later interruptions. Worker exited 0 and restarted.|test_fence_and_uncertain on both engines, test_worker_recovery, Compose and backlog drill|
|B24-B27|Bounded context retries, no automatic job replay for failed model attempts, retained telemetry after preview write failures, sanitized stage and correlation fields|test_rate_delay, test_generation_never_replayed, test_preview_failure_preserves_metrics, test_logging, test_lease|

Schema version 5 adds ownership, stage, timing, event SHA, attempt events and publication records. A job lease covers the configured timeout plus 30 seconds. A stopped worker finishes active work within the available grace period. Expired generation, persistence and publication become uncertain. A crash can still leave incomplete telemetry. Distinct payloads for a single commit may generate separate reviews. Publication control cannot make GitHub and PostgreSQL atomic, and a head can move after the final GET. Legacy local headless calls retain their existing behavior. See [triage](TROUBLESHOOTING.md).

## B28 through B30. Historical recovery

The offline inspector checks plans, revision and compatible settings, checkpoint integrity, overlapping work and incomplete markers. It never edits the source. The benchmark runner adds stage diagnostics and guards incomplete files. Tests test_recovery_segments and existing resume tests cover malformed or incompatible inputs. See [commands](OPERATIONS.md).

|Local source|Success|Partial|Uncertain|Untouched|Recorded requests|Recorded tokens|
|---|---:|---:|---:|---:|---:|---:|
|paired-20261220-193311|20|1|1|18|45|56,391|
|paired-20261220-193311-remaining9|17|1|0|0|36|42,284|
|Derived union|37|2|1|0|81|98,675|

The new local evaluation/artifacts/partB-derived/derived.json contains 39 saved results of 40 planned. Q12 improved had evidence mismatch, Q15 baseline invalid JSON or schema, Q18 improved a start without a result. The exact interruption cause and any unrecorded external use are unknown. Recorded free-tier monetary cost is zero. Overall tokens and cost remain null. Only 17 cases have two successful results. Baseline TP/FP/FN/TN were 5/0/6/6, improved 7/1/4/5. This subset excludes incomplete pairs and uses provisional labels. No new performance claim follows.

## B31 through B49. Operations

B31-B35 use test_operations, test_permissions, dashboard tests and [monitoring](MONITORING.md). B36-B42 use [measured disposable workloads](LOAD_TESTING.md), including simultaneous submission, duplicates, abandoned leases, dependency outages and backlog drain. Worker interruption was simulated via lease abandonment. The process shutdown check used an idle worker.

B43-B49 use the two local Compose rehearsals verify6d49b039ce45 and verifyc21bbdee5ab7. BuildKit used the local wheel mount. API, dashboard and worker ran as UID 10001. API health and readiness and dashboard health returned 200, unauthorized metrics returned 401, worker probe succeeded and Redis returned PONG. A synthetic row survived PostgreSQL and Redis restart. Project services stopped without deleting named volumes. Only API and dashboard bind loopback. Production override passed quiet validation using a placeholder file. Caddy is a preparation template only. See [deployment](DEPLOYMENT.md).

## B50 through B52. Restore evidence

The first combined rehearsal backed up 187 jobs including warmup, 375 job events, one heartbeat, one review, one AI record, one finding, one feedback row and zero publications. Archive SHA-256 was 6f81b6bdedc66562e4f55cd295b72c710dbf5392b129bab526865f2fe9aea035. A fresh database on the disposable cluster passed schema, relationship, count, feedback, telemetry, summary and insertion checks. No worker consumed restored data. test_bad_archive covers invalid input. See [recovery limitations](BACKUP_AND_RECOVERY.md).

## B53 through B58. Regression and CI

Local Windows 11, Python 3.11.18, Compose 5.8.1. CI YAML parsed with read-only contents permission, no persisted checkout credentials, Python dependency cache, 25 minute timeout and JUnit upload. Hosted execution is pending. Code and documentation pattern checks found no matching private-key or common token signatures. Git tracked no private .env, PEM or key files. Docker uses an allowlist and excludes private data. This is a targeted review, not an exhaustive security audit.

|Check|Before|After|
|---|---|---|
|Offline|212 passed|227 passed, 59.33 s|
|Combined overrides|Six previously reported failures|227 passed, 78.94 s|
|PostgreSQL and Redis|219 passed|235 passed, 70.11 s|
|Black, Ruff, mypy|Pass, 102 typed|Pass, 107 typed|
|Dependencies|160 compatible|160 compatible|
|FastAPI and dashboard|Existing regression coverage|Local startup, shutdown, health and unsigned webhook 401, dashboard tests|
|Worker and Docker|Prior Phase 3 evidence|Fresh builds, restart, fleet probe, expiry and persistence passed|
|Load and restore|No comparable Part B measurement|Synthetic load, dependency pauses and isolated restore passed|

Each full suite produced 16 upstream deprecation warnings. Compilation passed. Retry details are in [blockers](BLOCKERS.md).

## B60. File inventory and handover

Created under app/ are storage/backup.py and worker_health.py. Other additions are evaluation/benchmark/recovery.py, tests/rehearsal.py, tests/test_production.py, deployment/verify.py, deployment/production.yml, deployment/production.env.example, deployment/Caddyfile, docs/OPERATIONS.md, docs/MONITORING.md, docs/LOAD_TESTING.md, docs/BACKUP_AND_RECOVERY.md and this report. Private rehearsal outputs, snapshots and the derived artifact stay local.

Modified under app/ are main.py, worker.py, api/middleware/request_id.py, api/routes/operations.py, api/routes/webhook.py, core/config.py, core/logging.py, github/client.py, review/llm_reviewer.py, schemas/webhook.py, services/review_service.py, storage/database.py, storage/jobs.py and storage/maintenance.py. Other changes are dashboard/benchmarks.py, dashboard/operations.py, evaluation/benchmark/__main__.py, tests/conftest.py, tests/test_workflow.py, pytest.ini, docker-compose.yml, .github/workflows/ci.yml, AGENTS.md, README.md and docs/ARCHITECTURE.md, BLOCKERS.md, DECISIONS.md, DEPLOYMENT.md and TROUBLESHOOTING.md. No existing work was deleted.

The 60 local checks supplement Phase 4 reproducibility, reporting, dashboard, regression, installation, architecture, deployment and end-to-end validation. They do not close independent ground truth, genuine measurements, user acceptance or the final project gate. All 12 Part B manual checks remain external. See [ordered handover](OPERATIONS.md).

The final code repeat in snapshots/rehearsal-10920f1f698d4b459f82584fd5696b28 confirmed identical job and restore counts. Archive SHA-256 was f591e07ca40011e4a9ebeeff8d9438f753fd1a74deaf924683c11f1f2724e5d7. Checksum, restore and insert all passed.

PART B IMPLEMENTATION COMPLETE — EXTERNAL VERIFICATION PENDING
