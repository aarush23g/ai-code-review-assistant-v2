# Final verification · CodeSaver AI

Local results are separated from owner measurements and unexecuted live checks. See [closure report](PART_C_REPORT.md) for the command ledger and [release checklist](RELEASE_CHECKLIST.md) for remaining approvals.

## Fresh Part C results

|Gate|Before|After|
|---|---|---|
|Offline pytest|227 passed, 59.67 s|232 passed, 58.13 s|
|Disposable PostgreSQL and Redis suite|235 passed, 62.90 s|240 passed, 61.05 s|
|Dashboard, access, benchmark, maturity and workflow selection|Existing coverage|53 passed|
|Independent temporary source tree|Unmeasured|232 passed in 61.44 s with the same interpreter|
|Black and Ruff|Prior Part B pass|Pass including deployment/verify.py|
|Mypy|Prior Part B pass|107 source files passed|
|Compilation and dependencies|Existing virtual environment|Compile succeeded. uv found 160 compatible packages.|
|Compose|Prior Part B rehearsals|Five healthy services, verified shutdown and restart|

Five new offline tests also run in the service suite. Their subjects are unknown and zero pricing, history filters, access revocation, read-only local history and comparison tampering. The main suites each emitted 16 upstream deprecation warnings. The temporary tree emitted 17 warnings. These timings are observations from overlapping local processes.

The authenticated dashboard uses the repository endpoint with a scoped token. AppTest used mocked HTTP responses and verified that changing access from valid to 401 or 403 removed tables, metrics, selectors and diagnostics. Backend tests exercised repository grants and feedback permissions. Existing mock publication tests check partial suppression, head changes, reservation and ambiguous writes. No live comment was sent.

The verifyedaab2480de5 project used synthetic settings and disabled ingress. API /health and /ready returned 200, /metrics without authorization returned 401, Streamlit health returned 200 and Redis returned PONG. The worker heartbeat probe passed and the worker exited cleanly. A synthetic PostgreSQL row survived service restart and readiness returned 200 again. The verifier stopped its project without removing volumes. A separate quiet configuration check used the public template as a stand-in mount. No real key was mounted.

## Preserved benchmark evidence

The dataset audit counted quality 1.0.0 with 20 cases (13 positive, seven clean) and historical-1 with 84 (59 positive, 25 clean). They have different inputs and scoring contracts. The live paired experiment used the 20 quality cases only.

The original plans identify NVIDIA NIM, nvidia/nemotron-3.5-lightning-30b-a3b and quality-2.3. Read-only recovery of paired-20261220-193311 and paired-20261220-193311-remaining9 matched the preserved partB-derived report. The recovery tool checked source compatibility, fingerprints and checkpoint digests before aggregation.

|Planned predictions|Saved|Successful|Partial|Uncertain|Complete pairs|
|---:|---:|---:|---:|---:|---:|
|40|39|37|2|1|17|

Q12 improved had an evidence mismatch. Q15 baseline failed JSON or schema validation. Both were partial. Q18 improved has a started marker without a completed checkpoint. Its interruption cause and any unrecorded provider usage remain unknown. None became a successful negative prediction. Across the saved records, 81 requests and 98,675 tokens were reported. Recorded account-tier cost was zero. Total tokens and total expenditure remain unknown. Configured rates cannot independently confirm provider billing.

|Configuration|TP|FP|FN|TN|Precision|Recall|F1|Accuracy|Balanced accuracy|FPR|FNR|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Baseline|5|0|6|6|100%|45.45%|62.50%|64.71%|72.73%|0%|54.55%|
|Improved|7|1|4|5|87.50%|63.64%|73.68%|70.59%|73.48%|16.67%|36.36%|

Recall increased by 18.18 percentage points while precision fell 12.50 points. The comparison contains 11 positives and six clean cases. The accuracy intervals are wide (baseline 41.30–82.69%, improved 46.87–86.72%, 95% intervals). Completion-based selection and provisional labels limit interpretation. No significance or generalization claim is supported. See [evaluation methodology](EVALUATION_METHODOLOGY.md).

## Historical GitHub review activity

The owner reported 13 reviews across development iterations, with seven completed, four partial and two failed. They reported 13 summary issues, 11 inline findings, 54,240 tokens and 17.18 s mean processing duration. Part C did not open the operational database to remeasure these totals. The [historical review diagnostics](LIVE_REVIEW_DIAGNOSTICS.md) and [inline incident report](INLINE_CONTRACT_DIAGNOSTICS.md) document individual earlier observations. The aggregate cannot establish current production reliability or successful publication.

## Earlier synthetic infrastructure run

Read-only inspection of the owner's local rehearsal-8c846ed7b77c4902a84dd1c3e158c802/results.json confirmed 195 accepted submissions, 186 completed unique jobs, nine duplicates and zero failed jobs. Peak acknowledgment throughput was 109.18 requests/s at concurrency 10. Peak synthetic worker throughput was 85.46 jobs/s in the 50-way burst, where acknowledgment p95 was 441.32 ms. At concurrency 25, 100 jobs drained in 1.39 s. The archive recorded schema 5, restored true and checksum verified true.

This run used synthetic HTTP and queue traffic with mocked processing. It does not measure NVIDIA throughput. The two [Part B load drills](LOAD_TESTING.md) recorded different timings. Part C repeated normal regression and Compose checks and avoided unnecessary load or backup repetitions. The previous [restore drill](BACKUP_AND_RECOVERY.md) exercised a fresh database. Hosted disaster recovery, RPO and RTO remain unverified.

## Owner verification on 22 December 2026

The owner reran the offline suite (232 passed in 47.36 s) and the full service-enabled suite (240 passed in 53.43 s). Both exited with code 0 and 16 warnings. The service-enabled count includes the offline tests.

The scoped dashboard used a temporary copy of the 13-review SQLite history. The status filters returned seven complete, four partial and two failed reviews. The invalid-token test returned HTTP 401 and cleared the review display. Two HTTP 403 responses were consistent with the repository restriction test.

The owner counted 177 tracked and 37 untracked readable files. The total matched the 214-file candidate inventory. Windows denied direct access to the temporary candidate, so byte-level equivalence remains unverified. The separate pre-change recovery archive passed its ZIP integrity check with 181 entries.

## Outstanding validation

Independent dataset adjudication, developer acceptance, visual review, live external effects, hosted CI, HTTPS, deployment and final owner approval are still open. The single-host design and non-atomic remote publication boundary remain relevant. No historical attempt was replayed.
