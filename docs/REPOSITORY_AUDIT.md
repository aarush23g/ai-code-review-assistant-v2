# Repository audit · Part C

The starting checkout on main was one commit ahead of its local origin/main reference. HEAD was 0440a47fd46403b3cc02a32cb5382f425d849ede. The index was empty of changes. There were 57 modified paths and 32 untracked files. The private snapshot state.json records the original inventory. [Release checklist](RELEASE_CHECKLIST.md) lists the final paths.

## Method and boundaries

Reviewed 209 tracked and nonignored paths, including 108 Python files. Checked Python syntax trees and import references against module names, strings, direct file references, CLI invocations, FastAPI registration, Streamlit mode dispatch, pytest discovery, container commands and workflow steps. Inspected imports inside functions and runtime selection of providers, prompts, optional adapters and benchmark runners. A missing import edge alone says little about entry points, notebooks, migration utilities or files opened by path. No untrusted fixture code was run. Local secrets and operational databases are outside the source audit.

|Path or group|Classification and purpose|Dependencies and references|Evidence and action|Removal risk|
|---|---|---|---|---|
|app/main.py, app/api, app/core|Production ingress, validation, scoped endpoints|FastAPI, Settings, HTTP middleware and registered routers|test_routes, test_permissions and Compose probes. Keep.|Critical|
|app/github, app/services, app/review, app/schemas|PR retrieval, review, comment handling and data contracts|HTTPX, JWT, Pydantic, ReviewService and webhook handler|test_workflow and test_github. Keep the repository comment helper too.|Critical|
|app/ai|Model adapters, budget, retrieval, parsing and usage|Provider registry, llm_reviewer, cache, prompt builder|test_ai, test_build_budget, structured tests. Keep.|Critical|
|app/storage, app/worker.py, app/worker_health.py|Database adapter, migrations, lease processing and probes|SQLite, psycopg, Redis and Compose commands|Service tests and health probe. Keep.|Critical|
|app/storage/migrate.py, app/storage/backup.py|Administrative CLI entry points|Deployment guide, PostgreSQL tools and rehearsal harness|Independent entry points. Keep even when absent from API imports.|High|
|dashboard/dashboard_app.py, operations.py, benchmarks.py|Dashboard and scoped UI|Streamlit, pandas, httpx, local report loader and API telemetry projection|AppTest and Dockerfile dashboard command. Keep.|High|
|evaluation/benchmark, evaluation/quality_v1|Evaluation tooling and frozen versioned corpus|Module CLI, audit, corpus digest, scoring, report and recovery|test_maturity and integrity checks. Keep all inputs, annotations and manifest.|Critical|
|evaluation/evaluate.py, metrics.py, paired.py, visualize.py, dataset/|Legacy evaluation and fixtures|Original regression tests, plotting and dashboard loader|Historical 59 positive and 25 clean cases. Preserve independently of quality scoring.|High|
|evaluation/reports, evaluation/results, notebooks|Historical evidence and analyses|Bundled dashboard selectors, test_regression, plotting and notebook references|Preserve originals and hashes. Review before redistribution.|High|
|evaluation/simulate_benchmark.py|Optional simulator, limited references|Standalone analysis script outside live evaluation|Retain as historical tooling. Do not use simulations as genuine evidence.|Medium|
|tests, examples, pytest.ini, format.cmd|Fixtures, tests, opt-in rehearsals, sample repository config and Windows formatting|conftest, disposable Docker runner, README and CI|Both suites pass. Keep intentional test-only dependencies.|High|
|docs, AGENTS.md, README.md, LICENSE|Documentation, historical evidence and attribution|Relative links, phase reports and handover|Preserve provenance and outstanding gates.|High|
|Dockerfile, docker-compose.yml, deployment, .github/workflows/ci.yml|Build and deployment infrastructure|BuildKit wheel directory, role commands, health checks and runner|Keep the wheel directory README. Wheels themselves stay local.|High|
|.env.example, .gitignore, .dockerignore, .gitattributes, pyproject.toml, requirements files|Build and configuration inputs|Settings, pip, uv, Black, Ruff and mypy|Keep public templates and manifest pins. Never substitute real settings.|High|
|snapshots, backups, data, review_previews, evaluation/artifacts|Private generated evidence|Local recovery and owner experiments|Exclude from release. Preserve the interrupted Q18 marker.|Critical to owner|
|Virtual environments, caches, local wheels, diagnostics ZIP|Local generated files|Existing developer tooling and offline builds|Keep private. No cleanup during closure.|Variable|
|app/api/routes/metrics.py|Potentially unused legacy router|No registration or direct reference found. app/main.py serves the protected process endpoint.|External imports uncertain. Keep pending owner review.|Medium|
|assets/*.png and evaluation/results/*.png|Duplicate chart candidates|Matching SHA-256 by filename for both pairs|Notebook or external path references may exist. Keep.|Medium|

## Dependency and portability review

Python 3.11.18 ran all local checks. The dashboard imports pandas directly. It now declares the installed 2.3.3 release in requirements-dev.txt. Streamlit also supplies pandas in the existing Docker dashboard dependency tree. The API image does not load dashboard modules. Runtime and development manifests overlap on pytest, pytest-asyncio, Black, Ruff and mypy with consistent pins. Review future packaging separately. Preserve tenacity, orjson and aiosqlite pending direct, transitive and optional consumer checks. PyJWT imports as jwt, PyYAML as yaml and the PostgreSQL binary extra as psycopg. A compatible environment is not a fully locked supply chain.

Windows uses format.cmd and the virtual environment Scripts directory. Linux CI uses Python module commands. Local Docker built Linux images. Native Linux CI remains external. Use repository-root paths for evaluation and migration commands. The release candidate checks untracked modules without using the working Git index.

## Proposed deletion list for separate approval

No deletion recommended now. Investigate only the unregistered metrics router and the two duplicate image pairs (cost_quality_tradeoff.png and radar_chart.png) after confirming downstream imports, linked paths and archival obligations. The simulator is a standalone tool and remains outside the deletion list. Do not remove private evidence or the original datasets.
