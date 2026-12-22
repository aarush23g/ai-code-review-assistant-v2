# Phase 4 Part A | Evaluation maturity

## Scope and initial gap analysis

Preserved all 137 original checks (35/35, 30/30, 34/34 and 23/38). The original 15 open Phase 4 items remain open. The current Windows workspace already contained uncommitted NIM, diagnostics, authentication, anchored evidence, numbered input and partial-review changes. No production source edits were required. Python 3.11.18 in .venv-review. The supplied 200/207 baseline was reproduced. The 179/186 note in the earlier maintenance checklist predates the additional local tests.

| Part A evidence | Phase 4 mapping | Initial state and action |
|---|---|---|
| A01–A04 | Framework audit, preservation, regression | Existing runner, historical failure checks and reports verified. Added local recovery and hash inventory before source edits. |
| A05–A09 | Integrity, versioning, labels, leakage | Quality pins and group checks existed. Historical projection, combined audit, stricter schema and duplicate keys added. See test_legacy_projection, test_quality_damage, test_integrity and test_no_leakage. Independent label quality remains external. |
| A10–A13 | Reproducible runner, review errors | Production used a process flag absent from the plan. Mock expected patch even for rows. Added explicit scoped propagation, numbered fixture and summary accounting. test_nim_plan_to_wire, test_partial_benchmark and test_structured_counts_and_latency. |
| A14–A19 | Classification, evidence, duplicates, reliability | Existing inline score ignored summaries and could credit wrong evidence. Added independent quote gate, ambiguity, complete binary/channel scores, stage rates, rejection and partial coverage. test_match_channels, test_hand_scoring, test_binary_denominators. |
| A20–A23 | Latency, consumption, cost, uncertainty | Existing totals and two Wilson intervals extended with wall time, per-stage distributions, incomplete usage, bootstrap and calibration support. test_accounting, test_proxy_calibration, test_binary_denominators, test_structured_counts_and_latency. Actual calibration unavailable. |
| A24–A27 | CLI, comparison and safeguards | Existing ordered plan and attempt markers extended with case filters, process batches, caps, fingerprints and checkpoint integrity. test_limits, test_checkpoint_cancel, test_complete_quality_and_resume_integrity, test_zero_guard, test_commercial_budget. |
| A28–A30 | Baselines and paired analysis | Existing Ruff and B through E comparisons retained. Added same-model paired profiles, joint IDs, changes and paired resampling. test_nim_plan_to_wire and controlled results below. Genuine measurement external. |
| A31–A32 | Failure documentation | Added observed and inferred distributions, safe triage and separate read-only owner evidence. test_checkpoint_cancel and historical inspection below. |
| A33–A37 | Visualization and exports | Extended existing local benchmark view and export generator. AppTest, test_atomic_and_csv, test_complete_quality_and_resume_integrity. Visual approval external. |
| A38–A47 | Regression and verification | See gates and plans below. |
| A48–A50 | Documentation and preservation | See inventory, hashes, [methodology](EVALUATION_METHODOLOGY.md), [dataset card](DATASET_CARD.md), [architecture](ARCHITECTURE.md), [triage](FAILURE_ANALYSIS.md) and [operator handover](BENCHMARK_GUIDE.md). |

The older evaluate.py path has separate binary semantics. The prior binding fix already supplies production arguments. The historical run with 84 failures remains unscorable and simulated archives remain excluded. The maintained CLI uses FrozenRepository, production retrieval and chunking, prompts, adapter registry, parser and review service, with scoped overrides in isolated processes. No GitHub delivery or operational database is involved. Matching happens after review and before text removal. Aggregate reports publish after checkpointing.

## Dataset and controlled verification

| Manifest | Total | Positive | Clean | Canonical digest |
|---|---:|---:|---:|---|
| quality 1.0.0 | 20 | 13 | 7 | 57f233de752b7e385939f8805359bae27bfe7ea829d1a348fdab5df0a6d43f65 |
| historical-1 | 84 | 59 | 25 | 614ad69d46ff9b0f5078a8887b9f75e053e824522570d6ddf09c19d91016d79c |

Zero malformed, excluded, duplicate or near-duplicate records detected per corpus. Quality has 14 provisional reference findings. Historical group labels support case-level checks only. These are reused datasets. No independent test set or human adjudication is claimed.

**MOCK ONLY.** Local artifacts in evaluation/artifacts. Source digest 9625e4e1c31251d07d33620b7f7f829e7b9128da464ddd5014cc386440ae6004 matched the final app and benchmark Python sources. Seed 42. Integrity run partA-integrity verified all 20 with no calls. The deterministic provider looks for division by length and deliberately emits duplicate and invalid coordinates. Its counts test accounting and have no predictive interpretation.

| Fixture run | Complete | Partial | Failed | Calls | Case TP / FP / FN / TN |
|---|---:|---:|---:|---:|---|
| partA-history improved | 84 | 0 | 0 | 168 | 0 / 0 / 59 / 25 |
| partA-pair raw | 20 | 0 | 0 | 42 | 1 / 0 / 12 / 7 |
| partA-pair numbered | 19 | 1 | 0 | 42 | 0 / 0 / 12 / 7 |

