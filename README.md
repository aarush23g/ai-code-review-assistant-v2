# CodeSaver AI · AI Code Review Assistant

A Python GitHub App that reviews pull requests, checks proposed comments against changed lines and records the evidence behind each run. Publishing is off by default. A preview shows the summary and proposed inline comments.

**Local verification.** The offline suite passed 232 tests. The full suite including PostgreSQL and Redis passed 240. Hosted deployment, CI for this revision and live review publication remain unverified. Start with the [verification report](docs/FINAL_VERIFICATION_REPORT.md) or the [demo guide](docs/DEMO_GUIDE.md).

## Dashboard

![Repository dashboard showing 13 reviews, including seven completed, four partial and two failed](docs/screenshots/dashboard-overview.webp)

The dashboard separates repository totals from the filtered review history. These 13 demo reviews span several development versions.

<details>
<summary>Inspect the seven completed reviews and a selected pull request</summary>

![Completed reviews with token counts, latency and inline findings for pull request 3](docs/screenshots/review-history.webp)

The selected review recorded three summary issues and two inline findings. Repository names have been hidden.

</details>

## From diff to review

A plausible suggestion on an unchanged line wastes reviewer time. CodeSaver AI narrows the context to the change, tracks the reviewed commit and checks the model's response before allowing a comment.

~~~mermaid
flowchart LR
  GH[Signed GitHub event] --> API[FastAPI]
  API --> DB[(PostgreSQL jobs)]
  DB --> W[Worker]
  API --> Local[Local background task]
  W --> R[Review service]
  Local --> R
  R --> C[Diff and ranked context]
  C --> M[Model adapter]
  M --> V[Schema and evidence checks]
  V --> P[Preview or gated publication]
  V --> T[(Review telemetry)]
  UI[Streamlit] --> API
  API --> T
~~~

1. Verify the signature, event, installation and repository. Production queues the delivery before acknowledgment.
2. Fetch the PR head and changed files. Filter, chunk and rank context within the configured budget.
3. Generate the summary and inline suggestions with versioned prompts. Validate structure, evidence, line coordinates and duplicates.
4. Keep an incomplete inline review visibly partial. Publication requires a complete review, explicit authorization and a current commit.
5. Inspect outcomes, model usage, pricing basis, feedback and queue health in the dashboard.

