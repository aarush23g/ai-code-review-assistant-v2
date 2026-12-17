# Source audit | 16 December 2026

This Windows source export has no Git metadata, nested instructions, private .env, lockfile, tests or scripts directory. The original ignore rules even exclude tests. No working-tree ownership or historical diff can be inferred. A pre-edit snapshot was kept locally for comparison.

The application accepts GitHub App PRs and asks an OpenAI-compatible chat model for a summary and inline observations. Python 3.11, FastAPI, Uvicorn, HTTPX, PyJWT, PyYAML, Pydantic settings and SQLite form the active path. HTTPX handles GitHub directly despite the README's PyGithub mention. Streamlit reads SQLite and stored metrics. No JavaScript build or database server is needed. The two notebooks, duplicated chart assets, saved runs and simulator are analysis resources. Simulations cannot establish observed model performance.

## Original gaps and recommendations

- The service references three absent client methods. The first summary lookup stops a normal publication before inline generation. There is no safe preview. Add fixture-backed client tests and an operator-controlled write gate.
- Head-controlled YAML, no repository allowlist, unchecked hunk lengths, permissive file selection, line zero coerced to one and absent chunk-local coordinates undermine reliability. Limit work, use trusted configuration and check coordinates before posting.
- The provider URL setting is ignored. The mock flag has no implementation. Preserve chat and evaluation interfaces and inject fixtures. Token metrics cover summary only.
- The metrics route and request middleware are unregistered and have broken imports. The Redis module is empty. Redis, tenacity, orjson and client OAuth settings appear unused on the active path. Keep them pending a separate dependency review. CI runs Ruff and Black only. Docker Compose references a private .env. No frontend package manifest exists.
- The evaluator builds synthetic Python patches and dynamically imports prompt builders. It counts any finding as detection. Descriptions may reveal labels. Keep historical artifacts intact and defer benchmark conclusions, job durability and broader architecture work to authorized phases.
