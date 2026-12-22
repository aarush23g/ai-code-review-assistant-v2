# Decisions

- Compare against the original source snapshot using Git no-index because this export has no .git. Do not initialize a repository.
- Keep the service, schemas, FastAPI task and evaluation interfaces. Exercise the existing model boundary with controlled responses and HTTP fixtures. Never execute PR source.
- Use a trusted base revision for repository policy and the head SHA for review evidence. Restrict publishing to explicitly enabled, allowlisted repositories. A local dry run must never write to GitHub.

## Phase 2

- Keep the reviewer and existing SDK interface. Adapt native endpoints with the existing HTTPX dependency. Only operator-selected routes may receive content.
- Prefer bounded lexical retrieval at the pinned revision. No embeddings, index maintenance or repository execution.
- Default caching off. Keep provider outputs in process when enabled. Store only feedback references and usage metadata by default in SQLite.
- Separate failed evaluations from predictions. Preserve archived results and inspect legacy scores in memory.
- Use the local Black cache under .venv-review. The Windows helper uses cmd because the local PowerShell script policy is Restricted.

Phase 3 stage A | Preserve the local pipeline and verified 95-file snapshot. All 64 tests passed. See PRE_PHASE_3_BASELINE.md.

Phase 3 stage B | Use ordered transactional migrations and a read-only backup importer. 67 passed with PostgreSQL 16.

Phase 3 stage C | Durable mode uses signed body hashes, SQL leases and the existing review function. 70 passed with both databases.

Phase 3 stage D | Reuse Phase 2 keys and accounting with optional Redis TTL storage. 72 passed including cross-process Redis 8 and bypass.

Phase 3 stage E | Use expiring per-user bearer digests, explicit repository grants and feedback permission. 70 offline tests passed.

Phase 3 stage F | Use generated request IDs, sanitized JSON events, worker heartbeat and opt-in retention. 72 offline tests passed.

Phase 3 stage G | Use the existing Streamlit entry point and scoped API for production. All 73 offline tests passed including populated and empty states.

Phase 3 stage H | Compose smoke passed with a local wheel mount. Worker stopped with exit 0. See DEPLOYMENT.md.

Phase 3 stage I | Read-only CI config parsed. Local runner passed 76 tests with ephemeral services. Hosted execution pending.

Phase 3 stage J | 79 tests passed. Six threads submitted 18 events and claimed six unique jobs on both engines. Recovery reused the existing review pipeline.

Phase 3 stage K | Phase 3 complete locally. 64 original, 75 offline and 80 service-enabled tests passed. Hosted CI and live integrations remain unverified. See PHASE_3_REPORT.md.

Phase 4 | Keep historical files immutable. Use separate synthetic inputs and sealed annotations. No live inference, paid benchmarking or external contact authorized.

Use frozen in-memory PR data, a single-process benchmark CLI and SQL queue fixtures. Keep fixture output distinct from real model evidence. Compare only jointly scored cases. Exclude simulated legacy results from charts and retain selected local evidence under evaluation/reports.

## Post-Phase 4 maintenance | NIM compatibility

Use an explicit tri-state route option as the operator's declaration of model support. Avoid model-name heuristics and arbitrary provider payloads. Preserve default cache keys and separate configured variants. Normalize empty choices so reported usage reaches accounting before rejection. Record finish metadata and numeric reasoning counts in existing JSON, with no schema migration. Keep source coordinates and prompts unchanged after verifying RIGHT-side evidence. See [tests and scope](NVIDIA_NIM_COMPATIBILITY.md).

## Maintenance | NVIDIA Build zero-budget evaluation

Accept only the specified prototype model and exact HTTPS endpoint with explicit zero USD rates and the fixed account-holder provenance string. The default pricing tier is commercial. Reject redirects for the prototype client. Keep all genuine calls behind explicit authorization and preserve the paid budget checks. Retain only the fixed free source in the plan, keeping arbitrary commercial source text out of exports. See NVIDIA_NIM_COMPATIBILITY.md.

## Maintenance | Live review diagnostics

Use exact file and chunk coordinates for acceptance. Other evidence matches provide diagnostic counts and hints only. Retain opaque IDs and classifications alongside existing rejection codes. Use advisory unit warnings and versioned prompt instructions for semantic consistency. Do not infer free-tier eligibility from zero rates. See [live review diagnostics](LIVE_REVIEW_DIAGNOSTICS.md).

## Maintenance | Structured output

Keep stable public error codes and add safe validation details to request telemetry. Use the local Pydantic schema as guidance in quality-2.2 before budgeting. Preserve the two older rendered prompts. Reject ambiguous JSON and invalid-only findings. Keep compatibility for ignored extras and partial sets with individual rejection diagnostics. Avoid additional corrective inference because it would expand the authorized request and cost envelope. See [structured output diagnostics](STRUCTURED_OUTPUT_DIAGNOSTICS.md).

## Maintenance | Experiment 3

Use opt-in quality-2.3 to keep earlier request formats reproducible. Require all nine fields in a compact example validated by the same provider-independent model as the response. Reject ambiguous properties without translating aliases. Preserve the validated summary and safe findings with an explicit partial warning. Partial is a terminal queue state. Suppress both publication paths and discard pending cache writes. Keep source-bearing content only in the existing opt-in local preview. See [inline diagnostics](INLINE_CONTRACT_DIAGNOSTICS.md).

## Phase 4 Part A

Use the existing runner and reviewer. Keep the historical corpus offline and binary. Pair raw and numbered quality-2.3 with one seed and model. Process isolation protects scoped overrides. Retain only sanitized prediction metadata after matching. Report unsupported results as unavailable. See [Part A](PART_A_REPORT.md).

## Part B production maintenance

Reuse the existing SQL queue with additive schema version 5. Fence attempts by owner, number and expiry. Prefer uncertain terminal status to an automatic repeat of generation or publication. Reserve each reviewed head before external publication and preserve ambiguous outcomes. Keep the single fleet heartbeat distinct from per-job ownership. Use health-only mode for isolated Compose tests. Reconcile benchmark segments offline into a new directory with unknown totals when any attempt is uncertain. Keep load and backup drills opt-in and separate from routine CI. See PART_B_REPORT.md for tradeoffs.
