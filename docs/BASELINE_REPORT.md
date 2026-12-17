# Original baseline | 16 December 2026

Windows PowerShell 5.1. No project environment, private .env, Git metadata or installed system pip module. System Python 3.11.9. Used uv venv --managed-python --python 3.11.18 .venv-review and uv pip install --python .venv-review/Scripts/python.exe -r requirements-dev.txt. The install pipeline reported exit 1 while redirecting native progress. Independent uv pip check found all 155 packages compatible. See BLOCKERS.md for setup history.

Commands below use the isolated interpreter. All observations precede application edits.

| Check | Observation |
|---|---|
| git status --short | No repository. Captured original files in ignored .venv/original. |
| python -m compileall -q app dashboard evaluation | No syntax errors |
| python .venv/check.py (local probe) | FastAPI TestClient lifespan, GET /, /health and /openapi.json 200, unsigned POST /webhooks/github 401. Streamlit AppTest reported zero exceptions. |
| Client inspection | Missing list_issue_comments, create_issue_comment and create_pull_request_review_comment. No live publish attempted. |
| Import probe | Active app and evaluator load. Missing aiosqlite, seaborn and app.core.logging.request_id_var in optional modules. |
| evaluate.load_dataset and metrics.compute_metrics | Loaded 59 and 25 records and recalculated metrics on 84 saved entries from run_20260504_121707.json. No new model measurements or label verification. |
| python -m pytest -q | No tests collected (exit 5) |
| python -m ruff check app dashboard evaluation and python -m black --check app dashboard evaluation | Passed, 44 Python files formatted |
| docker compose config --no-env-resolution --quiet | Parsed with obsolete version and inaccessible user Docker config warnings. No image build or deployment. |

The baseline command python -m mypy app dashboard evaluation --no-pretty reported 16 errors in six files. These included SQLite insert IDs, missing YAML types and request context, dashboard dictionary types, config typing, absent client methods and optional installation IDs.

Live GitHub needs installation access, app key and a webhook secret. Inference needs an authorized endpoint and credentials. SQLite needs a writable path. No external calls, benchmark generation or artifact replacement were authorized.
