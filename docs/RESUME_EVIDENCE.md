# Resume evidence

Use one variant. All evidence is local and excludes live adoption, hosted deployment, real user satisfaction and LLM accuracy.

| ID | Implementation and test | Measurement and boundary |
|---|---|---|
| A | app/ai/providers.py and app/review/llm_reviewer.py, test_contract and test_timeout_and_fallback | Four provider contracts under injected responses. No real endpoints tested. |
| B | evaluation/quality_v1 and evaluation/benchmark/corpus.py, test_integrity and test_executable_contracts | [Integrity run](../evaluation/reports/v1-offline/report.md) covers 20 authored changes in four languages. Four Python behavior checks. Independent annotation pending. |
| C | evaluation/benchmark/scoring.py and report.py, test_hand_scoring and test_ablation_and_resume | [Ruff run](../evaluation/reports/v1-baseline/report.json) matched three of seven provisional findings on eight Python cases. Four mock configurations exercised 80 case/configuration pairs. No live quality claim. |
| D | app/storage/jobs.py and app/worker.py, test_concurrent_claims and test_worker_recovery | Six threads, 18 submissions, six unique claims on each of SQLite and PostgreSQL. Controlled fixtures. No production throughput estimate. |
| E | app/storage/migrate.py and app/storage/redis_client.py, test_transfer and test_shared_cache | Four tables copied from a disposable backup. Real PostgreSQL 16 and Redis 8 in local containers. No customer data. |
| F | evaluation/metrics.py, test_historical_failures and test_legacy_display | Archived May run had 84 failed cases and zero scoreable predictions. [Audit](EVALUATION_AUDIT.md). |

## AI Engineer

- Integrated four model adapters with tested routing, structured output validation and failure handling (A).
- Built a versioned 20-change benchmark across four languages and verified four Python contracts (B).
- Implemented one-to-one finding evaluation and ran four mock pipeline configurations across 80 observations (C).

## Backend Software Engineer

- Implemented leased SQL jobs and verified six unique claims from 18 concurrent submissions on two database engines (D).
- Validated four-table SQLite migration to PostgreSQL 16 and cross-process Redis 8 cache behavior locally (E).

## Applied AI or LLM Engineer

- Diagnosed 84 failed historical evaluations and excluded failed requests from prediction counts (F).
- Built reproducible quality, evidence and latency reports with a tested four-language fixture corpus (B, C).
- Tested four provider interfaces and bounded fallback using controlled responses (A).
