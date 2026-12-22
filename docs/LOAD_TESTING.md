# Synthetic capacity rehearsal

Run from the project root with Docker Desktop on the local Linux engine. Use a quiet host with postgres:16-alpine and redis:8-alpine available. Run only against the disposable containers created by the script. See [operations](OPERATIONS.md) for commands. The load scenario is bounded to 420 seconds for the async exercise. It submits signed synthetic HTTP events to a local Uvicorn server, warms up once, queues a batch with consumers stopped, then drains with four logical consumers in one process. The mock review coroutine sleeps 2 ms. This measures ingress and SQL queue overhead with the request limiter disabled. It excludes GitHub, inference, provider quotas and production network conditions.

Windows 11, Python 3.11.18, PostgreSQL 16.16 (2 CPUs, 512 MiB), Redis 8.12 (1 CPU, 256 MiB). These are limits. Utilization was not sampled. Evidence in the private local snapshots/rehearsal-56b6221948d743a1805c76c3a34b3263/results.json and results.md. Times are milliseconds except drain and total in seconds.

|Requests|Concurrency|Jobs|Ack p50/p95/p99|HTTP/s|Worker p50/p95/p99|Drain|Jobs/s|Total|
|---:|---:|---:|---|---:|---|---:|---:|---:|
|10|10|10|142.93/156.66/-|61.56|34.31/44.56/-|0.206|48.62|0.368|
|25|25|25|333.43/378.17/-|62.82|42.32/66.48/-|0.556|44.97|0.954|
|50|50|50|620.68/918.49/-|50.02|36.15/58.14/-|0.891|56.09|1.891|
|10 identical|10|1|215.15/246.26/-|38.83|38.54/38.54/-|0.119|8.43|0.376|
|100|25|100|340.95/470.77/494.59|53.29|39.08/64.14/67.89|1.878|53.26|3.754|

All 195 submissions accepted, zero 429s, rejections or HTTP errors. Nine duplicates coalesced. All 186 jobs completed, no terminal failures. A simulated abandoned claim in the 100-job backlog expired and completed on attempt two. First dispatch after restart took 113 ms, which does not measure time until that particular job was reclaimed. Total excludes simulated downtime. Independent pauses of PostgreSQL and Redis caused readiness 503, then 200 after unpause (recovery observed in 139 and 145 ms respectively). These are single local samples, not recovery objectives. The 50-way burst nearly doubled p95 compared with the bounded 25-way backlog. Start with bounded concurrency, monitor SQL connections and queue age, then repeat under representative conditions before setting capacity targets.

## Final code repeat

snapshots/rehearsal-10920f1f698d4b459f82584fd5696b28/results.json records a second successful all run. The same 195 requests produced 186 completed jobs and nine duplicates with zero failures or throttles. Ack p95 for 10, 25, 50, 10 identical and 100 requests was 181.24, 365.05, 865.98, 210.42 and 461.72 ms respectively. At concurrency 25 the 100-job batch handled 53.48 requests/s, with p50 349.35 and p99 485.15 ms. Drain took 1.398 seconds at 71.55 jobs/s, worker p50/p95/p99 30.51/46.88/79.01 ms. First dispatch took 62 ms. PostgreSQL and Redis readiness recovery took 140 and 173 ms. Timing variability across the two runs precludes a speedup claim.
