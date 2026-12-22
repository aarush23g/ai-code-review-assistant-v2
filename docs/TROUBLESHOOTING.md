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

## Production incident triage

- Startup failure. Check environment spelling, database and Redis URLs, job and AI timeouts, provider settings, active grant scope and UID 10001 key mount. Use quiet Compose validation. Avoid printing resolved environment values.
- Webhook 401, 403, 413 or 503. Check the HMAC against unchanged bytes, repository scope, payload cap and disabled ingress or SQL availability respectively. A 429 warrants backing off and reviewing proxy client identity. Do not weaken signature checks.
- Stalled jobs. Inspect readiness, redis-cli ping, pg_isready, fleet heartbeat, the scoped job history and queue age. Check WEBHOOK_ENABLED and repository allowlists on both services. Restore dependencies before restarting a worker. A valid lease stays exclusive until timeout plus 30 seconds. Wait for the next claim cycle. Do not edit lease timestamps.
- Transient GitHub transport, 429 and selected 5xx during context fetch can retry with exponential delay and numeric Retry-After. Correct credentials, permission and payload issues separately. Dead attempts stop at JOB_ATTEMPTS. A changed head requires a fresh event.
- Model timeout, rate limit, authentication, empty response, exhaustion, malformed structure or evidence mismatch. Review sanitized diagnostics and recorded usage. No automatic worker replay once generation starts. Partial inline results suppress publication. Never interpret missing findings as clean code.
- Uncertain outcome. Pause ingress and workers. Match review ID, SHA, request and job history against authorized GitHub App-owned summary and inline markers, stored IDs and provider accounting. Preserve reservations and started markers. Escalate ambiguous or partial writes for explicit reconciliation. Do not automatically resubmit or clear database rows.
- Preview failure. Check disk space and ACLs, then inspect retained metrics. Keep production previews disabled. For archive errors use [recovery](BACKUP_AND_RECOVERY.md). For benchmark interruptions use [operations](OPERATIONS.md).
