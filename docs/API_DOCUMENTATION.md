# HTTP API

Start the API as described in the [deployment guide](DEPLOYMENT.md). Local base URL http://127.0.0.1:8000. Inspect /docs or /openapi.json for request schemas. Responses include a generated X-Request-ID. Production clients should use TLS. Keep tokens out of URLs and logs.

| Method and path | Contract |
|---|---|
| GET / and /health | Process greeting and liveness. |
| GET /ready | 200 when required storage, worker heartbeat and Redis checks pass. 503 on missing dependencies. Does not test model access. |
| POST /webhooks/github | GitHub App signs raw JSON with X-Hub-Signature-256. X-GitHub-Event must be pull_request. Require repository.full_name, pull_request.number and installation.id. opened, reopened and synchronize accepted. 202 accepted or ignored. Durable acceptance adds X-Job-ID. 400 unsupported event or invalid payload, 401 bad signature, 403 unauthorized repository, 503 queue unavailable. |
| GET /repos/{owner}/{name}/jobs/{key} | Scoped status, attempts, error category and update time. 404 unknown job. |
| GET /repos/{owner}/{name}/reviews | Scoped summary, reviews, jobs and feedback aggregates. Use before with the smallest returned numeric run ID to page backward. |
| GET /metrics | Authenticated process HTTP counters. |
| GET or POST /reviews/{review_id}/findings/{finding_id}/feedback | Scoped history or creation. POST requires feedback write permission. 201 returns id. 404 unknown reference. Local shared X-Feedback-Token only when individual grants are absent. |

Use a short-lived personal bearer token from the operator. Missing/expired token gives 401, unauthorized access 403, invalid fields 422 and over-limit requests 429. Disabled local feedback returns 503. Only submit a voluntary decision on a real, authorized finding. Use helpful, incorrect, irrelevant, duplicate, accepted or dismissed with an optional explanation up to 1,000 characters.

~~~powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod "$base/health"
$headers = @{ Authorization = "Bearer $env:REVIEW_ACCESS_TOKEN" }
Invoke-RestMethod "$base/repos/org/demo/reviews" -Headers $headers
~~~

Set REVIEW_ACCESS_TOKEN in the client shell through private provisioning. The server stores digests in ACCESS_GRANTS. Replace org/demo with the granted repository. For a non-writing example of the full feedback transaction see tests/test_access.py using an isolated temporary store. There is no public benchmark-execution endpoint.

## Partial reviews

A webhook acknowledgment still means accepted for processing. After completion, repository-scoped review history may show status partial, reason and a warning. Job status partial is terminal, with no automatic job retry. The authenticated history endpoint does not expose source text or the provider output. The validated summary and safe comments are available in the configured local preview. Partial results cannot publish. See [inline contract diagnostics](INLINE_CONTRACT_DIAGNOSTICS.md).
