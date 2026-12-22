# Release checklist and independent walkthrough

## Local verification

Use a fresh PowerShell window at the root with the existing Python 3.11 environment and a local Docker Desktop Linux engine. Stop at any nonzero exit. The service runner provisions volatile services. The full operations guide covers the optional offline wheel cache and isolated Compose smoke.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
$env:TEST_POSTGRES = $null
$env:TEST_REDIS = $null
.\format.cmd --check
& $p -m ruff check app tests dashboard evaluation deployment/verify.py
& $p -m mypy app tests dashboard evaluation
& $p -m compileall -q app tests dashboard evaluation deployment
uv pip check --python $p
& $p -m pytest -q
& $p tests/run_services.py --durations=6
git diff --check
~~~

## Independent dashboard review

Use this local command from the root to launch a separate process with application settings cleared and a fresh temporary working directory. It does not change the owner's settings, access the operating database or grant access to authenticated data. This deliberately exercises only the local workspace. Existing local reports are read from the checkout. Keep the browser private.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
& $p -c "import os,sys,tempfile,subprocess,pathlib; from app.core.config import Settings; env={k:v for k,v in os.environ.items() if k.lower() not in Settings.model_fields}; work=tempfile.mkdtemp(); env['REVIEW_METRICS_DB_PATH']=str(pathlib.Path(work)/'empty.sqlite3'); app=pathlib.Path('dashboard/dashboard_app.py').resolve(); sys.exit(subprocess.call([sys.executable,'-m','streamlit','run',str(app),'--server.address=127.0.0.1','--server.headless=true','--browser.gatherUsageStats=false'],cwd=work,env=env))"
~~~

Open the loopback URL printed by Streamlit. Select Reviews for the empty state, then Benchmarks. Inspect v1-baseline, v1-mock and v1-ablation. Confirm distinct mode labels, matrix orientation, missing measurements and configuration changes. On the owner's checkout compare partB-derived against the [verification report](FINAL_VERIFICATION_REPORT.md). On a clean release this private comparison is absent. Stop with Ctrl+C.

For authenticated review, use only an independently approved test API with synthetic history and expiring repository grants. Set DASHBOARD_API_URL in a dedicated test environment. Start the dashboard there with the normal command below. The test API must be running already. Enter a token in the password widget only.

~~~powershell
& $p -m streamlit run dashboard/dashboard_app.py --server.address 127.0.0.1 --browser.gatherUsageStats=false
~~~

- [ ] Confirm an allowed repository, readiness, retained totals and recent page scope. Exercise PR, status, model and date filters. Inspect a complete review with zero findings and a partial one.
- [ ] Compare unavailable cost, configured zero, commercial and Build prototype examples when fixtures support them. Check feedback, worker age and retries.
- [ ] Confirm invalid or revoked access and unauthorized repositories clear the previous display. Do not capture token input or private history.
- [ ] Review light and dark themes, narrow windows and keyboard navigation. Inspect status text, table scroll and long labels.
- [ ] Capture genuine screenshots of the empty state, a clearly labeled mock comparison, the matrix and synthetic scoped history if authorized. Hide the sidebar, account identifiers, local paths, commit IDs and private findings. Review each image before sharing. Retain the mode and sample size in captions. No screenshot has been fabricated.

## Review before staging

The following inventory lists the working-tree delta, including pre-existing work. Keep the already tracked license, example config, historical public reports, frozen corpora and required fixtures. The 32 original untracked files include required imports and CLI entry points. All five new Part C documents belong with this release. Use the list to construct narrow path batches only after individual review.

- Keep local only all private environment files, key material, operational databases, logs, dumps, wheels, caches, review previews, recovery copies, diagnostic ZIPs, raw model output and evaluation/artifacts. Verify tracked status separately because ignore rules do not untrack files.
- Manually review the two synthetic credential-pattern hits in evaluation/dataset/vulnerable_snippets.json without printing values. Preserve this frozen fixture. Review notebook outputs, historical JSON and chart provenance, the public templates, CI permissions, and existing diagnostic reports for release approval. See the [audit](REPOSITORY_AUDIT.md).
- Review changes separately from HEAD and the already-ahead local commit. Confirm the intended target with the owner. Never use bulk staging or force-add. After authorization only, use git add -- followed by reviewed, literal file paths from one batch. Reinspect staged names, whitespace, secrets and diff privately. No staging or publication was performed.
- Rebuild from the reviewed candidate, rerun both suites, check the documentation links, review the screenshot permissions and obtain owner sign-off. Hosted CI, publication and deployment are separate approvals. See [operations](OPERATIONS.md).

