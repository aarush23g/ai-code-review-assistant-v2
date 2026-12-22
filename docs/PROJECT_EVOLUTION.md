# How CodeSaver AI evolved

The original Windows export predates the available Git history. [Source audit](PROJECT_AUDIT.md) and [baseline](BASELINE_REPORT.md) document that starting point. Local commit 6cf20ab already contains the V2 platform. Commit 0440a47 adds NIM reasoning controls and diagnostics. The Part C audit captured subsequent changes in the working tree before release. The phase reports, preserved results and tests provide the finer chronology.

## Decisions and consequences

|Milestone|Starting problem|Change and practical benefit|Verification and limits|
|---|---|---|---|
|[Phase 1](PHASE_1_REPORT.md)|The API started but three referenced comment methods were absent. No tests were collected.|GitHub client methods, trusted settings, diff and line mapping, dry runs and workflow tests in app/github, app/review and tests/test_workflow.py established a safe regression boundary.|33 passed. Fixtures cannot establish a live write.|
|[Phase 2](PHASE_2_REPORT.md)|The initial chat path ignored the configured endpoint and accounted only for summary tokens.|app/ai separated provider adapters, pricing, retrieval and validation. Versioned prompts and scoped caching let tests isolate generation from publication.|64 passed. Real provider response quality remained open.|
|[Phase 3](PHASE_3_REPORT.md)|Local background tasks and SQLite alone offered limited operational recovery.|app/storage, app/worker.py and app/api/access.py added migrations, durable jobs, bounded retries and scoped access. Compose separated workers from API traffic.|75 offline and 80 with services. Hosted verification remained external.|
|[Phase 4](PHASE_4_REPORT.md)|Historical detection counts could not establish location accuracy. Failed evaluations risked misleading conclusions.|evaluation/benchmark separated frozen inputs from reference annotations, added negative cases, matching, exports and baselines.|92 service-enabled tests at the gate. Independent labels, acceptance and end-to-end validation remain open.|
|[Part A](PART_A_REPORT.md)|Case detection, localization and incomplete predictions needed separate interpretation.|The corpus audit, scoring and report modules expose coverage, uncertainty and error categories. Fingerprints and checkpoints preserve experiment identity.|212 offline and 219 with services. Synthetic labels remain provisional.|
|[Part B](PART_B_REPORT.md)|A process interruption could leave remote effects ambiguous. Inherited benchmark settings affected regressions.|Schema 5 fences worker attempts. Publication reservations, recovery inspection, isolated fixtures and restoration rehearsals reduce replay risk.|227 offline and 235 with services. Remote writes and local records remain separate transactions.|
|[Part C](PART_C_REPORT.md)|Raw diagnostics and mixed metric scopes obscured operator decisions.|Shared Streamlit views separate retained totals from filtered history, preserve unknown costs and check the derived comparison against its sources. A release inventory documents dependencies outside the Git index.|See the [final checks](FINAL_VERIFICATION_REPORT.md). The owner checked the authenticated review dashboard. Final visual and release approval remain open.|

## Corrections informed by owner experiments

- [NIM compatibility](NVIDIA_NIM_COMPATIBILITY.md) made reasoning controls optional and isolated cache keys. Explicit NVIDIA Build pricing requires an eligible endpoint and zero rates. Authorization and budget checks still apply.
- [Review diagnostics](LIVE_REVIEW_DIAGNOSTICS.md) traced line evidence and price provenance. [Structured output](STRUCTURED_OUTPUT_DIAGNOSTICS.md) separated decoding, schema and semantic errors.
- [Inline contract](INLINE_CONTRACT_DIAGNOSTICS.md) retained valid summaries while marking incomplete inline work partial. Numbered changed lines and exact evidence checks constrain coordinates without relocating evidence to make it pass.
- [Benchmark recovery](PART_B_REPORT.md) reconciles compatible segments offline. Q18 improved has no saved prediction. Preserving its started marker prevents a silent second attempt.

## Before and after

|Concern|Original export|Current implementation|
|---|---|---|
|Providers|OpenAI-compatible chat|OpenAI, NIM, Anthropic and Ollama adapters|
|Review quality|Summary and inline suggestions|Separate channel outcomes and feedback. General improvement remains unproven.|
|Context|Patch and file selection|Bounded context ranking and chunk limits|
|Structured output|Schema-driven review|Explicit failure classes and versioned contracts|
|Evidence|Loose line handling|Changed RIGHT coordinates, evidence and duplicate checks|
|Persistence|SQLite review metrics|Versioned SQL, feedback, job and publication records|
|Processing|FastAPI background tasks|Local path plus durable worker|
|Authentication|Webhook signature|Signature plus expiring dashboard grants|
|Authorization|No repository allowlist in audit|Repository and feedback scope, explicit publishing|
|Caching|Redis module inactive|Optional local or shared cache with isolated keys|
|Recovery|Missing comment methods interrupted publication|Failure stages, bounded retries and uncertain outcomes|
|Evaluation|Historical any-finding detection|Separate case and finding scores, complete-pair comparison|
|Monitoring|Unregistered metrics path|Protected process metrics, readiness and job events|
|Dashboard|Local SQLite and metrics|Local analytics or authenticated API views|
|Testing|No collected tests|Offline, disposable service and dashboard suites|
|Deployment|Compose expected private configuration|Health-only verifier and single-host release override|
|Documentation|Setup and provider descriptions with discrepancies|Operational runbooks, corpus card, release and evidence records|
