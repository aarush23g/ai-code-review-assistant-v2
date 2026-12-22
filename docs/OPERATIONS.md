# Part B operator handover

## 1. Local PowerShell preflight and regression

Use a new PowerShell window in the repository root with the existing Python 3.11 environment, uv, local Docker Desktop Linux engine, BuildKit cache, trusted Linux wheels in deployment/wheels and local PostgreSQL 16 and Redis 8 Alpine images. Confirm a local Docker context and no remote engine overrides. Stop at any nonzero result. No private environment file is needed. Tests isolate application settings. The service runner creates its own databases.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
$env:TEST_POSTGRES = $null
$env:TEST_REDIS = $null
& $p --version
docker context show
docker compose version
& $p -c "from app.core.config import Settings; import os; os.environ.clear(); Settings(_env_file=None).validate_runtime(); print('Development defaults OK')"
& $p -m pytest -q tests/test_production.py
.\format.cmd --check
& $p -m ruff check app tests dashboard evaluation deployment/verify.py
& $p -m mypy app tests dashboard evaluation
& $p -m compileall -q app tests dashboard evaluation deployment
uv pip check --python $p
& $p -m pytest -q
& $p tests/run_services.py --durations=6
~~~

## 2. Start and inspect the isolated stack

In the first window run the following. This builds offline with the local wheel cache, starts five services under a random project, checks probes and non-root users, restarts services, verifies persistence and holds the restarted stack. No integration credentials or grants are provisioned. Do not substitute a normal Compose startup.

~~~powershell
$env:HOLD_STACK = '1'
& $p deployment/verify.py
~~~

Wait for the port printout. Open another PowerShell window at the same root. Enter the project name and ports printed by the first window. The dashboard runs automatically. Its unauthenticated state is expected.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
$project = Read-Host 'Project starting with verify'
if ($project -notmatch '^verify[a-f0-9]{12}$') { throw 'Unexpected project' }
$apiPort = [int](Read-Host 'API port')
$uiPort = [int](Read-Host 'Dashboard port')
$filter = "label=com.docker.compose.project=$project"
docker ps --filter $filter
$worker = docker ps --filter $filter --filter 'label=com.docker.compose.service=worker' -q
$pg = docker ps --filter $filter --filter 'label=com.docker.compose.service=postgres' -q
$redis = docker ps --filter $filter --filter 'label=com.docker.compose.service=redis' -q
Invoke-RestMethod "http://127.0.0.1:$apiPort/health"
Invoke-RestMethod "http://127.0.0.1:$apiPort/ready"
docker exec $worker python -m app.worker_health
docker exec $pg pg_isready -U review -d reviews
docker exec $pg psql -U review -d reviews -c 'SELECT * FROM worker_health'
docker exec $redis redis-cli ping
Invoke-RestMethod "http://127.0.0.1:$uiPort/_stcore/health"
Start-Process "http://127.0.0.1:$uiPort"
~~~

## 3. Disposable load, backup and restore

These independent runs use new containers, never the held stack. The backup scenario also restores, checks integrity and verifies a write. For one combined rehearsal use the all scenario instead of separate runs. Keep archives private.

~~~powershell
& $p tests/rehearsal.py load
if ($LASTEXITCODE) { throw 'Load rehearsal failed' }
$load = Get-ChildItem snapshots -Directory -Filter 'rehearsal-*' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content (Join-Path $load.FullName 'results.md')
& $p tests/rehearsal.py backup
if ($LASTEXITCODE) { throw 'Recovery rehearsal failed' }
$backup = Get-ChildItem snapshots -Directory -Filter 'rehearsal-*' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content (Join-Path $backup.FullName 'results.json')
~~~

## 4. Inspect existing local benchmark evidence

These commands require the owner's original local artifacts. The first is read-only. The second creates a fresh derived folder. Neither invokes a model.

~~~powershell
$first = 'paired-20261220-193311'
$next = 'paired-20261220-193311-remaining9'
& $p -m evaluation.benchmark.recovery $first $next
$name = 'derived-' + [guid]::NewGuid().ToString('N')
& $p -m evaluation.benchmark.recovery $first $next --derive $name
Get-Content "evaluation/artifacts/$name/derived.json"
~~~

Preserve locks, started markers, temporary files, original plans and checkpoints. Confirm the original process has stopped. A missing result after start has unknown use. Do not clear markers, force resume or charge another attempt. Compare configurations, revisions, cases and hashes. Investigate incompatible or duplicate evidence separately. Any new inference needs a separate approved plan and budget covering only eligible work.

## 5. Prepare publication and hosting locally

Run mocked publication tests and validate the override using the public template as a placeholder only. Do this in the second, disposable shell. Do not start a stack using this placeholder.

~~~powershell
& $p -m pytest -q tests/test_workflow.py -k 'publication or mock_write or publish or partial'
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString('N')
$env:BACKEND_ENV_FILE = 'deployment/production.env.example'
$env:APP_KEY_FILE = (Resolve-Path deployment/production.env.example).Path
docker compose --env-file deployment/production.env.example -f docker-compose.yml -f deployment/production.yml config --quiet
~~~

**Separate approval required for every live step.** Select a disposable private repository and controlled PR. Scope the App installation to it, with metadata and contents read, pull requests read/write and only necessary comment permissions. Provision a strong shared secret, read-only key mount and expiring scoped access. Keep publication off. Obtain independent approval for code transfer and inference cost even for dry runs. Verify HTTPS signature rejection, delivery ID, repository, job, SHA and completed findings first. For the authorized publication window enable publishing on the approved stack only, recreate API and worker, deliver a fresh reviewed commit and compare the summary marker and inline RIGHT positions with its SHA. Verify stored comment IDs, redelivery suppression and stale-head rejection. Disable publication, recreate both services and reconcile all ambiguous outcomes. Do not automatically repeat a provider call. See [deployment](DEPLOYMENT.md) for host setup.

## 6. Hosted CI only after an independently authorized push

With authenticated GitHub CLI in the correct repository, match the run to the approved main commit. Inspect failure logs privately and verify both JUnit artifacts within seven days.

~~~powershell
gh run list --workflow ci.yml --branch main --limit 5
$run = Read-Host 'Approved run ID'
gh run view $run
gh run watch $run --exit-status
~~~

## 7. Stop the verification stack

Press Enter in the first window. The script runs project-specific down without deleting volumes. In the second window confirm no running container remains, then close both temporary shells. Never run an unscoped down against another project.

~~~powershell
docker ps --filter $filter
~~~