~~~powershell
git status --short --branch -uall
git diff --stat
git diff --cached --name-status
git diff --cached --check
~~~

## Modified tracked paths (58)

**.github**

~~~text
.github/workflows/ci.yml
~~~

**Root**

~~~text
.env.example
.gitignore
AGENTS.md
README.md
docker-compose.yml
pytest.ini
requirements-dev.txt
~~~

**app**

~~~text
app/ai/config.py
app/ai/providers.py
app/ai/validation.py
app/api/middleware/request_id.py
app/api/routes/operations.py
app/api/routes/webhook.py
app/core/config.py
app/core/logging.py
app/github/auth.py
app/github/client.py
app/main.py
app/review/line_mapper.py
app/review/llm_reviewer.py
app/review/prompt_builder.py
app/schemas/review.py
app/schemas/webhook.py
app/services/review_service.py
app/storage/database.py
app/storage/jobs.py
app/storage/maintenance.py
app/storage/metrics_store.py
app/worker.py
~~~

**dashboard**

~~~text
dashboard/benchmarks.py
dashboard/dashboard_app.py
dashboard/operations.py
~~~

**docs**

~~~text
docs/AI_ARCHITECTURE.md
docs/API_DOCUMENTATION.md
docs/ARCHITECTURE.md
docs/BLOCKERS.md
docs/DATASET_CARD.md
docs/DECISIONS.md
docs/DEPLOYMENT.md
docs/EVALUATION_METHODOLOGY.md
docs/FAILURE_ANALYSIS.md
docs/NVIDIA_NIM_COMPATIBILITY.md
docs/PROMPT_MANAGEMENT.md
docs/TROUBLESHOOTING.md
~~~

**evaluation**

~~~text
evaluation/benchmark/__main__.py
evaluation/benchmark/corpus.py
evaluation/benchmark/pipeline.py
evaluation/benchmark/report.py
evaluation/benchmark/scoring.py
evaluation/evaluate.py
~~~

**tests**

~~~text
tests/conftest.py
tests/test_ai_integration.py
tests/test_dashboard.py
tests/test_jobs.py
tests/test_nim.py
tests/test_storage.py
tests/test_workflow.py
~~~

## Required untracked paths (37)

**app**

~~~text
app/ai/structured.py
app/review/anchored.py
app/review/evidence.py
app/review/numbered.py
app/storage/backup.py
app/worker_health.py
~~~

**deployment**

~~~text
deployment/Caddyfile
deployment/production.env.example
deployment/production.yml
deployment/verify.py
~~~

**docs**

~~~text
docs/BACKUP_AND_RECOVERY.md
docs/BENCHMARK_GUIDE.md
docs/FINAL_VERIFICATION_REPORT.md
docs/INLINE_CONTRACT_DIAGNOSTICS.md
docs/LIVE_REVIEW_DIAGNOSTICS.md
docs/LOAD_TESTING.md
docs/MONITORING.md
docs/OPERATIONS.md
docs/PART_A_REPORT.md
docs/PART_B_REPORT.md
docs/PART_C_REPORT.md
docs/PROJECT_EVOLUTION.md
docs/RELEASE_CHECKLIST.md
docs/REPOSITORY_AUDIT.md
docs/STRUCTURED_OUTPUT_DIAGNOSTICS.md
~~~

**evaluation**

~~~text
evaluation/benchmark/audit.py
evaluation/benchmark/historical.py
evaluation/benchmark/recovery.py
~~~

**tests**

~~~text
tests/rehearsal.py
tests/test_anchored_evidence.py
tests/test_build_budget.py
tests/test_inline_contract.py
tests/test_maturity.py
tests/test_numbered_diff.py
tests/test_production.py
tests/test_review_diagnostics.py
tests/test_structured_output.py
~~~
