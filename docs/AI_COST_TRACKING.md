# Usage, cost and caching

Each task accumulates request events on the PR context. Inspect result.ai in an opt-in dry-run preview, or join ai_runs.run_id to review_runs.id in SQLite. No complete prompt is saved in telemetry. A preview can contain private evidence. Keep previews disabled unless needed.

```sql
SELECT r.id, r.status, r.duration_ms, r.total_tokens, a.telemetry
FROM review_runs AS r JOIN ai_runs AS a ON a.run_id = r.id
ORDER BY r.id DESC LIMIT 5
```

- calls counts dispatched attempts, including failed attempts. failed_requests includes requests rejected before dispatch. A hit performs no provider call. The request duration covers the call or cache processing and validation. Review duration includes retrieval and review processing. The original duration_ms column also includes preview writing.
- Reported usage requires nonnegative input, output and matching total counts. A request with missing usage gets separately labeled estimates of input and output bytes divided by four, rounded up. The budget uses a different conservative bound. Estimates never become reported usage. If any call has unknown counts, aggregate usage is unavailable and reported_tokens is the known subtotal.
- Each AI_ROUTES entry may contain a price object with input_per_million, output_per_million, currency (three uppercase letters), optional source and effective (ISO date). Use verified rates for the selected deployment. Cost equals the sum of each reported count times its corresponding rate, divided by one million. No default provider prices are supplied. Unknown usage, missing rates or mixed currencies leave total cost unavailable.
- AI_COST_LIMIT is a per-attempt selection ceiling in AI_CURRENCY (default USD). Selection compares the conservative input bound plus reserved output at the configured rates. This does not cap a whole review or replace provider billing controls. Evaluation CLI rates are separate, explicit USD per thousand tokens.

## Memory cache

AI_CACHE_ENTRIES defaults to zero. A positive limit enables process-local LRU storage. AI_CACHE_SECONDS defaults to 300. Expired entries cannot be reused. Rotate AI_CACHE_EPOCH to invalidate keys or restart to clear memory. Set bypass_cache on an internal PR context to skip both reads and writes. Standalone evaluation requests have no repository identity and bypass caching.

SHA-256 keys include repository, head, context version, policy hash, provider, endpoint settings, selected model, prompt version, rendered inputs including changed code and support, generation settings and cache epoch. The value is normalized output without raw prompt, request headers, extra provider fields or usage metadata. It may contain model-generated source excerpts. Downstream line and evidence checks run on every hit. Failed or parser-rejected responses are excluded. No cache is written to disk. The cache is shared within one process, without synchronization between workers.