The backend uses Python 3.11, FastAPI, Pydantic and HTTPX. SQLite supports local use. PostgreSQL, Redis and a separate worker support durable processing. Provider adapters cover OpenAI, NVIDIA NIM, Anthropic and Ollama. See [current architecture](docs/ARCHITECTURE.md#current-implementation-maps) and [provider setup](docs/LLM_PROVIDER_GUIDE.md).

## What the measurements show

A historical NVIDIA NIM experiment used Nemotron 3.5 Lightning 30B A3B and prompt quality-2.3. Two configurations ran against 20 synthetic changes across Python, JavaScript, TypeScript and Java. Only **17 cases** had two successful results.

The baseline used raw patches without retrieval or downstream comment filters. The improved configuration used numbered lines, ranked context and production filters. Both used the same model and prompt version. The comparison measures these changes together.

These are **case-level detection scores**. A case counts as flagged if the summary or inline review raises any issue. A flag on a defective case can still identify the wrong defect or line.

|Configuration|Precision|Recall|F1|Accuracy|
|---|---:|---:|---:|---:|
|Baseline|100.00%|45.45%|62.50%|64.71%|
|Improved|87.50%|63.64%|73.68%|70.59%|

The improved configuration detected two more positive cases and added one false positive. Two partial results and one interrupted attempt limit interpretation. Labels are provisional. The separate 84-case historical corpus is outside this comparison. See [methodology](docs/EVALUATION_METHODOLOGY.md), [dataset card](docs/DATASET_CARD.md) and [limitations](docs/FAILURE_ANALYSIS.md).

A local synthetic rehearsal accepted 195 submissions and completed 186 jobs after coalescing nine duplicates. A separate database restore passed integrity checks. [Load results](docs/LOAD_TESTING.md) measure HTTP and queue behaviour with mocked reviews. They cannot predict live inference throughput.

<details>
<summary>Inspect the NVIDIA benchmark results and the three excluded cases</summary>

![NVIDIA comparison across 17 paired cases with the confusion counts and exclusions for Q12, Q15 and Q18](docs/screenshots/benchmark-comparison.webp)

The saved checkpoints account for 81 requests and 98,675 tokens. One interrupted attempt left total usage unknown.

</details>

## Try it offline

Use a clean checkout with Python 3.11 and uv. In PowerShell, create the environment only if missing.

~~~powershell
if (-not (Test-Path .\.venv-review\Scripts\python.exe)) {
    uv venv --python 3.11 .venv-review
}
$p = '.\.venv-review\Scripts\python.exe'
uv pip install --python $p -r requirements-dev.txt
uv pip check --python $p
$env:TEST_POSTGRES = $null
$env:TEST_REDIS = $null
& $p -m pytest -q tests/test_workflow.py::test_dry_run
& $p -m streamlit run dashboard/dashboard_app.py --server.address 127.0.0.1 --browser.gatherUsageStats=false
~~~

On Linux use .venv-review/bin/python. In a clean local configuration, choose **Benchmarks** and compare the bundled Ruff and mock reports. The Reviews workspace reads local history. With production or authenticated settings it requires the scoped API and never falls back to local history. [Dashboard walkthrough and screenshot checklist](docs/RELEASE_CHECKLIST.md).

For API development in a separate terminal, use the following in a clean environment with ingress disabled.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
$env:WEBHOOK_ENABLED = 'false'
$env:PUBLISH_REVIEWS = 'false'
& $p -m uvicorn app.main:app --host 127.0.0.1 --no-access-log
~~~

Check /health and /ready. For tests run the following from the root. The second command needs a local Docker engine.

~~~powershell
& $p -m pytest -q
& $p tests/run_services.py --durations=6
~~~

## Configuration and operations

Use [.env.example](.env.example) as a reference. Keep real credentials outside version control. Configure a GitHub App with a read-only private key mount, webhook secret, explicit repository allowlist and minimum required permissions. Expose only the signed POST webhook through a trusted HTTPS proxy. Keep the dashboard, database and cache private.

Publishing defaults off. A dry-run review can still send code to a provider and incur charges. Get authorization before enabling ingress or external inference. Missing pricing stays unknown. Never replay an uncertain write or inference attempt without reconciliation.

For the five-service Docker rehearsal use [PowerShell operations](docs/OPERATIONS.md). Its offline build requires the trusted Linux wheel cache. For a new host follow [deployment](docs/DEPLOYMENT.md), [monitoring](docs/MONITORING.md) and [recovery](docs/BACKUP_AND_RECOVERY.md). The deployment reference is single-host. Remote comments and SQL writes cannot commit atomically.

## Repository guide

|Path|Purpose|
|---|---|
|app/|API, GitHub integration, AI pipeline, worker and storage|
|dashboard/|Streamlit review and evaluation workspaces|
|evaluation/|Frozen inputs, scoring, reports and recovery tools|
|tests/|Offline tests, disposable service runner and synthetic rehearsals|
|deployment/|Compose override, proxy template and isolated verifier|
|docs/|[Evolution](docs/PROJECT_EVOLUTION.md), [API](docs/API_DOCUMENTATION.md), [benchmark guide](docs/BENCHMARK_GUIDE.md) and [release evidence](docs/PART_C_REPORT.md)|

## Credits and license

Aarush Garg developed the V2 extensions for provider routing, evidence validation, durable processing, evaluation and dashboard monitoring.

The original project is distributed under the [MIT license](LICENSE). Copyright (c) 2026 Aarush Gupta.
