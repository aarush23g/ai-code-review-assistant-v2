# Phase 4 | Evaluation and final validation

**Authorized and in progress. 23/38 verified.** Local implementation and verification finished. External validation and independent evidence remain pending. See [project verdict](FINAL_PROJECT_REPORT.md), [baseline](PRE_PHASE_4_BASELINE.md), [results](BENCHMARK_RESULTS.md) and [retry record](BLOCKERS.md).

## Gate

- Original 64 cases passed in a separate desktop selection. Offline pytest passed 87 tests in 12.72 seconds. The full Docker service harness passed 92 in 17.64 seconds, including 12 Phase 4 tests and PostgreSQL, Redis, queue, recovery, authentication and isolation coverage. Both final suites emitted 16 warnings from Starlette/AnyIO, Streamlit/Altair and Matplotlib/Pyparsing. No warning suppression or assertion changes.
- Black via format.cmd --check, Ruff, mypy and compileall passed for app, tests, dashboard and evaluation. Mypy and Black covered 88 Python files. uv pip check verified 160 compatible packages. A separate fresh uv environment under .venv/p4fresh passed dependency checks, imports and 17 benchmark and original regression tests. Existing .venv-review retained.
- Uvicorn served /, /health and /openapi.json with 200 and rejected unsigned events with 401. Startup and shutdown passed. Docker project p3verifyeda8158b built with PIP_NO_INDEX=1 and trusted local wheels. All five services started. API, readiness, worker heartbeat, protected metrics, Streamlit health and container AppTest passed. Worker exit 0. Stack stopped and volume retained.
- Verified the CLI integrity, Ruff, mock, paired cache and mock ablation commands, compatible resume, incompatible resume rejection, matched subset command and dry plans for eight, sixteen and thirty-two requests. Demo PowerShell retrieved Q01 line two. Authenticated fixture feedback and restart tests passed. Edge captured [baseline](images/benchmark.png) and [breakdown](images/breakdown.png) locally. No external credentials, live inference, genuine developer sessions or deployment.
- All prior test files and previous phase reports remain byte-identical to the 116-file pre-change snapshot. SHA-256 checks preserve evaluation/dataset, evaluation/results, notebooks and assets. Git no-index was used because the export lacks .git. No deletions or likely credentials found in additions. Selected reports and screenshots are intentional. Runtime checkpoints, installation and browser helper files stay ignored.
- All 137 checklist tasks were reviewed separately by phase. Checked items represent verified local scope only. [Checklist](../AGENTS.md) contains individual evidence and pending reasons. No regression detected. Phase 4 items 10, 13–22, 26–27, 30 and 38 remain open. The conventional baseline, mock pipeline, local timing and measurement code are verified. The pending metrics require genuine inference. End-to-end verification remains local with fixtures until approved live tests.

## Reproduction

Use the [README](../README.md) for installation and test commands. The [methodology](EVALUATION_METHODOLOGY.md), [dataset card](DATASET_CARD.md), [version procedure](DATASET_VERSIONING.md) and [failure analysis](FAILURE_ANALYSIS.md) describe evaluation boundaries. The [API](API_DOCUMENTATION.md), [deployment](DEPLOYMENT.md), [troubleshooting](TROUBLESHOOTING.md) and [demo](DEMO_GUIDE.md) guides describe operations. See [acceptance tasks](USER_ACCEPTANCE_TESTS.md) and [blank feedback form](DEVELOPER_FEEDBACK_TEMPLATE.md).

## File inventory

### Created (47)

- dashboard/benchmarks.py
- docs/ANNOTATION_GUIDE.md
- docs/API_DOCUMENTATION.md
- docs/BENCHMARK_RESULTS.md
- docs/DATASET_CARD.md
- docs/DATASET_VERSIONING.md
- docs/DEMO_GUIDE.md
- docs/DEVELOPER_FEEDBACK_TEMPLATE.md
- docs/EVALUATION_AUDIT.md
- docs/EVALUATION_METHODOLOGY.md
- docs/FAILURE_ANALYSIS.md
- docs/FINAL_PROJECT_REPORT.md
- docs/INTERVIEW_PREPARATION.md
- docs/PHASE_4_REPORT.md
- docs/PRE_PHASE_4_BASELINE.md
- docs/RESUME_EVIDENCE.md
- docs/TROUBLESHOOTING.md
- docs/USER_ACCEPTANCE_TESTS.md
- docs/USER_TESTING_GUIDE.md
- docs/images/benchmark.png
- docs/images/breakdown.png
- evaluation/benchmark/__init__.py
- evaluation/benchmark/__main__.py
- evaluation/benchmark/corpus.py
- evaluation/benchmark/pipeline.py
- evaluation/benchmark/report.py
- evaluation/benchmark/scoring.py
- evaluation/paired.py
- evaluation/quality_v1/annotations.json
- evaluation/quality_v1/inputs.json
- evaluation/quality_v1/manifest.json
- evaluation/reports/v1-ablation/cases.csv
- evaluation/reports/v1-ablation/report.json
- evaluation/reports/v1-ablation/report.md
- evaluation/reports/v1-baseline/cases.csv
- evaluation/reports/v1-baseline/report.json
- evaluation/reports/v1-baseline/report.md
- evaluation/reports/v1-mock/cases.csv
- evaluation/reports/v1-mock/report.json
- evaluation/reports/v1-mock/report.md
- evaluation/reports/v1-offline/cases.csv
- evaluation/reports/v1-offline/report.json
- evaluation/reports/v1-offline/report.md
- evaluation/reports/v1-queue/cases.csv
- evaluation/reports/v1-queue/report.json
- evaluation/reports/v1-queue/report.md
- tests/test_benchmark.py

### Modified (9)

- .gitignore
- AGENTS.md
- README.md
- dashboard/dashboard_app.py
- docs/ARCHITECTURE.md
- docs/BLOCKERS.md
- docs/DECISIONS.md
- docs/DEPLOYMENT.md
- evaluation/visualize.py