Independently recounted case cells from rows. Q01 was partial for an out-of-scope coordinate. The 19 comparable case decisions were unchanged. Both profiles parsed 42 documents. The improved path accepted two quotes, consolidated one duplicate and rejected one coordinate. Usage, cost and aggregate calibration were unavailable. No model improvement can be inferred. Mock adapter latency includes local overhead and cannot predict provider runtime.

Synthetic credential dry runs with quality-2.3, NIM nvidia/nemotron-3.5-lightning-30b-a3b, thinking false, cache and fallback off, prototype declaration and context 32768 yielded 42 requests / 1376256 tokens and 84 / 2752512 paired, each at configured USD 0. These are upper bounds. No account or genuine provider validation. The [operator commands](BENCHMARK_GUIDE.md) were exercised through planning only for live modes.

## Historical evidence

Read-only identity and telemetry verification for aarush23g/ai-review-demo using review ID recomputed from repository, PR and full head, exact preview fields, unique joined SQLite row and matching AI telemetry. No raw text exported. Each completed with zero failed calls, evidence rejections or published comments.

| Experiment | PR and head | Review | Files | Summary / preview inline | Calls | Tokens | ms |
|---|---|---|---:|---|---:|---:|---:|
| 9 | 2 eb9e1121e3ef7195d1ca4a32659285c7bce0f556 | a90cd143581ce44da5820cb8 | 1 | 1 / 2 | 2 | 3990 | 17318.93 |
| 10 | 2 f51f37ed323bf59171d126f4aa7bedc5c8276882 | b2b78efc0fced4260b89fc6e | 1 | 0 / 0 | 2 | 3435 | 12401.25 |
| 11 | 3 8ad6f117057d958bfe8abd4248da5edafeb82197 | c6ce9b3b460f207c839eee2f | 3 | 3 / 2 | 4 | 9310 | 22499.47 |

Owner annotations only. Experiment 9 identified a shipping defect plus one incorrect finding. Experiment 10 used corrected code. Experiment 11 reportedly detected four of five seeded defects with no extras, missing negative quantity validation. The owner reported correct coordinates, inconsistent severity and one incorrect suggested test. The owner's 100% precision, 80% recall and 88.89% F1 apply only to that manually classified example. No automated semantic validation, training or pooling with either corpus.

## File inventory and recovery

Created evaluation/benchmark/audit.py for manifests, historical.py for preview inspection, tests/test_maturity.py, docs/BENCHMARK_GUIDE.md and this report. Modified evaluation/benchmark/{__main__,corpus,pipeline,scoring,report}.py for planning, validation, provider parity, metrics and artifacts. Extended dashboard/benchmarks.py. Updated AGENTS.md, README.md and docs/{AI_ARCHITECTURE,ARCHITECTURE,BLOCKERS,DATASET_CARD,DECISIONS,EVALUATION_METHODOLOGY,FAILURE_ANALYSIS}.md. No files deleted.

Ignored local snapshots/partA contains original.zip (CRC checked), history.json, manifest.json, isolated guard sitecustomize.py and startup.py. Restore selectively by extracting the archive to a separate directory and comparing individual prior files before copying. It contains pre-existing work. No environment files, credentials, databases, wheels or previews were included. Ignored run directories also include partA-probe (interrupted Windows worker probe) and partA-probe2 (successful two-worker check). All 761 pre-existing dataset, notebook, preview, report, artifact and result hashes were preserved.

## Verification gate

| Check | Before | Final |
|---|---|---|
| Offline pytest | 200 | 212 |
| Disposable PostgreSQL 16 and Redis 8 including offline | 207 | 219 |
| Black via format.cmd, Ruff, mypy | pass, 99 files typed | pass, 102 files typed |
| uv pip check | 160 compatible | 160 compatible |
| Focused tests | existing suite | 55 existing and 12 new passed across focused checks |
| Compilation | covered by imports | compileall passed |
| FastAPI and dashboard | regression tests | loopback Uvicorn startup and shutdown, health and readiness 200, unsigned webhook 401, Streamlit health 200, AppTest passed |

Sandbox pytest used its separate cache. Initial service run had two additional desktop cache permission warnings. Final runs had 16 upstream deprecations per suite from Starlette/AnyIO, Streamlit/Altair and Matplotlib/Pyparsing. See BLOCKERS.md for corrections. Local verification used temporary storage, synthetic credentials and a Python socket guard against non-loopback connections. No dependency upgrades, provider calls, publication, private configuration changes, commits or pushes. Browser visual inspection was not performed.

All A01 to A50 local implementation checks verified. No local blockers. M01 to M07 require dataset acceptance, spending and quota authorization, genuine improved and optional baseline execution, independent review, visual inspection and result approval. Existing phase checklists remain intact. No subsequent work started.

**PART A IMPLEMENTATION COMPLETE — EXTERNAL VERIFICATION PENDING**
