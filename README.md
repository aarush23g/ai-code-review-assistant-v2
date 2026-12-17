# AI Code Review Assistant

Reviewers need to find consequential changes without chasing comments on untouched lines. This Python GitHub App prepares a summary and inline suggestions, checks each location against the diff and records review outcomes. Dry run is the default. Publishing requires explicit authorization, write permission and a matching repository allowlist.

**Local evidence** includes FastAPI, Streamlit, PostgreSQL, Redis and the worker. No hosted deployment, production adoption, live model accuracy or voluntary user acceptance is established. See the [final project report](docs/FINAL_PROJECT_REPORT.md).

## Review workflow

~~~mermaid
flowchart LR
  GitHub[GitHub signed PR] --> API[FastAPI]
  API -->|production| SQL[(PostgreSQL job queue)]
  SQL --> Worker[Background workers]
  Worker --> Review[ReviewService]
  API -->|local task| Review
  Review --> Context[Diff and ranked context]
  Context --> AI[Prompt budget and routing]
  AI --> Cache[(Redis or process cache)]
  AI --> Providers[OpenAI / NIM / Anthropic / Ollama]
  Providers --> Check[Schema, evidence and duplicate checks]
  Cache --> Check
  Check --> DB[(PostgreSQL or SQLite runs)]
  Check --> Preview[Preview or authorized comments]
  API --> DB
  UI[Streamlit] -->|scoped bearer| API
  DB -->|local only| UI
  Reports[Local benchmark exports] --> UI
~~~

1. Verify the HMAC signature, action, installation and repository. A 202 acknowledges acceptance or an ignored action.
2. In durable mode a worker claims a SQL lease and reads current PR state. The development path can use FastAPI BackgroundTasks.
3. Read base policy and head content, filter changed files and map added lines. Rank supporting context and fit prompts into a model budget.
4. Normalize summary and inline responses, verify evidence and consolidate duplicates. Save metrics and optionally previews. Developers can review findings and provide authenticated feedback.

Python 3.11, Pydantic, HTTPX, Uvicorn, psycopg, SQLite, Redis and Streamlit power the application. Source lives under app/api, app/services, app/review, app/ai and app/storage. See [architecture](docs/ARCHITECTURE.md), [AI details](docs/AI_ARCHITECTURE.md), dashboard/, tests/, evaluation/benchmark/, evaluation/quality_v1/ and docs/.

## Windows quick start

From the repository root with uv available. Skip environment creation if .venv-review already exists.

~~~powershell
if (!(Test-Path .venv-review)) { uv venv --managed-python --python 3.11 .venv-review }
$p = '.\.venv-review\Scripts\python.exe'
uv pip install --python $p -r requirements-dev.txt
uv pip check --python $p
& $p -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
~~~

In another terminal run the following. Open http://127.0.0.1:8501/?view=benchmark for the local benchmark explorer.

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/health
.\.venv-review\Scripts\python.exe -m streamlit run dashboard/dashboard_app.py --server.address 127.0.0.1
~~~

The [three-minute demo](docs/DEMO_GUIDE.md) uses only synthetic inputs, mock responses and disposable storage. For the existing signed dry-run test use python -m pytest -q tests/test_workflow.py::test_dry_run in the project environment.

## Configure and deploy locally

Use .env.example as a reference. Never overwrite private settings. Dry run prevents comment writes, but configured providers may still charge and receive code on real events.

