# Troubleshooting

| Symptom | Diagnosis and action |
|---|---|
| Black hangs or pytest cannot clean temporary files | Use format.cmd --check on Windows. Keep the desktop pytest default and the sandbox override -o cache_dir=.pytest_cache separate. See [retry history](BLOCKERS.md). |
| No job or readiness 503 | Check /health, database URL, schema, worker heartbeat and Redis. Production fails closed. Confirm identical worker and app configuration. |
| Docker pip timeout | Follow [local wheel build](DEPLOYMENT.md). Keep credentials and databases out of build context. |
| No benchmark scores | Check skipped language, failed stages, missing labels and simulated status. The May archive has no successful cases. |
| No provider access | Check only key presence and route availability privately. Use dry-run. No automatic paid retries. |
| Incompatible or interrupted run | Verify the source digest, split, model, rates and flags. See [resumption](EVALUATION_METHODOLOGY.md). Preserve evidence and investigate uncertain requests before any new spend. |
| No benchmark selector | The authenticated production dashboard is repository-only. Run local Streamlit with development settings and no production URL or access grants. |
| Warnings in tests | Starlette references an AnyIO alias. Streamlit uses deprecated Altair themes and Matplotlib uses old Pyparsing calls. Retain warnings until compatible updates have been tested. |