| Setting | Purpose |
|---|---|
| GITHUB_APP_ID, GITHUB_PRIVATE_KEY_PATH, GITHUB_WEBHOOK_SECRET | GitHub App installation, read-only private key mount and signed events. Subscribe to pull_request with minimum PR and content permissions. |
| ALLOWED_REPOSITORIES, PUBLISH_REVIEWS | JSON array such as ["org/demo"]. Required in production. Leave publishing false. |
| AI_ROUTES, AI_CACHE_ENTRIES, SHARED_CACHE | Operator-approved [models](docs/LLM_PROVIDER_GUIDE.md), optional caching and [cost tracking](docs/AI_COST_TRACKING.md). |
| REVIEW_OUTPUT_DIR | Opt-in dry-run preview path. Protect any source excerpts. |
| MAX_FILE_BYTES, MAX_PATCH_CHARS, MAX_REVIEW_FILES, MAX_REVIEW_CHUNKS | Default limits 250000 bytes, 12000 characters, 20 files and 12 chunks. |
| MAX_INLINE_COMMENTS, MIN_INLINE_SEVERITY, MIN_INLINE_COMMENT_CONFIDENCE | Defaults 3, low and 0.85. Base .aireview.yml can set policy and ignored_paths. |
| ACCESS_GRANTS, DATABASE_URL, REDIS_URL, DURABLE_QUEUE | Scoped tokens, database and worker configuration. See [deployment](docs/DEPLOYMENT.md). |

With Docker Desktop running, privately set POSTGRES_PASSWORD to a persistent random hex value in the host environment. Use a fresh Compose project for testing.

~~~powershell
docker compose config --quiet
docker compose build
docker compose up -d --wait
docker compose ps
~~~

See [installation, migrations and recovery](docs/DEPLOYMENT.md) for offline Linux wheels, worker startup and rollback. The Compose dashboard uses the protected API. GET /ready checks infrastructure. Inspect /docs locally for the API. Send GitHub events to POST /webhooks/github. Use X-Job-ID with GET /repos/{owner}/{name}/jobs/{key}. Read [API contracts](docs/API_DOCUMENTATION.md) before setting up access.

## Evaluation

The [versioned dataset](docs/DATASET_CARD.md) has 20 synthetic changes in four languages. Ground truth is provisional. The [scorer](docs/EVALUATION_METHODOLOGY.md) matches findings once by location, category and diagnostic terms. Failed calls do not become predictions. A separate confusion matrix counts flagged clean cases.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
$id = Get-Date -Format 'yyyyMMdd-HHmmss'
& $p -m evaluation.benchmark --mode offline --split all --run-id "$id-check"
& $p -m evaluation.benchmark --mode baseline --split all --run-id "$id-ruff"
& $p -m evaluation.benchmark --mode mock --dataset smoke --run-id "$id-fixture"
~~~

Ruff matched three of seven references on eight Python changes. Twelve changes were outside its language scope. Finding precision was 3/3, recall 3/7 and F1 0.60. Both clean Python cases were unflagged. These results describe only three lint rules on this small slice. The historical 84-case May evaluation failed before inference. June runs were simulated. [Results and commands](docs/BENCHMARK_RESULTS.md) · [Historical audit](docs/EVALUATION_AUDIT.md) · [Failure analysis](docs/FAILURE_ANALYSIS.md).

![Actual Streamlit dashboard showing the provisional Ruff baseline](docs/images/benchmark.png)

The original evaluation.evaluate, evaluation.metrics and evaluation.visualize entry points remain available. Legacy evaluation can send data externally. Use the offline runner above unless separately authorized. Keep historical files immutable.

## Testing

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
& $p -m pytest -q
.\format.cmd --check
& $p -m ruff check app tests dashboard evaluation
& $p -m mypy app tests dashboard evaluation
& $p tests/run_services.py --durations=6
~~~

The last command requires Docker and starts disposable services. [Troubleshooting](docs/TROUBLESHOOTING.md) covers Windows caches, timeouts and warnings.

## Limitations and next work

Lexical retrieval can miss dependencies. Line evidence cannot prove meaning. A worker crash can repeat work and jobs read current PR state. Validate labels independently, obtain approval for bounded provider studies and conduct [voluntary testing](docs/USER_TESTING_GUIDE.md) before reporting real quality or feedback. Hosted CI and deployment remain unverified.

Developed by Aarush. [MIT license](LICENSE).
